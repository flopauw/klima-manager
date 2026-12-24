"""Simulated Home Assistant notifications, never external recipients."""
from copy import deepcopy
from datetime import timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest

from custom_components.klima_manager.air_runtime import AirRuntime
from custom_components.klima_manager.manager import HeatingManager
from custom_components.klima_manager.websocket import sample_preview

pytestmark = pytest.mark.asyncio


def setup_air(hass):
    config = {
        "rooms": [{"id": "test", "name": "Test", "kind": "observation", "thermostats": [],
                   "contacts": ["binary_sensor.window"], "absolute_sensor": "sensor.indoor",
                   "ventilation": {"enabled": True, "notify": True, "target": "notify.test",
                                   "persons": ["person.test"], "outdoor_rh": None}}],
        "rules": [], "outdoor": {"absolute_sensor": "sensor.outdoor", "sensor": "sensor.temperature"},
    }
    manager = HeatingManager(AsyncMock(), config)
    manager.control = Mock(spec=["active", "ready", "resume_pending", "permitted"],
                           active=True, ready=True, resume_pending=False)
    manager.control.permitted.side_effect = lambda: manager.control.active
    for name, value in (("indoor", "11"), ("outdoor", "9.5")):
        hass.states.async_set("sensor." + name, value, {"unit_of_measurement": "g/m³"})
    hass.states.async_set("sensor.temperature", "2", {"unit_of_measurement": "°C"})
    hass.states.async_set("person.test", "home")
    hass.states.async_set("binary_sensor.window", "off", {"device_class": "window"})
    hass.states.async_set("notify.test", "unknown")
    manager.air = AirRuntime(hass, Mock(entry_id="test"), manager)
    manager.air.store = AsyncMock()
    return manager


async def test_interval_preview_restart_and_notification(hass):
    manager = setup_air(hass)
    air = manager.air
    air.store.async_load.return_value = None
    with patch("custom_components.klima_manager.air_runtime.async_track_time_interval") as timer:
        await air.setup(Mock())
        timer.assert_called_once_with(hass, air.tick, timedelta(minutes=5))
    with patch.object(type(hass.services), "async_call", new_callable=AsyncMock) as send:
        manager.control.active = False
        await air.tick()
        assert sample_preview(hass, manager)["moisture"]["rooms"]["test"]["ventilation"]["action"] == "open"
        send.assert_not_awaited()
        manager.control.active = True
        await air.tick()
        send.assert_awaited_once()
        assert send.await_args.args[:2] == ("notify", "send_message")
        assert send.await_args.kwargs["target"] == {"entity_id": "notify.test"}
        restored = AirRuntime(hass, Mock(entry_id="test"), manager)
        restored.previous = deepcopy(air.previous)
        restored.store = AsyncMock()
        hass.states.async_set("binary_sensor.window", "unknown")
        await restored.tick()
        hass.states.async_set("binary_sensor.window", "off")
        await restored.tick()
        send.assert_awaited_once()


async def test_contact_change_during_reservation_cancels_dispatch(hass):
    manager = setup_air(hass)
    air = manager.air

    async def save(state):
        if "notice" in state["test"]:
            hass.states.async_set("binary_sensor.window", "on")

    air.store.async_save.side_effect = save
    with patch.object(type(hass.services), "async_call", new_callable=AsyncMock) as send:
        await air.tick()
        send.assert_not_awaited()
        assert "notice" not in air.previous["test"]


async def test_notify_failure_warns_without_stopping_heating(hass):
    manager = setup_air(hass)
    with patch.object(type(hass.services), "async_call", new_callable=AsyncMock) as send:
        send.side_effect = RuntimeError("offline")
        await manager.air.tick()
        assert manager.control.active
        assert manager.air.warnings["test"]
        await manager.air.tick()
        send.assert_awaited_once()
