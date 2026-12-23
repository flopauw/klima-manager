"""Exercise the actual HA WebSocket transport with isolated test users."""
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
    manager.control = Mock(spec=["request_tick"])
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
