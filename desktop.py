"""Windows adapter. Poll shortcut keys only, without a keyboard hook."""

import ctypes as ct
from ctypes.wintypes import POINT


class Windows:
    def __init__(self):
        self.api = ct.windll.user32
        self.previous = set()
        self.held = False
        self.keys = set()

    def shortcuts(self):
        now = {k for k in (8, 9, 10, 12) if self.api.GetAsyncKeyState(111 + k) & 32768}
        new = now - self.previous
        self.previous = now
        if 12 in new and self.api.GetAsyncKeyState(17) & 32768:
            new.add("exit")
        return new

    def release(self):
        if self.held:
            self.send("up")
        for k in tuple(self.keys):
            self.api.keybd_event(k, 0, 2, 0)
            self.keys.remove(k)

    def chord(self, *keys):
        try:
            for k in keys:
                self.keys.add(k)
                self.api.keybd_event(k, 0, 0, 0)
        finally:
            for k in reversed(keys):
                self.api.keybd_event(k, 0, 2, 0)
                self.keys.discard(k)

    def send(self, a, v=None):
        u = self.api
        if a == "close":
            u.GetForegroundWindow.restype = ct.c_void_p
            target = u.GetForegroundWindow()
            if not target:
                return
            handle = ct.c_void_p(target)
            name = ct.create_unicode_buffer(256)
            if not u.GetClassNameW(handle, name, len(name)):
                return
            if name.value in {
                "Progman",
                "WorkerW",
                "Shell_TrayWnd",
                "Shell_SecondaryTrayWnd",
                "#32770",
            }:
                return
            if u.GetForegroundWindow() != target:
                return
            if name.value.startswith(
                ("Chrome_WidgetWin", "MozillaWindowClass", "CabinetWClass", "Notepad")
            ):
                self.chord(17, 87)
            else:
                # Request normal closure of this window, preserving save prompts.
                u.PostMessageW(handle, 0x0010, 0, 0)
        elif a in ("move", "drag"):
            if a == "drag" and not self.held:
                return
            origin = self.grab if a == "drag" else (0, 0)
            if not u.SetCursorPos(
                *[
                    origin[i] + round(x * (u.GetSystemMetrics(i) - 1))
                    for i, x in enumerate(v)
                ]
            ):
                raise OSError("Cursor unavailable")
        elif a in ("down", "up"):
            if a == "down":
                point = POINT()
                if not u.GetCursorPos(ct.byref(point)):
                    raise OSError("Cursor unavailable")
                self.grab = (point.x, point.y)
            elif not self.held:
                return
            self.held = a == "down"
            u.mouse_event(2 if self.held else 4, 0, 0, 0, 0)
        elif a in ("click", "double", "right_click"):
            for _ in range(2 if a == "double" else 1):
                flag = 8 if a == "right_click" else 2
                u.mouse_event(flag, 0, 0, 0, 0)
                u.mouse_event(flag * 2, 0, 0, 0, 0)
        elif a == "scroll":
            u.mouse_event(2048, 0, 0, round(v * 120), 0)
        elif a in ("maximize", "minimize", "restore"):
            u.GetForegroundWindow.restype = ct.c_void_p
            u.ShowWindowAsync(
                ct.c_void_p(u.GetForegroundWindow()),
                {"maximize": 3, "minimize": 6, "restore": 9}[a],
            )
        else:
            self.chord(
                *dict(
                    next_tab=(17, 9),
                    previous_tab=(17, 16, 9),
                    next_app=(18, 9),
                    previous_app=(18, 16, 9),
                    zoom_in=(17, 187),
                    zoom_out=(17, 189),
                    snap_left=(91, 37),
                    snap_right=(91, 39),
                    volume_up=(175,),
                    volume_down=(174,),
                    play=(179,),
                )[a]
            )


class Gate:
    """Fail closed on adapter errors. Practice never calls the send method."""

    def __init__(self, device):
        self.device = device
        self.live = False

    def pause(self):
        self.live = False
        self.device.release()

    def dispatch(self, events: list[tuple[str, object]]) -> None:
        for a, v in events:
            if a == "pause":
                self.pause()
                break
            if self.live:
                try:
                    self.device.send(a, v)
                except Exception:
                    self.pause()
                    raise
