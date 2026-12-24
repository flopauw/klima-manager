import unittest
from datetime import datetime, timedelta, timezone
from custom_components.klima_manager.alerts import open_window_alerts
from test_model import sample
class AlertTests(unittest.TestCase):
    def test_long_open(self):
        now=datetime.now(timezone.utc)
        self.assertEqual(open_window_alerts(sample(),{"binary_sensor.a":{"state":"on","last_changed":now-timedelta(minutes=31)}},now),[{"code":"window_open_long","entity_id":"binary_sensor.a"}])
    def test_short_or_closed(self):
        now=datetime.now(timezone.utc)
        self.assertEqual(open_window_alerts(sample(),{"binary_sensor.a":{"state":"on","last_changed":now-timedelta(minutes=5)},"binary_sensor.b":{"state":"off","last_changed":now-timedelta(days=1)}},now),[])

    def test_observation_contact_does_not_create_heating_alert(self):
        now = datetime.now(timezone.utc)
        config = sample()
        config["rooms"].append({"kind": "observation", "contacts": ["binary_sensor.observe"]})
        open_contact = {"state": "on", "last_changed": now - timedelta(minutes=31)}
        readings = {"binary_sensor.a": open_contact, "binary_sensor.observe": open_contact}
        self.assertEqual(open_window_alerts(config, readings, now),
                         [{"code": "window_open_long", "entity_id": "binary_sensor.a"}])
