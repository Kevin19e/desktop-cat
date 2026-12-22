"""Create Desktop / Start-menu shortcuts with the cat logo.

Windows does not let apps pin themselves to the taskbar, so we create normal
shortcuts; the user right-clicks one -> "Pin to taskbar".  Because starting the
app while it is running turns the cat off, the pinned icon becomes a
one-click on/off button.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

from . import APP_DISPLAY_NAME
from .paths import assets_dir, resource_root

log = logging.getLogger(__name__)

CREATE_NO_WINDOW = 0x08000000

# Paths are passed through environment variables, so no quoting problems.
_PS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$shell = New-Object -ComObject WScript.Shell
foreach ($folder in $env:DC_FOLDERS.Split('|')) {
    if (-not $folder) { continue }
    if (-not (Test-Path -LiteralPath $folder)) { New-Item -ItemType Directory -Path $folder | Out-Null }
    $lnk = $shell.CreateShortcut((Join-Path $folder ($env:DC_NAME + '.lnk')))
    $lnk.TargetPath = $env:DC_TARGET
    $lnk.Arguments = $env:DC_ARGS
    $lnk.WorkingDirectory = $env:DC_WORKDIR
    $lnk.IconLocation = $env:DC_ICON
    $lnk.Description = 'Turn Desktop Cat on or off'
    $lnk.Save()
}
"""

_PS_FOLDERS = ("[Environment]::GetFolderPath('Desktop') + '|' + "
               "[Environment]::GetFolderPath('Programs')")


def launch_command() -> tuple[str, str, str, str]:
    """(target, arguments, working dir, icon) that start this app."""
    if getattr(sys, "frozen", False):
        exe = sys.executable
        return exe, "", str(Path(exe).parent), f"{exe},0"   # icon is inside the exe
    root = resource_root()
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    target = pythonw if pythonw.exists() else Path(sys.executable)
    icon = assets_dir() / "icons" / "cat.ico"
    return str(target), f'"{root / "main.py"}"', str(root), f"{icon},0"


def _powershell(script: str, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True, text=True, timeout=30, env=env,
        creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"powershell exited with {result.returncode}")
    return result.stdout.strip()


def default_folders() -> list[Path]:
    """The user's Desktop (also when redirected to OneDrive) and Start menu."""
    out = _powershell(_PS_FOLDERS)
    return [Path(p) for p in out.split("|") if p]


def startup_folder() -> Path:
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def starts_with_windows() -> bool:
    return sys.platform == "win32" and (startup_folder() / f"{APP_DISPLAY_NAME}.lnk").exists()


def set_start_with_windows(on: bool) -> None:
    """A normal shortcut in the user's Startup folder: easy to see and to remove."""
    if on:
        create_shortcuts([startup_folder()], extra_args="--startup")
    else:
        (startup_folder() / f"{APP_DISPLAY_NAME}.lnk").unlink(missing_ok=True)
        log.info("Removed from Windows start-up")


def create_shortcuts(folders: list[Path] | None = None, extra_args: str = "") -> list[Path]:
    if sys.platform != "win32":
        raise RuntimeError("Shortcuts are only supported on Windows")
    folders = folders if folders is not None else default_folders()
    target, args, workdir, icon = launch_command()
    env = dict(os.environ, DC_FOLDERS="|".join(str(f) for f in folders), DC_NAME=APP_DISPLAY_NAME,
               DC_TARGET=target, DC_ARGS=f"{args} {extra_args}".strip(), DC_WORKDIR=workdir, DC_ICON=icon)
    _powershell(_PS_SCRIPT, env)
    created = [f / f"{APP_DISPLAY_NAME}.lnk" for f in folders]
    log.info("Created shortcuts: %s", ", ".join(str(p) for p in created))
    return created
