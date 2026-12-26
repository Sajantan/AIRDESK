"""Mirrored capture, nearest-palm association and palm-relative features."""

import logging
import queue
import threading
import time

import cv2
import numpy as np
from numpy.linalg import norm
from outline import surface

FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")
TIP_IDS = (4, 8, 12, 16, 20)

EDGES = [(0, 5), (5, 9), (9, 13), (13, 17), (17, 0), (0, 1)] + [
    (i, i + 1) for i in range(1, 20) if i % 4
]


class Hand:
    """A mirrored landmark observation, with scale in image-height units."""

    def __init__(self, points, label: str, score: float, aspect: float = 1.0):
        self.raw = np.asarray(points, float)
        self.aspect = aspect
        self.side = label
        self.score = score
        self.uid = -1
        self.surface = None
        self.velocity = np.zeros(3)
        self.acc = np.zeros(3)
        self.geometry(self.raw)

    def geometry(self, points: np.ndarray, previous=None):
        self.p = points
        p = (self.p - self.p[0]) * [self.aspect, 1, self.aspect]
        self.scale = max(norm(p[9]), 1e-5)
        q = self.q = p / self.scale
        n = np.cross(q[5], q[17])
        self.normal = n / max(norm(n), 1e-6)
        tips = q[list(TIP_IDS)]
        self.gaps = norm(tips[1:] - tips[0], axis=1)
        self.pinch, self.middle = self.gaps[:2]
        a, b = q[1::4] - q[2::4], tips - q[2::4]
        self.angles = np.degrees(
            np.arccos(
                np.clip(
                    (a * b).sum(1)
                    / np.maximum(norm(a, axis=1) * norm(b, axis=1), 1e-6),
                    -1,
                    1,
                )
            )
        )
        threshold = 145 if previous is None else np.where(previous.ext, 138, 151)
        # A hooked fingertip can look straight from the first knuckle.
        mid = q[3::4] - q[2::4]
        end = tips - q[3::4]
        alignment = (mid * end).sum(1) / np.maximum(
            norm(mid, axis=1) * norm(end, axis=1), 1e-6
        )
        limit = 0.55 if previous is None else np.where(previous.ext, 0.45, 0.65)
        self.ext = (
            (alignment > limit)
            & (self.angles > threshold)
            & (norm(tips, axis=1) > norm(q[2::4], axis=1))
        )
        self.pose = "".join(map(str, self.ext[1:].astype(int)))
        self.finger_gap = norm(q[8, :2] - q[12, :2])
        self.xy = self.p[8, :2]
        self.center = self.p[9, :2]
        self.roll = np.arctan2(q[9, 0], -q[9, 1])

    @property
    def fist(self) -> bool:
        # The camera image is mirrored. Index/pinky order reverses across hands.
        facing = self.normal[2] * (1 if self.side == "Left" else -1)
        curled = np.count_nonzero(self.angles[1:] < 125) >= 3
        return self.pose == "0000" and curled and facing > 0.32


class Tracks:
    def __init__(self):
        self.last = {}
        self.serial = 0

    @staticmethod
    def refine(h: Hand, old: Hand, dt: float):
        """Stabilize individual joints while passing large intentional moves through."""
        if dt > 0.18:
            return
        # Follow coherent palm displacement before filtering individual joints.
        # Ignore small inconsistent shifts so detector noise is not shared.
        anchors = [0, 5, 9, 13, 17]
        shifts = h.raw[anchors, :2] - old.p[anchors, :2]
        common = np.median(shifts, axis=0)
        spread = np.median(norm(shifts - common, axis=1))
        magnitude = norm(common)
        confidence = np.clip((magnitude - 1.6 * spread - 0.0015) / 0.004, 0, 1)
        reference = old.p.copy()
        reference[:, :2] += confidence * common
        delta = h.raw - reference
        distance = norm(delta * [h.aspect, 1, 0.22], axis=1)
        # Filter small residuals over several observations even at low FPS.
        # Larger displacements use the newest sample without prediction.
        noise = np.clip(old.scale * 0.034, 0.004, 0.01)
        u = np.clip((distance - noise) / (noise * 3), 0, 1)
        blend = u * u * (3 - 2 * u)
        floor = np.clip(1 - np.exp(-dt / 0.14), 0.16, 0.38)
        gain = floor + (1 - floor) * blend
        # A finger can bend without moving the palm. Trust a small fingertip
        # displacement when its preceding joint moves in the same direction.
        tips = delta[4::4, :2]
        adjacent = delta[3::4, :2]
        aligned = np.sum(tips * adjacent, axis=1)
        # The distal joint travels a shorter arc than the tip during flexion.
        support = np.clip(
            aligned / np.maximum(0.75 * np.sum(tips * tips, axis=1), 1e-8), 0, 1
        )
        evidence = np.clip((norm(tips, axis=1) - 0.003) / 0.006, 0, 1)
        gain[4::4] = np.maximum(gain[4::4], support * evidence)
        points = reference + gain[:, None] * delta
        points = np.clip(points, np.minimum(old.p, h.raw), np.maximum(old.p, h.raw))
        h.geometry(points, old)

    def update(self, hands: list[Hand], t: float) -> list[Hand]:
        self.last = {k: v for k, v in self.last.items() if t - v[0] < 0.32}
        pairs = sorted(
            (
                norm(h.center - old.center - old.velocity[:2] * min(0.08, t - stamp))
                + 0.06 * (h.side != old.side),
                i,
                k,
            )
            for i, h in enumerate(hands)
            for k, (stamp, old) in self.last.items()
        )
        used = set()
        for d, i, k in pairs:
            h = hands[i]
            if d > 0.32 or h.uid != -1 or k in used:
                continue
            used.add(k)
            stamp, old = self.last[k]
            dt = max(t - stamp, 0.005)
            h.uid = k
            h.side = old.side
            self.refine(h, old, dt)
            h.velocity = 0.55 * old.velocity + 0.45 * (h.p[9] - old.p[9]) / dt
            h.acc = (h.velocity - old.velocity) / dt
        for h in hands:
            if h.uid == -1:
                self.serial += 1
                h.uid = self.serial
            self.last[h.uid] = (t, h)
        return hands


def latest(q, item):
    try:
        q.get_nowait()
    except queue.Empty:
        pass
    q.put_nowait(item)


class Camera:
    """One owner per capture and inference resource, one pending packet per stage."""

    def __init__(self, c, notify=None):
        self.c = c.copy()
        self.notify = notify
        self.raw = queue.Queue(1)
        self.out = queue.Queue(1)
        self.stop = threading.Event()
        self.error = ""
        self.drops = 0
        self.read_ms = []
        self.workers = [
            threading.Thread(target=self.guard, args=(f,), daemon=True)
            for f in (self.capture, self.detect)
        ]

    def start(self):
        for w in self.workers:
            w.start()

    def guard(self, f):
        try:
            f()
        except Exception as e:
            logging.exception("camera")
            self.error = str(e) or type(e).__name__
            self.stop.set()

    def close(self):
        self.stop.set()
        for w in self.workers:
            w.join(0.4)

    def capture(self):
        c = self.c
        cap = cv2.VideoCapture(c["camera"], cv2.CAP_DSHOW)
        try:
            if not cap.isOpened():
                raise RuntimeError(
                    "Camera unavailable. Check device number and Windows permissions."
                )
            w, h = map(int, c["resolution"].split("x"))
            for key, val in [(3, w), (4, h), (5, c["fps"])]:
                cap.set(key, val)
            while not self.stop.is_set():
                start = time.perf_counter()
                ok, img = cap.read()
                captured = time.perf_counter()
                if len(self.read_ms) < 200:
                    self.read_ms.append(1000 * (captured - start))
                if not ok:
                    raise RuntimeError("Camera disconnected")
                if self.raw.full():
                    self.drops += 1
                latest(self.raw, (captured, img))
                # Drain the driver continuously in fast mode. A second sleep
                # after a blocking read can leave older frames in the driver.
                if not c["low_latency"]:
                    self.stop.wait(max(0, 1 / c["fps"] - time.perf_counter() + start))
        finally:
            cap.release()

    def detect(self):
        import mediapipe as mp

        c = self.c
        tracks = Tracks()
        balanced = c["performance"] == "Balanced"
        width = c["processing"] if balanced else min(c["processing"], 416)
        with mp.solutions.hands.Hands(
            max_num_hands=2,
            model_complexity=int(balanced),
            min_detection_confidence=c["detection"],
            min_tracking_confidence=c["tracking"],
        ) as net:
            while not self.stop.is_set():
                try:
                    t, img = self.raw.get(timeout=0.1)
                except queue.Empty:
                    continue
                start = time.perf_counter()
                h, w = img.shape[:2]
                s = min(1, width / w)
                if s < 1:
                    img = cv2.resize(img, None, fx=s, fy=s)
                rgb = cv2.cvtColor(cv2.flip(img, 1), cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False
                r = net.process(rgb)
                hands = []
                for lm, cls in zip(
                    r.multi_hand_landmarks or [], r.multi_handedness or []
                ):
                    x = cls.classification[0]
                    hands.append(
                        Hand(
                            [[p.x, p.y, p.z] for p in lm.landmark],
                            x.label,
                            x.score,
                            w / h,
                        )
                    )
                tracks.update(hands, t)
                if c["hand_surface"]:
                    for hand in hands:
                        try:
                            hand.surface = surface(rgb, hand.p)
                        except cv2.error:
                            logging.exception("surface")
                wake = self.out.empty()
                latest(
                    self.out,
                    (
                        t,
                        rgb,
                        hands,
                        1000 * (time.perf_counter() - start),
                    ),
                )
                if wake and self.notify and not self.stop.is_set():
                    self.notify()
