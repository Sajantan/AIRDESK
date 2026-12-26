"""Synthetic software fixtures only. No webcam or Windows input."""

from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
import pytest
from core import Profiles, validate
from gestures import Engine, Pointer
from desktop import Gate
from vision import Hand, Tracks, Camera


def fake(x=0.4, y=0.5, pin=0.8, pose="1000", uid=1):
    return SimpleNamespace(
        uid=uid,
        xy=np.array([x, y]),
        center=np.array([x, y]),
        pinch=pin,
        scale=0.16,
        fist=pose == "0000",
        finger_gap=0.24,
        middle=0.9,
        pose=pose,
    )


def test_geometry():
    p = np.zeros((21, 3))
    for i in range(5):
        p[1 + i * 4 : 5 + i * 4, 0] = (i - 2) * 0.07
        p[1 + i * 4 : 5 + i * 4, 1] = np.arange(1, 5) * -0.1
    a, b = [Hand(x, "Left", 0.9) for x in (p, p * 2 + 0.3)]
    np.testing.assert_allclose(a.q, b.q, atol=1e-6)
    assert a.pose == "1111"
    tracks = Tracks()
    tracks.update([a], 0)
    tracks.update([Hand(p + 0.01, "Left", 0.9)], 0.1)
    assert tracks.serial == 1


def test_profiles(tmp_path):
    p = Profiles(tmp_path / "profiles.json")
    p.save("Ada", {"fps": -3, "pinch": 0.2})
    assert Profiles(p.path).all["Ada"] == validate({"pinch": 0.2})


def test_mapping():
    p = Pointer(validate({}))
    assert max(p.map(np.array([0, 0]), 1)) == 0
    assert 0 < p.map(np.ones(2), 1.01)[0] < 1
    assert p.map(np.ones(2), 3)[0] > 0.99


def test_fast_pointing():
    fast = Engine(validate({}))
    standard = Engine(validate({"low_latency": False}))
    assert not standard.step([fake()], 1)
    assert fast.step([fake()], 1)[0][0] == "move"
    for engine in (standard, fast):
        engine.step([fake()], 1.05)
    x1 = fast.step([fake(0.52)], 1.083)[0][1][0]
    x2 = standard.step([fake(0.52)], 1.083)[0][1][0]
    target = (0.52 - 0.18) / 0.64
    assert x2 < x1 <= target
    assert target - x1 < 0.001


@pytest.fixture
def e():
    return Engine(validate({}))


def test_click(e):
    assert e.step([fake(pin=0.1)], 1) == []
    assert e.state == "PINCH_PENDING"
    events = []
    for t in [1.1, 1.2, 1.4, 1.55]:
        events.extend(e.step([fake()], t))
    assert [a for a, v in events if a != "move"] == ["click"]


def test_double(e):
    events = []
    for t, p in [(1, 0.1), (1.08, 0.6), (1.2, 0.1), (1.3, 0.6), (1.5, 0.6)]:
        events += e.step([fake(pin=p)], t)
    assert [a for a, v in events if a != "move"] == ["click", "click"]


@pytest.mark.parametrize("release", [[], [fake()]])
def test_drag(e, release):
    for t in [1, 1.2, 1.32]:
        events = e.step([fake(pose="0000")], t)
    assert [a for a, v in events] == ["down"]
    assert e.step([fake(0.5, pose="0000")], 1.36)[0][0] == "drag"
    assert e.step(release, 1.4) == [("up", None)]


def test_zoom(e):
    def pair(x):
        return [fake(pin=0.1), fake(x, pin=0.1, uid=2)]

    e.step(pair(0.55), 1)
    assert e.step(pair(0.7), 1.1) == [("zoom_in", None)]
    assert e.step([fake(pin=0.1)], 1.2) == []


@pytest.mark.parametrize("pose,action", [("1111", "next_tab"), ("1110", "next_app")])
def test_swipe(e, pose, action):
    e.step([fake(pose=pose)], 1)
    assert e.step([fake(0.7, pose=pose)], 1.2) == [(action, None)]
    assert not e.step([fake(0.8, pose=pose)], 1.3)


def test_safety():
    d = Mock()
    g = Gate(d)
    g.dispatch([("click", None)])
    d.send.assert_not_called()
    g.live = True
    g.dispatch([("pause", None), ("click", None)])
    d.release.assert_called_once()
    d.send.assert_not_called()
    assert not g.live


def test_cleanup(monkeypatch):
    cap = Mock()
    cap.isOpened.return_value = False
    monkeypatch.setattr("vision.cv2.VideoCapture", lambda *a: cap)
    cam = Camera(validate({}))
    cam.guard(cam.capture)
    cap.release.assert_called_once()
    assert cam.stop.is_set()


def test_right_click_debounce(e):
    h = fake()
    h.middle = 0.1
    assert e.step([h], 1) == []
    assert e.step([h], 1.1) == [("right_click", None)]
    assert not e.step([h], 1.2)


def test_two_finger_scroll(e):
    e.step([fake(pose="1100")], 1)
    assert e.step([fake(y=0.3, pose="1100")], 1.15) == [("scroll", 7)]


def test_fractional_scroll(e):
    e.step([fake(pose="1100")], 1)
    assert not e.step([fake(y=0.501, pose="1100")], 1.11)
    action, value = e.step([fake(y=0.51, pose="1100")], 1.15)[0]
    assert action == "scroll" and value == pytest.approx(-0.35)


def test_window(e):
    e.step([fake(pose="1111")], 1, "Window")
    assert e.step([fake(y=0.2, pose="1111")], 1.15, "Window") == [("maximize", None)]


def test_media(e):
    e.step([fake()], 1, "Media")
    assert e.step([fake(pin=0.5)], 1.15, "Media") == [("volume_down", None)]


def test_os_failure_releases():
    d = Mock()
    d.send.side_effect = OSError()
    g = Gate(d)
    g.live = True
    with pytest.raises(OSError):
        g.dispatch([("down", None)])
    assert not g.live
    d.release.assert_called_once()


def pair(x=0.24, gaps=(0.8, 0.8), pose="1111"):
    hands = [fake(x, pose=pose), fake(1 - x, pose=pose, uid=2)]
    for h, gap in zip(hands, gaps):
        h.middle = gap
    return hands


def test_clap(e):
    assert not e.step(pair(), 1)
    assert e.step(pair(0.44), 1.16) == [("minimize", None)]
    assert not e.step(pair(), 1.3)
    assert not e.step(pair(0.44), 1.45)


def test_slow_clap(e):
    for t, x in [(1, 0.24), (1.2, 0.29), (1.4, 0.32), (1.6, 0.39), (1.7, 0.44)]:
        assert not e.step(pair(x), t)


def test_snap(e):
    assert not e.step(pair(gaps=(0.1, 0.1)), 1)
    assert not e.step(pair(gaps=(0.8, 0.1)), 1.1)
    assert e.step(pair(), 1.17) == [("close", None)]
    assert not e.step(pair(gaps=(0.1, 0.1)), 1.25)
    assert not e.step(pair(), 1.35)


def test_one_snap_and_slow_release(e):
    assert not e.step(pair(gaps=(0.1, 0.8)), 1)
    assert not e.step(pair(), 1.1)
    for t in np.arange(1.2, 1.85, 0.1):
        assert not e.step(pair(gaps=(0.1, 0.1)), t)
    assert not e.step(pair(), 1.9)


def test_held_pinch(e):
    for t in np.arange(1, 2, 0.1):
        assert not e.step([fake(pin=0.12)], t)
    assert e.step([fake()], 2) == [("click", None)]


def test_scroll_direction_and_spacing(e):
    e.step([fake(pose="1100")], 1)
    assert e.step([fake(y=0.7, pose="1100")], 1.15)[0][1] < 0
    h = fake(pose="1100")
    h.finger_gap = 0.85
    assert not e.step([h], 1.3)


def test_knuckles_only():
    h = Hand(np.zeros((21, 3)), "Right", 0.9)
    h.angles[:] = 70
    h.normal[2] = -1
    assert h.fist
    h.normal[2] = 1
    assert not h.fist
    h.side = "Left"
    assert h.fist


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Chrome_WidgetWin_1", "tab"),
        ("MozillaWindowClass", "tab"),
        ("Other", "window"),
        ("Progman", "ignore"),
    ],
)
def test_close_routing(name, expected):
    from desktop import Windows

    device = Windows.__new__(Windows)
    device.api = Mock()
    device.api.GetForegroundWindow.return_value = 42

    def window_class(handle, buffer, size):
        buffer.value = name
        return len(name)

    device.api.GetClassNameW.side_effect = window_class
    device.chord = Mock()
    device.send("close")
    if expected == "tab":
        device.chord.assert_called_once_with(17, 87)
    else:
        device.chord.assert_not_called()
    assert device.api.PostMessageW.call_count == int(expected == "window")


def test_relative_grab():
    from desktop import Windows

    device = Windows.__new__(Windows)
    device.api = Mock()
    device.api.GetSystemMetrics.side_effect = lambda axis: [1001, 501][axis]

    def position(ptr):
        ptr._obj.x = 300
        ptr._obj.y = 230
        return True

    device.api.GetCursorPos.side_effect = position
    device.send("down")
    device.send("drag", [0.1, -0.1])
    device.api.SetCursorPos.assert_called_once_with(400, 180)
    device.send("up")
    assert not device.held
