"""Desktop Cat entry point.

    python main.py            start the cat
    python main.py --debug    verbose logging
    python main.py --reset    ignore saved settings for this run
"""

from __future__ import annotations

import logging
import sys


def _fatal_dialog(message: str) -> None:
    """Last-resort error box that works even if Qt failed to import."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, "Desktop Cat", 0x10)
            return
        except Exception:
            pass
    print(message, file=sys.stderr)


def main() -> int:
    from desktop_cat.logging_setup import setup_logging
    from desktop_cat.paths import log_dir

    log_file = setup_logging(log_dir(), debug="--debug" in sys.argv)
    log = logging.getLogger("desktop_cat")
    try:
        from desktop_cat.app import run
    except ImportError as exc:
        log.critical("Missing dependency: %s", exc)
        _fatal_dialog(f"A required package is missing:\n{exc}\n\n"
                      "Run run.bat (Windows) or ./run.sh (macOS/Linux), which install everything,\n"
                      "or: pip install -r requirements.txt")
        return 1
    try:
        return run(sys.argv)
    except Exception as exc:
        log.critical("Desktop Cat crashed", exc_info=True)
        _fatal_dialog(f"Desktop Cat stopped because of an error:\n{exc}\n\nDetails: {log_file}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
