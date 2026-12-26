"""Exercise the full Qt dispatch path with synthetic packets and a mock device."""

import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from queue import Queue
from types import SimpleNamespace
from unittest.mock import Mock
import time
import numpy as np
from main import App, QApplication


def test_pages_and_gate():
    qt = QApplication.instance() or QApplication([])
    device = Mock()
    window = App(device, smoke=True)
    window.show()
    assert window.performance.currentText() == window.c["performance"]
    assert window.performance.isVisible()
    camera = SimpleNamespace(out=Queue(1), error="", drops=0, close=Mock())
    window.camera = camera
    assert "Mouse off" in window.banner.text()
    window.arm()
    assert not window.gate.live

    def packet():
        camera.out.put(
            (time.perf_counter(), np.zeros((240, 320, 3), dtype="uint8"), [], 1.0)
        )
        window.tick()

    packet()
    assert window.gate.live
    assert "LIVE INPUT" in window.banner.text()
    assert window.nav.count()==window.stack.count()==7
    assert "model" not in window.settings.fields
    for i in range(1, 6):
        window.nav.setCurrentRow(i)
        packet()
        qt.processEvents()
        assert not window.gate.live
    assert window.space.faces
    window.nav.setCurrentRow(0)
    window.screen.aim = np.array([0.5, 0.5])
    assert not window.screen.grab().isNull()
    wizard = window.wizard
    wizard.i = 3
    wizard.show_step()
    hand = SimpleNamespace(uid=1, xy=np.array([0.2, 0.15]), pinch=0.2)
    for t in [1.0, 1.1, 1.2, 1.3, 1.4]:
        wizard.observe([hand], t)
    np.testing.assert_allclose(wizard.stable_reading(1.42), hand.xy)
    assert wizard.stable_reading(2) is None
    hand.uid = 2
    wizard.observe([hand], 1.5)
    assert wizard.stable_reading(1.5) is None
    window.close()
    camera.close.assert_called_once()
    device.send.assert_not_called()
