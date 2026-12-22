import unittest
from custom_components.klima_manager.analysis_privacy import pseudonymize_export

class PrivacyTests(unittest.TestCase):
    def test_pseudonyms(self):
        data={"sources":{"climate.private_room":{"current":{"attributes":{"heating_manager_room":"private_room"}}}},"configuration_at_export":{"rooms":[{"id":"private_room","name":"Private name","thermostats":["climate.private_room"]}],"rules":[]},"current_decisions":{"rooms":{"private_room":{"actual_temperature":19}}},"limitations":[]}
        result=pseudonymize_export(data)
        room=result["configuration_at_export"]["rooms"][0]
        self.assertEqual(room["name"],"Raum 01")
        self.assertIn(room["thermostats"][0],result["sources"])
        self.assertIn(room["id"],result["current_decisions"]["rooms"])
        self.assertEqual(data["configuration_at_export"]["rooms"][0]["name"],"Private name")
