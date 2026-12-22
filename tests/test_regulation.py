"""Time-series tests for local radiator sensors and a remote room reading."""
import unittest

from custom_components.klima_manager.actuation import plan_room
from custom_components.klima_manager.operating import room_temperature
from custom_components.klima_manager.regulation import Regulation


class RegulationTests(unittest.TestCase):
    def setUp(self):
        self.reg = Regulation()
        self.room = {"id": "bed", "sensor": "sensor.room", "thermostats": ["climate.a"]}
        self.device = dict(state="heat", hvac_modes=["heat","off"], min_temp=5, max_temp=30,
                           unit="°C", supported_features=1, target_temp_step=.5,
                           temperature=21.5, current_temperature=21.5)
        self.decision = dict(temperature_source="external", mode="heat", temperature=18.5,
                             actual_temperature=17.45, reason="schedule")

    def plan(self, seconds, advance=True, **changes):
        return plan_room(self.room, {**self.decision, **changes}, {"climate.a": self.device},
                         regulation=self.reg, now=seconds, advance=advance)

    def simulate(self, end):
        for t in range(0, end+1, 30):
            result = self.plan(t)
        return result

    def test_persistent_undershoot_and_approach(self):
        self.assertFalse(self.simulate(570)["commands"])
        self.assertEqual(self.plan(600)["commands"][0]["data"]["temperature"],22)
        self.device["temperature"] = 22
        self.assertFalse(self.plan(630,actual_temperature=18.15)["commands"])
        self.assertEqual(self.plan(660,actual_temperature=18.4)["commands"][0]["data"]["temperature"],21.5)
        self.assertLess(self.plan(690,actual_temperature=19)["devices"]["climate.a"]["target"],21.5)

    def test_ceiling_and_reset(self):
        self.device["current_temperature"] = 26
        self.assertEqual(self.simulate(3600)["devices"]["climate.a"]["target"],23.5)
        self.assertEqual(self.plan(3630,temperature=17)["devices"]["climate.a"]["limit"],3)

    def test_no_boost_during_window_vacation_or_frost(self):
        for change, expected in [({"reason":"window","temperature":5},5),
                                 ({"reason":"vacation","temperature":15},18),
                                 ({"actual_temperature":6,"temperature":5},9)]:
            self.simulate(600)
            self.assertEqual(self.plan(630,**change)["devices"]["climate.a"]["target"],expected)
            self.assertFalse(self.reg.tracking)

    def test_stale_and_missing_sensor(self):
        for value, age in [("17.4",1801),("unavailable",1)]:
            result = room_temperature(self.room,{"sensor.room":dict(state=value,age=age,unit="°C"),
                "climate.a":dict(state="heat",unit="°C",current_temperature=21.5)})
            self.assertEqual(result[:2],(21.5,"internal"))
            self.assertTrue(result[2])
            self.simulate(600)
            self.assertEqual(self.plan(630,temperature_source="internal")["devices"]["climate.a"]["target"],18.5)
        self.device["age"] = 3601
        self.assertEqual(self.plan(660)["devices"]["climate.a"]["target"],18.5)

    def test_no_accumulation_from_preview_or_after_control_gap(self):
        self.plan(0)
        for t in range(30,601,30):
            self.plan(t,advance=False)
        self.assertFalse(self.plan(630)["commands"])

    def test_throttle_does_not_block_reductions(self):
        self.simulate(570)
        self.reg.sent["climate.a"] = self.reg.tracking["climate.a"][0], 570
        self.assertTrue(self.plan(600)["devices"]["climate.a"]["waiting"])
        for t in range(630,871,30):
            result = self.plan(t)
        self.assertTrue(result["commands"])
        self.assertTrue(self.plan(880,reason="window",temperature=5)["commands"])
