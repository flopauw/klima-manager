"""Optional, read-only plant relationships and measurement capabilities."""
import math
import re

from .discovery import is_humidity, is_temperature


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


def _sensor(item, field):
    if field in item and (not isinstance(item[field], str)
                          or not re.fullmatch(r"sensor\.[a-z0-9_]+", item[field])):
        raise ValueError(f"Invalid {field}")


def validate_topology(config):
    floors = _index(config, "floors")
    plants = _index(config, "plants", ("kind", "read_enabled", "flow_sensor"))
    circuits = _index(config, "circuits", ("plant_id",))
    for plant in config.get("plants", []):
        if plant.get("kind") not in ("oil", "heat_pump") or type(plant.get("read_enabled", False)) is not bool:
            raise ValueError("Invalid plant type or read permission")
        _sensor(plant, "flow_sensor")
    for circuit in config.get("circuits", []):
        if not isinstance(circuit.get("plant_id"), str) or circuit["plant_id"] not in plants:
            raise ValueError("Unknown plant")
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
    temperatures = {r.get("sensor") for r in config["rooms"]}
    flow = {p["flow_sensor"] for p in config.get("plants", []) if "flow_sensor" in p}
    if temperatures & flow:
        raise ValueError("Vorlauffühler dürfen nicht als Raumfühler verwendet werden.")
    temperatures.update(flow)
    if any(r.get("humidity_sensor") and r["humidity_sensor"] in temperatures for r in config["rooms"]):
        raise ValueError("Conflicting sensor roles")


def measurement_roles(config):
    roles = {r["humidity_sensor"]: "humidity" for r in config["rooms"] if r.get("humidity_sensor")}
    for plant in config.get("plants", []):
        if plant.get("read_enabled") and plant.get("flow_sensor"):
            roles[plant["flow_sensor"]] = "temperature"
    return roles


def _measurement(sample, role):
    attrs = {"device_class": sample.get("device_class"), "unit_of_measurement": sample.get("unit")}
    humidity = role == "humidity"
    valid = is_humidity(attrs) if humidity else is_temperature(attrs)
    unit = sample.get("unit") if valid else None
    try:
        value = float(sample.get("state"))
        if (not valid or not math.isfinite(value) or not 0 <= sample.get("age", 0) <= 1800
                or (humidity and not 0 <= value <= 100)):
            value = None
    except (TypeError, ValueError, OverflowError):
        value = None
    return {"value": value, "unit": unit}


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
