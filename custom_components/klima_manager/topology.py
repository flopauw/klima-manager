"""Optional, read-only plant relationships and measurement capabilities."""
import math
import re

from .discovery import is_contact, is_humidity, is_mode, is_temperature


CIRCUIT_SOURCES = {"flow_sensor": "temperature", "return_sensor": "temperature"}
PLANT_SOURCES = {
    **CIRCUIT_SOURCES,
    "storage_sensor": "temperature",
    "burner_sensor": "status",
    "fault_sensor": "status",
    "mode_sensor": "mode",
}
MAX_SOURCE_AGE = 1800


def _index(config, group, extra=()):
    rows = config.get(group, [])
    if not isinstance(rows, list):
        raise ValueError(f"{group} must be a list")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"id", "name", *extra}:
            raise ValueError(f"Invalid fields in {group}")
        key = row.get("id")
        if not isinstance(key, str) or not re.fullmatch("[a-z0-9_]+", key) or key in ids:
            raise ValueError(f"Invalid or duplicate ID in {group}")
        if not isinstance(row.get("name"), str) or not row["name"].strip():
            raise ValueError(f"Missing name in {group}")
        ids.add(key)
    return ids


def _sensor(item, field, domain="sensor"):
    if field in item and (not isinstance(item[field], str)
                          or not re.fullmatch(domain + r"\.[a-z0-9_]+", item[field])):
        raise ValueError(f"Invalid {field}")


def validate_topology(config):
    floors = _index(config, "floors")
    plants = _index(config, "plants", ("kind", "read_enabled", *PLANT_SOURCES))
    circuits = _index(config, "circuits", ("plant_id", *CIRCUIT_SOURCES))
    plant_roles = {}
    for plant in config.get("plants", []):
        if plant.get("kind") not in ("oil", "heat_pump") or type(plant.get("read_enabled", False)) is not bool:
            raise ValueError("Invalid plant type or read permission")
        if ("burner_sensor" in plant and plant["kind"] != "oil"
                or "mode_sensor" in plant and plant["kind"] != "heat_pump"):
            raise ValueError("Invalid sensor for plant type")
        for field, role in PLANT_SOURCES.items():
            _sensor(plant, field, "binary_sensor" if role == "status" else "sensor")
            if field in plant:
                source_role = field if role == "status" else role
                if plant_roles.setdefault(plant[field], source_role) != source_role:
                    raise ValueError("Conflicting sensor roles")
    for circuit in config.get("circuits", []):
        if not isinstance(circuit.get("plant_id"), str) or circuit["plant_id"] not in plants:
            raise ValueError("Unknown plant")
        for field, role in CIRCUIT_SOURCES.items():
            _sensor(circuit, field)
            if field in circuit and plant_roles.setdefault(circuit[field], role) != role:
                raise ValueError("Conflicting sensor roles")
    humidity_sources = set()
    room_sensors = set()
    for room in config["rooms"]:
        if not isinstance(room, dict) or room.get("kind", "heating") not in ("heating", "observation"):
            raise ValueError("Invalid room type")
        if "floor_id" in room and (not isinstance(room["floor_id"], str) or room["floor_id"] not in floors):
            raise ValueError("Unknown floor")
        links = room.get("circuit_ids", [])
        if (not isinstance(links, list) or any(not isinstance(k, str) or k not in circuits for k in links)
                or len(set(links)) != len(links)):
            raise ValueError("Unknown or duplicate circuit")
        _sensor(room, "humidity_sensor")
        if "humidity_sensor" in room:
            humidity_sources.add(room["humidity_sensor"])
        if isinstance(room.get("sensor"), str):
            room_sensors.add(room["sensor"])
        contacts = room.get("contacts", [])
        if isinstance(contacts, list):
            room_sensors.update(contact for contact in contacts if isinstance(contact, str))
    if plant_roles.keys() & room_sensors or humidity_sources & (plant_roles.keys() | room_sensors):
        raise ValueError("Conflicting sensor roles")


def measurement_roles(config):
    roles = {r["humidity_sensor"]: "humidity" for r in config["rooms"] if r.get("humidity_sensor")}
    enabled_plants = set()
    for plant in config.get("plants", []):
        if plant.get("read_enabled"):
            enabled_plants.add(plant["id"])
            roles.update({plant[field]: role for field, role in PLANT_SOURCES.items() if field in plant})
    for circuit in config.get("circuits", []):
        if circuit["plant_id"] in enabled_plants:
            roles.update({circuit[field]: role for field, role in CIRCUIT_SOURCES.items() if field in circuit})
    return roles


def _measurement(sample, role):
    attrs = {"device_class": sample.get("device_class"), "unit_of_measurement": sample.get("unit")}
    value = sample.get("state")
    unit = None
    if role == "status":
        valid = not is_contact(attrs) and value in ("on", "off")
    elif role == "mode":
        options = sample.get("options")
        valid = (is_mode(attrs) and isinstance(value, str) and bool(value.strip())
                 and value not in ("unknown", "unavailable")
                 and (not isinstance(options, (list, tuple)) or value in options))
    else:
        humidity = role == "humidity"
        compatible = is_humidity(attrs) if humidity else is_temperature(attrs)
        unit = sample.get("unit") if compatible else None
        try:
            number = float(value)
            valid = (compatible and not isinstance(value, bool) and math.isfinite(number)
                     and (not humidity or 0 <= number <= 100))
            value = number
        except (TypeError, ValueError, OverflowError):
            valid = False
    age = sample.get("age", 0)
    status = "unavailable"
    if valid and isinstance(age, (int, float)) and 0 <= age < math.inf:
        status = "stale" if age > MAX_SOURCE_AGE else "ok"
    return {"value": value if status == "ok" else None, "unit": unit,
            "reported_at": sample.get("reported_at"), "status": status}


def topology_preview(config, readings):
    floors = {f["id"]: [] for f in config.get("floors", [])}
    circuits = {c["id"]: [] for c in config.get("circuits", [])}
    for room in config["rooms"]:
        if "floor_id" in room:
            floors[room["floor_id"]].append(room["id"])
        for circuit in room.get("circuit_ids", []):
            circuits[circuit].append(room["id"])
    return {"floors": floors, "circuits": circuits,
            "sources": {key: _measurement(readings.get(key, {}), role)
                        for key, role in measurement_roles(config).items()}}
