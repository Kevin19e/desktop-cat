"""Asks GitHub, at most once a day, whether a newer version exists.

Nothing about the user or the cat is sent: it is a plain download of the public
"latest release" page data.  Nothing is installed; the user gets a link.
"""

from __future__ import annotations

import json
import logging
import re

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from . import APP_NAME, __version__

log = logging.getLogger(__name__)

LATEST_API = "https://api.github.com/repos/Kevin19e/desktop-cat/releases/latest"
DOWNLOAD_PAGE = "https://github.com/Kevin19e/desktop-cat/releases/latest"
DAY = 24 * 3600


def parse_version(text: str) -> tuple[int, ...] | None:
    match = re.fullmatch(r"v?(\d+(?:\.\d+){0,3})", text.strip())
    if not match:
        return None
    parts = [int(p) for p in match.group(1).split(".")]
    return tuple(parts + [0] * (4 - len(parts)))


def newer_version(reply: bytes, current: str = __version__) -> str | None:
    """The version in GitHub's answer if it is newer than ``current``."""
    try:
        tag = json.loads(reply)["tag_name"]
        latest, mine = parse_version(tag), parse_version(current)
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return tag.strip().lstrip("v") if latest and mine and latest > mine else None


class UpdateChecker(QObject):
    found = Signal(str)          # a newer version
    up_to_date = Signal()
    failed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._net = QNetworkAccessManager(self)

    def check(self) -> None:
        request = QNetworkRequest(QUrl(LATEST_API))
        request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, APP_NAME)
        request.setTransferTimeout(10000)
        reply = self._net.get(request)
        reply.finished.connect(lambda: self._done(reply))

    def _done(self, reply: QNetworkReply) -> None:
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            log.info("Update check failed: %s", reply.errorString())
            self.failed.emit()
            return
        version = newer_version(bytes(reply.readAll()))
        if version:
            log.info("Version %s is available", version)
            self.found.emit(version)
        else:
            self.up_to_date.emit()
