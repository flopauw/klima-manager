"""Read-only indoor and outdoor moisture measurements."""
import math

from .discovery import is_humidity, is_temperature
from .operating import celsius


MAX_AGE = 1800
MAX_MEASUREMENT_GAP = 300


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _age(reading):
    age = _number(reading.get("age"))
    return age if age is not None and age >= 0 else None


def _metric(value, unit, age, sources, method="direct"):
    return {"value": value, "unit": unit, "age": age,
            "method": method if value is not None else "unknown", "sources": sources}


def _direct(entity, readings, unit):
    sample = readings.get(entity, {})
    age = _age(sample)
    value = _number(sample.get("state"))
    if age is None or age > MAX_AGE:
        value = None
    if value is not None:
        attrs = {"device_class": sample.get("device_class"), "unit_of_measurement": sample.get("unit")}
        if unit == "°C":
            value = celsius(value, sample.get("unit")) if is_temperature(attrs) else None
        elif unit == "%":
            if not is_humidity(attrs) or not 0 <= value <= 100:
                value = None
        elif sample.get("unit") not in ("g/m³", "g/m3") or value < 0:
            value = None
    return _metric(value, unit, age, [entity] if entity else [])


def _thermostat_temperature(room, readings, decision):
    sources = []
    ages = []
    for entity in room.get("thermostats", []):
        sample = readings.get(entity, {})
        actual = _number(sample.get("current_temperature"))
        if (sample.get("state") not in (None, "unknown", "unavailable")
                and celsius(actual, sample.get("unit")) is not None):
            sources.append(entity)
            ages.append(_age(sample))
    value = None
    age = max(ages) if ages and None not in ages else None
    if age is not None and age <= MAX_AGE and decision.get("temperature_source") == "internal":
        value = _number(decision.get("actual_temperature"))
    return _metric(value, "°C", age, sources)


def _measurement_sample(config, readings, decision=None):
    temperature = _direct(config.get("sensor"), readings, "°C")
    if decision is not None and not config.get("sensor"):
        temperature = _thermostat_temperature(config, readings, decision)
    relative = _direct(config.get("humidity_sensor"), readings, "%")
    absolute = _direct(config.get("absolute_sensor"), readings, "g/m³")
    if absolute["value"] is None and temperature["value"] is not None and relative["value"] is not None:
        sources = temperature["sources"] + relative["sources"]
        ages = [_age(readings[source]) for source in sources]
        if max(ages) - min(ages) <= MAX_MEASUREMENT_GAP:
            degrees = temperature["value"]
            # Magnus saturation pressure in hPa, converted to water vapour density.
            pressure = 6.112 * math.exp(17.62 * degrees / (243.12 + degrees))
            density = 216.7 * pressure * (relative["value"] / 100) / (273.15 + degrees)
            absolute = _metric(density, "g/m³", max(ages), sources, "calculated")
    return {"temperature": temperature, "relative": relative, "absolute": absolute}


def moisture_preview(config, readings, rooms):
    """Use synchronized readings from each location to report moisture."""
    return {
        "outdoor": _measurement_sample(config.get("outdoor", {}), readings),
        "rooms": {room["id"]: _measurement_sample(room, readings, rooms.get(room["id"]))
                  for room in config["rooms"]},
    }
