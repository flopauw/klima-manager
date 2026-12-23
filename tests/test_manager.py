import unittest
from unittest.mock import AsyncMock
from datetime import datetime, timezone
from custom_components.klima_manager.manager import HeatingManager
from test_model import sample

class ManagerTests(unittest.IsolatedAsyncioTestCase):
    async def test_persistence(self):
        store = AsyncMock()
        manager = HeatingManager(store, sample())
        config = manager.configuration()
        config["rooms"][0]["fallback"] = 21
        await manager.replace_configuration(config)
        store.async_save.assert_awaited_once_with(config)
        self.assertEqual(manager.configuration()["rooms"][0]["fallback"], 21)

    async def test_invalid_not_saved(self):
        store = AsyncMock()
        manager = HeatingManager(store, sample())
        config = manager.configuration()
        config["rooms"][0]["fallback"] = 100
        with self.assertRaises(ValueError):
            await manager.replace_configuration(config)
        store.async_save.assert_not_awaited()
        self.assertEqual(manager.configuration()["rooms"][0]["fallback"], 19)

    async def test_save_failure_preserves_config(self):
        store = AsyncMock()
        store.async_save.side_effect = OSError("disk")
        manager = HeatingManager(store, sample())
        config = manager.configuration()
        config["rooms"][0]["fallback"] = 21
        with self.assertRaises(OSError):
            await manager.replace_configuration(config)
        self.assertEqual(manager.configuration()["rooms"][0]["fallback"], 19)

    async def test_copy_isolation(self):
        manager = HeatingManager(AsyncMock(), sample())
        config = manager.configuration()
        config["rooms"].clear()
        self.assertEqual(len(manager.configuration()["rooms"]), 2)

    async def test_preview_and_references(self):
        manager = HeatingManager(AsyncMock(), sample())
        self.assertIn("climate.a", manager.referenced_entities())
        result = manager.evaluate({"binary_sensor.a": "on"}, datetime.now(timezone.utc))
        self.assertEqual(result["b"]["reason"], "window")

    async def test_next_phase_uses_current_schedule(self):
        now = datetime(2026, 12, 21, 10, tzinfo=timezone.utc)
        for presence, has_away_plan, expected in [
            (["home"], True, "18:00"),
            ([], True, "18:00"),
            (["unknown"], True, "18:00"),
            (["not_home", "unavailable"], True, "18:00"),
            (["work", "home"], True, "18:00"),
            (["not_home"], False, "18:00"),
            (["work", "not_home"], True, "10:30"),
        ]:
            with self.subTest(presence=presence, has_away_plan=has_away_plan):
                config = sample()
                room = config["rooms"][0]
                states = {f"person.p{i}": value for i, value in enumerate(presence)}
                room["persons"] = list(states)
                slot = {"weekdays": [0], "start": 1080, "end": 1200, "temperature": 20}
                room["slots"] = [slot]
                room["away_slots"] = [dict(slot, start=630)] if has_away_plan else []
                manager = HeatingManager(AsyncMock(), config, state_for=states.get)
                result = await manager.set_hold("a", now, "next_phase", 22)
                self.assertEqual(result["rooms"][0]["hold"]["expires"],
                                 f"2026-12-21T{expected}:00+00:00")
