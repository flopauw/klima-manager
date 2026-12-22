"""Bounded reference-temperature compensation, independent of HA."""
from .actuation import numeric

def compensated_target(target, actual, internal, low, high, ceiling=3):
    if not all(numeric(v) for v in (target,actual,internal,low,high)) or low>high:
        return target
    # Compensate the difference between radiator and reference readings.
    correction=max(-3.0,min(ceiling,internal-actual))
    return max(low,min(high,max(5,min(30,target+correction))))


class Regulation:
    """Track persistent undershoot only during control ticks, never UI reads."""

    def __init__(self):
        self.tracking = {}
        self.sent = {}

    def limit(self, entity, phase, error, gap, now, advance):
        # Extend the normal +3 K ceiling only after sustained saturation.
        previous = self.tracking.get(entity)
        if previous is None or previous[0] != phase or now - previous[2] > 120:
            since, extra = now, 0
        else:
            _, since, _, extra = previous
        if error <= 0.2 or gap < 3:
            since, extra = now, 0
        elif error < 0.5:
            since, extra = now, min(extra, 0.5)
        elif now - since >= 600:
            since, extra = now, min(2, extra + 0.5)
        if advance:
            self.tracking[entity] = phase, since, now, extra
        return 3 + extra

    def waiting(self, entity, phase, now):
        previous = self.sent.get(entity)
        return bool(previous and previous[0] == phase and now - previous[1] < 300)
