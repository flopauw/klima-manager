import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from custom_components.klima_manager.analysis_privacy import pseudonymize_export
from custom_components.klima_manager.manager import HeatingManager
from custom_components.klima_manager.model import validate_config
from custom_components.klima_manager.topology import topology_preview


NOW = datetime(2026, 12, 24, 12, tzinfo=timezone.utc)


def plant_config():
    return {
        "rooms": [{
            "id": "living", "name": "Wohnzimmer", "thermostats": ["climate.living"],
            "contacts": ["binary_sensor.window"], "fallback": 21,
            "circuit_ids": ["radiators", "floor_heat"],
        }],
        "rules": [{"id": "window", "sources": ["binary_sensor.window"], "targets": ["living"]}],
        "plants": [
            {
                "id": "boiler", "name": "Ölkessel", "kind": "oil", "read_enabled": True,
                "flow_sensor": "sensor.private_boiler_flow", "return_sensor": "sensor.private_boiler_return",
                "storage_sensor": "sensor.private_storage", "burner_sensor": "binary_sensor.private_burner",
                "fault_sensor": "binary_sensor.private_boiler_fault",
            },
            {
                "id": "pump", "name": "Wärmepumpe", "kind": "heat_pump", "read_enabled": True,
                "flow_sensor": "sensor.private_pump_flow", "mode_sensor": "sensor.private_pump_mode",
                "fault_sensor": "binary_sensor.private_pump_fault",
            },
            {
                "id": "disabled", "name": "Zweite Wärmepumpe", "kind": "heat_pump",
                "mode_sensor": "sensor.private_disabled_mode",
            },
        ],
        "circuits": [
            {"id": "radiators", "name": "Heizkörper", "plant_id": "boiler",
             "flow_sensor": "sensor.private_radiator_flow"},
            {"id": "floor_heat", "name": "Fußbodenheizung", "plant_id": "boiler",
             "return_sensor": "sensor.private_floor_return"},
            {"id": "pump_circuit", "name": "Pumpenkreis", "plant_id": "pump"},
            {"id": "disabled_circuit", "name": "Deaktivierter Kreis", "plant_id": "disabled",
             "flow_sensor": "sensor.private_disabled_flow"},
        ],
    }


class PlantPreviewTests(unittest.TestCase):
    def test_oil_and_heat_pump_with_partial_telemetry_and_multiple_circuits(self):
        def reported(state, age=0, **attributes):
            timestamp = NOW - timedelta(seconds=age)
            return {"state": state, "age": age, "reported_at": timestamp.isoformat(), **attributes}

        config = plant_config()
        manager = HeatingManager(AsyncMock(), config)
        readings = {
            "sensor.private_boiler_flow": reported("58.5", unit="°C"),
            "sensor.private_boiler_return": reported("42", age=1801, unit="°C"),
            "sensor.private_storage": reported("49", unit="°C"),
            "binary_sensor.private_burner": reported("on"),
            "binary_sensor.private_boiler_fault": reported("off"),
            "sensor.private_pump_flow": reported("unavailable", unit="°C"),
            "sensor.private_pump_mode": reported("heating", device_class="enum", options=["heating", "idle"]),
            "sensor.private_radiator_flow": reported("40", unit="°C"),
            "sensor.private_floor_return": reported("29", unit="°C"),
            "sensor.private_disabled_mode": reported("idle", device_class="enum"),
            "sensor.private_disabled_flow": reported("33", unit="°C"),
        }
        topology = topology_preview(manager.configuration(), readings)
        sources = topology["sources"]
        expected = {
            "sensor.private_boiler_flow": (58.5, "°C", "ok"),
            "sensor.private_boiler_return": (None, "°C", "stale"),
            "sensor.private_storage": (49, "°C", "ok"),
            "binary_sensor.private_burner": ("on", None, "ok"),
            "binary_sensor.private_boiler_fault": ("off", None, "ok"),
            "sensor.private_pump_flow": (None, "°C", "unavailable"),
            "sensor.private_pump_mode": ("heating", None, "ok"),
            "binary_sensor.private_pump_fault": (None, None, "unavailable"),
            "sensor.private_radiator_flow": (40, "°C", "ok"),
            "sensor.private_floor_return": (29, "°C", "ok"),
        }
        self.assertEqual(set(sources), set(expected))
        for entity, (value, unit, status) in expected.items():
            with self.subTest(entity=entity):
                timestamp = readings.get(entity, {}).get("reported_at")
                self.assertEqual(sources[entity], {
                    "value": value, "unit": unit, "status": status,
                    "reported_at": timestamp,
                })
        self.assertEqual(topology["circuits"], {
            "radiators": ["living"], "floor_heat": ["living"], "pump_circuit": [], "disabled_circuit": [],
        })
        self.assertEqual(manager.referenced_entities(), set(expected) | {"climate.living", "binary_sensor.window"})
        self.assertEqual(manager.control_entities(), {"binary_sensor.window"})

    def test_incompatible_live_sources_report_unavailable(self):
        readings = {
            "binary_sensor.private_burner": {"state": "on", "device_class": "opening"},
            "binary_sensor.private_boiler_fault": {"state": "problem", "device_class": "problem"},
            "sensor.private_pump_mode": {"state": "defrost", "device_class": "enum", "options": ["heating", "idle"]},
            "sensor.private_radiator_flow": {"state": "40", "unit": "%"},
            "sensor.private_floor_return": {"state": "nan", "unit": "°C"},
        }
        sources = topology_preview(plant_config(), readings)["sources"]
        for entity in readings:
            with self.subTest(entity=entity):
                self.assertEqual(sources[entity]["status"], "unavailable")
                self.assertIsNone(sources[entity]["value"])

    def test_rejects_misconfigured_sources_even_without_read_permission(self):
        for group, index, field, value in (
            ("plants", 0, "burner_sensor", "sensor.burner"),
            ("plants", 0, "mode_sensor", "sensor.mode"),
            ("plants", 1, "burner_sensor", "binary_sensor.burner"),
            ("plants", 1, "fault_sensor", "binary_sensor.window"),
            ("plants", 2, "fault_sensor", "binary_sensor.window"),
            ("circuits", 0, "return_sensor", "binary_sensor.window"),
            ("circuits", 0, "flow_sensor", "sensor.private_pump_mode"),
            ("rooms", 0, "sensor", "sensor.private_disabled_flow"),
            ("rooms", 0, "humidity_sensor", "sensor.private_floor_return"),
        ):
            with self.subTest(group=group, index=index, field=field, value=value):
                config = plant_config()
                config[group][index][field] = value
                with self.assertRaises(ValueError):
                    validate_config(config)

    def test_export_pseudonymizes_active_and_inactive_plant_and_circuit_sources(self):
        config = plant_config()
        historical_config = plant_config()
        historical_config["plants"][0]["storage_sensor"] = "sensor.private_old_storage"
        historical_config["circuits"][0]["flow_sensor"] = "sensor.private_old_radiator"
        data = {
            "configuration_at_export": config,
            "current_decisions": {"topology": topology_preview(config, {})},
            "journal": [{"kind": "configuration_saved", "data": historical_config}],
            "sources": {},
            "limitations": [],
        }

        result = pseudonymize_export(data)

        self.assertNotIn("private_", json.dumps(result))
        saved = result["configuration_at_export"]
        sources = result["current_decisions"]["topology"]["sources"]
        self.assertIn(saved["plants"][0]["burner_sensor"], sources)
        self.assertIn(saved["circuits"][0]["flow_sensor"], sources)
        self.assertNotIn(saved["circuits"][3]["flow_sensor"], sources)
        self.assertEqual(config["plants"][0]["storage_sensor"], "sensor.private_storage")

    def test_export_pseudonymizes_mode_values_in_preview_and_recorder_data(self):
        config = plant_config()
        current_entity = config["plants"][1]["mode_sensor"]
        historical_config = plant_config()
        historical_entity = "sensor.private_old_mode"
        historical_config["plants"][1]["mode_sensor"] = historical_entity
        mode = "Private current mode"
        previous_mode = "Private previous mode"
        readings = {current_entity: {"state": mode, "device_class": "enum"}}
        data = {
            "configuration_at_export": config,
            "current_decisions": {"topology": topology_preview(config, readings)},
            "journal": [{"kind": "configuration_saved", "data": historical_config}],
            "sources": {
                current_entity: {"current": {"state": mode}, "history": [
                    {"state": previous_mode}, {"state": mode}, {"state": "unknown"},
                ]},
                historical_entity: {"current": None, "history": [
                    {"state": previous_mode}, {"state": "unavailable"},
                ]},
                "binary_sensor.private_burner": {"current": {"state": "on"}, "history": []},
            },
            "limitations": [],
        }

        result = pseudonymize_export(data)

        saved = result["configuration_at_export"]
        saved_current = saved["plants"][1]["mode_sensor"]
        saved_historical = result["journal"][0]["data"]["plants"][1]["mode_sensor"]
        topology_sample = result["current_decisions"]["topology"]["sources"][saved_current]
        self.assertEqual(topology_sample["value"], "Modus 01")
        self.assertEqual(result["sources"][saved_current], {
            "current": {"state": "Modus 01"}, "history": [
                {"state": "Modus 02"}, {"state": "Modus 01"}, {"state": "unknown"},
            ],
        })
        self.assertEqual(result["sources"][saved_historical], {
            "current": None, "history": [{"state": "Modus 02"}, {"state": "unavailable"}],
        })
        saved_burner = saved["plants"][0]["burner_sensor"]
        self.assertEqual(result["sources"][saved_burner]["current"]["state"], "on")
        self.assertNotIn(mode, json.dumps(result))
        self.assertNotIn(previous_mode, json.dumps(result))
        self.assertEqual(data["sources"][current_entity]["current"]["state"], mode)
