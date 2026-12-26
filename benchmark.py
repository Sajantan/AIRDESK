"""Opt-in local camera profiling. No GUI, frame storage or OS adapter."""

import time, queue, sys
from vision import Camera
from core import validate
import numpy as np


def profile():
    camera = Camera(
        validate(
            {"performance": "Economy", "processing": 416, "low_latency": False}
            if "--economy" in sys.argv
            else {"low_latency": "--balanced" not in sys.argv}
        )
    )
    camera.start()
    deadline = time.monotonic() + 30
    results = []
    try:
        while len(results) < 100 and time.monotonic() < deadline:
            if camera.error:
                raise RuntimeError(camera.error)
            try:
                t, _, hands, ms = camera.out.get(timeout=0.2)
            except queue.Empty:
                continue
            results.append((t, ms, (time.perf_counter() - t) * 1000, len(hands)))
    finally:
        camera.close()
    if len(results) < 2:
        raise RuntimeError("Insufficient frames")
    a = np.array(results)
    print("median read ms", np.median(camera.read_ms))
    print(
        "Frames",
        len(a),
        "FPS",
        (len(a) - 1) / (a[-1, 0] - a[0, 0]),
        "mean processing ms",
        a[:, 1].mean(),
        "p95 capture-return to consumer ms",
        np.percentile(a[:, 2], 95),
        "drops",
        camera.drops,
        "frames with hands",
        np.count_nonzero(a[:, 3]),
    )


if __name__ == "__main__":
    profile()
