"""The "Choose your cat" window shown at start-up (and from "Change cat…")."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

from .animation import Animator
from .personality import personality_of

log = logging.getLogger(__name__)

PREVIEW = QSize(150, 110)

STYLE = """
QDialog { background: #1d1a2b; }
QLabel { color: #f2eeff; }
QLabel#title { font-size: 22px; font-weight: 700; }
QLabel#hint { color: #b9b0d6; font-size: 12px; }
QLabel#name { font-size: 14px; font-weight: 600; }
QLabel#motto { color: #b9b0d6; font-size: 12px; }
QFrame#card { background: #2a2540; border: 2px solid #2a2540; border-radius: 14px; }
QFrame#card:hover { border-color: #6d5ca8; }
QFrame#card[selected="true"] { border-color: #b48cff; background: #352d55; }
QCheckBox { color: #d9d2f2; }
QPushButton { background: #352d55; color: #f2eeff; border: none; border-radius: 8px;
              padding: 8px 22px; font-size: 13px; }
QPushButton:hover { background: #453a70; }
QPushButton#start { background: #8f63ff; font-weight: 700; }
QPushButton#start:hover { background: #a07aff; }
"""


def available_skins(assets: Path) -> list[dict]:
    """[{id, name}] from assets/cats/skins.json (only cats whose files exist)."""
    try:
        skins = json.loads((assets / "cats" / "skins.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log.error("Cannot read cat list: %s", exc)
        return []
    return [s for s in skins if (assets / "cats" / s["id"] / "manifest.json").exists()]


class CatCard(QFrame):
    clicked = Signal(str)
    activated = Signal(str)

    def __init__(self, assets: Path, skin: dict) -> None:
        super().__init__()
        self.setObjectName("card")
        self.skin_id = skin["id"]
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"{skin['name']} – double-click to start")
        manifest = json.loads((assets / "cats" / self.skin_id / "manifest.json").read_text(encoding="utf-8"))
        folder = assets / "cats" / self.skin_id
        self.frames: dict[str, list[QPixmap]] = {}
        for name in ("idle", "walk"):
            self.frames[name] = [
                QPixmap(str(folder / fn)).scaled(PREVIEW, Qt.AspectRatioMode.KeepAspectRatio,
                                                 Qt.TransformationMode.SmoothTransformation)
                for fn in manifest["animations"][name]["frames"]]
        self.anim = Animator()
        self.anim.play("idle")
        self.image = QLabel()
        self.image.setFixedSize(PREVIEW)
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name = QLabel(skin["name"])
        name.setObjectName("name")
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 12, 10, 12)
        lay.addWidget(self.image)
        lay.addWidget(name)
        motto = QLabel(personality_of(self.skin_id).motto)
        motto.setObjectName("motto")
        motto.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(motto)
        self.set_selected(False)
        self.tick(0.0)

    def set_selected(self, on: bool) -> None:
        self.setProperty("selected", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def tick(self, dt: float) -> None:
        want = "walk" if self.underMouse() else "idle"
        if self.anim.name != want:
            self.anim.play(want)
        self.anim.update(dt)
        sheet, index = self.anim.frame
        frames = self.frames["walk" if sheet == "walk" else "idle"]
        self.image.setPixmap(frames[index % len(frames)])

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.skin_id)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.activated.emit(self.skin_id)


class CatPicker(QDialog):
    def __init__(self, assets: Path, skins: list[dict], current: str, ask_again: bool,
                 icon: QIcon | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Desktop Cat – choose your cat")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        if icon is not None:
            self.setWindowIcon(icon)
        self.setStyleSheet(STYLE)
        self.selected = current if any(s["id"] == current for s in skins) else skins[0]["id"]

        title = QLabel("Choose your cat")
        title.setObjectName("title")
        hint = QLabel("Click a cat, then Start. You can change it any time: right-click the cat → Change cat…")
        hint.setObjectName("hint")
        row = QHBoxLayout()
        row.setSpacing(12)
        self.cards: list[CatCard] = []
        for skin in skins:
            card = CatCard(assets, skin)
            card.clicked.connect(self._select)
            card.activated.connect(self._start_with)
            row.addWidget(card)
            self.cards.append(card)
        self.dont_ask = QCheckBox("Don't ask again – always start with this cat")
        self.dont_ask.setChecked(not ask_again)
        cancel = QPushButton("Cancel")
        cancel.setAutoDefault(False)          # Enter never means Cancel
        cancel.clicked.connect(self.reject)
        start = QPushButton("Start")
        start.setObjectName("start")
        start.setAutoDefault(True)
        start.setDefault(True)
        start.clicked.connect(self.accept)
        buttons = QHBoxLayout()
        buttons.addWidget(self.dont_ask)
        buttons.addStretch(1)
        buttons.addWidget(cancel)
        buttons.addWidget(start)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(14)
        lay.addWidget(title)
        lay.addWidget(hint)
        lay.addLayout(row)
        lay.addLayout(buttons)
        self._select(self.selected)

        self._timer = QTimer(self)
        self._timer.timeout.connect(lambda: [c.tick(0.08) for c in self.cards])
        self._timer.start(80)
        for child in self.findChildren(QWidget):   # arrows pick a cat wherever focus is
            child.installEventFilter(self)
        start.setFocus()

    def _select(self, skin_id: str) -> None:
        self.selected = skin_id
        for card in self.cards:
            card.set_selected(card.skin_id == skin_id)

    def _start_with(self, skin_id: str) -> None:
        self._select(skin_id)
        self.accept()

    def _arrow(self, key) -> bool:
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(key)
        if step is None or not self.cards:
            return False
        ids = [c.skin_id for c in self.cards]
        self._select(ids[(ids.index(self.selected) + step) % len(ids)])
        return True

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.KeyPress and self._arrow(event.key()):
            return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if not self._arrow(event.key()):
            super().keyPressEvent(event)


def pick_cat(assets: Path, skins: list[dict], current: str, ask_again: bool,
             icon: QIcon | None = None) -> tuple[str, bool] | None:
    """Show the picker.  Returns (skin id, don't-ask-again) or None if cancelled."""
    if not skins:
        return None
    dialog = CatPicker(assets, skins, current, ask_again, icon)
    dialog.raise_()
    dialog.activateWindow()
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialog.selected, dialog.dont_ask.isChecked()
