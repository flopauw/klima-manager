import unittest

from custom_components.klima_manager.moisture import moisture_preview


def sample(value, unit, age=0, device_class=None):
    return {"state": value, "unit": unit, "age": age, "device_class": device_class}


class MoisturePreviewTests(unittest.TestCase):
    def test_prefers_fresh_direct_absolute_and_calculates_from_fahrenheit(self):
        config = {"outdoor": {"absolute_sensor": "sensor.outdoor_absolute"}, "rooms": [{
            "id": "room", "sensor": "sensor.room_temperature", "humidity_sensor": "sensor.room_relative",
            "absolute_sensor": "sensor.room_absolute",
        }]}
        readings = {
            "sensor.outdoor_absolute": sample("4.1", "g/m3", 1800),
            "sensor.room_temperature": sample("68", "°F", 0),
            "sensor.room_relative": sample("50", "%", 300, "humidity"),
            "sensor.room_absolute": sample("10", "g/m³", 1801),
        }

        result = moisture_preview(config, readings, {})

        self.assertEqual(result["outdoor"]["absolute"], {
            "value": 4.1, "unit": "g/m³", "age": 1800,
            "method": "direct", "sources": ["sensor.outdoor_absolute"],
        })
        inside = result["rooms"]["room"]
        self.assertEqual(inside["temperature"]["value"], 20)
        self.assertEqual(inside["temperature"]["unit"], "°C")
        self.assertEqual(inside["relative"]["value"], 50)
        self.assertAlmostEqual(inside["absolute"]["value"], 8.6, places=1)
        self.assertEqual(inside["absolute"]["method"], "calculated")
        self.assertEqual(inside["absolute"]["age"], 300)
        self.assertEqual(inside["absolute"]["sources"], ["sensor.room_temperature", "sensor.room_relative"])

        readings.update({"sensor.room_absolute": sample("10", "g/m³", 1800)})
        inside = moisture_preview(config, readings, {})["rooms"]["room"]
        self.assertEqual(inside["absolute"]["value"], 10)
        self.assertEqual(inside["absolute"]["method"], "direct")

    def test_rejects_invalid_and_misaligned_samples(self):
        config = {"rooms": [{"id": "room", "sensor": "sensor.temperature",
                             "humidity_sensor": "sensor.relative", "absolute_sensor": "sensor.absolute"}]}
        for humidity, temperature in (
            (sample("50", "%", 301, "humidity"), sample("20", "°C")),
            (sample("55", "%", 1801, "humidity"), sample("20", "°C", 1801)),
            (sample("101", "%", 0, "humidity"), sample("20", "°C")),
            (sample("50", "%", 0, "humidity"), sample("20", "K")),
            (sample("50", "%", None, "humidity"), sample("20", "°C")),
        ):
            with self.subTest(humidity=humidity, temperature=temperature):
                readings = {"sensor.temperature": temperature, "sensor.relative": humidity,
                            "sensor.absolute": sample("-3", "g/m³", 20)}
                result = moisture_preview(config, readings, {})["rooms"]["room"]
                self.assertEqual(result["absolute"], {
                    "value": None, "unit": "g/m³", "age": 20,
                    "method": "unknown", "sources": ["sensor.absolute"],
                })

    def test_thermostat_fallback_respects_preview_and_each_measurement_age(self):
        room = {"id": "room", "thermostats": ["climate.first", "climate.second"],
                "humidity_sensor": "sensor.relative"}
        config = {"rooms": [room]}
        readings = {
            "climate.first": {**sample("heat", "°C", 1700), "current_temperature": 19},
            "climate.second": {**sample("off", "°C", 1750), "current_temperature": 21},
            "sensor.relative": sample("50", "%", 1600, "humidity"),
        }
        rooms = {"room": {"actual_temperature": 20, "temperature_source": "internal"}}

        result = moisture_preview(config, readings, rooms)["rooms"]["room"]

        self.assertEqual(result["temperature"], {
            "value": 20, "unit": "°C", "age": 1750, "method": "direct",
            "sources": ["climate.first", "climate.second"],
        })
        self.assertAlmostEqual(result["absolute"]["value"], 8.6, places=1)
        readings["climate.first"]["age"] = 1300
        result = moisture_preview(config, readings, rooms)["rooms"]["room"]
        self.assertIsNone(result["absolute"]["value"])
        readings["climate.first"]["age"] = 1801
        result = moisture_preview(config, readings, rooms)["rooms"]["room"]
        self.assertIsNone(result["temperature"]["value"])
        self.assertIsNone(result["absolute"]["value"])
        readings["climate.first"]["age"] = 1700
        room["sensor"] = "sensor.missing"
        result = moisture_preview(config, readings, rooms)["rooms"]["room"]
        self.assertEqual(result["temperature"]["sources"], ["sensor.missing"])
        self.assertIsNone(result["temperature"]["value"])
