import json
import unittest
from copy import deepcopy
from datetime import datetime, timezone
from unittest.mock import AsyncMock

from custom_components.klima_manager.actuation import check_takeover, plan_room
from custom_components.klima_manager.manager import HeatingManager
from custom_components.klima_manager.model import validate_config
from custom_components.klima_manager.preview import preview
from custom_components.klima_manager.topology import topology_preview


NOW = datetime(2026, 12, 24, 12, tzinfo=timezone.utc)
HEATING_DEVICE = {
    "state": "heat",
    "current_temperature": 18,
    "temperature": 18,
    "unit": "°C",
    "hvac_modes": ["heat", "off"],
    "supported_features": 1,
    "min_temp": 5,
    "max_temp": 30,
}


def legacy_config():
    return {
        "rooms": [{
            "id": "living", "name": "Living room", "thermostats": ["climate.living"],
            "contacts": ["binary_sensor.window"], "fallback": 21,
        }],
        "rules": [{"id": "window", "sources": ["binary_sensor.window"], "targets": ["living"]}],
    }


def topology_config():
    config = legacy_config()
    config.update(
        floors=[{"id": "ground", "name": "Ground"}, {"id": "upper", "name": "Upper"}],
        plants=[
            {"id": "boiler", "name": "Boiler", "kind": "oil", "read_enabled": True,
             "flow_sensor": "sensor.flow"},
            {"id": "pump", "name": "Pump", "kind": "heat_pump", "read_enabled": False,
             "flow_sensor": "sensor.disabled_flow"},
        ],
        circuits=[
            {"id": "radiators", "name": "Radiators", "plant_id": "boiler"},
            {"id": "underfloor", "name": "Underfloor", "plant_id": "pump"},
        ],
    )
    config["rooms"][0].update(floor_id="ground", circuit_ids=["radiators", "underfloor"])
    config["rooms"].append({
        "id": "storage", "name": "Storage", "kind": "observation", "thermostats": [],
        "floor_id": "upper", "sensor": "sensor.storage_temperature",
        "humidity_sensor": "sensor.storage_humidity",
    })
    return config


class TopologyModelTests(unittest.TestCase):
    def test_read_only_sources_cannot_control_heating(self):
        for sensor in ("sensor.flow", "sensor.disabled_flow", "sensor.storage_humidity"):
            config = topology_config()
            config["rooms"][0]["sensor"] = sensor
            with self.assertRaises(ValueError):
                validate_config(config)
        config = topology_config()
        config["rooms"][1]["contacts"] = ["binary_sensor.observe"]
        config["rules"][0]["sources"] = ["binary_sensor.observe"]
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_duplicates_rejected(self):
        for collection in ("floors", "plants", "circuits"):
            with self.subTest(collection=collection):
                config = topology_config()
                config[collection].append(deepcopy(config[collection][0]))
                with self.assertRaises(ValueError):
                    validate_config(config)

        config = topology_config()
        config["rooms"][0]["circuit_ids"].append("radiators")
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_observation_rooms_reject_heating_configuration(self):
        for fields in (
            {"thermostats": ["climate.storage"]},
            {"fallback": 19},
            {"hold": {"kind": "permanent", "temperature": 19, "created": NOW.isoformat()}},
        ):
            with self.subTest(fields=fields):
                config = topology_config()
                config["rooms"][1].update(fields)
                with self.assertRaises(ValueError):
                    validate_config(config)

        config = topology_config()
        config["rules"][0]["targets"].append("storage")
        with self.assertRaises(ValueError):
            validate_config(config)

    def test_legacy_room_still_requires_a_thermostat(self):
        config = legacy_config()
        config["rooms"][0]["thermostats"].clear()
        with self.assertRaises(ValueError):
            validate_config(config)


class TopologyPreviewTests(unittest.TestCase):
    def test_groups_and_readings(self):
        config = topology_config()
        readings = {
            "sensor.flow": {"state": "42.5", "unit": "°C"},
            "sensor.storage_humidity": {"state": "55", "unit": "%", "device_class": "humidity"},
            "sensor.disabled_flow": {"state": "30", "unit": "°C"},
            "sensor.unconfigured": {"state": "20", "unit": "°C"},
        }
        result = topology_preview(config, readings)
        self.assertEqual(result["floors"], {"ground": ["living"], "upper": ["storage"]})
        self.assertEqual(result["circuits"], {"radiators": ["living"], "underfloor": ["living"]})
        self.assertEqual(result["sources"], {
            "sensor.flow": {"value": 42.5, "unit": "°C", "reported_at": None, "status": "ok"},
            "sensor.storage_humidity": {"value": 55.0, "unit": "%", "reported_at": None, "status": "ok"},
        })

    def test_incomplete_or_incompatible_sources_have_no_value(self):
        config = topology_config()
        for readings in (
            {},
            {
                "sensor.flow": {"state": "unavailable", "unit": "°C"},
                "sensor.storage_humidity": {"state": "55", "unit": "%"},
            },
            {
                "sensor.flow": {"state": "42", "unit": "%"},
                "sensor.storage_humidity": {"state": "55", "unit": "°C", "device_class": "humidity"},
            },
        ):
            with self.subTest(readings=readings):
                sources = topology_preview(config, readings)["sources"]
                self.assertIsNone(sources["sensor.flow"]["value"])
                self.assertIsNone(sources["sensor.storage_humidity"]["value"])
                self.assertNotIn("sensor.disabled_flow", sources)

    def test_observation_never_plans_heat_and_does_not_block_heating_room(self):
        config = topology_config()
        states = {"binary_sensor.window": "off"}
        devices = {"climate.living": HEATING_DEVICE}
        readings = {**devices, "sensor.storage_temperature": {"state": "6", "unit": "°C"}}
        baseline = preview(legacy_config(), states, NOW, readings)["living"]
        result = preview(config, states, NOW, readings)
        self.assertEqual(result["living"], baseline)
        storage = result["storage"]
        self.assertEqual(storage["mode"], "observation")
        self.assertIsNone(storage["temperature"])
        self.assertEqual(storage["actual_temperature"], 6)

        for room in config["rooms"]:
            decision = result[room["id"]]
            decision["proposed_actuation"] = plan_room(room, decision, devices)
        self.assertEqual(storage["proposed_actuation"]["commands"], [])
        self.assertEqual(storage["proposed_actuation"]["warnings"], [])
        self.assertTrue(result["living"]["proposed_actuation"]["commands"])
        check_takeover({"rooms": result})
        with self.assertRaises(ValueError):
            check_takeover({"rooms": {"storage": storage}})


class TopologyPersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_roundtrip_preserves_legacy_and_topology(self):
        for config in (legacy_config(), topology_config()):
            with self.subTest(topology="plants" in config):
                store = AsyncMock()
                manager = HeatingManager(store, config)
                self.assertEqual(manager.configuration(), config)
                self.assertEqual(await manager.replace_configuration(manager.configuration()), config)
                store.async_save.assert_awaited_once_with(config)
                saved = json.loads(json.dumps(store.async_save.await_args.args[0]))
                self.assertEqual(HeatingManager(store, saved).configuration(), config)

    async def test_dangling_references_do_not_change_or_save_config(self):
        config = topology_config()
        store = AsyncMock()
        manager = HeatingManager(store, config)
        for collection, field, invalid in (
            ("rooms", "floor_id", "missing_floor"),
            ("rooms", "circuit_ids", ["radiators", "missing_circuit"]),
            ("circuits", "plant_id", "missing_plant"),
        ):
            with self.subTest(field=field):
                candidate = manager.configuration()
                candidate[collection][0][field] = invalid
                with self.assertRaises(ValueError):
                    await manager.replace_configuration(candidate)
                store.async_save.assert_not_awaited()
                self.assertEqual(manager.configuration(), config)
