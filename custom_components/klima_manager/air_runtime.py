"""Read-only ventilation previews and separately scheduled HA notifications."""
import asyncio
import logging
from datetime import timedelta

from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .air_config import air_entities
from .moisture import moisture_preview
from .operating import room_temperature
from .ventilation import evaluate

_LOGGER = logging.getLogger(__name__)


def read_entities(hass, ids, now):
    states, readings = {}, {}
    for entity in ids:
        state = hass.states.get(entity)
        if state is None:
            continue
        states[entity] = state.state
        reported = getattr(state, "last_reported", None) or state.last_updated
        attrs = state.attributes
        readings[entity] = {
            "state": state.state, "last_changed": state.last_changed,
            "device_class": attrs.get("device_class"), "current_temperature": attrs.get("current_temperature"),
            "unit": attrs.get("unit_of_measurement") if state.domain == "sensor" else hass.config.units.temperature_unit,
            "options": attrs.get("options"), "reported_at": reported.isoformat(),
            "age": now.timestamp() - reported.timestamp(),
        }
    return states, readings


def air_preview(config, states, readings, now, previous, warnings):
    temperatures = {}
    for room in config["rooms"]:
        actual, source, _ = room_temperature(room, readings)
        temperatures[room["id"]] = {"actual_temperature": actual, "temperature_source": source}
    data = moisture_preview(config, readings, temperatures)
    pending = {}
    for room in config["rooms"]:
        rid = room["id"]
        sample = data["rooms"][rid]
        result, state = evaluate(room, sample, data["outdoor"], states, now, previous.get(rid, {}))
        result["warning"] = warnings.get(rid)
        sample["ventilation"] = result
        if room.get("ventilation", {}).get("enabled"):
            pending[rid] = state
    return data, pending


class AirRuntime:
    def __init__(self, hass, entry, manager):
        self.hass = hass
        self.manager = manager
        self.store = Store(hass, 1, "klima_manager.ventilation." + entry.entry_id)
        self.lock = asyncio.Lock()
        self.previous = {}
        self.warnings = {}
        self.closed = False
        self.generation = 0

    async def setup(self, entry):
        self.previous = await self.store.async_load() or {}
        entry.async_on_unload(async_track_time_interval(self.hass, self.tick, timedelta(minutes=5)))

    def request(self):
        self.generation += 1
        if not self.closed:
            self.hass.async_create_task(self.tick())

    def changed(self, entity):
        for room in self.manager._config["rooms"]:
            opts = room.get("ventilation", {})
            if opts.get("enabled") and (entity in room.get("contacts", []) or entity in opts.get("persons", [])):
                self.request()
                return

    def snapshot(self, config, previous):
        now = dt_util.now()
        states, readings = read_entities(self.hass, air_entities(config), now)
        return air_preview(config, states, readings, now, previous, self.warnings)

    async def tick(self, _now=None):
        async with self.lock:
            if self.closed or not self.hass.is_running:
                return
            try:
                await self._process()
            except Exception:
                _LOGGER.exception("Lüftungsprüfung fehlgeschlagen")

    async def _process(self):
        config = self.manager.configuration()
        generation = self.generation
        control = self.manager.control
        if not control.ready or control.resume_pending:
            return
        previous = self.previous
        data, pending = self.snapshot(config, previous)
        due = {}
        # Separate contact timers from delivery reservations. Preview-only checks
        # must never consume the first notification of a later active session.
        for rid, state in pending.items():
            decision = data["rooms"][rid]["ventilation"]
            if not control.active:
                for key in ("notice", "reminder", "reminded"):
                    state.pop(key, None)
            elif decision["due"]:
                due[rid] = decision["action"]
                for key in ("notice", "reminded"):
                    state.pop(key, None)
                    if key in previous.get(rid, {}):
                        state[key] = previous[rid][key]
        await self.persist(pending)
        for room in config["rooms"]:
            rid = room["id"]
            settings = room.get("ventilation", {})
            target = settings.get("target")
            if not (settings.get("enabled") and settings.get("notify") and target):
                self.warnings.pop(rid, None)
                continue
            if rid not in due or due[rid] not in ("open", "close"):
                continue
            if not self.allowed(generation, config):
                return
            fresh, updated = self.snapshot(config, previous)
            decision = fresh["rooms"][rid]["ventilation"]
            if not decision["due"] or decision["action"] != due[rid]:
                continue
            # Reserve just this delivery before calling HA to avoid restart duplicates.
            before = self.previous
            await self.persist({**before, rid: updated[rid]})
            fresh, _ = self.snapshot(config, previous)
            decision = fresh["rooms"][rid]["ventilation"]
            if (not self.allowed(generation, config) or not decision["due"]
                    or decision["action"] != due[rid]):
                await self.persist(before)
                continue
            action = "öffnen" if decision["action"] == "open" else "schließen"
            message = f'{room["name"]} – Bitte Fenster {action}. {decision["reason"]}'
            try:
                if self.hass.states.get(target) is None or self.hass.states.is_state(target, "unavailable"):
                    raise ValueError("Missing notification entity")
                async with asyncio.timeout(15):
                    await self.hass.services.async_call("notify", "send_message", {"message": message},
                                                        target={"entity_id": target}, blocking=True)
                self.warnings.pop(rid, None)
            except Exception:
                self.warnings[rid] = "Versand fehlgeschlagen. Bitte Benachrichtigungsziel prüfen."
                _LOGGER.warning("Lüftungshinweis konnte nicht versendet werden")

    def allowed(self, generation, config):
        return (not self.closed and self.hass.is_running and generation == self.generation
                and self.manager.control.permitted() and self.manager.configuration() == config)

    async def persist(self, state):
        if self.previous != state:
            await self.store.async_save(state)
            self.previous = state
