"""Room pause and fault indicators."""
from homeassistant.components.binary_sensor import BinarySensorEntity,BinarySensorDeviceClass
from .room_entities import RoomEntity,setup_rooms

async def async_setup_entry(hass,entry,async_add_entities):
    await setup_rooms(hass,entry,async_add_entities,lambda m,e,r:[RoomBinary(m,e,r,"window","Fensterpause"),RoomBinary(m,e,r,"fault","Störung")])

class RoomBinary(RoomEntity,BinarySensorEntity):
    def __init__(self,m,e,r,k,n):
        super().__init__(m,e,r,k,n)
        self.key=k
        if k=="fault":self._attr_device_class=BinarySensorDeviceClass.PROBLEM
    @property
    def is_on(self):
        if self.key=="window":return self.decision.get("reason")=="window"
        return bool(self.decision.get("warnings") or self.decision.get("proposed_actuation",{}).get("warnings") or self.manager.control.status().get("error"))
