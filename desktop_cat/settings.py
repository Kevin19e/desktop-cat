"""User settings, stored as JSON in ``%APPDATA%\\DesktopCat\\settings.json``."""

from __future__ import annotations

import json
import logging
import math
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .friendship import Friend, load_friends

log = logging.getLogger(__name__)

SPEED_CHOICES = {"Slow": 0.5, "Relaxed": 0.75, "Normal": 1.0, "Lively": 1.5, "Hyper": 2.0}
SIZE_CHOICES = {"Small": 0.75, "Normal": 1.0, "Large": 1.5, "Huge": 2.0}
VOLUME_CHOICES = {"Quiet": 0.25, "Medium": 0.55, "Loud": 1.0}


def _is_number(value) -> bool:
    """A real, finite number (JSON files can also hold NaN and Infinity)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


@dataclass
class Settings:
    visible: bool = True
    chase: bool = False          # follow the mouse cursor
    wander: bool = True          # walk around on its own
    gravity: bool = True         # stay on the taskbar / fall when dropped
    climb: bool = True           # jump onto other windows
    hide_fullscreen: bool = True # step aside for films, games and slides
    check_updates: bool = True   # ask GitHub once a day for a newer version
    last_update_check: float = 0.0
    announced_version: str = ""  # newest version already mentioned
    speed: float = 1.0           # animation + movement speed multiplier
    scale: float = 1.0           # cat size multiplier
    sound: bool = True
    volume: float = 0.55
    welcomed: bool = False       # first-run tip shown
    skin: str = "tabby"          # which cat
    ask_skin: bool = True        # show the cat picker at start-up
    friends: dict[str, Friend] = field(default_factory=dict)   # name and friendship of each cat
    pos_x: float | None = None   # last foot position (logical pixels)
    pos_y: float | None = None

    @classmethod
    def load(cls, path: Path) -> "Settings":
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("settings file is not a JSON object")
        except (OSError, ValueError) as exc:
            log.warning("Could not read settings (%s); using defaults", exc)
            return cls()
        settings = cls()
        for f in fields(cls):
            if f.name in data:
                setattr(settings, f.name, data[f.name])
        settings._sanitize()
        return settings

    def _sanitize(self) -> None:
        defaults = Settings()
        for name in ("visible", "chase", "wander", "gravity", "sound", "welcomed", "ask_skin",
                     "climb", "hide_fullscreen", "check_updates"):
            if not isinstance(getattr(self, name), bool):
                setattr(self, name, getattr(defaults, name))
        for name, lo, hi in (("speed", 0.25, 3.0), ("scale", 0.5, 3.0), ("volume", 0.0, 1.0),
                             ("last_update_check", 0.0, 1e11)):
            value = getattr(self, name)
            if not _is_number(value):
                value = getattr(defaults, name)
            setattr(self, name, float(min(hi, max(lo, value))))
        if not isinstance(self.announced_version, str):
            self.announced_version = ""
        if not isinstance(self.skin, str) or not self.skin.isidentifier():
            self.skin = defaults.skin
        self.friends = load_friends(self.friends)
        for name in ("pos_x", "pos_y"):
            value = getattr(self, name)
            if value is not None and not (_is_number(value) and abs(value) < 1e6):
                setattr(self, name, None)

    @property
    def friend(self) -> Friend:
        """The cat that is on now."""
        return self.friends.setdefault(self.skin, Friend())

    @property
    def mode(self) -> str:
        return "follow" if self.chase else "walk" if self.wander else "stay"

    @mode.setter
    def mode(self, mode: str) -> None:
        self.chase = mode == "follow"
        if mode != "follow":
            self.wander = mode == "walk"

    def save(self, path: Path) -> None:
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except OSError as exc:
            log.error("Could not save settings to %s: %s", path, exc)
