"""Shared snapshot and dynamic room platform registration."""
import asyncio

from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import async_get_current_platform
from homeassistant.helpers import entity_registry as er
from homeassistant.core import callback

from .const import DOMAIN
from .websocket import sample_preview

def signal(entry):
    return "klima_manager_rooms_"+entry.entry_id

def room_entity_unique_id(entry, room_id, key):
    return f"{entry.entry_id}_{room_id}_{key}"


async def setup_rooms(hass, entry, factory, heating, observation=()):
    platform = async_get_current_platform()
    registry = er.async_get(hass)
    lock = asyncio.Lock()
    managed_keys = {key for key, _ in heating + observation}
    unique_id_prefix = f"{entry.entry_id}_"
    known = None

    async def sync():
        nonlocal known
        async with lock:
            manager = getattr(entry, "runtime_data", None)
            if manager is None:
                return
            desired = {}
            for room in manager.configuration()["rooms"]:
                if room.get("kind") == "observation":
                    specs = observation if room.get("sensor") else ()
                else:
                    specs = heating
                for key, label in specs:
                    desired[room_entity_unique_id(entry, room["id"], key)] = (room, key, label)

            if desired.keys() != known:
                # Remove obsolete registrations, including unavailable states restored at startup.
                for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
                    unique_id = registered.unique_id
                    if (registered.platform != DOMAIN or registered.domain != platform.domain
                            or not unique_id.startswith(unique_id_prefix)
                            or unique_id.rsplit("_", 1)[-1] not in managed_keys
                            or unique_id in desired):
                        continue
                    if entity := platform.entities.get(registered.entity_id):
                        await entity.async_remove(force_remove=True)
                    registry.async_remove(registered.entity_id)
                await platform.async_add_entities([
                    factory(manager, entry, *args)
                    for unique_id, args in desired.items()
                    if known is None or unique_id not in known
                ])
                known = set(desired)

            for entity in platform.entities.values():
                entity.async_write_ha_state()

    @callback
    def schedule_sync():
        entry.async_create_task(hass, sync(), "Klima Manager room entities")

    entry.async_on_unload(async_dispatcher_connect(hass, signal(entry), schedule_sync))
    await sync()

def publish(hass,entry):
    manager=entry.runtime_data
    manager.entity_snapshot=sample_preview(hass,manager)
    async_dispatcher_send(hass,signal(entry))

class RoomEntity(Entity):
    _attr_should_poll=False
    def __init__(self,manager,entry,room,key,label):
        self.manager=manager
        self.entry=entry
        self.room_id=room["id"]
        self._attr_unique_id=room_entity_unique_id(entry,self.room_id,key)
        previous = entry.data.get("entity_ids", {}).get(self.room_id + "_" + key)
        if previous:
            self.entity_id = previous
        self._attr_name=("Klima Manager "+room["name"]+" "+label).strip()
    @property
    def room(self):
        return next((r for r in self.manager.configuration()["rooms"] if r["id"]==self.room_id),None)
    @property
    def decision(self):
        return getattr(self.manager,"entity_snapshot",{}).get("rooms",{}).get(self.room_id,{})
    @property
    def available(self):
        return self.room is not None and bool(self.decision)
