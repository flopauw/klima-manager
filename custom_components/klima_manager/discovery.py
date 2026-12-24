"""Identify measurement and contact capabilities from entity attributes."""
def is_temperature(attributes):
    unit = attributes.get("unit_of_measurement")
    kind = attributes.get("device_class")
    return unit in ("°C", "°F") and kind in (None, "", "temperature")


def is_humidity(attributes):
    return attributes.get("device_class") == "humidity" and attributes.get("unit_of_measurement") == "%"


def is_mode(attributes):
    return attributes.get("device_class") == "enum"


def is_contact(attributes):
    return attributes.get("device_class") in ("window", "door", "opening")
