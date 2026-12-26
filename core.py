"""Profile schema. GUI controls and disk validation share the same bounds."""

import json
import logging
import os
from pathlib import Path

DATA = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "AirDesk"
DATA.mkdir(exist_ok=True)
logging.basicConfig(
    filename=DATA / "events.log",
    format="%(asctime)s level=%(levelname)s thread=%(threadName)s event=%(message)s",
    level=logging.INFO,
)
options = dict(
    camera=(0, 0, 12),
    hand_surface=True,
    resolution=["640x480", "1280x720", "1920x1080"],
    fps=(30, 10, 60),
    processing=(640, 320, 1280),
    detection=(0.65, 0.3, 0.99),
    tracking=(0.6, 0.3, 0.99),
    dominant=["Right", "Left"],
    sensitivity=(1.0, 0.6, 2.0),
    low_latency=True,
    smoothing=(0.055, 0.001, 0.3),
    dead_zone=(0.003, 0.0, 0.03),
    precision=False,
    acceleration=(0.12, 0.0, 1.0),
    left=(0.18, 0.0, 0.45),
    right=(0.82, 0.55, 1.0),
    top=(0.15, 0.0, 0.45),
    bottom=(0.85, 0.55, 1.0),
    pinch=(0.29, 0.08, 0.6),
    drag_seconds=(0.30, 0.18, 1.0),
    swipe=(0.19, 0.06, 0.5),
    scroll=(35, 5, 120),
    cooldown=(0.65, 0.2, 2.0),
    hold=(1.0, 0.45, 3.0),
    hud=False,
    opacity=(0.8, 0.1, 1.0),
    animation=(1.0, 0.0, 2.0),
    theme=["Ion", "Polar blue"],
    performance=["Balanced", "Economy"],
    debug=False,
)
actions = [
    "move",
    "click",
    "right_click",
    "drag",
    "scroll",
    "next_tab",
    "previous_tab",
    "next_app",
    "previous_app",
    "maximize",
    "minimize",
    "restore",
    "snap_left",
    "snap_right",
    "zoom_in",
    "zoom_out",
    "volume_up",
    "volume_down",
    "play",
]
options.update(use_close=True, use_clap=True)
options.update({"use_" + a: True for a in actions})


def validate(values: dict) -> dict:
    result = {}
    for k, s in options.items():
        default = s if isinstance(s, bool) else s[0]
        x = values.get(k, default)
        if type(x) == type(default) and (
            isinstance(s, bool)
            or (x in s if isinstance(s, list) else s[1] <= x <= s[2])
        ):
            result[k] = x
        else:
            result[k] = default
    return result


class Profiles:
    def __init__(self, path=DATA / "profiles.json"):
        self.path = path
        try:
            d = json.loads(path.read_text())
            self.all = {k: validate(v) for k, v in d["profiles"].items()}
            self.name = d["active"]
            self.all[self.name]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.name = "Default"
            self.all = {self.name: validate({})}

    def save(self, name: str, values: dict):
        self.name = name
        self.all[name] = validate(values)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(active=name, profiles=self.all), indent=2))
        tmp.replace(self.path)
