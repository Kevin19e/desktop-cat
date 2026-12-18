"""The transparent, borderless, always-on-top window the cat is drawn in.

Only the painted pixels react to the mouse: Qt draws translucent frameless
windows as per-pixel-alpha layered windows on Windows, so clicks on the
transparent area pass straight through to whatever is underneath.
"""

from __future__ import annotations

import ctypes
import logging
import sys
import time
from collections import deque

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from .effects import Effects
from .sprites import SpriteLibrary

log = logging.getLogger(__name__)

PAD_X = 40     # room beside the frame for the food bowl (logical px at scale 1)
PAD_TOP = 56   # room above the frame for hearts and Zzz


class CatWindow(QWidget):
    clicked = Signal()
    drag_started = Signal(QPointF)
    drag_moved = Signal(QPointF)
    drag_finished = Signal(float, float)   # release velocity, px/s
    menu_requested = Signal(QPoint)

    def __init__(self, library: SpriteLibrary, effects: Effects) -> None:
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.Tool | Qt.WindowType.NoDropShadowWindowHint
                 | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if sys.platform == "darwin":
            # macOS hides tool windows whenever another app is active; the cat must stay visible.
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setWindowTitle("Desktop Cat")
        self.library = library
        self.effects = effects
        self.scale = 1.0
        self._sprite: QPixmap | None = None
        self._flip = False
        self._prop: QPixmap | None = None
        self._prop_pos = QPointF()
        self._press: QPointF | None = None
        self._dragging = False
        self._samples: deque[tuple[float, QPointF]] = deque(maxlen=8)
        self.set_scale(1.0)

    # ----------------------------------------------------------------- geometry
    def set_scale(self, scale: float) -> None:
        self.scale = scale
        lib = self.library
        w = round((lib.frame_w + 2 * PAD_X) * scale)
        h = round((lib.frame_h + PAD_TOP) * scale)
        self.setFixedSize(w, h)
        self.sprite_rect = QRectF((w - lib.frame_w * scale) / 2, PAD_TOP * scale,
                                  lib.frame_w * scale, lib.frame_h * scale)
        # where the cat's feet are, in window coordinates
        self.foot = QPointF(w / 2, (PAD_TOP + lib.ground_y) * scale)
        gx, gy = lib.grab_point
        grab = QPointF(self.sprite_rect.left() + gx * scale, self.sprite_rect.top() + gy * scale)
        # foot point relative to the grabbed point while being carried
        self.carry_offset = self.foot - grab

    def top_left_for(self, foot_x: float, foot_y: float) -> QPoint:
        return QPoint(round(foot_x - self.foot.x()), round(foot_y - self.foot.y()))

    # ------------------------------------------------------------------ drawing
    def set_content(self, sprite: QPixmap, flip: bool, prop: QPixmap | None, prop_pos: QPointF) -> None:
        self._sprite, self._flip, self._prop, self._prop_pos = sprite, flip, prop, prop_pos
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        try:
            if self._sprite is not None:
                rect = self.sprite_rect
                if self._flip:
                    painter.save()
                    cx = rect.center().x()
                    painter.translate(cx, 0)
                    painter.scale(-1, 1)
                    painter.translate(-cx, 0)
                    painter.drawPixmap(rect.topLeft(), self._sprite)
                    painter.restore()
                else:
                    painter.drawPixmap(rect.topLeft(), self._sprite)
            if self._prop is not None:
                painter.drawPixmap(self._prop_pos, self._prop)
            if self.effects.active:
                self.effects.paint(painter, self.library, self.scale, self.devicePixelRatioF())
        finally:
            painter.end()

    # -------------------------------------------------------------------- mouse
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.globalPosition()
            self._dragging = False
            self._samples.clear()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._press is None or not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        pos = event.globalPosition()
        if not self._dragging and (pos - self._press).manhattanLength() >= QApplication.startDragDistance():
            self._dragging = True
            self.drag_started.emit(pos)
        if self._dragging:
            self._samples.append((time.monotonic(), pos))
            self.drag_moved.emit(pos)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton or self._press is None:
            return
        if self._dragging:
            self.drag_finished.emit(*self._release_velocity())
        else:
            self.clicked.emit()
        self._press = None
        self._dragging = False

    def _release_velocity(self) -> tuple[float, float]:
        now = time.monotonic()
        recent = [(t, p) for t, p in self._samples if now - t < 0.12]
        if len(recent) < 2:
            return 0.0, 0.0
        (t0, p0), (t1, p1) = recent[0], recent[-1]
        dt = max(1e-3, t1 - t0)
        return (p1.x() - p0.x()) / dt, (p1.y() - p0.y()) / dt

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        self.menu_requested.emit(event.globalPos())

    @property
    def dragging(self) -> bool:
        return self._dragging

    # ------------------------------------------------------------ always on top
    def reassert_topmost(self) -> None:
        """Some full-screen apps knock topmost windows down; push back up
        without stealing focus."""
        if sys.platform != "win32" or not self.isVisible():
            return
        try:
            hwnd_topmost, flags = -1, 0x0001 | 0x0002 | 0x0010  # NOSIZE|NOMOVE|NOACTIVATE
            ctypes.windll.user32.SetWindowPos(int(self.winId()), hwnd_topmost, 0, 0, 0, 0, flags)
        except Exception:  # pragma: no cover - cosmetic only
            log.debug("SetWindowPos failed", exc_info=True)
