"""Local, opt-in diagnostic export. No external transmission."""
from datetime import timedelta
from homeassistant.components.recorder import history
from homeassistant.components.recorder import get_instance
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

ATTRS={"current_temperature","temperature","target_temp_high","target_temp_low",
       "hvac_action","hvac_modes","preset_mode","unit_of_measurement","device_class",
       "regulation_reason","regulation_fault","control_active","per_thermostat",
       "heating_manager_room","valve_position","position","min_temp","max_temp","target_temp_step"}

def serialize_state(state, person=False):
    if person:
        value=state.state if state.state in ("home","unknown","unavailable") else "away"
        attrs={}
    else:
        value=state.state
        attrs={k:v for k,v in state.attributes.items() if k in ATTRS}
    return {"time":state.last_updated.isoformat(),"state":value,"attributes":attrs}

async def build_export(hass,manager,days,include_presence,extras,pseudonymize=False):
    from .websocket import sample_preview
    from .const import DOMAIN
    now=dt_util.utcnow()
    start=now-timedelta(days=days)
    config=manager.configuration()
    ids=manager.referenced_entities()
    registry=er.async_get(hass)
    entries=hass.config_entries.async_entries(DOMAIN)
    entry_ids={e.entry_id for e in entries}
    for item in registry.entities.values():
        if item.config_entry_id in entry_ids and item.platform==DOMAIN:
            ids.add(item.entity_id)
    for entity in extras:
        state=hass.states.get(entity)
        if state is None or state.domain!="sensor":
            raise ValueError("Additional source must be an existing sensor: "+entity)
        if state.attributes.get("device_class") not in ("temperature","humidity","power","energy") and state.attributes.get("unit_of_measurement") not in ("°C","°F","%","W","kW","Wh","kWh"):
            raise ValueError("Unsupported additional sensor: "+entity)
        ids.add(entity)
    if not include_presence:
        ids={e for e in ids if not e.startswith("person.")}
        for room in config["rooms"]:
            room["persons"]=[]
    ids=sorted(ids)
    if len(ids)>200:
        raise ValueError("Too many sources; maximum 200")
    result={"schema":"klima-manager.analysis.v1","generated_at":now.isoformat(),
            "period":{"start":start.isoformat(),"end":now.isoformat()},
            "integration_version":manager.version,"timezone":str(hass.config.time_zone),"temperature_unit":str(hass.config.units.temperature_unit),
            "configuration_at_export":config,"current_decisions":sample_preview(hass,manager),
            "current_control":{k:v for k,v in manager.control.status().items() if k!="legacy"},
            "parameters":{"compensation_limit_celsius":3,"fallback_tick_seconds":30},
            "sources":{},"limitations":["Configuration is the current snapshot, not historical configuration.","Recorder retention, exclusions and downtime may cause gaps.","Heating action is not a measurement of energy use.","Proposed commands are not proof of executed commands.","Presence, if included, is reduced to home/away/unknown/unavailable."]}
    if not include_presence:
        for room in result["current_decisions"]["rooms"].values():
            room.pop("away",None)
        result["limitations"].append("Presence omitted; heating schedules can indirectly indicate occupancy.")
    for entity in ids:
        state=hass.states.get(entity)
        result["sources"][entity]={"current":serialize_state(state,entity.startswith("person.")) if state else None,"history":[]}
    def read_history():
        return history.get_significant_states(hass,start,now,entity_ids=ids,
            include_start_time_state=True,significant_changes_only=False,minimal_response=False,no_attributes=False)
    if ids:
        records=await get_instance(hass).async_add_executor_job(read_history)
        count=sum(len(v) for v in records.values())
        if count>75000:
            raise ValueError("Export too large; choose a shorter period")
        for entity in ids:
            result["sources"][entity]["history"]=[serialize_state(s,entity.startswith("person.")) for s in records.get(entity,[])]
        result["coverage"]={"requested_sources":len(ids),"recorded_sources":sum(bool(v["history"]) for v in result["sources"].values()),"state_records":count,"missing_history":[e for e,v in result["sources"].items() if not v["history"]]}
    journal=getattr(manager,"journal",None)
    result["journal"]=[]
    if journal:
        snap=journal.snapshot()
        result["journal_started"]=snap["started"]
        for item in snap["records"]:
            if not start.isoformat()<=item["time"]<=now.isoformat():
                continue
            if not include_presence and item["kind"] in ("configuration_saved","integration_setup"):
                for room in item["data"].get("rooms",[]):
                    room["persons"]=[]
            result["journal"].append(item)
    result["limitations"].append("Journal is limited to 30 days and 20,000 entries; service completion is not physical device confirmation. Recent records may be lost on abrupt shutdown.")
    # Delivery endpoints have no diagnostic value, even in a full export.
    configs = [config] + [item["data"] for item in result["journal"]
                          if item["kind"] in ("configuration_saved", "integration_setup")]
    for snapshot in configs:
        for room in snapshot["rooms"]:
            ventilation = room.get("ventilation", {})
            ventilation.pop("target", None)
            if not include_presence:
                ventilation.pop("persons", None)
    if not include_presence:
        for sample in result["current_decisions"].get("moisture", {}).get("rooms", {}).values():
            sample.pop("ventilation", None)
    if pseudonymize:
        from .analysis_privacy import pseudonymize_export
        result=pseudonymize_export(result)
    return result
