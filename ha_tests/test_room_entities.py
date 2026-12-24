"""Verify room entity registration follows the configured room role."""
from unittest.mock import patch

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_component

from custom_components.klima_manager.const import DOMAIN, STORAGE_VERSION


@pytest.mark.asyncio
@pytest.mark.usefixtures("enable_custom_integrations")
async def test_room_role_changes_update_entities(hass, hass_ws_client):
    for component in ("frontend", "panel_custom", "recorder"):
        mock_component(hass, component)
    await hass_ws_client(hass)
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    registry = er.async_get(hass)

    def room_entities(room):
        prefix = f"{entry.entry_id}_{room}_"
        return {
            entity.unique_id.removeprefix(prefix): entity.entity_id
            for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
            if entity.unique_id.startswith(prefix)
        }

    heating = {"id": "test", "name": "Test", "fallback": 18,
               "thermostats": ["climate.test"], "sensor": "sensor.room_temperature"}
    observation = {"id": "test", "name": "Test", "kind": "observation",
                   "thermostats": [], "sensor": "sensor.room_temperature", "contacts": []}
    another_room = {"id": "other", "name": "Other", "fallback": 18,
                    "thermostats": ["climate.other"]}
    store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
    await store.async_save({"rooms": [heating, another_room], "rules": []})
    hass.states.async_set("sensor.room_temperature", "21.5", {
        "device_class": "temperature", "unit_of_measurement": "°C",
    })

    with (
        patch("homeassistant.components.panel_custom.async_register_panel"),
        patch("homeassistant.components.http.HomeAssistantHTTP.async_register_static_paths"),
        patch("homeassistant.components.frontend.async_remove_panel"),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        manager = entry.runtime_data

        async def change_rooms(rooms):
            await manager.replace_configuration({"rooms": rooms, "rules": []})
            manager.publish_entities()
            await hass.async_block_till_done()

        before = room_entities("test")
        unaffected = room_entities("other")
        assert set(before) == set(unaffected) == {
            "actual", "target", "reason", "next", "compensation", "climate", "window", "fault",
        }
        assert all(hass.states.get(entity_id) is not None for entity_id in before.values())

        await change_rooms([observation, another_room])
        assert room_entities("test") == {"actual": before["actual"]}
        assert float(hass.states.get(before["actual"]).state) == 21.5
        assert all(hass.states.get(entity_id) is None for key, entity_id in before.items() if key != "actual")

        await change_rooms([heating, another_room])
        assert room_entities("test") == before
        assert all(hass.states.get(entity_id) is not None for entity_id in before.values())

        await change_rooms([dict(observation, sensor=None), another_room])
        assert room_entities("test") == {}
        assert all(hass.states.get(entity_id) is None for entity_id in before.values())
        assert room_entities("other") == unaffected

        assert await hass.config_entries.async_unload(entry.entry_id)
