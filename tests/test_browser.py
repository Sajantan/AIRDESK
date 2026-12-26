"""Local Chromium integration check with synthetic gestures and mocked OS input."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.environ["QT_QPA_PLATFORM"] == "offscreen":
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
from queue import Queue
from types import SimpleNamespace
from unittest.mock import Mock
import time
import numpy as np
from main import App, QApplication


def test_browser_scroll():
    qt = QApplication.instance() or QApplication([])
    device = Mock()
    w = App(device, smoke=True)
    w.show()

    def until(condition):
        end = time.perf_counter() + 12
        while not condition() and time.perf_counter() < end:
            qt.processEvents()
            time.sleep(0.01)
        assert condition()

    try:
        w.nav.setCurrentRow(6)
        page = w.browser.view.page()
        until(
            lambda: (
                not page.isLoading()
                and page.contentsSize().height() > w.browser.view.height() + 200
            )
        )
        w.camera = SimpleNamespace(out=Queue(1), close=Mock(), error="", drops=0)
        w.arm()
        assert not w.gate.live and not w.pending

        def packet(y):
            h = SimpleNamespace(
                uid=1,
                side="Right",
                score=0.9,
                pose="1100",
                center=np.array([0.5, y]),
                xy=np.array([0.5, y]),
                pinch=0.8,
                fist=False,
                finger_gap=0.23,
                middle=0.8,
                p=np.zeros((21, 3)),
                q=np.arange(63).reshape(21, 3),
            )
            w.camera.out.put(
                (time.perf_counter(), np.zeros((240, 320, 3), np.uint8), [h], 1.0)
            )
            w.tick()

        positions = []
        # Wait for the first composited frame before simulating a camera stream.
        page.runJavaScript(
            "requestAnimationFrame(()=>document.body.dataset.painted='yes')"
        )
        painted = []

        def ready():
            page.runJavaScript("document.body.dataset.painted", painted.append)
            return "yes" in painted

        until(ready)
        page.scrollPositionChanged.connect(lambda p: positions.append(p.y()))
        packet(0.4)
        time.sleep(0.12)
        packet(0.52)
        # End the synthetic camera stream before testing browser-only input.
        w.camera = None
        until(lambda: page.scrollPosition().y() > 100)
        assert any(0 < y < 350 for y in positions), positions
        w.browser.feed("SCROLLING", [("scroll", 5)], True)
        until(lambda: page.scrollPosition().y() == 0)
        b = w.browser

        def js(script):
            result = []
            page.runJavaScript(script, result.append)
            until(lambda: bool(result))
            return result[0]

        def point(element):
            import json

            x, y = json.loads(
                js(
                    f"(()=>{{const r=document.getElementById('{element}').getBoundingClientRect();return JSON.stringify([r.x+r.width/2,r.y+r.height/2])}})()"
                )
            )
            from PySide6.QtCore import QPoint

            p = b.view.mapTo(b.tabs, QPoint(round(x), round(y)))
            return np.array(
                [p.x() / (b.tabs.width() - 1), p.y() / (b.tabs.height() - 1)]
            )

        def send(action, value=None):
            b.feed("TRACKING", [(action, value)], True)
            qt.processEvents()

        send("move", point("tap"))
        send("click")
        until(
            lambda: (
                "registered" in js("document.getElementById('feedback').textContent")
            )
        )
        start = point("orb")
        end = point("target")
        send("move", start)
        send("down")
        send("drag", end - start)
        send("up")
        until(lambda: js("document.getElementById('target').textContent") == "HIT")
        send("right_click")
        until(lambda: "reset" in js("document.getElementById('feedback').textContent"))
        send("zoom_in")
        assert b.view.zoomFactor() > 1
        send("zoom_out")
        send("minimize")
        assert b.minimized and b.tabs.isHidden()
        send("restore")
        assert b.tabs.isVisible()
        send("snap_left")
        assert b.zone.stretch(2) == 1
        send("maximize")
        assert not b.scope.isVisible()
        send("restore")
        send("volume_up")
        until(
            lambda: (
                js("String(Math.round(document.querySelector('video').volume*100))")
                == "55"
            )
        )
        send("play")
        until(lambda: js("String(document.querySelector('video').paused)") == "false")
        send("play")
        until(lambda: js("String(document.querySelector('video').paused)") == "true")
        first = b.view
        b.add_tab()
        assert b.tabs.count() == 2
        send("previous_tab")
        assert b.view is first
        bar = b.tabs.tabBar()

        def label(index):
            pt = bar.mapTo(b.tabs, bar.tabRect(index).center())
            return np.array(
                [pt.x() / (b.tabs.width() - 1), pt.y() / (b.tabs.height() - 1)]
            )

        a, bpos = label(0), label(1)
        send("move", a)
        send("down")
        send("drag", bpos - a)
        send("up")
        assert b.tabs.widget(1) is first
        send("close")
        assert b.tabs.count() == 1
        from test_outline import example
        from gesture_lab import TESTS

        hand, img, _ = example()
        old_mode = b.mode.currentText()
        for index, (mode, target, _, _) in enumerate(TESTS, 1):
            b.exercise.setCurrentIndex(index)
            assert b.mode.currentText() == mode and b.preview is b.lab.scope
            b.preview.frame = img
            b.preview.hands = [hand]
            b.feed("DOUBLE_SNAP", [("close", None)], True, 1)
            assert b.lab.trial.passed == (target == "close")
            assert b.tabs.count() == 1
            if index == 1:
                qt.processEvents()
                assert not b.lab.grab().isNull()
            b.retry.click()
            assert not b.lab.trial.passed
        b.exercise.setCurrentIndex(0)
        assert b.mode.currentText() == old_mode and b.preview is b.scope
        device.send.assert_not_called()
    finally:
        w.close()
        qt.processEvents()
