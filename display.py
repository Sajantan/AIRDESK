"""Native raster scopes and a click-through, non-activating cursor overlay."""

import math
import time
from copy import copy
from dataclasses import replace
import numpy as np

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, QLineF
from PySide6.QtGui import (
    QColor,
    QCursor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPolygonF,
    QFont,
    QPen,
)
from PySide6.QtWidgets import QLabel, QPushButton, QWidget

from vision import EDGES

CYAN = "#00E5FF"
FINGER_BONES = [(0, base) for base in (1, 5, 9, 13, 17)] + [
    (i, i + 1) for i in range(1, 20) if i % 4
]


def draw_landmarks(p, hand, w, h):
    """Five wrist-to-tip chains aligned to the currently displayed image."""
    points = [QPointF(float(x * w), float(y * h)) for x, y, _ in hand.p]
    stroke = max(1.4, min(2.6, h / 235))
    p.setPen(QPen(QColor("#39ff14"), stroke, Qt.SolidLine, Qt.RoundCap))
    p.drawLines([QLineF(points[i], points[j]) for i, j in FINGER_BONES])
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ff162b"))
    for point in points:
        p.drawEllipse(point, stroke * 1.14, stroke * 1.14)
    p.setBrush(Qt.NoBrush)


def title(s):
    w = QLabel(s)
    w.setObjectName("title")
    return w


def button(s, f):
    w = QPushButton(s)
    w.clicked.connect(lambda checked=False: f())
    return w


def theme(c):
    return """
 QWidget{background:#050A10;color:#dcefff;font: 10pt "Segoe UI";}
 QLabel{background:transparent;}
 #title {font:600 17pt "Segoe UI"; color:#eefaff;padding:6px 0;}
 #brand{font:700 17pt "Segoe UI";letter-spacing:3px;color:#00E5FF;padding:20px 8px;}
 #card,QTextEdit,QListWidget,QScrollArea{background:#0b1622;border:1px solid #19384b;border-radius:10px;padding:10px;}
 QListWidget::item{padding:12px 5px;border-radius:6px;color:#92afc7;}
 QListWidget::item:selected{background:#103147;color:#00E5FF;}
 QPushButton,QComboBox,QLineEdit,QSpinBox,QDoubleSpinBox{background:#0e2132;border:1px solid #254962;border-radius:6px;padding:7px;color:#dff7ff;}
 QPushButton:hover,QPushButton:checked{border-color:#00E5FF;color:#00E5FF;background:#103346;}
 #primary{background:#00E5FF;color:#05202b;font-weight:bold;}
 QProgressBar{border:none;background:#10263a;color:white;text-align:center;height:12px;}
 QProgressBar::chunk{background:#007bff;}
 QCheckBox{spacing:10px;padding:6px;}
 QToolTip{color:white;background:#102638;}
 """.replace("#00E5FF", CYAN if c["theme"] == "Ion" else "#66aaff")


def paint_surface(p, hand, w, h, t):
    """Clip the triangulation to the silhouette, including spaces between fingers."""
    mesh = getattr(hand, "surface", None)
    if mesh is None:
        return
    p.save()

    def pt(v):
        return QPointF(float(v[0] * w), float(v[1] * h))

    path = QPainterPath()
    border = mesh.border
    path.moveTo(pt((border[-1] + border[0]) * 0.5))
    for i, v in enumerate(border):
        after = border[(i + 1) % len(border)]
        path.lineTo(pt(v * 0.91 + border[i - 1] * 0.09))
        path.quadTo(pt(v), pt(v * 0.91 + after * 0.09))
        path.lineTo(pt((v + after) * 0.5))
    path.closeSubpath()
    box = path.boundingRect()
    tint = QColor("#53faff" if mesh.measured else "#709fd4")
    p.setPen(QPen(QColor("#400774af"), 6))
    p.drawPath(path)
    p.setPen(QPen(tint, 1.5, Qt.SolidLine if mesh.measured else Qt.DashLine))
    p.drawPath(path)
    p.save()
    p.setClipPath(path)
    gradient = QLinearGradient(box.topLeft(), box.bottomRight())
    gradient.setColorAt(0, QColor("#2800ecff"))
    gradient.setColorAt(1, QColor("#440053d9"))
    p.fillPath(path, gradient)
    if w > 300:
        p.setPen(QPen(QColor("#6246dffc"), 0.9))
        p.drawLines([QLineF(pt(a), pt(b)) for a, b in mesh.lines])
        scan = box.top() + box.height() * (0.5 + 0.5 * math.sin(t * 1.6))
        p.setPen(QPen(QColor("#885affff"), 1.2))
        p.drawLine(QPointF(box.left(), scan), QPointF(box.right(), scan))
    p.restore()
    p.setPen(QPen(QColor("#e0fcff"), 2.4))
    for v in mesh.vertices:
        p.drawPoint(pt(v))
    if w > 400:
        p.setPen(QPen(tint, 1.6))
        for x, dx in ((box.left() - 7, 12), (box.right() + 7, -12)):
            for y, dy in ((box.top() - 7, 12), (box.bottom() + 7, -12)):
                p.drawPolyline(
                    QPolygonF([QPointF(x + dx, y), QPointF(x, y), QPointF(x, y + dy)])
                )
        tag = QRectF(
            max(0, min(w - 160, box.left() - 7)), max(0, box.top() - 32), 160, 20
        )
        p.fillRect(tag, QColor("#db061426"))
        p.setFont(QFont("Consolas", 9))
        p.drawText(
            tag,
            Qt.AlignCenter,
            f"{hand.side.upper()}  /  {hand.uid:02d}  •  {'EDGE' if mesh.measured else 'ESTIMATE'}",
        )
    p.restore()


class PreviewMotion:
    """Short visual interpolation only. Recognition keeps the latest measurement."""

    def __init__(self):
        self.previous = {}
        self.current = {}
        self.start = 0.0
        self.duration = 0.035

    def sample(self, hands, now):
        if not hands or any(not hasattr(h, "uid") for h in hands):
            self.previous.clear()
            self.current.clear()
            return hands
        if self.current.get(hands[0].uid) is not hands[0]:
            dt = now - self.start
            self.previous = self.current if 0 < dt < 0.2 else {}
            self.current = {h.uid: h for h in hands}
            self.start = now
            self.duration = min(0.06, max(0.016, dt * 0.65))
        remaining = max(0.0, 1 - (now - self.start) / self.duration)
        if not remaining:
            return hands
        result = []
        for h in hands:
            old = self.previous.get(h.uid)
            if old is None:
                result.append(h)
                continue
            delta = old.p - h.p
            # Limit visual separation from the actual camera image on fast moves.
            weight = remaining * min(
                0.8, 0.022 / max(0.001, np.linalg.norm(delta[:, :2], axis=1).max())
            )
            view = copy(h)
            view.p = h.p + weight * delta
            mesh = getattr(h, "surface", None)
            prior = getattr(old, "surface", None)
            if mesh and prior and mesh.lines.shape == prior.lines.shape:
                offset = weight * delta[[0, 5, 9, 13, 17], :2].mean(0)
                view.surface = replace(
                    mesh,
                    border=mesh.border + offset,
                    lines=mesh.lines + weight * (prior.lines - mesh.lines),
                    vertices=mesh.vertices + weight * (prior.vertices - mesh.vertices),
                )
            result.append(view)
        return result


class Scope(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 210)
        self.frame = None
        self.aim = None
        self.hands = []
        self.region = None
        self.motion = PreviewMotion()
        self.skeleton = False
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.update)

    def showEvent(self, event):
        self.timer.start(16)
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        self.motion = PreviewMotion()
        super().hideEvent(event)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0, QColor("#102639"))
        g.setColorAt(1, QColor("#060e19"))
        p.fillRect(self.rect(), g)
        t = time.monotonic()
        if self.frame is not None:
            a = self.frame
            y, x = a.shape[:2]
            s = min(w / x, h / y)
            w0, h0 = x * s, y * s
            p.translate((w - w0) / 2, (h - h0) / 2)
            w, h = w0, h0
            p.drawImage(
                QRectF(0, 0, w, h),
                QImage(a.data, x, y, a.strides[0], QImage.Format_RGB888),
            )
        elif not self.hands:
            p.setPen(QColor("#193044"))
            for i in range(0, w, 36):
                p.drawLine(i, 0, i, h)
            for i in range(0, h, 36):
                p.drawLine(0, i, w, i)
            p.translate(w / 2, h / 2)
            for i, r in enumerate([62, 75, 94]):
                p.setPen(QPen(QColor(["#00e5ff", "#33648a", "#154865"][i]), 2))
                for j in range(4):
                    p.drawArc(
                        -r,
                        -r,
                        2 * r,
                        2 * r,
                        int((90 * j + t * 18 * (-1) ** i) * 16),
                        1060,
                    )
            p.setPen(QColor(CYAN))
            p.drawText(QRectF(-120, -20, 240, 40), Qt.AlignCenter, "STANDBY")
            return
        if self.region:
            c = self.region
            p.setPen(QPen(QColor(CYAN), 1, Qt.DashLine))
            p.drawRect(
                QRectF(
                    w * c["left"],
                    h * c["top"],
                    w * (c["right"] - c["left"]),
                    h * (c["bottom"] - c["top"]),
                )
            )
        if self.skeleton:
            for hand in self.hands:
                draw_landmarks(p, hand, w, h)
            return
        for hand in self.motion.sample(self.hands, time.perf_counter()):
            paint_surface(p, hand, w, h, t)
            pts = [QPointF(x * w, y * h) for x, y, z in hand.p]
            for color, size in [("#88143156", 4), (CYAN, 1.6)]:
                p.setPen(QPen(QColor(color), size))
                for i, j in EDGES:
                    p.drawLine(pts[i], pts[j])
            for i, q in enumerate(pts):
                p.setPen(QPen(QColor("#adfcff"), 1.2))
                p.setBrush(QColor("#081a30"))
                p.drawEllipse(q, 3.2, 3.2)
                p.setPen(QPen(QColor("white"), 2))
                p.drawPoint(q)
                p.setBrush(Qt.NoBrush)
                if i and not i % 4:
                    r = 7 + 2 * math.sin(t * 6)
                    p.setPen(QColor(CYAN))
                    p.drawEllipse(q, r, r)
                    if w > 400:
                        p.setPen(QPen(QColor("#e8ffff"), 1.5))
                        p.drawArc(
                            QRectF(q.x() - 11, q.y() - 11, 22, 22),
                            int(t * 150 * 16),
                            115 * 16,
                        )
        if self.aim is not None:
            center = QPointF(w * self.aim[0], h * self.aim[1])
            for color, size in [("#102036", 4), ("#00ffaa", 2)]:
                p.setPen(QPen(QColor(color), size))
                p.drawEllipse(center, 10, 10)
                for axis in (QPointF(1, 0), QPointF(0, 1)):
                    p.drawLine(center - axis * 15, center + axis * 15)


class HUD(QWidget):
    def __init__(self):
        super().__init__(
            None,
            Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.resize(210, 160)
        self.state = "PAUSED"
        self.progress = 0
        self.flash = 0
        self.arrow = 0
        self.power = 1
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.clock.start(24)

    def tick(self):
        if self.isVisible():
            self.move(QCursor.pos() - self.rect().center())
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.rect().center())
        t = time.monotonic()
        r = 31 - 16 * self.progress + self.power * math.sin(5 * t)
        p.setPen(QPen(QColor("#00ffaa" if self.state == "DRAGGING" else CYAN), 2))
        p.drawEllipse(QPointF(), r, r)
        dt = t - self.flash
        if dt < 0.5:
            R = 28 + dt * 64 * self.power
            if self.arrow:
                p.drawText(QPointF(self.arrow * R, 0), "▶" if self.arrow > 0 else "◀")
            else:
                p.drawEllipse(QPointF(), R, R)
        p.fillRect(-88, 40, 176, 24, QColor("#ce05101b"))
        p.drawText(QRectF(-88, 40, 176, 24), Qt.AlignCenter, self.state)
