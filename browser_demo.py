"""Local browser gesture targets. Never inject input into other applications."""

from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QLabel,
    QProgressBar,
    QComboBox,
    QCheckBox,
    QTabWidget,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEnginePage
from browser_input import BrowserPointer
from display import button, Scope, title
from gesture_lab import GestureLab, TESTS

# Use the compositor's clock in a private JS world. One pending callback per page.
SCROLL = """
((delta)=>{
 const s=globalThis.airdeskScroll ??= {pending:0, id:0};
 if(!delta){cancelAnimationFrame(s.id);s.pending=0;s.id=0;return}
 if(delta*s.pending<0)s.pending=0;
 s.pending+=delta;
 function frame(){
   const step=Math.abs(s.pending)<2 ? Math.round(s.pending) : Math.round(s.pending*.32);
   if(!step){s.id=0;return}
   window.scrollBy({top:step,behavior:'instant'});
   s.pending-=step;
   s.id=requestAnimationFrame(frame);
 }
 if(!s.id)s.id=requestAnimationFrame(frame);
})
"""

HOME = QUrl.fromLocalFile(str(Path(__file__).resolve().with_name("practice.html")))


class WebPage(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, main):
        if main and url != HOME and url.scheme() not in ("https", "http", "about"):
            return False
        return super().acceptNavigationRequest(url, kind, main)


class BrowserDemo(QWidget):
    def __init__(self, app):
        super().__init__()
        self.scrolling = False
        self.minimized = False
        self.view = None
        box = QVBoxLayout(self)
        top = QHBoxLayout()
        box.addLayout(top)
        top.addWidget(title("Browser demo"))
        top.addStretch()
        self.mode = QComboBox()
        self.mode.addItems(["Desktop", "Window", "Media"])
        self.mode.currentIndexChanged.connect(app.pause)
        top.addWidget(self.mode)
        top.addWidget(button("Start camera", app.start))
        top.addWidget(button("Stop camera", app.stop))
        controls = QHBoxLayout()
        box.addLayout(controls)
        controls.addWidget(QLabel("Gesture tests"))
        self.exercise = QComboBox()
        self.exercise.addItem("Free browser")
        for mode, target, name, _ in TESTS:
            self.exercise.addItem(f"{mode}  /  {name}")
        controls.addWidget(self.exercise, 1)
        self.retry = button(
            "Retry", lambda: self.select_test(self.exercise.currentIndex())
        )
        self.retry.setEnabled(False)
        controls.addWidget(self.retry)
        controls.addWidget(
            button(
                "Next test",
                lambda: self.exercise.setCurrentIndex(
                    self.exercise.currentIndex() % len(TESTS) + 1
                ),
            )
        )
        self.lab = GestureLab()
        box.addWidget(self.lab, 1)
        self.lab.hide()
        self.playground = QWidget()
        box.addWidget(self.playground, 1)
        box = QVBoxLayout(self.playground)
        box.setContentsMargins(0, 0, 0, 0)
        self.pause_input = app.pause
        self.free_mode = "Desktop"
        self.exercise.currentIndexChanged.connect(self.select_test)
        nav = QHBoxLayout()
        box.addLayout(nav)
        nav.addWidget(button("←", lambda: self.view.back()))
        nav.addWidget(button("→", lambda: self.view.forward()))
        nav.addWidget(button("Demo", self.home))
        self.address = QLineEdit()
        self.address.setPlaceholderText("Website address")
        self.address.returnPressed.connect(self.open_url)
        nav.addWidget(self.address, 1)
        nav.addWidget(button("Go", self.open_url))
        nav.addWidget(button("+ Tab", self.add_tab))
        self.zoom = button("100%", lambda: self.set_zoom(1))
        nav.addWidget(self.zoom)
        nav.addWidget(button("Restore", lambda: self.layout_action("restore")))
        self.progress = QProgressBar()
        self.progress.setFixedHeight(5)
        self.progress.setTextVisible(False)
        box.addWidget(self.progress)
        body = QHBoxLayout()
        box.addLayout(body, 1)
        self.zone = QHBoxLayout()
        body.addLayout(self.zone, 1)
        self.zone.addStretch(0)
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setMinimumWidth(180)
        self.tabs.currentChanged.connect(self.changed)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.zone.addWidget(self.tabs, 1)
        self.zone.addStretch(0)
        self.shelf = button(
            "Browser minimized   /   Restore", lambda: self.layout_action("restore")
        )
        self.zone.addWidget(self.shelf, 1)
        self.shelf.hide()
        self.pointer = BrowserPointer(self)
        panel = QWidget()
        panel.setFixedWidth(209)
        body.addWidget(panel)
        side = QVBoxLayout(panel)
        side.setContentsMargins(4, 0, 0, 0)
        self.scope = Scope()
        self.scope.setMinimumSize(170, 120)
        self.scope.setFixedHeight(140)
        side.addWidget(self.scope)
        self.state = QLabel()
        self.state.setObjectName("card")
        self.state.setWordWrap(True)
        side.addWidget(self.state)
        self.permission = QCheckBox("Allow site clicks")
        self.permission.setToolTip(
            "Allow gesture clicks and drags on this page. Site actions are real."
        )
        self.permission.toggled.connect(self.pointer.reset)
        side.addWidget(self.permission)
        self.help = QLabel()
        self.help.setWordWrap(True)
        side.addWidget(self.help)
        self.mode.currentTextChanged.connect(self.instructions)
        self.instructions("Desktop")
        side.addStretch()
        self.position = QLabel()
        side.addWidget(self.position)
        self.message = QLabel()
        self.message.setWordWrap(True)
        side.addWidget(self.message)
        self.reset()

    def select_test(self, index):
        self.pause_input()
        if self.mode.isEnabled():
            self.free_mode = self.mode.currentText()
        self.mode.setEnabled(not index)
        self.retry.setEnabled(bool(index))
        self.mode.setCurrentText(
            self.lab.select(index - 1) if index else self.free_mode
        )
        self.playground.setVisible(not index)
        self.lab.setVisible(bool(index))

    @property
    def preview(self):
        return self.lab.scope if self.exercise.currentIndex() else self.scope

    def instructions(self, mode):
        self.help.setText(
            {
                "Desktop": "Point to aim • Pinch to click\nFist to drag • Open to drop\nTwo fingers to scroll\nSwipe to switch tabs\nTwo pinches to zoom\nDouble snap to close\nClap to minimize",
                "Window": "Open palm swipe\n↑ Expand   ↓ Minimize\n← Dock left   → Dock right\nHold two fingers to restore.",
                "Media": "Change the thumb–index gap for page volume. Hold an open palm for play or pause. Requires an audio or video element.",
            }[mode]
        )

    def activate(self):
        if self.view is None:
            self.add_tab()

    def add_tab(self):
        self.layout_action("restore")
        view = QWebEngineView()
        page = WebPage(view)
        view.setPage(page)
        page.scrollPositionChanged.connect(
            lambda *_: self.measure() if self.view is view else None
        )
        page.contentsSizeChanged.connect(
            lambda *_: self.measure() if self.view is view else None
        )
        view.urlChanged.connect(
            lambda url: self.url_changed(url) if self.view is view else None
        )
        view.loadStarted.connect(lambda: self.loading() if self.view is view else None)
        view.loadFinished.connect(
            lambda ok: self.loaded(ok) if self.view is view else None
        )
        view.titleChanged.connect(
            lambda text: (
                self.tabs.setTabText(self.tabs.indexOf(view), text[:19])
                if self.tabs.indexOf(view) >= 0
                else None
            )
        )
        self.tabs.setCurrentIndex(self.tabs.addTab(view, "Gesture lab"))
        self.home()

    def changed(self, index):
        if index < 0:
            return
        self.cancel()
        self.view = self.tabs.widget(index)
        self.url_changed(self.view.url())
        self.zoom.setText(f"{self.view.zoomFactor():.0%}")
        self.measure()

    def close_tab(self, index):
        if index < 0:
            return
        self.cancel()
        if self.tabs.count() == 1:
            self.home()
            self.message.setText("Last tab reset to Demo")
            return
        view = self.tabs.widget(index)
        self.tabs.removeTab(index)
        view.deleteLater()

    def layout_action(self, action):
        self.cancel()
        self.minimized = action == "minimize"
        self.shelf.setVisible(self.minimized)
        self.tabs.setVisible(not self.minimized)
        self.zone.setStretch(0, int(action == "snap_right"))
        self.zone.setStretch(2, int(action == "snap_left"))
        self.scope.parentWidget().setVisible(action != "maximize")

    def home(self):
        self.layout_action("restore")
        self.set_zoom(1)
        self.view.setUrl(HOME)

    def url_changed(self, url):
        self.cancel()
        self.permission.setChecked(False)
        self.permission.setVisible(url != HOME)
        self.address.setText(
            url.toString() if url.scheme() in ("https", "http") else ""
        )

    def loading(self):
        self.cancel()
        self.permission.setChecked(False)
        self.message.setText("Loading…")

    def can_interact(self):
        return not self.view.page().isLoading() and (
            self.view.url() == HOME or self.permission.isChecked()
        )

    def open_url(self):
        text = self.address.text().strip()
        if not text:
            return self.home()
        url = QUrl.fromUserInput(text if "://" in text else "https://" + text)
        if url.scheme() in ("http", "https") and url.isValid() and url.host():
            self.layout_action("restore")
            self.view.setUrl(url)
        else:
            self.message.setText("Enter a valid HTTP or HTTPS address.")

    def loaded(self, ok):
        self.message.setText(
            "" if ok else "Page unavailable. Try Demo or another address."
        )
        self.measure()

    def measure(self):
        page = self.view.page()
        y = page.scrollPosition().y()
        extent = (
            page.contentsSize().height() - self.view.height() / self.view.zoomFactor()
        )
        percent = max(0, min(100, round(100 * y / max(1, extent))))
        self.position.setText(f"PAGE   /   {percent}%   •   {round(y)} px")
        self.progress.setValue(percent)

    def set_zoom(self, factor):
        self.view.setZoomFactor(max(0.5, min(2.5, factor)))
        self.zoom.setText(f"{self.view.zoomFactor():.0%}")
        self.measure()

    def cancel(self):
        self.lab.reset_stream()
        self.scroll(0)
        self.pointer.reset()

    def reset(self):
        self.cancel()
        self.permission.setChecked(False)
        self.scope.frame = None
        self.scope.hands = []
        self.state.setText("Camera off")

    def scroll(self, pixels):
        if self.view and (pixels or self.scrolling):
            self.view.page().runJavaScript(SCROLL + f"({float(pixels)})", 1)
        self.scrolling = bool(pixels)

    def media(self, action):
        op = {
            "play": "if(m.paused){m.play().catch(()=>{});}else{m.pause();}",
            "volume_up": "m.volume=Math.min(1,m.volume+.05);",
            "volume_down": "m.volume=Math.max(0,m.volume-.05);",
        }[action]
        script = (
            "(()=>{const m=document.querySelector('video,audio');if(!m)return 'No page media';m.dispatchEvent(new Event('prepare'));"
            + op
            + "return 'Page volume '+Math.round(100*m.volume)+'%';})()"
        )
        self.view.page().runJavaScript(
            script, 1, lambda text: self.message.setText(text) if text else None
        )

    def feed(self, state, events, enabled, t=0, progress=0, uid=None):
        if self.exercise.currentIndex():
            self.lab.scope.hands = sorted(
                self.lab.scope.hands, key=lambda h: h.uid != uid
            )
            self.lab.feed(state, events, t, progress)
            return
        if state != "SCROLLING" or not enabled:
            self.scroll(0)
        if state == "IDLE" and self.pointer.pos is not None:
            self.cancel()
        self.state.setText(state.replace("_", " ").title())
        for action, value in events:
            if action in ("minimize", "restore", "maximize", "snap_left", "snap_right"):
                self.layout_action(action)
            elif self.minimized:
                continue
            elif action in ("move", "down", "up", "drag", "click", "right_click"):
                self.pointer.run(action, value)
            elif action == "scroll" and enabled:
                self.scroll(-value * 90)
                self.state.setText("↓  DOWN" if value < 0 else "↑  UP")
            elif action == "close":
                self.close_tab(self.tabs.currentIndex())
            elif action in ("next_tab", "previous_tab", "next_app", "previous_app"):
                self.tabs.setCurrentIndex(
                    (
                        self.tabs.currentIndex()
                        + (1 if action.startswith("next") else -1)
                    )
                    % self.tabs.count()
                )
            elif action in ("zoom_in", "zoom_out"):
                self.set_zoom(
                    self.view.zoomFactor() + (0.1 if action == "zoom_in" else -0.1)
                )
            elif action in ("play", "volume_up", "volume_down"):
                self.media(action)
