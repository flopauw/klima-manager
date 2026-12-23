import asyncio
import importlib
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

class StartupTests(unittest.IsolatedAsyncioTestCase):
    def make(self, active=True):
        states={}
        store=SimpleNamespace(async_load=AsyncMock(return_value={"active":active,"legacy":{"automation.old":"on"}}),async_save=AsyncMock())
        modules={"homeassistant":types.ModuleType("homeassistant"),"homeassistant.helpers":types.ModuleType("homeassistant.helpers"),"homeassistant.helpers.event":SimpleNamespace(async_track_time_interval=lambda *a:None),"homeassistant.helpers.storage":SimpleNamespace(Store=lambda *a:store)}
        with patch.dict(sys.modules,modules):
            module=importlib.import_module("custom_components.klima_manager.runtime")
        hass=SimpleNamespace(loop=asyncio.get_running_loop(),states=SimpleNamespace(get=states.get),services=SimpleNamespace(async_call=AsyncMock()))
        runtime=module.Runtime(hass,SimpleNamespace(entry_id="test"),None,lambda *a:{"rooms":{}})
        return runtime,states,store

    async def test_wait_then_resume(self):
        r,states,store=self.make()
        await r.setup()
        self.assertFalse(r.permitted())
        self.assertFalse(r.controller.enabled)
        r.ready=True
        r.startup_deadline=r.hass.loop.time()+120
        await r.resume()
        self.assertTrue(r.resume_pending)
        self.assertTrue(r.active)
        states["automation.old"]=SimpleNamespace(state="off")
        await r.resume()
        self.assertTrue(r.permitted())
        self.assertTrue(r.controller.enabled)
        store.async_save.assert_not_awaited()

    async def test_fresh_install_stays_inactive(self):
        r,states,store=self.make(False)
        store.async_load.return_value={}
        await r.setup()
        await r.startup()
        self.assertFalse(r.active)
        self.assertFalse(r.permitted())

    async def test_restore_failure_keeps_snapshot(self):
        r,states,store=self.make(False)
        await r.setup()
        r.ready=True
        r.hass.services.async_call.side_effect=RuntimeError("not available")
        await r.rollback()
        self.assertEqual(r.legacy,{"automation.old":"on"})
        self.assertFalse(r.active)
        self.assertIsNotNone(r.recovery_error)

    async def test_standalone_activation_restart_and_disable(self):
        r, _, store = self.make()
        store.async_load.return_value = {}
        r.manager = SimpleNamespace(configuration=lambda: {"rooms": [{"thermostats": ["climate.test"]}]})
        command = {"entity_id": "climate.test", "service": "set_temperature", "data": {"temperature": 19}}
        r.controller.sample = lambda: {"rooms": {"a": {"proposed_actuation": {"commands": [command]}}}}
        await r.setup()
        await r.startup()
        await r.activate([])
        r.hass.services.async_call.assert_awaited_once_with(
            "climate", "set_temperature", command["data"], target={"entity_id": "climate.test"}, blocking=True)
        store.async_load.return_value = store.async_save.await_args.args[0]
        await r.setup()
        self.assertFalse(r.permitted())
        await r.startup()
        self.assertTrue(r.controller.enabled)
        self.assertTrue(r.permitted())
        await r.disable()
        self.assertFalse(r.permitted())
        r.hass.services.async_call.assert_awaited_once()
        await r.close()

    async def test_invalid_activation(self):
        r, _, store = self.make()
        store.async_load.return_value = {}
        await r.setup()
        await r.startup()
        r.manager = SimpleNamespace(configuration=lambda: {"rooms": []})
        with self.assertRaisesRegex(ValueError, "No rooms"):
            await r.activate([])
        with self.assertRaisesRegex(ValueError, "Invalid"):
            await r.activate(["switch.lamp"])
        r.hass.services.async_call.assert_not_awaited()

    def takeover(self, plans):
        r, states, store = self.make()
        r.ready = True
        rooms = [{"id": name, "thermostats": ["climate." + name]} for name in plans]
        r.manager = SimpleNamespace(configuration=lambda: {"rooms": rooms})
        r.controller.sample = lambda: {"rooms": {
            name: {"proposed_actuation": plan} for name, plan in plans.items()
        }}
        states["automation.old"] = SimpleNamespace(state="on")

        async def service(domain, action, data, **kwargs):
            if domain == "automation":
                states["automation.old"].state = action.removeprefix("turn_")
            else:
                raise RuntimeError("device error")

        r.hass.services.async_call.side_effect = service
        return r, states, store

    async def test_unready_room_does_not_disable_legacy(self):
        from custom_components.klima_manager.actuation import plan_room
        room = {"thermostats": ["climate.a"]}
        for decision in ({}, {"actual_temperature": 18, "mode": "heat", "temperature": 20}):
            plan = plan_room(room, decision, {})
            r, states, store = self.takeover({"a": plan})
            with self.assertRaisesRegex(ValueError, plan["warnings"][0]):
                await r.activate(["automation.old"])
            r.hass.services.async_call.assert_not_awaited()
            store.async_save.assert_not_awaited()
            self.assertEqual(states["automation.old"].state, "on")
            self.assertFalse(r.active)

    async def test_no_change_and_advisories_allow_activation(self):
        for warnings in ([], ["frost_protection"], ["internal_sensor_stale:climate.a"]):
            r, _, _ = self.takeover({"a": {"commands": [], "warnings": warnings}})
            await r.activate(["automation.old"])
            self.assertTrue(r.permitted())
            r.hass.services.async_call.assert_awaited_once()

    async def test_second_check_precedes_first_command(self):
        command = {"entity_id": "climate.a", "service": "set_temperature", "data": {"temperature": 19}}
        plans = {"a": {"commands": [command]}, "b": {"commands": [], "warnings": []}}
        r, states, _ = self.takeover(plans)
        service = r.hass.services.async_call.side_effect

        async def lose_reading(*args, **kwargs):
            await service(*args, **kwargs)
            plans["b"]["warnings"] = ["room_temperature_unavailable"]

        r.hass.services.async_call.side_effect = lose_reading
        with self.assertRaisesRegex(RuntimeError, "b: room_temperature_unavailable"):
            await r.activate(["automation.old"])
        self.assertEqual([call.args[1] for call in r.hass.services.async_call.await_args_list],
                         ["turn_off", "turn_on"])
        self.assertEqual(states["automation.old"].state, "on")
        self.assertFalse(r.active)

    async def test_live_device_error_stops_control_and_restores_legacy(self):
        plan = {"commands": []}
        r, states, _ = self.takeover({"a": plan})
        await r.activate(["automation.old"])
        plan["commands"].append({"entity_id": "climate.a", "service": "set_temperature",
                                 "data": {"temperature": 19}})
        await r.tick()
        self.assertFalse(r.active)
        self.assertEqual(states["automation.old"].state, "on")
        self.assertIn("climate.a: device error", r.status()["error"])
