"""Evaluate ventilation advice and notification timing without device access."""
import math
from datetime import time


def _value(readings, measurement):
    value = readings.get(measurement, {}).get("value")
    if type(value) in (float, int) and math.isfinite(value):
        return value
    return None


def _in_window(now, settings):
    start = time.fromisoformat(settings.get("start", "00:00"))
    end = time.fromisoformat(settings.get("end", "00:00"))
    current = now.time()
    if start == end:
        return True
    if end < start:
        return current >= start or current < end
    return start <= current < end


def _contact(room, states):
    contacts = [states.get(entity) for entity in room.get("contacts", [])]
    if not contacts or any(value not in ("on", "off") for value in contacts):
        return None
    return "on" if "on" in contacts else "off"


def _notice(state, previous, settings, action, timestamp, last_reminder=None):
    target = settings.get("target")
    if not settings.get("notify") or not target or action not in ("open", "close"):
        return False
    pending = previous.get("notice", {})
    if (pending.get("action"), pending.get("target")) != (action, target):
        pending = {"action": action, "target": target}
    sent = pending.get("sent", last_reminder)
    repeat = settings.get("repeat_minutes", 0)
    due = sent is None or repeat > 0 and timestamp - sent >= repeat * 60
    state["notice"] = {**pending, "sent": timestamp if due else sent}
    return due


def evaluate(room, indoor, outdoor, states, now, previous):
    """Return current advice and the state to persist before issuing a due notice."""
    settings = room.get("ventilation", {})
    inside = _value(indoor, "absolute")
    outside = _value(outdoor, "absolute")
    delta = round(inside - outside, 9) if inside is not None and outside is not None else None
    timestamp = now.timestamp()
    contact = _contact(room, states)
    state = {}
    contacts = sorted(room.get("contacts", []))
    same_contact = contact is not None and (previous.get("contact"), previous.get("contacts")) == (contact, contacts)
    if contact is not None:
        state["contact"] = contact
        state["contacts"] = contacts
        state["contact_since"] = previous.get("contact_since", timestamp) if same_contact else timestamp
    temperature = _value(outdoor, "temperature")
    cold = temperature is not None and temperature <= 2
    reminder = settings.get("reminder_minutes", 300)
    target = settings.get("target")
    if contact == "on" and settings.get("enabled") and settings.get("notify") and target and reminder:
        waiting = previous.get("reminder", {})
        if same_contact and waiting.get("target") == target:
            state["reminder"] = waiting
            if "reminded" in previous:
                state["reminded"] = previous["reminded"]
        elif cold:
            state["reminder"] = {"since": timestamp, "target": target}

    result = {"action": "none", "delta": delta, "reason": "", "due": False}
    if not settings.get("enabled"):
        result["reason"] = "Lüftungsempfehlung deaktiviert."
    elif delta is None:
        result["reason"] = "Absolute Feuchte innen oder außen unbekannt."
    elif contact is None:
        result["reason"] = "Kein verlässlicher Fensterkontakt verfügbar."
    elif not any(states.get(entity) == "home" for entity in settings.get("persons", [])):
        result["reason"] = "Keine ausgewählte Person ist zu Hause."
    elif not _in_window(now, settings):
        result["reason"] = "Außerhalb des eingestellten Zeitfensters."
    # During HA startup individual sources can be restored in any order.
    # An unknown reading is not evidence of a new contact or advice cycle.
    missing_person = any(states.get(p) in (None, "unknown", "unavailable")
                         for p in settings.get("persons", []))
    temporary_gap = (contact is None or delta is None or
                     (missing_person and not any(states.get(p) == "home" for p in settings["persons"])) or
                     (contact == "off" and settings.get("outdoor_rh", 50) is not None
                      and _value(outdoor, "relative") is None))
    if (temporary_gap and settings.get("enabled") and settings.get("notify")
            and settings.get("target") and previous.get("contacts") == contacts
            and (same_contact or contact is None)):
        if not result["reason"]:
            result["reason"] = "Relative Außenfeuchte unbekannt."
        if contact is None:
            state = dict(previous)
            if previous.get("reminder", {}).get("target") != target or not reminder:
                state.pop("reminder", None)
                state.pop("reminded", None)
        notice = previous.get("notice", {})
        if notice.get("target") == target:
            state["notice"] = notice
        else:
            state.pop("notice", None)
        return result, state
    if result["reason"]:
        return result, state

    minimum = settings.get("minimum_minutes", 0)
    duration_met = timestamp - state["contact_since"] >= minimum * 60
    reminder_advice = False
    if contact == "on":
        result.update(action="airing", reason="Das Fenster ist geöffnet.")
        if not duration_met:
            result["reason"] = "Die Mindestdauer bei geöffnetem Fenster läuft."
        elif delta != 0 and delta < -settings.get("close_delta", 0):
            result.update(action="close", reason="Die Außenluft ist absolut feuchter als die Raumluft.")
        elif (cold and "reminder" in state and delta != 0
              and timestamp - state["reminder"]["since"] >= reminder * 60):
            result.update(action="close", reason="Das Fenster ist seit der eingestellten Erinnerungsdauer geöffnet.")
            reminder_advice = True
    else:
        relative = _value(outdoor, "relative")
        threshold = settings.get("outdoor_rh", 50)
        if delta <= max(0, settings.get("open_delta", 1.2)):
            result["reason"] = "Das Trocknungspotenzial reicht nicht zum Lüften."
        elif threshold is not None and relative is None:
            result["reason"] = "Relative Außenfeuchte unbekannt."
        elif threshold is not None and relative <= threshold:
            result["reason"] = "Die relative Außenfeuchte liegt unter oder auf der eingestellten Schwelle."
        elif not duration_met:
            result["reason"] = "Die Mindestdauer bei geschlossenem Fenster läuft."
        else:
            result.update(action="open", reason="Die Außenluft kann den Raum trocknen.")
    result["due"] = _notice(state, previous if same_contact else {}, settings, result["action"], timestamp,
                            state.get("reminded") if reminder_advice else None)
    if result["due"] and reminder_advice:
        state["reminded"] = timestamp
    return result, state
