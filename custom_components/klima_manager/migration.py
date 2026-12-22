"""One-time, local handover after the previous controller has been disabled."""
from .model import validate_config

OLD = "ha_heating_manager"


def validate_handover(snapshot):
    validate_config(snapshot["config"])
    control = snapshot["control"]
    if not isinstance(control["active"], bool) or not isinstance(control["legacy"], dict):
        raise ValueError("Invalid controller state")
    if not control["active"] and control["legacy"]:
        raise ValueError("Finish the previous controller's recovery first")
    for entity, state in control["legacy"].items():
        if not entity.startswith(("automation.", "switch.")) or state not in ("on", "off"):
            raise ValueError("Invalid previous control state")
    return snapshot


async def capture(hass, old):
    from homeassistant.helpers import entity_registry as er
    from homeassistant.helpers.storage import Store
    if old.disabled_by is None or old.state.value != "not_loaded":
        raise ValueError("Disable the old controller first")
    uid = old.entry_id
    prefix = uid + "_"
    ids = {e.unique_id[len(prefix):]: e.entity_id
           for e in er.async_entries_for_config_entry(er.async_get(hass), uid)
           if e.platform == OLD and e.unique_id.startswith(prefix)}
    config = await Store(hass, 1, f"{OLD}.{uid}").async_load()
    control = await Store(hass, 1, f"{OLD}.control.{uid}").async_load()
    journal = await Store(hass, 1, f"{OLD}.analysis.{uid}").async_load()
    return validate_handover({"config": config, "ids": ids, "journal": journal,
                              "control": control or {"active": False, "legacy": {}}})


async def import_once(hass, entry, store):
    from homeassistant.helpers.storage import Store
    from .const import DOMAIN
    pending = Store(hass, 1, f"{DOMAIN}.handover")
    snapshot = validate_handover(await pending.async_load())
    if hass.config_entries.async_entries(OLD):
        raise ValueError("Previous controller still configured")
    if snapshot.get("journal"):
        await Store(hass, 1, f"{DOMAIN}.analysis.{entry.entry_id}").async_save(snapshot["journal"])
    await Store(hass, 1, f"{DOMAIN}.control.{entry.entry_id}").async_save(snapshot["control"])
    await store.async_save(snapshot["config"])
    await pending.async_remove()
    return snapshot["config"]
