from types import SimpleNamespace
import numpy as np
from scrolling import ScrollMotion
from display import PreviewMotion


def test_scroll_steps_preserve_distance_and_stop():
    motion = ScrollMotion()
    motion.push(90, 1)
    samples = [motion.take(1 + i * 0.01) for i in range(1, 20)]
    assert sum(samples) == 90 and max(samples) < 20 and samples[-1] == 0
    motion.push(-180, 2)
    assert motion.take(2.02) < 0
    motion.push(30, 2.03)
    assert motion.take(2.04) > 0
    motion.clear()
    assert motion.take(2.05) == 0
    motion.push(100, 3)
    assert motion.take(3.4) == 0


def test_preview_never_changes_input_or_blends_different_ids():
    motion = PreviewMotion()
    a = SimpleNamespace(uid=1, p=np.zeros((21, 3)))
    b = SimpleNamespace(uid=1, p=np.full((21, 3), 0.025))
    motion.sample([a], 1)
    x = motion.sample([b], 1.08)[0].p[0, 0]
    y = motion.sample([b], 1.10)[0].p[0, 0]
    assert 0 < x < y < 0.025
    assert motion.sample([b], 1.15)[0] is b
    assert np.all(b.p == 0.025)
    assert not motion.sample([], 1.16)
    assert motion.sample([a], 1.17)[0] is a
    assert motion.sample([SimpleNamespace(uid=2, p=b.p)], 1.18)[0].p is b.p
