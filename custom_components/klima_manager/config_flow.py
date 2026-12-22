"""Configure Klima Manager or resume a verified local handover."""
from homeassistant import config_entries
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .migration import OLD, capture, validate_handover


class KlimaManagerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        previous = self.hass.config_entries.async_entries(OLD)
        pending = Store(self.hass, 1, f"{DOMAIN}.handover")
        if previous:
            if len(previous) != 1 or previous[0].disabled_by is None:
                return self.async_abort(reason="disable_old")
            if user_input is None:
                return self.async_show_form(step_id="user", description_placeholders={})
            try:
                snapshot = await capture(self.hass, previous[0])
            except (ValueError, KeyError, TypeError):
                return self.async_abort(reason="invalid_old")
            await pending.async_save(snapshot)
            return await self.async_step_handover()
        if await pending.async_load() is not None:
            return await self.async_step_handover()
        if user_input is not None:
            return self.async_create_entry(title="Klima Manager", data={})
        return self.async_show_form(step_id="user")

    async def async_step_handover(self, user_input=None):
        snapshot = validate_handover(await Store(self.hass, 1, f"{DOMAIN}.handover").async_load())
        if user_input is not None and not self.hass.config_entries.async_entries(OLD):
            return self.async_create_entry(title="Klima Manager",
                data={"migration": True, "entity_ids": snapshot["ids"]})
        return self.async_show_form(step_id="handover",
            description_placeholders={"count": str(len(snapshot["config"]["rooms"]))},
            errors={"base": "remove_old"} if user_input is not None else {})
