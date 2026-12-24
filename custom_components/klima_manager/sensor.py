"""Recorder-compatible room measurements."""
from homeassistant.components.sensor import SensorEntity,SensorDeviceClass,SensorStateClass
from homeassistant.const import UnitOfTemperature
from .room_entities import RoomEntity,setup_rooms
from .operating import next_boundary
from homeassistant.util import dt as dt_util

async def async_setup_entry(hass,entry,async_add_entities):
    actual = (("actual", "Isttemperatur"),)
    await setup_rooms(hass, entry, RoomSensor, actual + (
        ("target", "Solltemperatur"),
        ("reason", "Regelungsgrund"),
        ("next", "Nächste Heizphase"),
        ("compensation", "Temperaturkompensation"),
    ), observation=actual)

class RoomSensor(RoomEntity,SensorEntity):
    def __init__(self,m,e,r,k,n):
        super().__init__(m,e,r,k,n)
        self.key=k
        if k in ("actual","target"):
            self._attr_device_class=SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement=UnitOfTemperature.CELSIUS
            self._attr_state_class=SensorStateClass.MEASUREMENT
        elif k=="compensation":
            self._attr_native_unit_of_measurement="°C"
        elif k=="next":
            self._attr_device_class=SensorDeviceClass.TIMESTAMP
    @property
    def native_value(self):
        d=self.decision
        if self.key=="actual":return d.get("actual_temperature")
        if self.key=="target":return d.get("temperature")
        if self.key=="reason":return d.get("reason")
        if self.key == "next":
            room = self.room
            return next_boundary(dt_util.now(), room, self.manager.state_for) if room else None
        values=self.extra_state_attributes.get("per_thermostat",{})
        return round(sum(values.values())/len(values),2) if values else None
    @property
    def extra_state_attributes(self):
        if self.key!="compensation":return {}
        d=self.decision
        target=d.get("temperature")
        values={}
        if target is not None and d.get("temperature_source")=="external" and d.get("reason")!="window":
            for entity, info in d.get("proposed_actuation", {}).get("devices", {}).items():
                values[entity] = round(info["target"] - target, 2)
        return {"per_thermostat":values}
