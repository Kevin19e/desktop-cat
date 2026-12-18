"""File locations, working both from source and from a PyInstaller build."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from . import APP_NAME


def resource_root() -> Path:
    """Folder that contains ``assets/`` (PyInstaller unpacks to ``_MEIPASS``)."""
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:
        return Path(bundled)
    return Path(__file__).resolve().parent.parent


def assets_dir() -> Path:
    return resource_root() / "assets"


def user_data_dir() -> Path:
    """Per-user folder for settings and logs: ``%APPDATA%\\DesktopCat`` on Windows,
    ``~/Library/Application Support/DesktopCat`` on macOS, ``~/.config/DesktopCat`` elsewhere."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_file() -> Path:
    return user_data_dir() / "settings.json"


def log_dir() -> Path:
    path = user_data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path
