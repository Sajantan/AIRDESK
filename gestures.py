"""Time-driven exclusive gesture arbitration. Events have no OS side effects."""

import numpy as np
from numpy.linalg import norm
from vision import Hand
from shortcuts import Shortcuts


class Pointer:
    def __init__(self, c):
        self.c = c
        self.pos = None
        self.t = 0

    def map(self, p: np.ndarray, t: float) -> np.ndarray:
        c = self.c
        v = (p - [c["left"], c["top"]]) / [
            c["right"] - c["left"],
            c["bottom"] - c["top"],
        ]
        target = np.clip(0.5 + (v - 0.5) * c["sensitivity"], 0, 1)
        dt = max(0.001, t - self.t)
        self.t = t
        if self.pos is None:
            self.pos = target
        else:
            d = target - self.pos
            speed = norm(d) / dt
            tau = (
                c["smoothing"]
                * (2 if c["precision"] else 1)
                / (1 + c["acceleration"] * speed)
            )
            # Keep fine aim stable while letting deliberate movement catch up
            # in one sample. Never extrapolate beyond the observed target.
            if c["low_latency"] and not c["precision"]:
                tau = min(tau, max(0.003, 0.032 / (1 + 4 * speed)))
            # Soft dead zone: damp tiny changes without discarding fine aim.
            distance = norm(d)
            if c["dead_zone"] and distance < 4 * c["dead_zone"]:
                quiet = np.clip((4 - distance / c["dead_zone"]) / 3, 0, 1)
                tau = max(tau, 0.11 * quiet**2)
            if distance > min(0.00005, c["dead_zone"]):
                self.pos = self.pos + d * (1 - np.exp(-dt / tau))
        return self.pos


class Engine:
    """Consume ordered observations and emit exclusive actions at monotonic time t."""

    def __init__(self, c):
        self.c = c
        self.pointer = Pointer(c)
        self.uid = None
        self.state = "IDLE"
        self.progress = 0
        self.start = 0
        self.until = 0
        self.pose = ""
        self.anchor = None
        self.latched = False
        self.base = None
        self.last = 0
        self.shortcuts = Shortcuts()
        self.block = False
        self.right = False
        self.pointed = -10.0

    def reset(self):
        until = self.shortcuts.until
        self.__init__(self.c)
        self.shortcuts.until = until

    def step(
        self,
        hands: list[Hand],
        t: float,
        mode: str = "Desktop",
    ) -> list[tuple[str, object]]:
        c = self.c
        out = []

        def emit(a, v=None):
            if c.get("use_" + a, True):
                out.append((a, v))

        if hands and self.uid is not None:
            hands = sorted(hands, key=lambda x: x.uid != self.uid)
        if not hands or (
            self.uid is not None and (hands[0].uid != self.uid or t - self.last > 0.24)
        ):
            if self.state == "DRAGGING":
                emit("up")
            self.reset()
            return out
        h = hands[0]
        self.uid = h.uid
        self.last = t
        self.progress = 0
        p = h.pose
        pin = c["pinch"]
        pos = h.center
        if self.pose != p:
            self.pose = p
            self.start = t
            self.anchor = pos.copy()
            self.latched = False
        age = t - self.start

        def once(a):
            if not self.latched and t >= self.until:
                emit(a)
                self.until = t + c["cooldown"]
                self.latched = True

        shortcut = self.shortcuts.detect(hands, t, pin) if mode == "Desktop" else None
        if len(hands) > 1 or self.block:
            if self.state == "DRAGGING":
                emit("up")
            if shortcut:
                self.state = "CLAP" if shortcut == "clap" else "DOUBLE_SNAP"
                if shortcut == "clap" and c["use_clap"]:
                    emit("minimize")
                elif shortcut == "close":
                    emit("close")
                self.block = True
                return out
            self.block = any(x.pinch < pin * 1.4 for x in hands)
            if (
                len(hands) == 2
                and all(
                    x.pinch < pin * (1.4 if self.state == "ZOOMING" else 1)
                    for x in hands
                )
                and mode == "Desktop"
            ):
                gap = norm(h.xy - hands[1].xy)
                if self.state == "ZOOMING" and abs(gap - self.base) > 0.045:
                    emit("zoom_in" if gap > self.base else "zoom_out")
                    self.base = gap
                elif self.state != "ZOOMING":
                    self.base = gap
                self.state = "ZOOMING"
            else:
                self.state = "TRACKING"
                self.base = None
            return out
        if self.state == "DRAGGING":
            if p != "0000":
                emit("up")
                self.pointer.pos = self.drop
                self.pointer.t = t
                self.state = "DROPPED"
                self.start = t
                return out
            shift = (
                (pos - self.offset)
                * c["sensitivity"]
                / [c["right"] - c["left"], c["bottom"] - c["top"]]
            )
            self.drop = np.clip(self.origin + shift, 0, 1)
            self.progress = 1
            emit("drag", shift)
            return out
        if mode == "Desktop" and h.fist:
            if self.state != "GRAB_PENDING":
                self.down = t
            self.state = "GRAB_PENDING"
            self.progress = min(1, (t - self.down) / c["drag_seconds"])
            if self.progress >= 1 and c["use_drag"]:
                self.state = "DRAGGING"
                self.offset = pos.copy()
                self.origin = (
                    self.pointer.pos
                    if self.pointer.pos is not None
                    else self.pointer.map(pos, t)
                )
                self.drop = self.origin
                emit("down")
            return out
        if self.state == "PINCH_PENDING":
            if h.pinch > pin * 1.42:
                if t - self.down >= 0.035:
                    emit("click")
                self.state = "CLICKING"
                self.start = t
                self.right = True
            return out
        self.state = "TRACKING"
        can_pinch = p != "0000" or t - self.pointed < 0.32
        if p == "0000" and not (can_pinch and h.pinch < pin):
            return out
        delta = pos - self.anchor
        dx, dy = delta
        if mode == "Media":
            self.state = "MEDIA_CONTROL"
            if p == "1111":
                self.base = None
                self.progress = min(1, age / c["hold"])
                if self.progress >= 1:
                    once("play")
            elif self.base is None:
                self.base = h.pinch
            elif abs(h.pinch - self.base) > 0.09:
                emit("volume_up" if h.pinch > self.base else "volume_down")
                self.base = h.pinch
            return out
        if mode == "Window":
            self.state = "WINDOW_CONTROL"
            if p == "1100":
                self.progress = min(1, age / c["hold"])
                if self.progress >= 1:
                    once("restore")
            if p == "1111" and 0.08 < age < 0.85 and max(abs(delta)) > c["swipe"]:
                if abs(dx) > 1.5 * abs(dy):
                    once("snap_right" if dx > 0 else "snap_left")
                elif abs(dy) > 1.5 * abs(dx):
                    once("minimize" if dy > 0 else "maximize")
            return out
        if h.middle > pin * 1.4:
            self.right = False
        if h.pinch < pin and h.pinch <= h.middle and can_pinch:
            self.state = "PINCH_PENDING"
            self.down = t
        elif h.middle < pin and p != "0000":
            if not self.right and age > 0.06:
                once("right_click")
                self.right = True
        elif p == "1000" and (c["low_latency"] or age > 0.04):
            self.pointed = t
            self.state = "POINTING"
            emit("move", self.pointer.map(h.xy, t))
        elif p == "1100":
            if h.finger_gap > 0.52:
                self.anchor = pos.copy()
                self.start = t
                return out
            if age <= 0.1:
                return out
            self.state = "SCROLLING"
            if abs(dy) > abs(dx) and abs(dy) >= 0.004:
                emit("scroll", float(-dy * c["scroll"]))
                self.anchor = pos.copy()
            elif abs(dx) > 0.025:
                self.anchor = pos.copy()
        elif p in ("1111", "1110"):
            self.state = "SWIPING"
            if age > 0.7:
                self.start = t
                self.anchor = pos.copy()
            elif age > 0.08 and abs(dx) > c["swipe"] and abs(dx) > 2 * abs(dy):
                once(
                    ("next_" if dx > 0 else "previous_")
                    + ("tab" if p == "1111" else "app")
                )
        return out
