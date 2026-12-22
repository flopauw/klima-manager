"""Replace known room and entity identifiers consistently, not anonymization."""
import re
from copy import deepcopy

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
    result=transform(data)
    result["limitations"].append("Known room names and entity IDs are pseudonymized, not anonymized. Times, schedules and free-text diagnostics may still reveal private information.")
    return result
