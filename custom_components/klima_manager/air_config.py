"""Optional humidity sources and room-specific ventilation settings."""
import re

from .topology import PLANT_SOURCES, CIRCUIT_SOURCES

FIELDS = ("sensor", "humidity_sensor", "absolute_sensor")
LIMITS = {"open_delta", "close_delta", "outdoor_rh"}
MINUTES = {"minimum_minutes", "repeat_minutes", "reminder_minutes"}
SWITCHES = {"enabled", "notify"}


def validate_air(config):
    outdoor = config.get("outdoor", {})
    if not isinstance(outdoor, dict) or set(outdoor) - set(FIELDS):
        raise ValueError("Ungültige Außenquellen")
    reserved = {item[field] for group, fields in (("plants", PLANT_SOURCES), ("circuits", CIRCUIT_SOURCES))
                for item in config.get(group, []) for field in fields if field in item}
    roles = {}
    for location in [outdoor, *config["rooms"]]:
        for key in FIELDS:
            value = location.get(key)
            if value is None and (key not in location or key == "sensor" and location is not outdoor):
                continue
            if not isinstance(value, str) or not re.fullmatch(r"sensor\.[a-z0-9_]+", value):
                raise ValueError("Ungültige Raumklimaquelle")
            role = (location is outdoor, key)
            if value in reserved or roles.setdefault(value, role) != role:
                raise ValueError("Außen-, Anlagen- und Raumquellen getrennt zuordnen")
    for room in config["rooms"]:
        settings = room.get("ventilation", {})
        allowed = LIMITS | MINUTES | SWITCHES | {"persons", "start", "end", "target"}
        if not isinstance(settings, dict) or set(settings) - allowed:
            raise ValueError("Ungültige Lüftungsoptionen")
        for key, value in settings.items():
            if key == "outdoor_rh" and value is None:
                continue
            if key in LIMITS and (type(value) not in (int, float) or not 0 <= value <= 100):
                raise ValueError("Lüftungsgrenze außerhalb 0–100")
            if key in MINUTES and (type(value) is not int or not 0 <= value <= 10080):
                raise ValueError("Dauer in ganzen Minuten zwischen 0 und 10080 angeben")
            if key in SWITCHES and type(value) is not bool:
                raise ValueError("Ungültige Freigabe")
            if key in ("start", "end") and (not isinstance(value, str)
                    or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value)):
                raise ValueError("Ungültige Uhrzeit")
            if key == "target" and (not isinstance(value, str) or not re.fullmatch(r"notify\.[a-z0-9_]+", value)):
                raise ValueError("Nur notify-Entitäten als Ziel zulässig")
            if key == "persons" and (not isinstance(value, list) or any(
                    not isinstance(p, str) or not re.fullmatch(r"person\.[a-z0-9_]+", p) for p in value)
                    or len(value) != len(set(value))):
                raise ValueError("Ungültige Anwesenheitsauswahl")


def air_entities(config):
    ids = set(config.get("outdoor", {}).values())
    for room in config["rooms"]:
        ids.update(room[key] for key in FIELDS if room.get(key))
        ids.update(room.get("contacts", []))
        ids.update(room.get("thermostats", []))
        ids.update(room.get("ventilation", {}).get("persons", []))
    return ids
