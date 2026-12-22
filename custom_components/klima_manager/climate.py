"""Virtual room thermostat: delegates all changes to the heating manager."""
from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode, HVACAction
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from .room_entities import RoomEntity,setup_rooms,publish

async def async_setup_entry(hass,entry,async_add_entities):
    await setup_rooms(hass,entry,async_add_entities,lambda m,e,r:[RoomClimate(m,e,r)])

class RoomClimate(RoomEntity,ClimateEntity):
    _attr_native_temperature_unit=UnitOfTemperature.CELSIUS
    _attr_min_temp=5
    _attr_max_temp=30
    _attr_target_temperature_step=0.5
    _attr_supported_features=ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
    _attr_hvac_modes=[HVACMode.HEAT,HVACMode.AUTO]
    _attr_preset_modes=["Automatik","Manuell"]
    def __init__(self,m,e,r):
        super().__init__(m,e,r,"climate","")
    @property
    def native_current_temperature(self):
        return self.decision.get("actual_temperature")
    @property
    def native_target_temperature(self):
        return self.decision.get("temperature")
    # Older Home Assistant versions read the original ClimateEntity properties.
    if not hasattr(ClimateEntity, "native_temperature_unit"):
        _attr_temperature_unit = _attr_native_temperature_unit
        current_temperature = native_current_temperature
        target_temperature = native_target_temperature

    @property
    def hvac_mode(self):
        return HVACMode.HEAT if self.decision.get("reason") in ("manual","confirmed_override") else HVACMode.AUTO
    @property
    def preset_mode(self):
        return "Manuell" if self.hvac_mode==HVACMode.HEAT else "Automatik"
    @property
    def hvac_action(self):
        if self.decision.get("mode")=="off":
            return HVACAction.OFF
        states=[self.hass.states.get(e) for e in (self.room or {}).get("thermostats",[])]
        return HVACAction.HEATING if any(s and s.attributes.get("hvac_action")=="heating" for s in states) else HVACAction.IDLE
    @property
    def extra_state_attributes(self):
        d=self.decision
        return {"heating_manager_room":self.room_id,"regulation_reason":d.get("reason"),
                "device_targets": [v["target"] for v in d.get("proposed_actuation", {}).get("devices", {}).values()],
                "control_active":self.manager.control.permitted(),
                "regulation_fault":bool(d.get("warnings") or d.get("proposed_actuation",{}).get("warnings") or self.manager.control.status().get("error"))}
    async def change(self,kind,value=None):
        if not self.room or not self.manager.control.permitted():
            raise HomeAssistantError("Heizungssteuerung nicht aktiv")
        try:
            await self.manager.set_hold(self.room_id,dt_util.now(),kind,value)
        except (ValueError,TypeError,KeyError) as exc:
            raise HomeAssistantError(str(exc)) from exc
        self.manager.control.request_tick()
        publish(self.hass,self.entry)
    async def async_set_temperature(self,**kwargs):
        if self.decision.get("reason") in ("window","vacation"):
            raise HomeAssistantError("Fensterpause oder Urlaub aktiv; Änderungen im Klima Manager vornehmen")
        if ATTR_TEMPERATURE in kwargs:
            await self.change("next_phase",kwargs[ATTR_TEMPERATURE])
    async def async_set_hvac_mode(self,hvac_mode):
        if hvac_mode==HVACMode.AUTO:
            await self.change("auto")
        elif hvac_mode==HVACMode.HEAT and self.native_target_temperature is not None:
            await self.change("next_phase",self.native_target_temperature)
    async def async_set_preset_mode(self,preset_mode):
        await self.async_set_hvac_mode(HVACMode.AUTO if preset_mode=="Automatik" else HVACMode.HEAT)
