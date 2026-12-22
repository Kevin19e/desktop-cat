"""What is around the cat: window edges to stand on, full-screen apps, and
whether anybody is at the computer.

Only window positions, window types and the time since the last input are read:
never window titles, contents or what is typed.  Window edges and full-screen
apps are Windows-only for now; elsewhere those functions report nothing.
"""

from __future__ import annotations

import ctypes
import logging
import os
import sys
from dataclasses import dataclass

log = logging.getLogger(__name__)

WINDOWS = sys.platform == "win32"

# Parts of Windows itself: the desktop, taskbars, task switcher, Start and search.
SHELL_CLASSES = {
    "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow",
    "XamlExplorerHostIslandWindow", "MultitaskingViewFrame", "ForegroundStaging",
}
# Screenshot tools cover the whole screen for a moment; the cat should be in the picture.
SCREENSHOT_APPS = {"snippingtool.exe", "screenclippinghost.exe", "screensketch.exe"}

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x20, 0x80, 0x08000000
OVERLAY_STYLES = WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAKED = 9, 14


@dataclass(frozen=True)
class Box:
    """A window's visible rectangle in physical screen pixels."""
    id: int
    left: int
    top: int
    right: int
    bottom: int


def open_stretches(windows: list[Box], min_width: int = 1) -> list[tuple[Box, int, int]]:
    """The parts of each window's top edge that no window in front covers.

    ``windows`` is ordered front to back.  Returns (window, left, right).
    """
    result = []
    for i, win in enumerate(windows):
        free = [(win.left, win.right)]
        for front in windows[:i]:
            if front.top <= win.top < front.bottom:
                free = [part for a, b in free
                        for part in ((a, min(b, front.left)), (max(a, front.right), b))
                        if part[1] > part[0]]
        result += [(win, a, b) for a, b in free if b - a >= min_width]
    return result


if WINDOWS:
    from ctypes import wintypes

    class _LastInput(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    class _MonitorInfo(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    # Private library objects, so these signatures cannot clash with other code.
    _user = ctypes.WinDLL("user32")
    _kernel = ctypes.WinDLL("kernel32")
    _dwm = ctypes.WinDLL("dwmapi")
    _EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user.EnumWindows.argtypes = [_EnumProc, wintypes.LPARAM]
    for _name in ("IsWindowVisible", "IsIconic"):
        getattr(_user, _name).argtypes = [wintypes.HWND]
    _user.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    _user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _user.GetForegroundWindow.restype = wintypes.HWND
    _user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    _user.MonitorFromWindow.restype = wintypes.HANDLE
    _user.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MonitorInfo)]
    _user.GetLastInputInfo.argtypes = [ctypes.POINTER(_LastInput)]
    _dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    _kernel.GetTickCount.restype = wintypes.DWORD
    _kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel.OpenProcess.restype = wintypes.HANDLE
    _kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                   ctypes.POINTER(wintypes.DWORD)]

    def _box(hwnd: int) -> Box | None:
        """The window as the user sees it, or None if it is not a normal app window."""
        if not _user.IsWindowVisible(hwnd) or _user.IsIconic(hwnd):
            return None
        if _user.GetWindowLongW(hwnd, GWL_EXSTYLE) & OVERLAY_STYLES:
            return None                                # e.g. invisible graphics-card overlays
        cloaked = wintypes.DWORD()                     # hidden, or on another virtual desktop
        _dwm.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), 4)
        if cloaked.value or _pid(hwnd) == os.getpid():
            return None
        name = ctypes.create_unicode_buffer(80)
        _user.GetClassNameW(hwnd, name, 80)
        if name.value in SHELL_CLASSES:
            return None
        rect = wintypes.RECT()
        if _dwm.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect),
                                      ctypes.sizeof(rect)) != 0:
            return None
        return Box(int(hwnd), rect.left, rect.top, rect.right, rect.bottom)

    def _pid(hwnd: int) -> int:
        pid = wintypes.DWORD()
        _user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def _program(hwnd: int) -> str:
        handle = _kernel.OpenProcess(0x1000, False, _pid(hwnd))   # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ""
        try:
            size = wintypes.DWORD(1024)
            path = ctypes.create_unicode_buffer(size.value)
            ok = _kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size))
            return os.path.basename(path.value).lower() if ok else ""
        finally:
            _kernel.CloseHandle(handle)

    def list_windows() -> list[Box]:
        """Normal app windows on screen, front to back."""
        found: list[Box] = []

        @_EnumProc
        def visit(hwnd, _param):
            box = _box(hwnd)
            if box is not None and box.right > box.left and box.bottom - box.top >= 40:
                found.append(box)
            return True

        _user.EnumWindows(visit, 0)
        return found

    def fullscreen_box() -> Box | None:
        """The window in use, if it fills its whole monitor (film, game, slides)."""
        hwnd = _user.GetForegroundWindow()
        box = _box(hwnd) if hwnd else None
        if box is None:
            return None
        info = _MonitorInfo(cbSize=ctypes.sizeof(_MonitorInfo))
        if not _user.GetMonitorInfoW(_user.MonitorFromWindow(hwnd, 2), ctypes.byref(info)):
            return None
        m = info.rcMonitor
        fills = box.left <= m.left and box.top <= m.top and box.right >= m.right and box.bottom >= m.bottom
        return box if fills and _program(hwnd) not in SCREENSHOT_APPS else None

    def idle_seconds() -> float | None:
        """Seconds since the mouse or keyboard was last used."""
        info = _LastInput(cbSize=ctypes.sizeof(_LastInput))
        if not _user.GetLastInputInfo(ctypes.byref(info)):
            return None
        return ((_kernel.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000.0

else:
    def list_windows() -> list[Box]:
        return []

    def fullscreen_box() -> Box | None:
        return None

    _mac_idle = None
    if sys.platform == "darwin":
        try:
            _mac_idle = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/"
                                    "ApplicationServices").CGEventSourceSecondsSinceLastEventType
            _mac_idle.argtypes = [ctypes.c_int32, ctypes.c_uint32]
            _mac_idle.restype = ctypes.c_double
        except (OSError, AttributeError):  # pragma: no cover
            log.info("Idle time is not available on this Mac")

    def idle_seconds() -> float | None:
        """Seconds since the mouse or keyboard was last used (None = unknown)."""
        if _mac_idle is None:
            return None
        return float(_mac_idle(0, 0xFFFFFFFF))   # this login session, any kind of input
