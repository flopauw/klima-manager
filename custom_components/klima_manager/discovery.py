"""Identify usable temperature entities, including sensors without device_class."""
def is_temperature(attributes):
    unit = attributes.get("unit_of_measurement")
    kind = attributes.get("device_class")
    return unit in ("°C", "°F") and kind in (None, "", "temperature")


def is_humidity(attributes):
    return attributes.get("device_class") == "humidity" and attributes.get("unit_of_measurement") == "%"
