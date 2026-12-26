"""Camera-only exercises. Consume the same actions as the browser."""

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QHBoxLayout, QProgressBar
from display import Scope, CYAN
from vision import FINGERS, TIP_IDS

# action, title, instruction
DESKTOP = [
    *(
        (
            name,
            name,
            f"Extend your {name.lower()} and fold the other fingers. Hold for 0.4 seconds.",
        )
        for name in FINGERS
    ),
    ("move", "Aim", "Point with only your index finger. Move the tip sideways."),
    ("click", "Click", "Point, touch thumb to index, then release."),
    (
        "double",
        "Double click",
        "Pinch and release thumb and index twice within half a second.",
    ),
    (
        "right_click",
        "Right click",
        "Touch thumb to middle finger with your index extended.",
    ),
    ("down", "Grab", "Make a fist with knuckles toward the camera. Hold it still."),
    ("drag", "Drag", "Hold a knuckles-forward fist, then move it sideways."),
    ("up", "Drop", "Hold a knuckles-forward fist until grabbed, then open your hand."),
    (
        "scroll_up",
        "Scroll up",
        "Raise index and middle together, pause, then move both up.",
    ),
    (
        "scroll_down",
        "Scroll down",
        "Raise index and middle together, pause, then move both down.",
    ),
    (
        "close",
        "Double snap",
        "Keep hands apart. Touch thumb to middle on both hands and flick both free together.",
    ),
    (
        "minimize",
        "Clap",
        "Start with two open hands apart and bring them together quickly.",
    ),
    ("zoom_in", "Zoom in", "Pinch thumb and index on both hands. Move hands apart."),
    (
        "zoom_out",
        "Zoom out",
        "Pinch thumb and index on both hands. Move hands together.",
    ),
    ("next_tab", "Next tab", "Swipe an open hand right."),
    ("previous_tab", "Previous tab", "Swipe an open hand left."),
    ("next_app", "Next app", "Extend index, middle and ring. Swipe right."),
    ("previous_app", "Previous app", "Extend index, middle and ring. Swipe left."),
]
WINDOW = [
    ("maximize", "Maximize", "Swipe an open hand up."),
    ("minimize", "Minimize", "Swipe an open hand down."),
    ("snap_left", "Dock left", "Swipe an open hand left."),
    ("snap_right", "Dock right", "Swipe an open hand right."),
    ("restore", "Restore", "Hold index and middle fingers up and still."),
]
MEDIA = [
    ("play", "Play / pause", "Hold an open palm still."),
    (
        "volume_up",
        "Volume up",
        "Fold the last three fingers. Increase the thumb–index gap.",
    ),
    (
        "volume_down",
        "Volume down",
        "Fold the last three fingers. Reduce the thumb–index gap.",
    ),
]
TESTS = [
    (mode, *item)
    for mode, group in (("Desktop", DESKTOP), ("Window", WINDOW), ("Media", MEDIA))
    for item in group
]


class FingerScope(Scope):
    def paintEvent(self, event):
        super().paintEvent(event)
        if self.frame is None or not self.hands:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h, w = self.frame.shape[:2]
        s = min(self.width() / w, self.height() / h)
        p.translate((self.width() - w * s) / 2, (self.height() - h * s) / 2)
        hand = self.hands[0]
        used = []
        for name, i, extended in zip(FINGERS, TIP_IDS, hand.ext):
            x, y = hand.p[i, :2] * [w * s, h * s]
            color = QColor(self.accent if extended else "#ced8e6")
            width = p.fontMetrics().horizontalAdvance(name) + 16
            left = max(0, min(x - width / 2, w * s - width))
            for offset in (-34, 12, -60, 38, -86, 64, -112, 90, -138, 116):
                rect = QRectF(left, max(0, min(y + offset, h * s - 23)), width, 22)
                if not any(rect.intersects(old) for old in used):
                    break
            used.append(rect)
            p.setPen(QPen(color, 1))
            tip = QPointF(x, y)
            delta = rect.center() - tip
            distance = (delta.x() ** 2 + delta.y() ** 2) ** 0.5
            gap = (10 if i == 8 else 5) * max(0.65, min(1.4, h * s / 480))
            if distance > gap:
                p.drawLine(tip + delta * (gap / distance), rect.center())
            p.setBrush(QColor("#081727"))
            p.drawRoundedRect(rect, 6, 6)
            p.drawText(rect, Qt.AlignCenter, name)
        p.end()


class Trial:
    def __init__(self, target):
        self.target = target
        self.clear()
        self.passed = False

    def clear(self):
        self.uid = None
        self.started = None
        self.origin = None
        self.grabbed = False
        self.last_click = -1
        self.progress = 0
        self.last = "Waiting for gesture"

    def observe(self, hands, state, events, t):
        if self.passed:
            return
        if not hands:
            self.clear()
            return
        h = hands[0]
        if h.uid != self.uid:
            self.clear()
            self.uid = h.uid
        target = self.target
        if target in FINGERS:
            i = FINGERS.index(target)
            if len(hands) == 1 and h.ext[i] and h.pose.count("1") == int(i != 0):
                if self.started is None:
                    self.started = t
                self.progress = min(100, int((t - self.started) * 250))
                self.passed = self.progress >= 100
            else:
                self.started = None
                self.progress = 0
            return
        for action, value in events:
            if action == "scroll":
                if not value:
                    continue
                action = "scroll_up" if value > 0 else "scroll_down"
            self.last = action.replace("_", " ").capitalize()
            if action == "down":
                self.grabbed = True
            if target == "double" and action == "click":
                self.passed = 0 < t - self.last_click <= 0.5
                self.last_click = t
                self.last = "First click"
            elif target == action:
                if action == "move":
                    if self.origin is None:
                        self.origin = value[0]
                    self.progress = min(100, int(abs(value[0] - self.origin) * 1000))
                    self.passed = self.progress >= 100
                elif action == "drag":
                    self.passed = self.grabbed and abs(value[0]) > 0.045
                elif action == "up":
                    self.passed = self.grabbed and state == "DROPPED"
                else:
                    self.passed = True
            if action == "up":
                self.grabbed = False
            if self.passed:
                break


class GestureLab(QWidget):
    def __init__(self):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.scope = FingerScope()
        self.scope.skeleton = True
        row.addWidget(self.scope, 1)
        panel = QWidget()
        panel.setFixedWidth(276)
        row.addWidget(panel)
        col = QVBoxLayout(panel)

        def label(text=""):
            widget = QLabel(text)
            widget.setWordWrap(True)
            col.addWidget(widget)
            return widget

        self.heading = label()
        self.heading.setStyleSheet(f"font-size:20px;color:{CYAN};font-weight:bold")
        self.hint = label()
        col.addStretch()
        self.side = label()
        self.digits = [label() for _ in FINGERS]
        col.addStretch()
        self.live = label()
        self.result = label()
        self.result.setObjectName("card")
        self.bar = QProgressBar()
        col.addWidget(self.bar)
        label("Practice only · Tabs and apps stay unchanged.")
        self.select(0)

    def select(self, index):
        mode, target, name, hint = TESTS[index]
        self.heading.setText(name)
        self.hint.setText(hint)
        self.trial = Trial(target)
        self.reset_stream()
        return mode

    def reset_stream(self):
        self.scope.hands = []
        self.scope.frame = None
        self.trial.clear()
        self.feed("IDLE", [], 0, 0)

    def feed(self, state, events, t, progress):
        hands = self.scope.hands
        trial = self.trial
        trial.observe(hands, state, events, t)
        self.side.setText(
            f"{hands[0].side} hand · {len(hands)} tracked"
            if hands
            else "No hand detected"
        )
        for i, (label, name) in enumerate(zip(self.digits, FINGERS)):
            status = (
                ("Extended" if hands[0].ext[i] else "Bent / resting") if hands else "—"
            )
            label.setText(f"{name}   ·   {status}")
        self.live.setText(
            state.replace("_", " ").title() + "  /  " + trial.last
            if hands
            else "Show your whole hand"
            if self.scope.frame is not None
            else "Start camera to practice"
        )
        self.result.setText("Passed   ✓" if trial.passed else "Try the gesture")
        amount = trial.progress
        if trial.target in ("down", "drag", "up") and state == "GRAB_PENDING":
            amount = int(progress * 100)
        elif trial.target in ("drag", "up") and trial.grabbed:
            amount = 60
            self.live.setText(
                "Grabbed · Move sideways"
                if trial.target == "drag"
                else "Grabbed · Open your hand"
            )
        elif trial.target in ("play", "restore"):
            amount = int(progress * 100)
        self.bar.setValue(100 if trial.passed else min(99, amount))
