"""Controlled silhouettes for measuring mask fit without opening the webcam."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np
import cv2
from PySide6.QtWidgets import QApplication
from display import Scope
from vision import Hand
from outline import surface


def example():
    points = np.array(
        [
            (300, 394),
            (246, 341),
            (203, 314),
            (169, 280),
            (141, 245),
            (245, 253),
            (230, 197),
            (222, 154),
            (216, 120),
            (292, 235),
            (290, 170),
            (290, 120),
            (291, 77),
            (340, 242),
            (355, 185),
            (364, 145),
            (371, 108),
            (378, 265),
            (404, 223),
            (426, 195),
            (447, 170),
        ]
    )
    truth = np.zeros((480, 640), np.uint8)
    cv2.fillConvexPoly(
        truth,
        cv2.convexHull(
            np.array(
                [
                    (244, 392),
                    (190, 313),
                    (226, 242),
                    (292, 214),
                    (349, 223),
                    (396, 259),
                    (355, 395),
                ]
            )
        ),
        255,
    )
    for base, r in zip([1, 5, 9, 13, 17], [22, 18, 19, 17, 14]):
        cv2.polylines(truth, [points[base : base + 4]], False, 255, r * 2)
    img = np.zeros((480, 640, 3), np.uint8)
    img[:] = [17, 28, 49]
    img[truth != 0] = [163, 107, 87]
    hand = Hand(
        np.column_stack((points / [640, 480], np.zeros(21))), "Right", 0.95, 4 / 3
    )
    hand.uid = 1
    return hand, img, truth


def test_fingers():
    hand, img, truth = example()
    mesh = surface(img, hand.p)
    assert mesh.measured
    mask = np.zeros_like(truth)
    cv2.fillPoly(mask, [np.rint(mesh.border * [640, 480]).astype("int32")], 255)
    iou = np.sum((mask & truth) > 0) / np.sum((mask | truth) > 0)
    print("Synthetic IoU", iou)
    assert iou > 0.89
    assert mask[150, 255] == 0 and mask[150, 290]
    assert len(mesh.vertices) > 40 and len(mesh.lines) > 60


def test_fallback():
    hand, img, _ = example()
    assert not surface(img * 0, hand.p).measured
    assert surface(img, hand.p + [0, 0.25, 0]) is not None
    assert surface(img, hand.p + 2) is None


def test_overlay():
    qt = QApplication.instance() or QApplication([])
    hand, img, _ = example()
    hand.surface = surface(img, hand.p)
    scope = Scope()
    scope.frame = img
    scope.hands = [hand]
    scope.resize(820, 615)
    assert not scope.grab().isNull()
    scope.close()
    qt.processEvents()


def test_reference_view():
    qt = QApplication.instance() or QApplication([])
    hand, img, _ = example()
    scope = Scope()
    scope.skeleton = True
    scope.frame = img
    scope.hands = [hand]
    scope.resize(640, 480)
    rendered = scope.grab().toImage()
    rendered.setDevicePixelRatio(1)
    image = rendered.scaled(640, 480)
    for x, y, z in hand.p:
        pixel = image.pixelColor(round(x * 640), round(y * 480))
        assert min(pixel.getRgb()[:3]) > 200
    for x, y in [(296, 314), (224, 120)]:
        pixel = image.pixelColor(x, y)
        assert pixel.blue() > 180 and pixel.green() > pixel.red() + 80
    scope.close()
    qt.processEvents()
