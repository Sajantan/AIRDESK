import numpy as np
import pytest
from gesture_lab import Trial
from vision import FINGERS, Hand


def sample(digit, mirror=1):
    points = np.zeros((21, 3))
    for i in range(5):
        points[1 + 4 * i : 5 + 4 * i, 0] = mirror * (i - 2) * 0.07
        points[1 + 4 * i : 5 + 4 * i, 1] = [
            -0.1,
            -0.2,
            -0.3,
            -0.4 if i == digit else -0.24,
        ]
    # Rotate sideways. The hooked ends still reach farther than the first joint.
    return Hand(points[:, [1, 0, 2]], "Right" if mirror == 1 else "Left", 0.99)


@pytest.mark.parametrize("mirror", [1, -1])
@pytest.mark.parametrize("digit", range(5))
def test_individual_fingers(digit, mirror):
    h = sample(digit, mirror)
    assert np.flatnonzero(h.ext).tolist() == [digit]
    trial = Trial(FINGERS[digit])
    trial.observe([sample((digit + 1) % 5)], "TRACKING", [], 1)
    trial.observe([h], "TRACKING", [], 1.5)
    assert not trial.passed
    trial.observe([h], "TRACKING", [], 1.91)
    assert trial.passed


def test_drop_requires_deliberate_release():
    trial = Trial("up")
    hands = [sample(1)]
    trial.observe(hands, "DRAGGING", [("down", None)], 1)
    trial.observe([], "IDLE", [("up", None)], 1.1)
    assert not trial.passed
    trial.observe(hands, "DROPPED", [("up", None)], 1.2)
    assert not trial.passed
    trial.observe(hands, "DRAGGING", [("down", None)], 1.3)
    trial.observe(hands, "DROPPED", [("up", None)], 1.4)
    assert trial.passed


def test_scroll_direction():
    trial = Trial("scroll_up")
    trial.observe([sample(1)], "SCROLLING", [("scroll", -2)], 1)
    assert not trial.passed
    trial.observe([sample(1)], "SCROLLING", [("scroll", 2)], 1.1)
    assert trial.passed
