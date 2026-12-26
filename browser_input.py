"""A virtual pointer that only delivers events to the selected WebEngine view."""

import time
from PySide6.QtCore import Qt, QPointF, QPoint, QEvent
from PySide6.QtGui import QMouseEvent, QPainter, QColor, QPen
from PySide6.QtWidgets import QApplication, QWidget


class Reticle(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background:transparent")
        self.setFixedSize(38, 38)
        self.holding = False
        self.hide()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for width, color in [
            (5, "#cc04101e"),
            (2, "#ffb347" if self.holding else "#00f8ed"),
        ]:
            p.setPen(QPen(QColor(color), width))
            p.drawEllipse(QPointF(19, 19), 11, 11)
            p.drawPoint(19, 19)


class BrowserPointer:
    def __init__(self, browser):
        self.browser = browser
        self.marker = Reticle(browser.tabs)
        self.pos = None
        self.target = None
        self.tab = -1
        self.last_click = None

    def place(self, x, y):
        tabs = self.browser.tabs
        self.pos = (max(0, min(1, x)), max(0, min(1, y)))
        self.pixel = QPoint(
            round(self.pos[0] * (tabs.width() - 1)),
            round(self.pos[1] * (tabs.height() - 1)),
        )
        self.marker.move(self.pixel - QPoint(19, 19))
        self.marker.raise_()
        self.marker.show()

    def send(self, kind, button, buttons):
        view = self.browser.view
        receiver = view.focusProxy() or view
        local = QPointF(
            receiver.mapFromGlobal(self.browser.tabs.mapToGlobal(self.pixel))
        )
        event = QMouseEvent(
            kind,
            local,
            QPointF(receiver.mapToGlobal(local.toPoint())),
            button,
            buttons,
            Qt.NoModifier,
        )
        QApplication.sendEvent(receiver, event)

    def release(self):
        if self.target is not None and self.target is self.browser.view:
            self.target = None
            self.send(QEvent.MouseButtonRelease, Qt.LeftButton, Qt.NoButton)
        self.target = None
        self.tab = -1
        self.marker.holding = False
        self.marker.update()

    def reset(self):
        self.release()
        self.marker.hide()
        self.pos = None
        self.last_click = None

    def run(self, action, value):
        b = self.browser
        bar = b.tabs.tabBar()
        if action == "up":
            self.release()
            return
        if action == "move":
            self.place(*value)
        elif self.pos is None:
            return
        if action == "drag":
            if self.target is None and self.tab < 0:
                return
            self.place(self.origin[0] + value[0], self.origin[1] + value[1])
            if self.tab >= 0:
                other = bar.tabAt(QPoint(self.pixel.x() - bar.x(), bar.height() // 2))
                if other >= 0 and self.tab != other:
                    bar.moveTab(self.tab, other)
                    self.tab = other
            else:
                self.send(QEvent.MouseMove, Qt.NoButton, Qt.LeftButton)
            return
        index = bar.tabAt(bar.mapFrom(b.tabs, self.pixel))
        if index >= 0:
            if action == "click":
                b.tabs.setCurrentIndex(index)
            elif action == "down":
                self.origin = self.pos
                self.tab = index
                self.marker.holding = True
                self.marker.update()
            return
        view = b.view
        local = view.mapFrom(b.tabs, self.pixel)
        if not view.rect().contains(local):
            return
        if not b.can_interact():
            if action != "move":
                b.message.setText("Enable site clicks to interact with this website.")
            return
        if action == "move":
            self.send(QEvent.MouseMove, Qt.NoButton, Qt.NoButton)
        elif action == "down":
            self.origin = self.pos
            self.target = view
            self.marker.holding = True
            self.marker.update()
            self.send(QEvent.MouseButtonPress, Qt.LeftButton, Qt.LeftButton)
        elif action == "click":
            now = time.monotonic()
            double = (
                self.last_click
                and now - self.last_click[0] < QApplication.doubleClickInterval() / 1000
                and (self.pixel - self.last_click[1]).manhattanLength() < 6
            )
            self.last_click = None if double else (now, self.pixel)
            self.send(
                QEvent.MouseButtonDblClick if double else QEvent.MouseButtonPress,
                Qt.LeftButton,
                Qt.LeftButton,
            )
            self.send(QEvent.MouseButtonRelease, Qt.LeftButton, Qt.NoButton)
        elif action == "right_click":
            x, y = local.x() / view.zoomFactor(), local.y() / view.zoomFactor()
            view.page().runJavaScript(
                f"document.elementFromPoint({x},{y})?.dispatchEvent(new MouseEvent('contextmenu',{{bubbles:true,cancelable:true,clientX:{x},clientY:{y},button:2}}))",
                1,
            )
