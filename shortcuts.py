"""Visual two-hand shortcuts. No audio input or OS calls."""

from numpy.linalg import norm


class Shortcuts:
    def __init__(self):
        self.until = 0.0
        self.wait_open = False
        self.clear()

    def clear(self):
        self.contacts = {}
        self.releases = {}
        self.apart = None
        self.ids = None

    def detect(self, hands, t, pin):
        if len(hands) != 2 or t < self.until:
            self.clear()
            return None
        ids = frozenset(h.uid for h in hands)
        if self.ids != ids:
            self.clear()
            self.ids = ids
        a, b = sorted(hands, key=lambda x: x.center[0])
        if self.wait_open:
            if all(h.middle > max(0.48, pin * 1.45) for h in hands):
                self.wait_open = False
            else:
                return None
        gap = norm(a.center - b.center)
        size = (a.scale + b.scale) / 2
        if any(h.pinch < pin * 1.25 for h in hands):
            self.clear()
            return None

        # Require both contacts before either release and a short release interval.
        if gap > max(0.18, 1.15 * size):
            for h in hands:
                if h.middle < pin:
                    self.contacts.setdefault(h.uid, t)
                    if t - self.contacts[h.uid] > 0.42:
                        self.clear()
                        self.wait_open = True
                        return None
                elif h.middle > max(0.48, pin * 1.45) and h.uid in self.contacts:
                    if len(self.contacts) != 2 or t - self.contacts[h.uid] > 0.42:
                        self.clear()
                        return None
                    self.releases.setdefault(h.uid, t)
            if len(self.releases) == 2:
                times = list(self.releases.values())
                ok = abs(times[0] - times[1]) <= 0.18
                self.clear()
                if ok:
                    self.until = t + 1.5
                    return "close"
                return None
        else:
            self.contacts.clear()
            self.releases.clear()

        # A clap starts with two open hands and requires fast bilateral convergence.
        if any(h.pose.count("1") < 3 for h in hands) or self.contacts:
            self.apart = None
            return None
        if self.apart and t - self.apart[0] > 0.55:
            self.apart = None
        if gap > max(0.32, size * 2.2) and (
            self.apart is None or gap >= self.apart[3] - 0.015
        ):
            self.apart = (t, a.center[0], b.center[0], gap)
        if self.apart and gap < min(0.18, size * 0.95):
            stamp, left, right, start = self.apart
            if (
                0.035 <= t - stamp <= 0.55
                and start - gap > 0.2
                and a.center[0] - left > 0.065
                and right - b.center[0] > 0.065
            ):
                self.clear()
                self.until = t + 1.3
                return "clap"
        return None
