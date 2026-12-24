from copy import deepcopy
import json
import unittest

from custom_components.klima_manager.analysis_privacy import pseudonymize_export
from custom_components.klima_manager.manager import HeatingManager, heating_settings
from custom_components.klima_manager.model import validate_config


class AirConfigTests(unittest.TestCase):
    def setUp(self):
        self.base = {"rooms": [{"id": "bed", "name": "Bedroom", "thermostats": ["climate.bed"],
                                "fallback": 18, "contacts": ["binary_sensor.window"]}], "rules": []}
        self.config = deepcopy(self.base)
        self.config["outdoor"] = {"sensor": "sensor.outside_private", "absolute_sensor": "sensor.abs_private"}
        self.config["rooms"][0].update(absolute_sensor="sensor.indoor_private", ventilation={
            "enabled": True, "notify": True, "target": "notify.phone_private",
            "persons": ["person.private"], "outdoor_rh": None, "start": "22:30", "end": "06:00"})

    def test_isolated_from_heating(self):
        manager = HeatingManager(None, self.config)
        self.assertEqual(heating_settings(self.base), heating_settings(manager.configuration()))
        self.assertEqual(manager.control_entities(), {"binary_sensor.window"})
        self.assertIn("person.private", manager.referenced_entities())
        self.assertNotIn("notify.phone_private", manager.referenced_entities())

    def test_invalid_settings(self):
        for key, value in (("enabled", 1), ("notify", "on"), ("target", "switch.power"),
                           ("start", "25:00"), ("open_delta", float("nan")), ("end", "01:60"),
                           ("minimum_minutes", -1), ("outdoor_rh", 101), ("persons", ["sensor.temp"]),
                           ("repeat_minutes", 1.5), ("service", "homeassistant.stop")):
            with self.subTest(key=key):
                config = deepcopy(self.config)
                config["rooms"][0]["ventilation"][key] = value
                with self.assertRaises(ValueError):
                    validate_config(config)
        self.config["outdoor"]["sensor"] = "sensor.indoor_private"
        with self.assertRaises(ValueError):
            validate_config(self.config)

    def test_pseudonyms_cover_history_and_preview(self):
        previous = deepcopy(self.config)
        previous["outdoor"]["sensor"] = "sensor.old_private"
        export = {"sources": {}, "configuration_at_export": self.config, "limitations": [],
                  "current_decisions": {"moisture": {"outdoor": {"temperature": {
                      "sources": ["sensor.outside_private"]}}}},
                  "journal": [{"kind": "configuration_saved", "data": previous}]}
        result = pseudonymize_export(export)
        self.assertNotRegex(json.dumps(result), r"(person\.private|_private)")
        self.assertNotIn("target", result["configuration_at_export"]["rooms"][0]["ventilation"])
