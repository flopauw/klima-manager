import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from custom_components.klima_manager.migration import capture, import_once, validate_handover


class MigrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_migrate(self):
        config = {"rooms": [], "rules": []}
        control = {"active": True, "legacy": {"automation.heat": "on"}}
        journal = {"records": [{"kind": "configuration_saved"}]}
        items = {"ha_heating_manager.a": config, "ha_heating_manager.control.a": control,
                 "ha_heating_manager.analysis.a": journal}

        class Store:
            def __init__(self, hass, version, name):
                self.name = name
            async def async_load(self):
                return items.get(self.name)
            async def async_save(self, data):
                items[self.name] = data
            async def async_remove(self):
                items.pop(self.name)

        entry = SimpleNamespace(entry_id="a", state=SimpleNamespace(value="not_loaded"), disabled_by=None)
        entity = SimpleNamespace(platform="ha_heating_manager", unique_id="a_room_climate",
                                 entity_id="climate.custom_room")
        entries = [entry]
        hass = SimpleNamespace(config_entries=SimpleNamespace(async_entries=lambda _: entries))
        er = SimpleNamespace(async_get=lambda _: None, async_entries_for_config_entry=lambda *_: [entity])
        with patch.dict(sys.modules, {"homeassistant.helpers": SimpleNamespace(entity_registry=er),
                                     "homeassistant.helpers.storage": SimpleNamespace(Store=Store)}):
            with self.assertRaises(ValueError):
                await capture(hass, entry)
            entry.disabled_by = "user"
            snapshot = await capture(hass, entry)
            self.assertEqual(snapshot["ids"], {"room_climate": "climate.custom_room"})
            items["klima_manager.handover"] = snapshot
            new = SimpleNamespace(entry_id="b")
            store = Store(hass, 1, "klima_manager.b")
            with self.assertRaises(ValueError):
                await import_once(hass, new, store)
            entries.clear()
            await import_once(hass, new, store)
            self.assertEqual(items["klima_manager.b"], config)
            self.assertEqual(items["klima_manager.control.b"], control)
            self.assertEqual(items["klima_manager.analysis.b"], journal)
            self.assertNotIn("klima_manager.handover", items)

    def test_refuse_unfinished_or_invalid_legacy(self):
        for state in ({"active": False, "legacy": {"automation.x":"on"}},
                      {"active": True, "legacy": {"light.x":"on"}}):
            with self.assertRaises(ValueError):
                validate_handover({"config":{"rooms":[],"rules":[]}, "control":state})
