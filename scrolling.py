"""Spread fractional wheel travel over short intervals between camera samples."""

from math import exp
from time import perf_counter


class ScrollMotion:
    def __init__(self):
        self.clear()

    def clear(self):
        self.pending = 0.0
        self.last = self.end = 0.0

    def push(self, units: float, now=None):
        now = perf_counter() if now is None else now
        if self.pending * units < 0 or now >= self.end or not self.pending:
            self.pending = 0.0
            self.last = now
        self.pending += units
        self.end = now + 0.13

    def take(self, now=None) -> int:
        now = perf_counter() if now is None else now
        if abs(self.pending) < 0.5:
            return 0
        dt = now - self.last
        if dt > 0.2:
            self.clear()
            return 0
        if dt < 0.007:
            return 0
        fraction = 1 if now >= self.end else 1 - exp(-min(dt, 0.032) / 0.052)
        step = round(self.pending * fraction)
        if step:
            self.pending -= step
            self.last = now
        return step
