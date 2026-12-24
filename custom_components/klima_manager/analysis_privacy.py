"""Replace known room and entity identifiers consistently, not anonymization."""
import re
from copy import deepcopy
from .topology import CIRCUIT_SOURCES, PLANT_SOURCES

def pseudonymize_export(data):
    data=deepcopy(data)
    mapping={}
    counters={}
    def entity(value):
        if not isinstance(value,str) or not re.fullmatch(r"(climate|sensor|binary_sensor|person)\.[a-z0-9_]+",value):
            return
        if value not in mapping:
            domain=value.split(".")[0]
            counters[domain]=counters.get(domain,0)+1
            mapping[value]=f"{domain}.quelle_{counters[domain]:03d}"
    for e in data["sources"]:entity(e)
    configs=[data["configuration_at_export"]]+[j["data"] for j in data.get("journal",[]) if j["kind"] in ("configuration_saved","integration_setup")]
    # Remap each namespace separately. A floor ID can also be a room ID
    # or a schema key, so do not substitute it throughout the entire export.
    groups = {"floors": "Etage", "plants": "Anlage", "circuits": "Heizkreis"}
    source_fields = {"plants": PLANT_SOURCES, "circuits": CIRCUIT_SOURCES}
    aliases = {group: {} for group in groups}
    mode_entities = set()
    for config in configs:
        for group, label in groups.items():
            ids = aliases[group]
            for item in config.get(group, []):
                index = ids.setdefault(item["id"], len(ids) + 1)
                item["id"] = f"{label.lower()}_{index:02d}"
                item["name"] = f"{label} {index:02d}"
                for field in source_fields.get(group, ()):
                    entity(item.get(field))
                if group == "plants" and "mode_sensor" in item:
                    mode_entities.add(item["mode_sensor"])
    def alias(group, key):
        return f"{groups[group].lower()}_{aliases[group][key]:02d}"
    for config in configs:
        for source in config.get("outdoor", {}).values():
            entity(source)
        for circuit in config.get("circuits", []):
            circuit["plant_id"] = alias("plants", circuit["plant_id"])
        for room in config.get("rooms", []):
            entity(room.get("humidity_sensor"))
            entity(room.get("absolute_sensor"))
            ventilation = room.get("ventilation", {})
            ventilation.pop("target", None)
            for person in ventilation.get("persons", []):
                entity(person)
            if "floor_id" in room:
                room["floor_id"] = alias("floors", room["floor_id"])
            if "circuit_ids" in room:
                room["circuit_ids"] = [alias("circuits", k) for k in room["circuit_ids"]]
    topology = data.get("current_decisions", {}).get("topology", {})
    for group in ("floors", "circuits"):
        if group in topology:
            topology[group] = {alias(group, key): rooms for key, rooms in topology[group].items()}
    room_ids={}
    for config in configs:
        for room in config.get("rooms",[]):
            rid=room["id"]
            if rid not in room_ids:room_ids[rid]=f"raum_{len(room_ids)+1:02d}"
            for key in ("thermostats","contacts","persons"):
                for e in room.get(key,[]):entity(e)
            entity(room.get("sensor"))
        for rule in config.get("rules",[]):
            for e in rule.get("sources",[]):entity(e)
    for j in data.get("journal",[]):
        entity(j.get("data",{}).get("command",{}).get("entity_id"))
    replacements={**mapping,**room_ids}
    pattern=re.compile(r"(?<![A-Za-z0-9_])(?:"+ "|".join(re.escape(k) for k in sorted(replacements,key=len,reverse=True))+r")(?![A-Za-z0-9_])") if replacements else None
    def transform(v):
        if isinstance(v,dict):return {transform(k):transform(x) for k,x in v.items()}
        if isinstance(v,list):return [transform(x) for x in v]
        if isinstance(v,str) and pattern:return pattern.sub(lambda m:replacements[m.group()],v)
        return v
    for config in configs:
        for room in config.get("rooms",[]):
            room["name"]="Raum "+room_ids[room["id"]].split("_")[-1]
    modes = {}

    def mode(value):
        if not isinstance(value, str) or value in ("unknown", "unavailable"):
            return value
        return modes.setdefault(value, f"Modus {len(modes) + 1:02d}")

    for key, sample in topology.get("sources", {}).items():
        if key in mode_entities:
            sample["value"] = mode(sample["value"])
    for key in sorted(mode_entities):
        source = data["sources"].get(key, {})
        if source.get("current"):
            source["current"]["state"] = mode(source["current"]["state"])
        for record in source.get("history", []):
            record["state"] = mode(record["state"])
    result=transform(data)
    result["limitations"].append("Known room names, entity IDs and configured plant mode values are pseudonymized, not anonymized. Times, schedules and free-text diagnostics may still reveal private information.")
    return result
