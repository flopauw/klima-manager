"""Exercise the actual HA WebSocket transport with isolated test users."""
import asyncio
from unittest.mock import Mock

import pytest
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.klima_manager.const import DOMAIN, STORAGE_VERSION
from custom_components.klima_manager.manager import HeatingManager
from custom_components.klima_manager.websocket import register_api

pytestmark = pytest.mark.asyncio


async def test_admin_can_save_and_invalid_write_is_atomic(hass, hass_ws_client):
    client = await hass_ws_client(hass)
    register_api(hass)
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
    manager = HeatingManager(store, {"rooms": [], "rules": []})
    manager.control = Mock(spec=["request_tick", "guard", "active"], active=False, guard=asyncio.Lock())
    entry.runtime_data = manager

    room = {"id": "test", "name": "Test", "fallback": 18, "thermostats": ["climate.test"]}
    config = {"rooms": [room], "rules": []}
    await client.send_json({"id": 1, "type": f"{DOMAIN}/config/save", "config": config})
    saved = await client.receive_json()
    assert saved["success"]
    assert saved["result"] == config

    await client.send_json({"id": 2, "type": f"{DOMAIN}/config/save", "config": {}})
    rejected = await client.receive_json()
    assert not rejected["success"]
    assert rejected["error"]["code"] == "invalid_config"
    await client.send_json({"id": 3, "type": f"{DOMAIN}/config/get"})
    assert (await client.receive_json())["result"] == config
    assert await store.async_load() == config
    manager.control.request_tick.assert_called_once_with()


async def test_non_admin_cannot_save(hass, hass_ws_client, hass_read_only_access_token):
    client = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    register_api(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/config/save", "config": {}})
    rejected = await client.receive_json()
    assert not rejected["success"]
    assert rejected["error"]["code"] == "unauthorized"


async def test_active_read_only_changes_do_not_wake_control(hass, hass_ws_client):
    client = await hass_ws_client(hass)
    register_api(hass)
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
    heat = {"id": "heat", "name": "Heat", "fallback": 18, "thermostats": ["climate.test"]}
    manager = HeatingManager(store, {"rooms": [heat], "rules": []})
    manager.control = Mock(spec=["active", "request_tick", "status", "guard"], active=True, guard=asyncio.Lock())
    manager.control.status.return_value = {"error": None}
    entry.runtime_data = manager
    hass.states.async_set("sensor.rh", "58", {"device_class": "humidity", "unit_of_measurement": "%"})
    observation = {"id": "obs", "name": "Obs", "kind": "observation",
                   "thermostats": [], "humidity_sensor": "sensor.rh"}
    config = {"rooms": [heat, observation], "rules": []}
    await client.send_json({"id": 1, "type": f"{DOMAIN}/config/save", "config": config})
    assert (await client.receive_json())["success"]
    assert "sensor.rh" not in manager.control_entities()
    await client.send_json({"id": 2, "type": f"{DOMAIN}/preview"})
    result = (await client.receive_json())["result"]
    assert result["topology"]["sources"]["sensor.rh"]["value"] == 58
    assert result["rooms"]["obs"]["proposed_actuation"]["commands"] == []
    await client.send_json({"id": 3, "type": f"{DOMAIN}/config/save",
                            "config": {"rooms": [observation], "rules": []}})
    assert not (await client.receive_json())["success"]
    assert await store.async_load() == config
    manager.control.request_tick.assert_not_called()


async def test_live_plant_sources_are_read_only(hass, hass_ws_client):
    client = await hass_ws_client(hass)
    register_api(hass)
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
    room = {"id": "room", "name": "Room", "fallback": 20, "thermostats": ["climate.room"],
            "contacts": ["binary_sensor.window"]}
    baseline = {"rooms": [room], "rules": [
        {"id": "window", "sources": ["binary_sensor.window"], "targets": ["room"]},
    ]}
    manager = HeatingManager(store, baseline)
    manager.control = Mock(spec=["active", "request_tick", "status", "guard"], active=True, guard=asyncio.Lock())
    manager.control.status.return_value = {"error": None}
    entry.runtime_data = manager
    hass.states.async_set("climate.room", "heat", {
        "current_temperature": 19, "temperature": 18, "hvac_modes": ["heat", "off"],
        "supported_features": 1, "min_temp": 5, "max_temp": 30,
    })
    hass.states.async_set("binary_sensor.window", "off", {"device_class": "window"})
    hass.states.async_set("binary_sensor.burner", "on", {"device_class": "running"})
    hass.states.async_set("binary_sensor.fault", "on", {"device_class": "problem"})
    hass.states.async_set("sensor.pump_mode", "heating", {"device_class": "enum", "options": ["heating", "idle"]})
    hass.states.async_set("sensor.circuit_flow", "39.5", {"unit_of_measurement": "°C"})

    await client.send_json({"id": 1, "type": f"{DOMAIN}/devices"})
    devices = {device["entity_id"]: device for device in (await client.receive_json())["result"]}
    assert devices["binary_sensor.burner"]["measurement"] == "status"
    assert devices["binary_sensor.fault"]["measurement"] == "status"
    assert devices["binary_sensor.window"].get("measurement") != "status"
    assert devices["sensor.pump_mode"]["measurement"] == "mode"
    assert devices["sensor.circuit_flow"]["measurement"] == "temperature"

    await client.send_json({"id": 2, "type": f"{DOMAIN}/preview"})
    before = (await client.receive_json())["result"]["rooms"]["room"]
    config = {
        **baseline,
        "rooms": [{**room, "circuit_ids": ["circuit"]}],
        "plants": [
            {"id": "boiler", "name": "Boiler", "kind": "oil", "read_enabled": True,
             "burner_sensor": "binary_sensor.burner"},
            {"id": "pump", "name": "Pump", "kind": "heat_pump", "read_enabled": True,
             "mode_sensor": "sensor.pump_mode", "fault_sensor": "binary_sensor.fault"},
        ],
        "circuits": [{"id": "circuit", "name": "Circuit", "plant_id": "pump", "flow_sensor": "sensor.circuit_flow"}],
    }
    await client.send_json({"id": 3, "type": f"{DOMAIN}/config/save", "config": config})
    assert (await client.receive_json())["success"]
    assert await store.async_load() == config
    assert manager.control_entities() == {"binary_sensor.window"}
    manager.control.request_tick.assert_not_called()

    await client.send_json({"id": 4, "type": f"{DOMAIN}/preview"})
    result = (await client.receive_json())["result"]
    assert result["rooms"]["room"] == before
    sources = result["topology"]["sources"]
    assert set(sources) == {"binary_sensor.burner", "binary_sensor.fault", "sensor.pump_mode", "sensor.circuit_flow"}
    for entity, value in (("binary_sensor.burner", "on"), ("binary_sensor.fault", "on"),
                          ("sensor.pump_mode", "heating"), ("sensor.circuit_flow", 39.5)):
        state = hass.states.get(entity)
        reported = getattr(state, "last_reported", None) or state.last_updated
        assert sources[entity] == {
            "value": value, "unit": state.attributes.get("unit_of_measurement"),
            "reported_at": reported.isoformat(), "status": "ok",
        }


@pytest.mark.parametrize("command", ["devices", "preview"])
async def test_non_admin_cannot_read_plant_api(hass, hass_ws_client, hass_read_only_access_token, command):
    client = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    register_api(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/{command}"})
    rejected = await client.receive_json()
    assert not rejected["success"]
    assert rejected["error"]["code"] == "unauthorized"
