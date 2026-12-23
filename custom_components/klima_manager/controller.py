"""Opt-in command execution. Preview remains the default."""
import asyncio
import logging
from .actuation import check_takeover
_LOGGER=logging.getLogger(__name__)

class Controller:
    def __init__(self, sample, send, permitted):
        self.sample=sample
        self.send=send
        self.permitted=permitted
        self.enabled=False
        self.lock=asyncio.Lock()
        self.last_error=None

    async def stop(self):
        self.enabled=False
        async with self.lock:
            pass

    async def tick(self, *, initial=False):
        async with self.lock:
            if not self.enabled or not self.permitted():
                return False
            try:
                result=self.sample()
                if initial:
                    # Sensors can change while legacy rules are being disabled.
                    check_takeover(result)
                for room in result["rooms"].values():
                    for command in room["proposed_actuation"]["commands"]:
                        if not self.enabled or not self.permitted():
                            return False
                        try:
                            await self.send(command)
                        except Exception as exc:
                            raise RuntimeError(f"{command['entity_id']}: {exc}") from exc
                self.last_error=None
                return True
            except Exception as exc:
                self.last_error=str(exc)
                self.enabled=False
                _LOGGER.exception("Heating control stopped")
                return False
