"""Preview alerts: no notification delivery or physical actuation."""
from datetime import timedelta

def open_window_alerts(config, readings, now, minutes=30):
    alerts=[]
    contacts = {contact for room in config["rooms"] if room.get("kind") != "observation"
                for contact in room.get("contacts", [])}
    for contact in sorted(contacts):
        state=readings.get(contact,{})
        changed=state.get("last_changed")
        if state.get("state")=="on" and changed is not None and now-changed>=timedelta(minutes=minutes):
            alerts.append({"code":"window_open_long","entity_id":contact})
    return alerts
