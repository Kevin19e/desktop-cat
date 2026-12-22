"""Small floating effects: hearts, sparkles, Zzz and a "!" for hard landings."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap

from .sprites import SpriteLibrary

LIFETIME = {"heart": 1.6, "sparkle": 1.1, "zzz": 2.6, "alert": 1.0,
            "emote_meow": 1.8, "emote_question": 1.8, "emote_angry": 1.8}
MAX_PARTICLES = 24
# What a cat "says": text and size (the sheet's emote heads are all grey tabbies).
SAYINGS = {"emote_meow": ("mew!", 16), "emote_question": ("?", 24), "emote_angry": ("hmph!", 16)}


@dataclass
class Particle:
    kind: str
    x: float
    y: float
    vx: float
    vy: float
    life: float
    age: float = 0.0
    phase: float = 0.0


class Effects:
    def __init__(self) -> None:
        self.items: list[Particle] = []
        self._rng = random.Random()
        self._letters: dict[tuple, QPixmap] = {}   # drawing text is slow, so it is kept

    @property
    def active(self) -> bool:
        return bool(self.items)

    def clear(self) -> None:
        self.items.clear()

    def spawn(self, kind: str, x: float, y: float, scale: float, facing: int) -> None:
        if kind not in LIFETIME or len(self.items) >= MAX_PARTICLES:
            return
        r = self._rng
        if kind == "heart":
            p = Particle(kind, x + r.uniform(-14, 14) * scale, y, r.uniform(-6, 6) * scale,
                         -32 * scale, LIFETIME[kind], phase=r.uniform(0, 6.28))
        elif kind == "sparkle":
            p = Particle(kind, x + r.uniform(-24, 24) * scale, y + r.uniform(-10, 10) * scale,
                         0.0, -12 * scale, LIFETIME[kind], phase=r.uniform(0, 6.28))
        elif kind == "zzz":
            p = Particle(kind, x, y, facing * 9 * scale, -16 * scale, LIFETIME[kind])
        elif kind.startswith("emote_"):
            p = Particle(kind, x + facing * 8 * scale, y - 10 * scale, 0.0, -5 * scale, LIFETIME[kind])
        else:  # alert
            p = Particle(kind, x, y, 0.0, -20 * scale, LIFETIME[kind])
        self.items.append(p)

    def update(self, dt: float) -> None:
        alive = []
        for p in self.items:
            p.age += dt
            if p.age >= p.life:
                continue
            p.x += p.vx * dt
            p.y += p.vy * dt
            alive.append(p)
        self.items = alive

    def paint(self, painter: QPainter, library: SpriteLibrary, scale: float, dpr: float) -> None:
        for p in self.items:
            t = p.age / p.life
            alpha = 1.0 if t < 0.6 else max(0.0, 1.0 - (t - 0.6) / 0.4)
            painter.setOpacity(alpha)
            if p.kind in ("heart", "sparkle"):
                factor = 0.42 if p.kind == "heart" else 0.5
                if p.kind == "sparkle":
                    factor *= 0.8 + 0.25 * math.sin(p.age * 9 + p.phase)
                pix = library.prop(p.kind, round(scale * factor, 3), dpr)
                if pix is not None:
                    sway = math.sin(p.age * 4 + p.phase) * 4 * scale if p.kind == "heart" else 0.0
                    w = pix.width() / pix.devicePixelRatio()
                    h = pix.height() / pix.devicePixelRatio()
                    painter.drawPixmap(QPointF(p.x - w / 2 + sway, p.y - h / 2), pix)
            elif p.kind.startswith("emote_"):
                text, size = SAYINGS[p.kind]
                pop = min(1.0, 0.5 + p.age * 4)        # appears with a little pop
                self._text(painter, text, p.x, p.y, size * scale * pop, QColor(250, 246, 255), dpr)
            elif p.kind == "zzz":
                self._text(painter, "z", p.x, p.y, (14 + 10 * t) * scale, QColor(250, 246, 255), dpr)
            else:
                self._text(painter, "!", p.x, p.y, 24 * scale, QColor(255, 214, 64), dpr)
        painter.setOpacity(1.0)

    def _text(self, painter: QPainter, text: str, x: float, y: float, size: float, color: QColor,
              dpr: float) -> None:
        """Draw ``text`` with its baseline starting at x, y."""
        key = (text, max(6, round(size)), dpr)
        pix = self._letters.get(key)
        if pix is None:
            if len(self._letters) > 80:                # many size changes
                self._letters.clear()
            pix = self._letters[key] = self._letter(text, key[1], color, dpr)
        painter.drawPixmap(QPointF(x - key[1] * 0.5, y - key[1] * 1.5), pix)

    @staticmethod
    def _letter(text: str, size: int, color: QColor, dpr: float) -> QPixmap:
        pix = QPixmap(math.ceil((1.0 + len(text)) * size * dpr), math.ceil(2 * size * dpr))
        pix.setDevicePixelRatio(dpr)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        font = QFont()
        font.setFamilies(["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"])  # Windows, Mac, Linux
        font.setPixelSize(size)
        font.setBold(True)
        path = QPainterPath()
        path.addText(QPointF(size * 0.5, size * 1.5), font, text)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        outline = QPen(QColor(50, 40, 60), max(2.0, size / 5), Qt.PenStyle.SolidLine,
                       Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.strokePath(path, outline)     # dark outline first...
        painter.fillPath(path, color)         # ...then the light fill on top
        painter.end()
        return pix
