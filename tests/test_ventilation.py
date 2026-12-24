import json
import unittest
from datetime import datetime, timedelta, timezone

from custom_components.klima_manager.ventilation import evaluate


class VentilationTests(unittest.TestCase):
    def setUp(self):
        self.settings = {"enabled": True, "notify": True, "target": "notify.test", "persons": ["person.test"]}
        self.room = {"contacts": ["binary_sensor.window"], "ventilation": self.settings}
        self.states = {"person.test": "home", "binary_sensor.window": "off"}
        self.indoor = self.readings(2, 11, 55)
        self.outdoor = self.readings(10, 9.5, 65)
        self.start = datetime(2026, 8, 24, 21, 54, tzinfo=timezone(timedelta(hours=2)))
        self.previous = {}

    @staticmethod
    def readings(temperature, absolute, relative):
        return {key: {"value": value} for key, value in (
            ("temperature", temperature), ("absolute", absolute), ("relative", relative),
        )}

    def evaluate_at(self, minutes, action, due=False):
        result, self.previous = evaluate(self.room, self.indoor, self.outdoor, self.states,
                                         self.start + timedelta(minutes=minutes), self.previous)
        self.assertEqual((result["action"], result["due"]), (action, due), result["reason"])
        return result

    def test_strict_boundaries_and_absolute_delta(self):
        self.outdoor["absolute"]["value"] = 9.8
        self.assertEqual(self.evaluate_at(0, "none")["delta"], 1.2)
        self.outdoor["absolute"]["value"] = 9.5
        for rh in (49, 50, None):
            self.outdoor["relative"]["value"] = rh
            self.evaluate_at(1, "none")
        self.outdoor["relative"]["value"] = 50.1
        self.evaluate_at(2, "open", True)
        self.settings["outdoor_rh"] = None
        self.outdoor["relative"]["value"] = None
        self.evaluate_at(3, "open")

    def test_initial_advice_and_persisted_repeat_do_not_depend_on_temperature(self):
        self.outdoor["temperature"]["value"] = None
        self.evaluate_at(0, "open", True)
        self.previous = json.loads(json.dumps(self.previous))
        self.settings["repeat_minutes"] = 10
        self.evaluate_at(9.99, "open")
        self.evaluate_at(10, "open", True)
        self.evaluate_at(11, "open")

    def test_contact_change_revokes_prior_open_and_close_notifications(self):
        self.evaluate_at(0, "open", True)
        self.states["binary_sensor.window"] = "on"
        self.evaluate_at(4, "airing")
        self.settings["close_delta"] = 0.3
        self.outdoor["absolute"]["value"] = 11.3
        self.evaluate_at(5, "airing")
        self.outdoor["absolute"]["value"] = 11.4
        self.evaluate_at(6, "close", True)
        self.states["binary_sensor.window"] = "off"
        self.evaluate_at(10, "none")
        self.states["binary_sensor.window"] = "on"
        self.evaluate_at(11, "close", True)
        self.evaluate_at(16, "close")
        self.outdoor["absolute"]["value"] = 11
        self.evaluate_at(17, "airing")

    def test_minimum_duration_applies_to_both_contact_positions(self):
        self.settings["minimum_minutes"] = 10
        self.evaluate_at(0, "none")
        self.evaluate_at(9.99, "none")
        self.evaluate_at(10, "open", True)
        self.states["binary_sensor.window"] = "on"
        self.outdoor["absolute"]["value"] = 11.4
        self.evaluate_at(11, "airing")
        self.evaluate_at(20.99, "airing")
        self.evaluate_at(21, "close", True)

    def test_overnight_window_presence_and_invalid_data_gate_advice(self):
        self.settings.update(start="22:00", end="06:00")
        self.evaluate_at(5.99, "none")
        self.evaluate_at(6, "open", True)
        self.states["person.test"] = "away"
        self.evaluate_at(8, "none")
        self.states["person.test"] = "home"
        self.evaluate_at(9, "open", True)
        self.outdoor["absolute"]["value"] = None
        self.assertIsNone(self.evaluate_at(11, "none")["delta"])
        self.outdoor["absolute"]["value"] = 9.5
        self.evaluate_at(12, "open")  # Missing data did not establish a new transition.
        self.evaluate_at(17, "open")
        self.evaluate_at(486, "none")

    def test_notification_withdrawal_and_reminder_after_restart(self):
        self.states["binary_sensor.window"] = "on"
        self.evaluate_at(0, "airing")  # Indoors is 2 °C, outdoors is too warm.
        self.evaluate_at(301, "airing")
        self.outdoor["temperature"]["value"] = 2
        self.evaluate_at(302, "airing")
        self.settings["target"] = ""
        self.evaluate_at(601, "airing")
        self.settings["target"] = "notify.test"
        self.evaluate_at(602, "airing")
        self.previous = json.loads(json.dumps(self.previous))
        self.evaluate_at(901.99, "airing")
        self.evaluate_at(902, "close", True)
        self.previous = json.loads(json.dumps(self.previous))
        self.evaluate_at(903, "close")
        self.settings["repeat_minutes"] = 10
        self.evaluate_at(911.99, "close")
        self.evaluate_at(912, "close", True)
        self.states["binary_sensor.window"] = "off"
        self.evaluate_at(913, "open", True)
        self.states["binary_sensor.window"] = "on"
        self.evaluate_at(914, "airing")

    def test_unknown_contact_still_shows_drying_potential(self):
        self.states["binary_sensor.window"] = "unknown"
        self.assertEqual(self.evaluate_at(0, "none")["delta"], 1.5)
        self.room["contacts"] = []
        self.assertEqual(self.evaluate_at(35, "none")["delta"], 1.5)

    def test_advice_without_enabled_delivery(self):
        self.settings.update(notify=False, start="07:00", end="07:00")
        self.evaluate_at(0, "open")
        self.evaluate_at(10, "open")
        self.settings["enabled"] = False
        self.evaluate_at(11, "none")

    def test_missing_data_does_not_restart_the_cold_timer(self):
        self.states["binary_sensor.window"] = "on"
        self.outdoor["temperature"]["value"] = 2
        self.evaluate_at(0, "airing")
        self.outdoor["absolute"]["value"] = None
        self.evaluate_at(299, "none")
        self.outdoor["absolute"]["value"] = 9.5
        self.evaluate_at(300, "close", True)
        self.settings["target"] = "notify.other"
        self.evaluate_at(301, "airing")
        self.evaluate_at(601, "close", True)

    def test_cold_timer_starts_even_while_away_and_survives_earlier_wet_air(self):
        self.states.update({"binary_sensor.window": "on", "person.test": "away"})
        self.outdoor["temperature"]["value"] = 1.9
        self.evaluate_at(0, "none")
        self.states["person.test"] = "home"
        self.outdoor["absolute"]["value"] = 12
        self.evaluate_at(10, "close", True)
        self.outdoor["absolute"]["value"] = 9
        self.evaluate_at(20, "airing")
        self.evaluate_at(300, "close", True)
        self.evaluate_at(305, "close")
