"""AIRDESK entry point. Native UI and desktop dispatch stay on the GUI thread."""

import sys
from pathlib import Path

if (
    __name__ == "__main__"
    and Path(sys.prefix).resolve() != Path(__file__).resolve().parent / ".venv"
):
    from run import launch

    sys.exit(launch())
import logging
import queue
import time
import traceback
from collections import deque

import numpy as np
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMenu,
    QProgressBar,
    QStackedWidget,
    QSystemTrayIcon,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from controls import Settings, Wizard, field
from core import Profiles, validate
from desktop import Gate, Windows
from display import CYAN, HUD, Scope, button, theme, title
from gestures import Engine
from scrolling import ScrollMotion
from space import Space
from vision import Camera
from browser_demo import BrowserDemo

GUIDE = """<h2>Desktop</h2>
<p>Point with your index finger to aim. Pinch thumb and index, then release for one click. Two quick clicks use Windows double-click timing. Pinch thumb and middle finger for right-click.</p>
<p>Aim over the target, then close your fist with knuckles toward the webcam. Hold until the ring fills, move your fist to drag and open it to drop. Hold index and middle fingers side by side and move up or down to scroll.</p>
<p>Snap both hands together in time by briefly touching each thumb to its middle finger, then releasing quickly. This closes the active tab or window. Clap with open hands to minimize. Test in Practice first.</p>
<p>Swipe four extended fingers left or right for tabs, three (index through ring) for apps. Pinch with both hands, spread or close to zoom.</p>
<h2>Window</h2>Swipe an open palm up to maximize, down to minimize, sideways to snap. Hold two fingers up to restore.
<h2>Media</h2>Change thumb–index gap for volume. Hold an open hand for playback.
<h2>Safety</h2>F8 toggles control on Dashboard. F9 toggles HUD. F10 toggles practice. F12 stops camera and input. Esc exits when focused. Use Settings to disable individual actions.
"""


class App(QWidget):
    frame_ready = Signal()

    def __init__(self, device=None, smoke=False):
        super().__init__()
        self.smoke = smoke
        self.setWindowTitle("AIRDESK   /   Spatial input")
        self.resize(1210, 800)
        self.profiles = Profiles()
        self.c = self.profiles.all[self.profiles.name].copy()
        self.gate = Gate(device or Windows())
        self.wheel = ScrollMotion()
        self.engine = Engine(self.c)
        self.camera = None
        self.hud = HUD()
        self.history = deque(maxlen=180)
        self.last = 0
        self.uid = None
        self.transitions = deque(maxlen=8)
        self.pending = False
        root = QHBoxLayout(self)
        root.setSpacing(22)
        root.setContentsMargins(20, 18, 24, 20)
        rail = QVBoxLayout()
        root.addLayout(rail)
        logo = QLabel("◈  AIRDESK")
        logo.setObjectName("brand")
        rail.addWidget(logo)
        self.nav = QListWidget()
        self.nav.setFixedWidth(217)
        self.nav.addItems(
            [
                "01    Dashboard",
                "02    Gesture Library",
                "03    Calibration",
                "04    Performance Analytics",
                "05    Virtual Workspace",
                "06    Settings",
                "07    Browser Demo",
            ]
        )
        rail.addWidget(self.nav)
        rail.addWidget(
            QLabel("F8    Control       F9    HUD\nF10  Practice     F12   Stop")
        )
        rail.addWidget(button("Emergency stop", self.stop))
        body = QVBoxLayout()
        root.addLayout(body, 1)
        self.banner = QLabel()
        self.banner.setObjectName("card")
        body.addWidget(self.banner)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self.notice = QLabel(
            "Choose a camera and calibrate before enabling desktop input."
        )
        self.notice.setWordWrap(True)
        body.addWidget(self.notice)
        dash = QWidget()
        d = QVBoxLayout(dash)
        row = QHBoxLayout()
        d.addLayout(row)
        row.addWidget(title("Tracking console"))
        row.addStretch()
        row.addWidget(QLabel("Performance"))
        self.performance = field("performance", self.c["performance"])
        self.performance.textActivated.connect(
            lambda value: self.apply(dict(self.c, performance=value))
        )
        self.performance.setToolTip(
            "Balanced uses full tracking resolution. Economy uses the lighter model. Changing mode returns to practice."
        )
        row.addWidget(self.performance)
        self.mode = QComboBox()
        self.mode.addItems(["Desktop", "Window", "Media"])
        self.mode.currentIndexChanged.connect(self.pause)
        row.addWidget(self.mode)
        self.cam = field("camera", self.c["camera"])
        row.addWidget(QLabel("Camera"))
        row.addWidget(self.cam)
        start = button("Start camera", self.start)
        start.setObjectName("primary")
        row.addWidget(start)
        row.addWidget(button("Stop", self.stop))
        self.screen = Scope()
        d.addWidget(self.screen, 1)
        self.readout = QLabel("No camera stream")
        self.readout.setObjectName("card")
        d.addWidget(self.readout)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setMaximumHeight(6)
        d.addWidget(self.bar)
        line = QHBoxLayout()
        d.addLayout(line)
        line.addWidget(button("Calibrate", lambda: self.nav.setCurrentRow(2)))
        line.addWidget(QLabel("Sensitivity"))
        self.speed = field("sensitivity", self.c["sensitivity"])
        line.addWidget(self.speed)
        line.addWidget(
            button(
                "Apply",
                lambda: self.apply(
                    dict(self.c, sensitivity=self.speed.read(), camera=self.cam.read())
                ),
            )
        )
        line.addWidget(button("Toggle HUD", self.toggle_hud))
        line.addWidget(button("Arm / pause   F8", self.arm))
        guide = QTextEdit()
        guide.setReadOnly(True)
        guide.setHtml(GUIDE)
        self.wizard = Wizard(self)
        self.stats = QTextEdit()
        self.stats.setReadOnly(True)
        self.stats.setPlainText("Start a camera to measure throughput and latency.")
        space = QWidget()
        s = QVBoxLayout(space)
        s.addWidget(title("Spatial lab   /   isolated"))
        self.space = Space()
        s.addWidget(self.space, 1)
        s.addWidget(
            QLabel(
                "Pinch to grab  •  Twist wrist to rotate  •  Second pinch to scale  •  Second V up/down for depth"
            )
        )
        s.addWidget(button("Reset scene", self.space.reset))
        self.settings = Settings(self.profiles, self.apply)
        self.browser = BrowserDemo(self)
        for page in [
            dash,
            guide,
            self.wizard,
            self.stats,
            space,
            self.settings,
            self.browser,
        ]:
            self.stack.addWidget(page)
        self.nav.currentRowChanged.connect(self.navigate)
        self.nav.setCurrentRow(0)
        pix = QPixmap(64, 64)
        pix.fill(QColor("#081525"))
        p = QPainter(pix)
        p.setPen(QPen(QColor(CYAN), 5))
        p.drawEllipse(7, 7, 50, 50)
        p.drawLine(18, 42, 32, 18)
        p.drawLine(32, 18, 46, 42)
        p.end()
        self.setWindowIcon(QIcon(pix))
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        menu = QMenu(self)
        for text, fn in [
            ("Open AIRDESK", self.showNormal),
            ("Pause", self.pause),
            ("Exit", self.close),
        ]:
            menu.addAction(text, fn)
        self.tray.setContextMenu(menu)
        if not smoke and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.configure()
        self.timer = QTimer(self)
        self.frame_ready.connect(self.tick, Qt.QueuedConnection)
        self.timer.timeout.connect(self.tick)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.start(10)

    def navigate(self, i):
        self.pause()
        self.browser.permission.setChecked(False)
        self.space.interact([], 0)
        self.stack.setCurrentIndex(i)
        if i == 6:
            self.browser.activate()
            self.notice.setText(
                "Gestures control the embedded browser only. Site clicks require opt-in."
            )
        if i == 2:
            self.wizard.restart()

    def configure(self):
        c = self.c
        self.engine = Engine(c)
        self.setStyleSheet(theme(c))
        self.hud.setWindowOpacity(c["opacity"])
        self.hud.power = c["animation"]
        self.hud.setVisible(c["hud"] and not self.smoke)
        self.settings.load(c)
        self.speed.write(c["sensitivity"])
        self.cam.write(c["camera"])
        self.performance.write(c["performance"])
        self.screen.region = c if c["hand_surface"] else None
        for scope in (
            self.screen,
            self.browser.scope,
            self.wizard.scope,
        ):
            scope.skeleton = not c["hand_surface"]
            scope.accent = CYAN if c["theme"] == "Ion" else "#66aaff"
        self.browser.lab.scope.accent = self.screen.accent
        self.status()

    def apply(self, c, name=None):
        restart = self.camera and any(
            c[k] != self.c[k]
            for k in [
                "camera",
                "resolution",
                "fps",
                "processing",
                "detection",
                "tracking",
                "performance",
                "hand_surface",
                "low_latency",
            ]
        )
        self.pause()
        if restart:
            self.stop()
        self.c = validate(c)
        self.profiles.save(name or self.profiles.name, self.c)
        self.configure()
        if restart:
            self.start()

    def toggle_hud(self):
        self.c["hud"] = not self.c["hud"]
        self.hud.setVisible(self.c["hud"])
        self.settings.fields["hud"].write(self.c["hud"])
        self.profiles.save(self.profiles.name, self.c)

    def status(self):
        if self.nav.currentRow() == 6:
            self.banner.setText(
                "●   BROWSER ONLY     /     Gesture practice     /     Desktop input off"
            )
            self.banner.setStyleSheet("color:" + CYAN)
            return
        state = (
            "LIVE INPUT"
            if self.gate.live
            else "ARMING • Move both hands out of camera view"
            if self.pending
            else "PRACTICE • Mouse off • Arm / pause or F8 on Dashboard"
        )
        self.banner.setText(f"●   {state}       /       {self.profiles.name}")
        self.banner.setStyleSheet("color:" + ("#ffb347" if self.gate.live else CYAN))

    def pause(self, *args):
        self.wheel.clear()
        self.browser.cancel()
        self.screen.aim = None
        self.action_until = 0
        self.last_action = "—"
        self.gate.pause()
        self.pending = False
        self.engine.reset()
        self.hud.state = "PAUSED"
        self.hud.progress = 0
        self.status()

    def arm(self):
        if self.nav.currentRow() == 6:
            self.notice.setText("Browser gestures work without F8. Press F12 to stop.")
            return
        if self.gate.live or self.pending:
            self.pause()
            return
        if self.nav.currentRow() != 0 or not self.camera:
            self.notice.setText("Start camera on Dashboard before arming.")
            return
        self.pause()
        self.pending = True
        self.deadline = time.perf_counter() + 6
        self.status()
        self.notice.setText(
            "Remove both hands from view briefly to activate. F12 stops."
        )

    def start(self):
        if self.camera:
            return
        if self.cam.read() != self.c["camera"]:
            self.apply(dict(self.c, camera=self.cam.read()))
        self.camera = Camera(self.c, self.frame_ready.emit)
        self.camera.start()
        self.history.clear()
        self.notice.setText("Starting local tracking…")
        self.last = 0

    def stop(self):
        self.pause()
        self.browser.reset()
        if self.camera:
            self.camera.close()
            self.camera = None
        for v in (
            self.screen,
            self.wizard.scope,
        ):
            v.frame = None
            v.hands = []
        self.space.interact([], 0)
        self.readout.setText("No camera stream")
        self.bar.setValue(0)
        self.notice.setText("Stopped • desktop input disabled")

    def tick(self):
        if not self.smoke:
            keys = self.gate.device.shortcuts()
            if "exit" in keys:
                self.close()
                return
            if 12 in keys:
                self.stop()
                return
            if 9 in keys:
                self.toggle_hud()
            if keys & {8, 10}:
                self.arm()
        if not self.camera:
            return
        if self.camera.error:
            err = self.camera.error
            self.stop()
            self.notice.setText(err)
            return
        now = time.perf_counter()
        if self.pending and now > self.deadline:
            self.pause()
        if self.last and now - self.last > 0.28:
            self.pause()
            self.last = 0
            self.notice.setText("Stream stalled. Input disabled.")
        try:
            t, img, hands, ms = self.camera.out.get_nowait()
        except queue.Empty:
            self.animate_scroll(now)
            return
        if now - t > 0.24:
            self.pause()
            return
        self.last = t
        hands.sort(key=lambda h: (h.side != self.c["dominant"], h.uid != self.uid))
        if self.pending and not hands:
            self.pending = False
            self.gate.live = True
            self.status()
        self.uid = hands[0].uid if hands else None
        if not hands:
            self.gate.device.release()
        page = self.nav.currentRow()
        if page == 6:
            self.browser.preview.frame = img
            self.browser.preview.hands = hands
        for v in (
            self.screen,
            self.wizard.scope,
        ):
            v.frame = img
            v.hands = hands
        if page in (0, 2, 6):
            {
                0: self.screen,
                2: self.wizard.scope,
                6: self.browser.preview,
            }[page].update()
        if page == 2:
            self.wizard.observe(hands, t)
        if page == 4:
            self.space.interact(hands, self.c["pinch"])
        prev = self.engine.state
        events = (
            self.engine.step(
                hands,
                t,
                self.browser.mode.currentText()
                if page == 6
                else self.mode.currentText(),
            )
            if page in (0, 6)
            else []
        )
        if time.perf_counter() - t > 0.25:
            self.pause()
            return
        if page == 6:
            self.browser.feed(
                self.engine.state,
                events,
                self.c["use_scroll"],
                t,
                self.engine.progress,
                self.engine.uid,
            )
            events = []
        else:
            if self.engine.state != "SCROLLING":
                self.wheel.clear()
            for action, value in events:
                if action == "scroll" and self.gate.live:
                    self.wheel.push(value * 120)
            self.gate.dispatch([(a, v) for a, v in events if a != "scroll"])
        self.animate_scroll(time.perf_counter())
        state = self.engine.state
        self.screen.aim = (
            self.engine.pointer.pos if page == 0 and state == "POINTING" else None
        )
        if state != prev:
            self.transitions.append(f"{prev} → {state}")
        for action, _ in events:
            if action in ("up", "next_tab", "previous_tab"):
                self.hud.flash = time.monotonic()
                self.hud.arrow = {"up": 0, "next_tab": 1, "previous_tab": -1}[action]
            if action == "pause":
                self.pause()
        self.hud.state = state if self.gate.live else "PAUSED"
        self.hud.progress = self.engine.progress
        self.bar.setValue(round(self.engine.progress * 100))
        self.history.append((t, ms, (time.perf_counter() - t) * 1000))
        fps = (len(self.history) - 1) / max(0.001, t - self.history[0][0])
        if events:
            self.last_action = events[-1][0]
            self.action_until = now + 0.55
        action = self.last_action if now < self.action_until else "—"
        self.readout.setText(
            f"{state}     /     {action}       •       {len(hands)} hands       •       {fps:.1f} FPS       •       {self.history[-1][2]:.1f} ms"
        )
        self.notice.setText(
            "   ".join(f"{h.side} #{h.uid}  handedness {h.score:.0%}" for h in hands)
            or "No hands detected   /   check lighting and framing"
        )
        if page == 0:
            if self.pending:
                self.notice.setText("Keep hands out of view until LIVE INPUT appears.")
            elif self.mode.currentText() != "Desktop":
                self.notice.setText(
                    "Select Desktop for mouse movement, then arm again."
                )
            elif not self.c["use_move"]:
                self.notice.setText(
                    "Mouse movement disabled. Enable Use move in Settings."
                )
            elif hands:
                if state in ("GRAB_PENDING", "DRAGGING"):
                    hint = "Keep knuckles facing the camera. Open to drop."
                elif len(hands) > 1:
                    hint = "Snap both hands to close. Clap to minimize."
                elif state == "SCROLLING":
                    hint = "Move up to scroll up, down to scroll down."
                elif state == "PINCH_PENDING":
                    hint = "Release the pinch to click."
                elif state == "POINTING":
                    hint = (
                        "Moving cursor"
                        if self.gate.live
                        else "Pointing detected. Arm to move the real cursor."
                    )
                else:
                    hint = "Extend only your index. Keep thumb away from fingertips."
                self.notice.setText(hint + "    /    " + self.notice.text())
        if page == 3:
            samples = np.array(self.history)
            self.stats.setPlainText(
                f"PERFORMANCE    /    last {len(samples)} frames\n\nThroughput    {fps:.2f} FPS\nProcessing mean    {samples[:, 1].mean():.1f} ms\nCapture return to dispatch p95    {np.percentile(samples[:, 2], 95):.1f} ms\nCapture queue drops    {self.camera.drops}\n\n"
                + "\n".join(self.transitions)
            )
        if self.c["debug"] and hands and page == 0:
            h = hands[0]
            self.notice.setText(
                f"#{h.uid}  {h.pose}   angles {h.angles.round()}   pinch {h.gaps.round(2)}   {ms:.1f}ms   {prev} → {state}\n"
                + np.array2string(h.raw.round(3).flatten(), max_line_width=140)
            )

    def animate_scroll(self, now):
        if self.gate.live and self.nav.currentRow() == 0:
            delta = self.wheel.take(now)
            if delta:
                self.gate.dispatch([("scroll", delta / 120)])

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self.timer.stop()
        self.stop()
        self.hud.close()
        self.tray.hide()
        e.accept()


def main():
    smoke = "--smoke" in sys.argv
    app = QApplication(sys.argv)
    window = App(smoke=smoke)

    def failed(kind, value, tb):
        window.gate.pause()
        window.timer.stop()
        traceback.print_exception(kind, value, tb)
        logging.error("fatal", exc_info=(kind, value, tb))
        window.close()
        app.exit(1)

    sys.excepthook = failed
    window.show()
    if smoke:
        for i in range(7):
            QTimer.singleShot(100 * i, lambda j=i: window.nav.setCurrentRow(j))
        QTimer.singleShot(900, window.close)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
