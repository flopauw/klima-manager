"""Shared snapshot and dynamic room platform registration."""
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.entity import Entity
from homeassistant.core import callback
from .websocket import sample_preview

def signal(entry):
    return "klima_manager_rooms_"+entry.entry_id

async def setup_rooms(hass,entry,add,factory):
    known=set()
    @callback
    def sync():
        manager=entry.runtime_data
        for room in manager.configuration()["rooms"]:
            if room["id"] not in known:
                known.add(room["id"])
                add(factory(manager,entry,room))
    entry.async_on_unload(async_dispatcher_connect(hass,signal(entry),sync))
    sync()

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
        self._attr_unique_id=entry.entry_id+"_"+self.room_id+"_"+key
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
    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(self.hass,signal(self.entry),self.refresh))
    @callback
    def refresh(self):
        self.async_write_ha_state()
