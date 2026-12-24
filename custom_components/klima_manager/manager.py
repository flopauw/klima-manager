"""Local configuration management and read-only state previews."""
import asyncio
from copy import deepcopy
from .air_config import air_entities
from .model import validate_config
from .preview import preview
from .history import PreviewHistory
from .topology import measurement_roles


def heating_settings(config):
    """Exclude optional read-only fields when deciding whether to wake control."""
    metadata = {"floor_id", "circuit_ids", "humidity_sensor", "ventilation", "absolute_sensor", "kind", "name"}
    rooms = [{k: v for k, v in room.items() if k not in metadata}
             for room in config["rooms"] if room.get("kind") != "observation"]
    return rooms, config["rules"], config.get("vacation")


class HeatingManager:
    def __init__(self, store, config, *, state_for=lambda _: None):
        self.state_for = state_for
        self._store = store
        self._config = deepcopy(validate_config(config))
        self._lock = asyncio.Lock()
        self.history = PreviewHistory()
        self.journal = None

    def configuration(self):
        return deepcopy(self._config)

    async def replace_configuration(self, config):
        candidate = deepcopy(config)
        validate_config(candidate)
        async with self._lock:
            if getattr(getattr(self, "control", None), "active", False):
                def roles(config):
                    return {r["id"]: r.get("kind", "heating") for r in config["rooms"]}
                before, after = roles(self._config), roles(candidate)
                if (any(before[k] != after[k] for k in before.keys() & after.keys())
                        or not any(v == "heating" for v in after.values())):
                    raise ValueError("Vor einem Raumtypwechsel bitte die Steuerung beenden.")
            await self._store.async_save(candidate)
            self._config = candidate
            if self.journal:
                self.journal.record('configuration_saved',candidate)
        return self.configuration()

    def evaluate(self, states, now, readings=None):
        result = preview(self._config, states, now, readings)
        self.history.record(now, result)
        return result

    async def set_hold(self, room_id, now, kind, value=None, minutes=60, override=False):
        from .operating import new_hold
        async with self._lock:
            candidate = self.configuration()
            room = next((r for r in candidate["rooms"] if r["id"] == room_id), None)
            if room is None:
                raise ValueError("Room not found")
            if room.get("kind") == "observation":
                raise ValueError("Observation rooms cannot be controlled")
            if kind == "auto":
                room.pop("hold", None)
            else:
                room["hold"] = new_hold(room, now, kind, value, minutes, override, state_for=self.state_for)
            validate_config(candidate)
            await self._store.async_save(candidate)
            self._config = candidate
        return self.configuration()

    def control_entities(self):
        ids = set()
        for room in self._config["rooms"]:
            if room.get("kind") != "observation":
                ids.update(room.get("contacts", []))
                ids.update(room.get("persons", []))
                if room.get("sensor"):
                    ids.add(room["sensor"])
        return ids

    def referenced_entities(self):
        ids = set(measurement_roles(self._config)) | air_entities(self._config)
        for room in self._config["rooms"]:
            for key in ("thermostats", "contacts", "persons"):
                ids.update(room.get(key, []))
            if room.get("sensor"):
                ids.add(room["sensor"])
        return ids
