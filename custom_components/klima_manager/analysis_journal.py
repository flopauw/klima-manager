"""Bounded local journal. Logging failures must never interrupt heating."""
from datetime import datetime,timezone,timedelta
from copy import deepcopy
import logging
_LOGGER=logging.getLogger(__name__)

class AnalysisJournal:
    def __init__(self,store):
        self.store=store
        self.records=[]
        self.started=None
    async def load(self):
        try:
            data=await self.store.async_load() or {}
            self.records=data.get("records",[])
            self.started=data.get("started") or datetime.now(timezone.utc).isoformat()
            self.prune()
        except Exception:
            self.started=datetime.now(timezone.utc).isoformat()
            _LOGGER.exception("Analysis journal could not be loaded")
    def prune(self):
        cutoff=(datetime.now(timezone.utc)-timedelta(days=30)).isoformat()
        self.records=[r for r in self.records if r["time"]>=cutoff][-20000:]
    def snapshot(self):
        self.prune()
        return {"started":self.started,"records":deepcopy(self.records)}
    def record(self,kind,data):
        try:
            self.records.append({"time":datetime.now(timezone.utc).isoformat(),"kind":kind,"data":deepcopy(data)})
            if len(self.records)>20000:self.records=self.records[-20000:]
            self.store.async_delay_save(self.snapshot,30)
        except Exception:
            _LOGGER.exception("Analysis journal entry could not be queued")
    async def flush(self):
        try:
            await self.store.async_save(self.snapshot())
        except Exception:
            _LOGGER.exception("Analysis journal could not be saved")
