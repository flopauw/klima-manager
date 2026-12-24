"""Pure command planner. Never sends device commands."""
from math import isfinite
from decimal import Decimal, ROUND_HALF_UP

def numeric(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and isfinite(value)

def check_takeover(result):
    """Validate all rooms before any takeover commands, including partial plans."""
    if not any(r.get("mode") != "observation" for r in result["rooms"].values()):
        raise ValueError("No rooms")
    # These notices still leave a usable target. Unknown warnings fail closed.
    advisory = {"frost_protection", "internal_sensor_stale"}
    blockers = [
        f"{room_id}: {warning}"
        for room_id, room in result["rooms"].items()
        for warning in room["proposed_actuation"].get("warnings", [])
        if warning.partition(":")[0] not in advisory
    ]
    if blockers:
        raise ValueError("Steuerung nicht bereit: " + ", ".join(blockers))


def plan_room(room, decision, devices, frost=7, *, regulation=None, now=0, advance=False):
    """Return proposed service calls and warnings; refuse ambiguous capabilities.

    External readings can provide bounded setpoint compensation.
    Frost protection is a proposed room-level safeguard, not a hardware guarantee.
    """
    if room.get("kind") == "observation":
        return {"commands": [], "warnings": []}
    actual=decision.get("actual_temperature")
    mode=decision.get("mode")
    target=decision.get("temperature")
    warnings=[]
    commands=[]
    details = {}
    if advance and regulation:
        for entity in room["thermostats"]:
            if (not numeric(actual) or actual <= frost or mode != "heat"
                    or decision.get("temperature_source") != "external"
                    or decision.get("reason") in ("vacation", "window", "confirmed_override")):
                regulation.tracking.pop(entity, None)
                regulation.sent.pop(entity, None)
    if not numeric(actual):
        return {"commands":[],"warnings":["room_temperature_unavailable"]}
    if mode not in ("heat","off"):
        return {"commands":[],"warnings":["invalid_mode"]}
    if actual <= frost:
        mode,target="heat",max(frost+2,target if numeric(target) else frost+2)
        warnings.append("frost_protection")
    if mode=="heat" and (not numeric(target) or not 5<=target<=30):
        return {"commands":[],"warnings":["invalid_target"]}
    for entity in room["thermostats"]:
        state=devices.get(entity,{})
        modes=state.get("hvac_modes",[])
        if state.get("state") in (None,"unknown","unavailable"):
            warnings.append("device_unavailable:"+entity)
            continue
        if not isinstance(modes, (list, tuple, set)) or mode not in modes:
            warnings.append("unsupported_mode:"+entity)
            continue
        if mode=="off":
            if state["state"]!="off":
                commands.append({"service":"set_hvac_mode","entity_id":entity,"data":{"hvac_mode":"off"}})
            continue
        features = state.get("supported_features")
        if not isinstance(features, int) or isinstance(features, bool) or features < 0 or not features & 1:
            warnings.append("unsupported_target:"+entity)
            continue
        low,high,step=(state.get(k) for k in ("min_temp","max_temp","target_temp_step"))
        if not numeric(low) or not numeric(high) or low >= high:
            warnings.append("invalid_limits:"+entity)
            continue
        if step is not None and (not numeric(step) or step <= 0):
            warnings.append("invalid_step:"+entity)
            continue
        if state.get("unit")!="°C":
            warnings.append("unsupported_capabilities:"+entity)
            continue
        device_target=target
        internal = state.get("current_temperature")
        phase = (room.get("id"), room.get("sensor"), decision.get("reason"), target, decision.get("away"))
        ceiling = 3
        external = (decision.get("temperature_source") == "external"
                    and decision.get("reason") != "window" and actual > frost)
        adaptive = False
        if external:
            from .regulation import compensated_target
            if not numeric(internal) or not 0 <= state.get("age", 0) <= 3600:
                warnings.append("internal_sensor_stale:" + entity)
                if advance and regulation:
                    regulation.tracking.pop(entity, None)
                    regulation.sent.pop(entity, None)
            else:
                adaptive = regulation is not None and decision.get("reason") in ("schedule", "manual", "fallback")
                if adaptive:
                    ceiling = regulation.limit(entity, phase, target-actual, internal-actual, now, advance)
                device_target = compensated_target(target, actual, internal, low, high, ceiling)
        if not low<=device_target<=high:
            warnings.append("target_out_of_range:"+entity)
            continue
        # Home Assistant permits devices to omit target_temp_step.
        # Let the integration handle precision when no grid is advertised.
        rounded = device_target
        if step is not None:
            dlow, dstep = Decimal(str(low)), Decimal(str(step))
            steps = (Decimal(str(device_target)) - dlow) / dstep
            rounded = float(dlow + steps.to_integral_value(rounding=ROUND_HALF_UP) * dstep)
        if not low<=rounded<=high:
            warnings.append("target_out_of_range:"+entity)
            continue
        details[entity] = {"target": rounded, "actual": internal, "reported": state.get("temperature"),
                           "action": state.get("hvac_action"), "limit": ceiling, "waiting": False}
        if (adaptive and state["state"] == "heat" and numeric(state.get("temperature"))
                and rounded > state["temperature"] and regulation.waiting(entity, phase, now)):
            details[entity]["waiting"] = True
            continue
        if state["state"]!="heat" or not numeric(state.get("temperature")) or abs(state["temperature"]-rounded)>0.001:
            commands.append({"service":"set_temperature","entity_id":entity,"data":{"temperature":rounded,"hvac_mode":"heat"}})
    result = {"commands": commands, "warnings": warnings}
    if regulation is not None:
        result["devices"] = details
    return result
