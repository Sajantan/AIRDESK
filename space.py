"""Software 3D renderer with perspective projection and depth-ordered face picking."""

import time

import numpy as np
from numpy import cos, pi, sin
from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget


def mesh(kind):
    if kind == 1:
        u, v = np.meshgrid(np.linspace(0, 2 * pi, 15), np.linspace(-pi / 2, pi / 2, 10))
        verts = np.stack([cos(u) * cos(v), sin(v), sin(u) * cos(v)], -1).reshape(-1, 3)
        return verts, [[i, i + 1, i + 16, i + 15] for i in range(135) if i % 15 != 14]
    pts = np.array([[x, y, z] for z in [-1, 1] for y in [-1, 1] for x in [-1, 1]])
    return pts * ([1, 0.65, 0.08] if kind == 2 else [0.75] * 3), [
        [0, 1, 3, 2],
        [4, 5, 7, 6],
        [0, 4, 5, 1],
        [2, 6, 7, 3],
        [0, 4, 6, 2],
        [1, 5, 7, 3],
    ]


class Space(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(320, 260)
        self.reset()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(33)
        self.stars = np.random.default_rng(4).random((100, 2))

    def reset(self):
        self.objects = [
            [mesh(i), np.array([x, 0.0, 6.0]), 0.72, 0.23]
            for i, x in enumerate([-2.0, 0.0, 2.0])
        ]
        self.selected = None
        self.cursor = None
        self.faces = []
        self.second = None

    def interact(self, hands, threshold):
        if not hands:
            self.selected = None
            self.cursor = None
            return
        h = hands[0]
        point = h.xy * [self.width(), self.height()]
        self.cursor = QPointF(*point)
        if h.pinch > threshold * (1.4 if self.selected is not None else 1):
            self.selected = None
            return
        if self.selected is None:
            for _, i, poly, _ in reversed(self.faces):
                if poly.containsPoint(self.cursor, Qt.OddEvenFill):
                    self.selected = i
                    self.roll = h.roll
                    self.uid = h.uid
                    self.second = None
                    _, pos, _, _ = self.objects[i]
                    self.offset = self.project(pos[None])[0] - point
                    break
        if self.selected is None:
            return
        if h.uid != self.uid:
            self.selected = None
            return
        o = self.objects[self.selected]
        o[3] += h.roll - self.roll
        self.roll = h.roll
        if len(hands) == 2:
            other = hands[1]
            mode = (
                "size"
                if other.pinch < threshold
                else "depth"
                if other.pose == "1100"
                else None
            )
            value = (
                np.linalg.norm(other.xy - h.xy) if mode == "size" else other.center[1]
            )
            if mode and self.second == mode:
                if mode == "size":
                    o[2] = np.clip(o[2] + (value - self.prev) * 3, 0.2, 1.6)
                else:
                    o[1][2] = np.clip(o[1][2] + (value - self.prev) * 8, 3, 10)
            self.prev = value
            self.second = mode
        else:
            self.second = None
        o[1][:2] = (point + self.offset - self.center) * o[1][2] / self.f

    def project(self, p):
        matrix = np.array(
            [[self.f, 0, self.center[0]], [0, self.f, self.center[1]], [0, 0, 1]]
        )
        v = p @ matrix.T
        return v[:, :2] / v[:, 2:]

    def paintEvent(self, e):
        w, h = self.width(), self.height()
        self.center = np.array([w, h]) * 0.5
        self.f = min(w * 0.86, h * 1.1)
        t = time.monotonic()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#06101d"))
        p.setPen(QColor("#16384f"))

        def line(a, b):
            x, y = self.project(np.array([a, b]))
            p.drawLine(QPointF(*x), QPointF(*y))

        for i in range(-12, 13):
            line([i, 1.6, 2], [i, 1.6, 22])
            if i > 1:
                line([-12, 1.6, i], [12, 1.6, i])
        for color, v in zip(["#ff8464", "#47ffbc", "#00adff"], np.eye(3)):
            p.setPen(QColor(color))
            a = np.array([-2.0, 1.3, 5])
            line(a, a + v * 0.45)
        for x, y in self.stars:
            p.drawPoint(QPointF(x * w, ((y - t * 0.024) % 1) * h))
        self.faces = []
        for i, ((vertices, faces), pos, size, a) in enumerate(self.objects):
            b = 0.4 + 0.15 * sin(t * 0.6 + i)
            rot = np.array(
                [[cos(a), -sin(a), 0], [sin(a), cos(a), 0], [0, 0, 1]]
            ) @ np.array([[cos(b), 0, sin(b)], [0, 1, 0], [-sin(b), 0, cos(b)]])
            pts = vertices @ rot.T * size + pos
            screen = self.project(pts)
            for f in faces:
                x, y, z = pts[f[:3]]
                n = np.cross(y - x, z - x)
                light = abs(n @ [sin(t), 0.6, cos(t)]) / (np.linalg.norm(n) + 1e-6)
                self.faces.append(
                    (
                        pts[f, 2].mean(),
                        i,
                        QPolygonF([QPointF(*q) for q in screen[f]]),
                        light,
                    )
                )
        self.faces.sort(key=lambda f: -f[0])
        for _, i, poly, light in self.faces:
            color = QColor(
                "#ffb347"
                if i == self.selected
                else ["#00e5ff", "#579bff", "#46efbb"][i]
            )
            p.setPen(QPen(color, 1))
            color.setAlpha(int(20 + 100 * light))
            p.setBrush(color)
            p.drawPolygon(poly)
        if self.cursor is not None:
            p.setPen(QColor("white"))
            p.drawEllipse(self.cursor, 9, 9)
