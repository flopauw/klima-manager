import unittest
from custom_components.klima_manager.actuation import plan_room

class ActuationTests(unittest.TestCase):
    def setUp(self):
        self.room={"thermostats":["climate.a","climate.b"]}
        self.device={"state":"heat","hvac_modes":["heat","off"],"min_temp":5,"max_temp":35,"target_temp_step":.5,"temperature":18,"unit":"°C","supported_features":1}
        self.devices={e:self.device.copy() for e in self.room["thermostats"]}
        self.decision={"actual_temperature":19,"mode":"heat","temperature":21}
    def plan(self):
        return plan_room(self.room,self.decision,self.devices)
    def test_group(self):
        self.assertEqual(len(self.plan()["commands"]),2)
    def test_no_redundant_commands(self):
        self.decision["temperature"]=18
        self.assertEqual(self.plan()["commands"],[])
    def test_rounding(self):
        self.decision["temperature"]=21.3
        self.assertEqual(self.plan()["commands"][0]["data"]["temperature"],21.5)
    def test_unavailable(self):
        self.devices["climate.a"]["state"]="unavailable"
        self.assertEqual(len(self.plan()["commands"]),1)
    def test_no_measurement(self):
        self.decision["actual_temperature"]=None
        self.assertFalse(self.plan()["commands"])
    def test_off(self):
        self.decision.update(mode="off",temperature=None)
        self.assertEqual(self.plan()["commands"][0]["data"],{"hvac_mode":"off"})
    def test_frost_overrides_off(self):
        self.decision.update(mode="off",temperature=None,actual_temperature=6)
        self.assertEqual(self.plan()["commands"][0]["data"],{"hvac_mode":"heat","temperature":9})
    def test_out_of_range(self):
        self.devices["climate.a"]["max_temp"]=20
        self.assertIn("target_out_of_range:climate.a",self.plan()["warnings"])
    def test_unsupported_unit(self):
        self.devices["climate.a"]["unit"]="°F"
        self.assertIn("unsupported_capabilities:climate.a",self.plan()["warnings"])
    def test_unsupported_feature(self):
        self.devices["climate.a"]["supported_features"]=0
        self.assertIn("unsupported_target:climate.a",self.plan()["warnings"])

    def test_missing_step_with_single_target(self):
        from enum import IntFlag
        features = IntFlag("Features", {"TARGET": 1})
        for entity in self.devices:
            device = self.devices[entity]
            device.pop("target_temp_step")
            device.update(supported_features=features(385), current_temperature=22.2, temperature=22, max_temp=30)
        self.decision.update(actual_temperature=22.2, temperature=22)
        self.assertEqual(self.plan(), {"commands": [], "warnings": []})
        self.devices["climate.b"]["target_temp_step"] = None
        self.decision["temperature"] = 21.5
        result = self.plan()
        self.assertEqual(result["warnings"], [])
        self.assertEqual([cmd["data"]["temperature"] for cmd in result["commands"]], [21.5, 21.5])

    def test_bad_metadata_does_not_block_other_devices(self):
        for key, value, warning in [
            ("target_temp_step", 0, "invalid_step"),
            ("target_temp_step", float("nan"), "invalid_step"),
            ("min_temp", None, "invalid_limits"),
            ("hvac_modes", None, "unsupported_mode"),
            ("supported_features", None, "unsupported_target"),
            ("supported_features", 2, "unsupported_target"),
        ]:
            with self.subTest(key=key, value=value):
                self.devices["climate.a"] = {**self.device, key: value}
                result = self.plan()
                self.assertEqual(result["warnings"], [warning + ":climate.a"])
                self.assertEqual([c["entity_id"] for c in result["commands"]], ["climate.b"])
