"""Home Assistant execution lifecycle. Optional takeover of existing heating rules."""
from datetime import timedelta
import asyncio
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from .actuation import check_takeover
from .controller import Controller

class Runtime:
    def __init__(self,hass,entry,manager,sample):
        self.hass=hass
        self.manager=manager
        self.store=Store(hass,1,"klima_manager.control."+entry.entry_id)
        self.legacy={}
        self.active=False
        self.guard=asyncio.Lock()
        self.pending=None
        self.closed=False
        self.ready=False
        self.resume_pending=False
        self.startup_deadline=None
        self.recovery_error=None
        from .regulation import Regulation
        self.regulation = Regulation()
        self.in_control_tick = False

        def control_sample():
            self.in_control_tick = self.active  # A preflight must not advance regulation.
            try:
                return sample(hass, manager)
            finally:
                self.in_control_tick = False

        self.controller=Controller(control_sample,self.send,self.permitted)

    def request_tick(self):
        if self.closed or not self.ready or not self.active:
            return
        if self.pending is None:
            self.pending=self.hass.loop.call_later(0.25,self.dispatch_tick)

    def dispatch_tick(self):
        self.pending=None
        if not self.closed:
            self.hass.async_create_task(self.tick())

    async def close(self):
        self.closed=True
        if self.pending is not None:
            self.pending.cancel()
            self.pending=None
        async with self.guard:
            await self.controller.stop()

    def permitted(self):
        return self.ready and not self.resume_pending and self.active and all(
            (state:=self.hass.states.get(e)) is not None and state.state=="off"
            for e in self.legacy)

    async def send(self,cmd):
        if not self.permitted():
            raise RuntimeError("Legacy interlock")
        if cmd["entity_id"] not in {e for r in self.manager.configuration()["rooms"] for e in r["thermostats"]}:
            raise ValueError("Unconfigured thermostat")
        if cmd["service"] not in ("set_temperature","set_hvac_mode"):
            raise ValueError("Unsupported command")
        journal=getattr(self.manager,"journal",None)
        try:
            await self.hass.services.async_call("climate",cmd["service"],cmd["data"],target={"entity_id":cmd["entity_id"]},blocking=True)
        except Exception as exc:
            if journal:journal.record("command_failed",{"command":cmd,"error_type":type(exc).__name__})
            raise
        entity = cmd["entity_id"]
        track = self.regulation.tracking.get(entity)
        if track:
            self.regulation.sent[entity] = track[0], self.hass.loop.time()
        if journal:journal.record("command_service_completed",{"command":cmd})

    async def setup(self):
        data=await self.store.async_load() or {}
        self.legacy=data.get("legacy",{})
        self.active=data.get("active",False) is True and "legacy" in data
        self.controller.enabled=False
        self.resume_pending=self.active or bool(self.legacy)
        self.startup_deadline=None

    async def startup(self):
        async with self.guard:
            if self.closed:
                return
            self.ready=True
            self.startup_deadline=self.hass.loop.time()+120
            await self.resume()
        self.request_tick()

    async def resume(self):
        if not self.resume_pending:
            return
        # At startup the scheduler and automation entities may not exist yet.
        states=[self.hass.states.get(e) for e in self.legacy]
        if any(s is None or s.state not in ('on','off') for s in states):
            if self.hass.loop.time()<self.startup_deadline:
                return
            self.recovery_error='Legacy entities not ready; recovery pending'
            return
        if self.active and all(s.state=='off' for s in states):
            self.resume_pending=False
            self.controller.enabled=True
            self.recovery_error=None
        else:
            await self.rollback()

    async def tick(self,_now=None):
        async with self.guard:
            if self.closed or not self.ready:
                return
            if self.resume_pending:
                await self.resume()
                if self.resume_pending:
                    return
            if not self.active:
                if self.legacy:
                    await self.rollback()
                return
            if not self.permitted():
                await self.rollback()
                return
            if not await self.controller.tick():
                await self.rollback()

    async def activate(self,entities):
        async with self.guard:
            if not self.ready:
                raise ValueError('Home Assistant startup not complete')
            if self.active or self.legacy:
                raise ValueError("Existing activation or recovery pending")
            if any(not e.startswith(("automation.","switch.schedule_")) for e in entities):
                raise ValueError("Invalid heating automation or schedule")
            if not self.manager.configuration()["rooms"]:
                raise ValueError("No rooms")
            check_takeover(self.controller.sample())
            snapshot={}
            for e in entities:
                state=self.hass.states.get(e)
                if state is None or state.state not in ("on","off"):
                    raise ValueError("Legacy state unavailable: "+e)
                snapshot[e]=state.state
            self.legacy=snapshot
            await self.store.async_save({"active":False,"legacy":snapshot})
            try:
                for e in snapshot:
                    await self.hass.services.async_call(e.split(".")[0],"turn_off",{"stop_actions":True} if e.startswith("automation.") else {},target={"entity_id":e},blocking=True)
                self.active=True
                self.controller.enabled=True
                if not self.permitted():
                    raise RuntimeError("Legacy interlock")
                if not await self.controller.tick(initial=True):
                    raise RuntimeError(self.controller.last_error or "Initial execution failed")
                await self.store.async_save({"active":True,"legacy":snapshot})
                if getattr(self.manager,"journal",None):self.manager.journal.record("control_activated",{})
            except Exception:
                await self.rollback()
                raise

    async def rollback(self):
        if getattr(self.manager,"journal",None):self.manager.journal.record("control_rollback",{})
        self.active=False
        self.resume_pending=False
        await self.controller.stop()
        self.regulation.tracking.clear()
        self.regulation.sent.clear()
        await self.store.async_save({"active":False,"legacy":self.legacy})
        errors=[]
        for e,state in self.legacy.items():
            try:
                await self.hass.services.async_call(e.split('.')[0],'turn_'+state,{'stop_actions':True} if e.startswith('automation.') and state=='off' else {},target={'entity_id':e},blocking=True)
                actual=self.hass.states.get(e)
                if actual is None or actual.state!=state:
                    errors.append(e)
            except Exception:
                errors.append(e)
        if errors:
            self.recovery_error='Legacy restore pending: '+', '.join(errors)
            return
        self.legacy={}
        self.recovery_error=None
        await self.store.async_save({"active":False,"legacy":{}})

    async def disable(self):
        async with self.guard:
            await self.rollback()

    def status(self):
        return {"active":self.active,"interlock":self.permitted(),"legacy":self.legacy,"error":self.recovery_error or self.controller.last_error,"starting":not self.ready or self.resume_pending}
