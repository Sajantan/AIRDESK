"""Repeatable simulated aim check, no camera or desktop inputs."""

import numpy as np
from core import validate
from gestures import Pointer
from vision import Hand, Tracks


def test_small_coherent_motion_and_isolated_noise():
    base = np.zeros((21, 3))
    base[9, 1] = -0.22
    track = Tracks()
    track.update([Hand(base, "Right", 0.99)], 1)
    moved = base + [0.009, 0, 0]
    moved[8, 0] += 0.003
    sample = track.update([Hand(moved, "Right", 0.99)], 1.033)[0]
    assert 0.009 <= sample.xy[0] < 0.010
    bent = moved.copy()
    bent[7:9, 0] += 0.012
    sample = track.update([Hand(bent, "Right", 0.99)], 1.066)[0]
    assert abs(sample.xy[0] - bent[8, 0]) < 0.002


def trial(fps):
    rng = np.random.default_rng(23)
    pointer = Pointer(validate({}))
    tracks = Tracks()
    base = np.zeros((21, 3))
    base[:, :2] = [0.5, 0.75]
    base[9, 1] = 0.6
    base[8, :2] = 0.5

    def sample(i, delta, noise):
        pts = base.copy()
        pts[:, 0] += delta * 0.64
        pts[:, :2] += rng.normal(0, noise, (21, 2))
        t = i / fps
        h = tracks.update([Hand(pts, "Right", 0.97, 4 / 3)], t)[0]
        return (pointer.map(h.xy, t)[0] - 0.5) * 1920

    trace = [sample(i, 0, 0.002) for i in range(fps * 8)]
    i = len(trace)
    for j in range(fps):
        sample(i + j, 0, 0)
    for j in range(fps):
        fine = sample(i + fps + j, 2 / 1920, 0)
    jump = sample(i + 2 * fps, 0.18, 0)
    return np.std(trace[fps:]), fine, jump


def test_aim():
    for fps in (8, 15, 30):
        jitter, fine, jump = trial(fps)
        assert jitter < 3
        assert abs(fine - 2) < 0.2
        assert abs(jump - 345.6) < 0.25


if __name__ == "__main__":
    for rate in (8, 15, 30):
        print(rate, trial(rate))
