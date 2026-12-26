"""Schema-driven preferences and guided calibration."""

import numpy as np
import time

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core import options, validate
from display import Scope, button, title


def field(k, v):
    s = options[k]
    if isinstance(s, list):
        w = QComboBox()
        w.addItems(s)
        w.setCurrentText(v)
        w.read = w.currentText
        w.write = w.setCurrentText
    elif isinstance(s, bool):
        w = QCheckBox()
        w.setChecked(v)
        w.read = w.isChecked
        w.write = w.setChecked
    else:
        w = QSpinBox() if isinstance(v, int) else QDoubleSpinBox()
        if isinstance(v, float):
            w.setDecimals(3)
            w.setSingleStep(0.01)
        w.setRange(*s[1:])
        w.setValue(v)
        w.read = w.value
        w.write = w.setValue
    return w


class Settings(QWidget):
    def __init__(self, profiles, apply):
        super().__init__()
        self.profiles = profiles
        self.apply = apply
        box = QVBoxLayout(self)
        box.addWidget(title("Control preferences"))
        line = QHBoxLayout()
        box.addLayout(line)
        self.users = QComboBox()
        self.users.addItems(profiles.all)
        self.users.setCurrentText(profiles.name)
        self.name = QLineEdit(profiles.name)
        line.addWidget(self.users)
        line.addWidget(self.name)
        line.addWidget(button("Save as profile", self.save))
        line.addWidget(button("Defaults", lambda: self.load(validate({}))))
        area = QScrollArea()
        area.setWidgetResizable(True)
        box.addWidget(area)
        inner = QWidget()
        area.setWidget(inner)
        form = QFormLayout(inner)
        self.fields = {}
        for k, v in profiles.all[profiles.name].items():
            if k in ("camera", "sensitivity", "pinch", "hud", "use_move"):
                form.addRow(
                    title(
                        dict(
                            camera="Capture",
                            sensitivity="Pointer",
                            pinch="Recognition",
                            hud="Display",
                            use_move="Enabled gestures",
                        )[k]
                    )
                )
            self.fields[k] = field(k, v)
            form.addRow(k.replace("_", " ").capitalize(), self.fields[k])
        self.users.textActivated.connect(self.choose)
        box.addWidget(button("Apply settings   /   returns to practice", self.save))

    def choose(self, name):
        self.name.setText(name)
        self.load(self.profiles.all[name])
        self.save()

    def load(self, c):
        for k, w in self.fields.items():
            w.write(c[k])

    def save(self):
        name = self.name.text().strip() or "Default"
        if self.users.findText(name) < 0:
            self.users.addItem(name)
        self.users.setCurrentText(name)
        self.apply({k: w.read() for k, w in self.fields.items()}, name)


class Wizard(QWidget):
    steps = [
        "Choose camera number and press Next to start.",
        "Show your dominant hand. Wait for a skeleton.",
        "Rest your wrist comfortably near the center.",
        "Point at the comfortable upper left limit.",
        "Point at the comfortable lower right limit.",
        "Touch thumb and index together. Hold while pressing Next.",
        "Adjust pointer sensitivity.",
        "Choose smoothing time in seconds.",
        "Set horizontal travel required for a swipe.",
        "Confirm dominant hand.",
        "Show both hands together. Press Next to save.",
    ]

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.i = 0
        b = QVBoxLayout(self)
        b.addWidget(title("Calibrate   /   interaction region"))
        self.bar = QProgressBar()
        self.bar.setMaximum(len(self.steps))
        b.addWidget(self.bar)
        self.text = QLabel()
        b.addWidget(self.text)
        self.scope = Scope()
        b.addWidget(self.scope, 1)
        self.fields = {
            i: field(k, app.c[k])
            for i, k in [
                (0, "camera"),
                (6, "sensitivity"),
                (7, "smoothing"),
                (8, "swipe"),
                (9, "dominant"),
            ]
        }
        for w in self.fields.values():
            b.addWidget(w)
        b.addWidget(button("Next   →", self.advance))
        b.addWidget(button("Restart calibration", self.restart))
        self.restart()

    def restart(self):
        self.i = 0
        self.c = self.app.c.copy()
        self.scope.region = self.c
        for i, k in zip(
            self.fields, ["camera", "sensitivity", "smoothing", "swipe", "dominant"]
        ):
            self.fields[i].write(self.c[k])
        self.show_step()

    def show_step(self):
        self.samples = []
        self.text.setText(f"{self.i + 1:02}   /   " + self.steps[self.i])
        self.bar.setValue(self.i)
        for i, w in self.fields.items():
            w.setVisible(i == self.i)

    def observe(self, hands, t):
        if self.i not in (3, 4, 5):
            return
        if len(hands) != 1:
            self.samples = []
            return
        h = hands[0]
        self.samples = [s for s in self.samples if s[1] == h.uid and t - s[0] < 0.65]
        self.samples.append((t, h.uid, *h.xy, h.pinch))

    def stable_reading(self, now):
        if len(self.samples) < 4 or now - self.samples[-1][0] > 0.28:
            return None
        data = np.array(self.samples)
        if data[-1, 0] - data[0, 0] < 0.25:
            return None
        readings = data[:, 4:] if self.i == 5 else data[:, 2:4]
        center = np.median(readings, axis=0)
        if np.quantile(np.abs(readings - center), 0.85) > (
            0.06 if self.i == 5 else 0.018
        ):
            return None
        return center

    def advance(self):
        i = self.i
        hands = self.scope.hands
        if i in (1, 2, 3, 4, 5, 10) and len(hands) < (2 if i == 10 else 1):
            self.text.setText("Waiting for tracking   /   " + self.steps[i])
            return
        if i in self.fields:
            self.c[
                {
                    0: "camera",
                    6: "sensitivity",
                    7: "smoothing",
                    8: "swipe",
                    9: "dominant",
                }[i]
            ] = self.fields[i].read()
        if i == 0:
            self.app.apply(self.c.copy())
            self.app.start()
        if i in (3, 4, 5):
            reading = self.stable_reading(time.perf_counter())
            if reading is None:
                self.text.setText(
                    "Hold one hand steady for a second, then press Next again."
                )
                return
        if i in (3, 4):
            x, y = map(float, reading)
            if not (
                0 <= min(x, y) and max(x, y) <= 0.45
                if i == 3
                else min(x, y) >= 0.55 and max(x, y) <= 1
            ):
                self.text.setText("Reach further toward that corner")
                return
            self.c.update(dict(left=x, top=y) if i == 3 else dict(right=x, bottom=y))
        if i == 5:
            if reading[0] > 0.48:
                self.text.setText("Bring fingertips closer")
                return
            self.c["pinch"] = max(0.16, float(reading[0]) + 0.1)
        if i == 10:
            self.app.apply(self.c)
            self.app.nav.setCurrentRow(0)
            self.restart()
            return
        self.i += 1
        self.show_step()
