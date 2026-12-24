"""Admin-only local configuration and preview API. No device writes."""
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from .const import DOMAIN
from .alerts import open_window_alerts
from .actuation import plan_room
from .discovery import is_contact, is_humidity, is_mode, is_temperature
from .manager import heating_settings
from .topology import topology_preview

def manager_for(hass):
    entries = [e for e in hass.config_entries.async_entries(DOMAIN)
               if getattr(e, "runtime_data", None) is not None]
    if len(entries) != 1:
        raise ValueError("Klima Manager is not loaded")
    return entries[0].runtime_data

def register_api(hass):
    if hass.data.get(f"{DOMAIN}_api_registered"):
        return
    for handler in (get_config, save_config, get_preview, get_devices, set_hold, get_history, control_status, control_set, analysis_export):
        websocket_api.async_register_command(hass, handler)
    hass.data[f"{DOMAIN}_api_registered"] = True

@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/config/get"})
@websocket_api.require_admin
@websocket_api.async_response
async def get_config(hass, connection, msg):
    try:
        connection.send_result(msg["id"], manager_for(hass).configuration())
    except ValueError as exc:
        connection.send_error(msg["id"], "not_loaded", str(exc))

@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/config/save", vol.Required("config"): dict})
@websocket_api.require_admin
@websocket_api.async_response
async def save_config(hass, connection, msg):
    try:
        manager = manager_for(hass)
        # Serialize role changes with takeover and the running control loop.
        async with manager.control.guard:
            previous = heating_settings(manager.configuration())
            result = await manager.replace_configuration(msg["config"])
            if heating_settings(result) != previous:
                manager.control.request_tick()
        if hasattr(manager,'publish_entities'):
            manager.publish_entities()
        connection.send_result(msg["id"], result)
    except (ValueError, TypeError, KeyError) as exc:
        connection.send_error(msg["id"], "invalid_config", str(exc))

@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/preview"})
@websocket_api.require_admin
@websocket_api.async_response
async def get_preview(hass, connection, msg):
    try:
        manager = manager_for(hass)
        result = sample_preview(hass, manager)
        result["control_error"] = manager.control.status()["error"]
        connection.send_result(msg["id"], result)
    except (ValueError, TypeError, KeyError) as exc:
        connection.send_error(msg["id"], "preview_failed", str(exc))

@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/devices"})
@websocket_api.require_admin
@websocket_api.async_response
async def get_devices(hass, connection, msg):
    result = []
    registry = er.async_get(hass)
    for state in hass.states.async_all():
        domain = state.domain
        if domain not in ("climate", "binary_sensor", "sensor", "person"):
            continue
        registered = registry.async_get(state.entity_id)
        if registered and registered.platform == DOMAIN:
            continue
        measurement = None
        if domain == "sensor":
            if is_temperature(state.attributes):
                measurement = "temperature"
            elif is_humidity(state.attributes):
                measurement = "humidity"
            elif is_mode(state.attributes):
                measurement = "mode"
            else:
                continue
        elif domain == "binary_sensor" and not is_contact(state.attributes):
            measurement = "status"
        device = {"entity_id": state.entity_id, "name": state.name, "domain": domain,
                  "available": state.state not in ("unknown", "unavailable")}
        if measurement:
            device["measurement"] = measurement
        result.append(device)
    connection.send_result(msg["id"], sorted(result, key=lambda x: (x["domain"], x["name"])))

@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/hold/set",
    vol.Required("room_id"): str,
    vol.Required("kind"): vol.In(["auto", "next_phase", "duration", "permanent"]),
    vol.Optional("temperature"): vol.Any(int, float),
    vol.Optional("minutes", default=60): int,
    vol.Optional("override", default=False): bool,
})
@websocket_api.require_admin
@websocket_api.async_response
async def set_hold(hass, connection, msg):
    try:
        manager = manager_for(hass)
        result = await manager.set_hold(msg["room_id"], dt_util.now(), msg["kind"],
                                                msg.get("temperature"), msg["minutes"], msg["override"])
        manager.control.request_tick()
        if hasattr(manager,'publish_entities'):
            manager.publish_entities()
        connection.send_result(msg["id"], result)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        connection.send_error(msg["id"], "invalid_hold", str(exc))

@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/history", vol.Required("room_id"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def get_history(hass, connection, msg):
    try:
        connection.send_result(msg["id"], manager_for(hass).history.export(msg["room_id"]))
    except ValueError as exc:
        connection.send_error(msg["id"], "not_loaded", str(exc))

def sample_preview(hass, manager):
    states, readings = {}, {}
    now = dt_util.now()
    control = getattr(manager, "control", None)
    regulation = getattr(control, "regulation", None)
    advance = getattr(control, "in_control_tick", False)
    clock = hass.loop.time() if regulation else 0
    for entity in manager.referenced_entities():
        state = hass.states.get(entity)
        if state is not None:
            states[entity] = state.state
            reported = getattr(state, "last_reported", None) or state.last_updated
            readings[entity] = {"state": state.state, "last_changed": state.last_changed,
                                "device_class": state.attributes.get("device_class"),
                                "current_temperature": state.attributes.get("current_temperature"),
                                "unit": state.attributes.get("unit_of_measurement") if state.domain == "sensor" else hass.config.units.temperature_unit,
                                "options": state.attributes.get("options"), "reported_at": reported.isoformat(),
                                "age": now.timestamp() - reported.timestamp()}
    results = manager.evaluate(states, now, readings)
    config = manager.configuration()
    devices = {}
    for room in config["rooms"]:
        for entity in room["thermostats"]:
            state = hass.states.get(entity)
            if state is not None:
                devices[entity] = {**state.attributes, "state": state.state,
                                   "age": readings[entity]["age"],
                                   "unit": hass.config.units.temperature_unit}
        results[room["id"]]["proposed_actuation"] = plan_room(
            room, results[room["id"]], devices, regulation=regulation, now=clock, advance=advance
        )
    return {"preview_only": not getattr(getattr(manager,"control",None),"active",False), "rooms": results,
            "topology": topology_preview(config, readings),
            "alerts": open_window_alerts(config, readings, now)}

@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/control/status"})
@websocket_api.require_admin
@websocket_api.async_response
async def control_status(hass, connection, msg):
    connection.send_result(msg["id"], manager_for(hass).control.status())

@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/control/set",vol.Required("active"):bool,vol.Optional("legacy",default=[]):[str]})
@websocket_api.require_admin
@websocket_api.async_response
async def control_set(hass, connection, msg):
    try:
        runtime=manager_for(hass).control
        if msg["active"]:
            await runtime.activate(msg["legacy"])
        else:
            await runtime.disable()
        connection.send_result(msg["id"],runtime.status())
    except Exception as exc:
        connection.send_error(msg["id"],"control_failed",str(exc))

@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/analysis/export",
    vol.Optional("days",default=7): vol.All(int,vol.Range(min=1,max=30)),
    vol.Optional("include_presence",default=False): bool,
    vol.Optional("extras",default=[]): [str],
    vol.Optional("pseudonymize",default=True): bool,
    vol.Optional("profile",default="full"): vol.In(["full","human","ai"]),
})
@websocket_api.require_admin
@websocket_api.async_response
async def analysis_export(hass,connection,msg):
    try:
        from .analysis_export import build_export
        result=await build_export(hass,manager_for(hass),msg["days"],msg["include_presence"],msg["extras"],msg["pseudonymize"])
        from .analysis_package import make_package
        archive=await hass.async_add_executor_job(make_package,result,msg["profile"])
        connection.send_result(msg["id"],{"zip_base64":archive,"coverage":result.get("coverage",{})})
    except Exception as exc:
        connection.send_error(msg["id"],"export_failed",str(exc))
