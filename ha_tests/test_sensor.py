"""The timestamp entity and a new hold must use the same live schedule."""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.klima_manager.manager import HeatingManager
from custom_components.klima_manager.sensor import RoomSensor


@pytest.mark.asyncio
async def test_next_phase_sensor_tracks_presence_and_hold():
    now = datetime(2026, 12, 21, 10, tzinfo=timezone.utc)
    states = {"person.test": "home"}
    slot = {"weekdays": [0], "start": 1080, "end": 1200, "temperature": 20}
    room = {"id": "test", "name": "Test", "fallback": 18,
            "thermostats": ["climate.test"], "persons": list(states),
            "slots": [slot], "away_slots": [dict(slot, start=630)]}
    manager = HeatingManager(AsyncMock(), {"rooms": [room], "rules": []},
                             state_for=states.get)
    entry = SimpleNamespace(entry_id="test", data={})
    sensor = RoomSensor(manager, entry, room, "next", "Nächste Heizphase")
    with patch("custom_components.klima_manager.sensor.dt_util.now", return_value=now):
        for state, hour, minute in [("home", 18, 0), ("not_home", 10, 30), ("unknown", 18, 0)]:
            states["person.test"] = state
            assert sensor.native_value == now.replace(hour=hour, minute=minute)
            saved = await manager.set_hold("test", now, "next_phase", 22)
            assert saved["rooms"][0]["hold"]["expires"] == sensor.native_value.isoformat()
        await manager.replace_configuration({"rooms": [], "rules": []})
        assert sensor.native_value is None
