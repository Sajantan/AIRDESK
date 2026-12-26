"""Local hand silhouettes guided by palm and finger landmarks, in frame coordinates."""

from dataclasses import dataclass
import cv2
import numpy as np


@dataclass
class Surface:
    border: np.ndarray
    vertices: np.ndarray
    lines: np.ndarray
    measured: bool


def surface(rgb: np.ndarray, points: np.ndarray) -> Surface | None:
    """Use the current palm as the appearance sample. Never assume a fixed skin tone."""
    height, width = rgb.shape[:2]
    frame = np.array([width, height])
    xy = points[:, :2] * frame
    if not np.isfinite(xy).all():
        return None
    size = max(np.linalg.norm(xy[9] - xy[0]), np.linalg.norm(xy[5] - xy[17]))
    if size < 12:
        return None
    start = np.maximum(0, np.floor(xy.min(0) - size * 0.42)).astype(int)
    end = np.minimum(frame, np.ceil(xy.max(0) + size * 0.42)).astype(int)
    w, h = end - start
    if min(w, h) < 12:
        return None
    # Bound per-hand cost on high-resolution cameras.
    ratio = min(1.0, 240 / max(w, h))
    crop = rgb[start[1] : end[1], start[0] : end[0]]
    if ratio < 1:
        crop = cv2.resize(crop, None, fx=ratio, fy=ratio)
    h, w = crop.shape[:2]
    pts = np.rint((xy - start) * ratio).astype(np.int32)
    scale = size * ratio
    # Seed a closed palm including the wrist width and tapered finger capsules.
    axis = pts[5] - pts[17]
    palm = np.vstack(
        (pts[[0, 1, 2, 5, 9, 13, 17]], pts[0] + axis * 0.31, pts[0] - axis * 0.31)
    ).astype("int32")
    prior = np.zeros((h, w), np.uint8)
    cv2.fillConvexPoly(prior, cv2.convexHull(palm), 255)
    for base, thickness in zip([1, 5, 9, 13, 17], [0.144, 0.115, 0.118, 0.11, 0.094]):
        for k in range(3):
            radius = max(1, round(thickness * scale * (1 - 0.12 * k)))
            cv2.line(
                prior, tuple(pts[base + k]), tuple(pts[base + k + 1]), 255, 2 * radius
            )

    def kernel(r):
        n = 2 * max(1, round(scale * r)) + 1
        return cv2.getStructuringElement(cv2.MORPH_RECT, (n, n))

    inner = cv2.erode(prior, kernel(0.045))
    if cv2.countNonZero(inner) < 30:
        return None
    outer = cv2.dilate(prior, kernel(0.11))
    lab = cv2.cvtColor(cv2.GaussianBlur(crop, (3, 3), 0), cv2.COLOR_RGB2YCrCb)
    mean, std = cv2.meanStdDev(lab, mask=inner)
    tolerance = np.clip(std[:, 0] * 2.8, [33, 10, 10], [76, 32, 32])
    good = cv2.inRange(lab, mean[:, 0] - tolerance, mean[:, 0] + tolerance)
    ring = cv2.subtract(outer, prior)
    contrast = (cv2.mean(good, inner)[0] - cv2.mean(good, ring)[0]) / 255
    measured = contrast > 0.33
    mask = prior
    if measured:
        mask = cv2.bitwise_or(inner, cv2.bitwise_and(outer, good))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel(0.017))
        mask = cv2.medianBlur(mask, 3)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return None
    border = max(contours, key=cv2.contourArea)
    if len(border) < 12:
        return None
    # Support must come from image gradients rather than just the seed boundary.
    if measured:
        gradient = cv2.morphologyEx(lab, cv2.MORPH_GRADIENT, kernel(0.02))
        x, y = border[:, 0].T
        if np.mean(gradient[y, x].max(axis=1) > 14) < 0.33:
            measured = False
            border = max(
                cv2.findContours(prior, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0],
                key=cv2.contourArea,
            )
    border = cv2.approxPolyDP(border, max(0.65, scale * 0.008), True)[:, 0, :]
    if len(border) < 3:
        return None
    # Bind each triangle to the same bones across frames, even when fingers cross.
    joints = (xy - start) * ratio
    fingers = joints[1:].reshape(5, 4, 2)
    tangent = np.gradient(fingers, axis=1)
    normal = (
        tangent[:, :, ::-1]
        * [-1, 1]
        / np.maximum(np.linalg.norm(tangent, axis=2, keepdims=True), 1)
    )
    radii = (
        scale
        * np.array([0.115, 0.093, 0.096, 0.09, 0.077])[:, None, None]
        * np.array([1, 0.95, 0.83, 0.58])[None, :, None]
    )
    left = fingers - normal * radii
    right = fingers + normal * radii

    def connect(a, b):
        return np.stack((a.reshape(-1, 2), b.reshape(-1, 2)), axis=1)

    palm = (
        joints[0]
        + (fingers[:, 0] - joints[0]) * np.array([0.33, 0.66, 1])[:, None, None]
    )
    edges = np.concatenate(
        [
            connect(left, right),
            connect(left[:, :-1], right[:, 1:]),
            connect(left[:, :-1], left[:, 1:]),
            connect(right[:, :-1], right[:, 1:]),
            connect(palm[:, :-1], palm[:, 1:]),
            connect(palm[:-1], palm[1:]),
            connect(palm[:-1, :-1], palm[1:, 1:]),
        ]
    )
    nodes = np.vstack((left.reshape(-1, 2), right.reshape(-1, 2), palm.reshape(-1, 2)))

    def normalized(a):
        return (a / ratio + start) / frame

    return Surface(normalized(border), normalized(nodes), normalized(edges), measured)
