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

    def test_topology_in_current_and_historical_configurations(self):
        def config(prefix):
            return {
                "plants": [{"id": prefix, "name": prefix, "flow_sensor": "sensor."+prefix}],
                "circuits": [{"id": prefix, "name": prefix, "plant_id": prefix}],
                "floors": [{"id": prefix, "name": prefix}],
                "rooms": [{"id": "test", "name": prefix, "floor_id": prefix,
                           "circuit_ids": [prefix], "humidity_sensor": "sensor.rh_"+prefix}],
            }
        data = {"sources": {}, "configuration_at_export": config("private_new"),
                "journal": [{"kind": "configuration_saved", "data": config("private_old")}],
                "current_decisions": {"topology": {"floors": {"private_new": ["test"]},
                                                    "circuits": {"private_new": ["test"]}}},
                "limitations": []}
        result = pseudonymize_export(data)
        self.assertNotIn("private_", str(result))
        cfg = result["configuration_at_export"]
        self.assertEqual(cfg["circuits"][0]["plant_id"], cfg["plants"][0]["id"])
        self.assertEqual(cfg["rooms"][0]["circuit_ids"], [cfg["circuits"][0]["id"]])
        self.assertIn(cfg["rooms"][0]["floor_id"], result["current_decisions"]["topology"]["floors"])
