"""Render a "how to use" demo video of Desktop Cat (no screen recording).

The real cat brain, sprites, effects and menus play a scripted tour on a
clean, fake desktop, so no personal screen content ends up in the video.

    python tools/make_demo.py                 # 16:9  -> media/desktop-cat-demo.mp4
    python tools/make_demo.py --vertical      # 9:16  -> media/desktop-cat-demo-vertical.mp4
    python tools/make_demo.py --gif           # also docs/demo.gif (README preview)

Needs ffmpeg on PATH.  Uses the normal Windows Qt platform for fonts but never
shows a window.
"""

from __future__ import annotations

import argparse
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (QAction, QColor, QFont, QIcon, QImage, QLinearGradient,  # noqa: E402
                           QPainter, QPainterPath, QPen, QPixmap)
from PySide6.QtWidgets import QApplication, QMenu  # noqa: E402

from desktop_cat.behavior import CatBrain, World  # noqa: E402
from desktop_cat.cat_window import CatWindow  # noqa: E402
from desktop_cat.effects import Effects  # noqa: E402
from desktop_cat.paths import assets_dir  # noqa: E402
from desktop_cat.picker import CatPicker, available_skins  # noqa: E402
from desktop_cat.sprites import SpriteLibrary  # noqa: E402

FPS = 30
TASKBAR = 48
REPO_URL = "github.com/Kevin19e/desktop-cat"


def ease(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


class Demo:
    def __init__(self, width: int, height: int, scale: float) -> None:
        self.W, self.H, self.scale = width, height, scale
        self.floor = height - TASKBAR
        self.lib = SpriteLibrary(assets_dir())
        self.effects = Effects()
        self.effects._rng = random.Random(5)
        self.win = CatWindow(self.lib, self.effects)   # used for geometry only
        self.win.set_scale(scale)
        self.brain = CatBrain(random.Random(11))
        self.brain.place(width * 0.55, self.floor)
        self.chase = False
        self.cat_alpha = 0.0
        self.cat_fade = 0.0
        self.cursor = QPointF(width * 0.5, height * 0.45)
        self.moves: list[tuple[float, float, QPointF, QPointF | None]] = []
        self.ripples: list[tuple[float, QPointF, QColor]] = []
        self.menu_img: tuple[QPixmap, QPointF] | None = None
        self.carrying = False
        self.events: list[tuple[float, callable]] = []
        self.captions: list[tuple[float, float, str]] = []
        self.icon = QPixmap(str(self.lib.icon_path()))
        self.vertical = height > width
        self.off = 0.0
        self.picker: CatPicker | None = None
        self.picker_pix: QPixmap | None = None
        self.skins = available_skins(assets_dir())
        self.lineup = [QPixmap(str(assets_dir() / "cats" / s["id"] / "idle_0.png")) for s in self.skins]
        self._build_timeline()

    # ---------------------------------------------------------------- helpers
    def at(self, t: float, fn) -> None:
        self.events.append((t + self.off, fn))

    def move(self, t0: float, t1: float, x: float, y: float) -> None:
        self.moves.append((t0 + self.off, t1 + self.off, None, QPointF(x, y)))

    def move_to(self, t0: float, t1: float, point_fn) -> None:
        """Move to a point that is only known at t0 (e.g. the cat's head)."""
        a, b = t0 + self.off, t1 + self.off
        self.events.append((a, lambda: self.moves.append((a, b, None, point_fn()))))

    def click(self, t: float, right: bool = False, double: bool = False) -> None:
        color = QColor(255, 120, 160) if right else QColor(255, 255, 255)
        self.at(t, lambda: self.ripples.append((self.t, QPointF(self.cursor), color)))
        if double:
            self.at(t + 0.15, lambda: self.ripples.append((self.t, QPointF(self.cursor), color)))

    def caption(self, t0: float, t1: float, text: str) -> None:
        self.captions.append((t0 + self.off, t1 + self.off, text))

    def world(self) -> World:
        cur = (self.cursor.x(), self.cursor.y()) if self.chase else None
        return World(0, 0, self.W, self.floor, cursor=cur, chase=self.chase, wander=False,
                     gravity=True, speed=1.0, scale=self.scale)

    def walk_to(self, x: float, run: bool = False) -> None:
        b = self.brain
        b.target = (x, self.floor)
        b.facing = 1 if x > b.x else -1
        b._enter("run" if run else "walk", "run" if run else "walk")

    def head(self) -> QPointF:
        s = self.scale
        return QPointF(self.brain.x + self.brain.facing * 14 * s, self.floor - 70 * s)

    def grab_point(self) -> QPointF:
        off = self.win.carry_offset
        return QPointF(self.brain.x - off.x(), self.brain.y - off.y() + 40 * self.scale)

    def show_menu(self, menu: QMenu, anchor: QPointF, above: bool = False) -> None:
        menu.adjustSize()
        pix = menu.grab()
        pos = QPointF(anchor.x() + 4, anchor.y() + 4)
        if above:
            pos = QPointF(anchor.x() - pix.width() + 30, anchor.y() - pix.height() - 8)
        size = pix.deviceIndependentSize()
        if above:
            pos = QPointF(anchor.x() - size.width() + 30, anchor.y() - size.height() - 8)
        pos.setX(max(8, min(self.W - size.width() - 8, pos.x())))
        pos.setY(max(8, min(self.floor - size.height() - 4, pos.y())))
        self.menu_img = (pix, pos)
        self.menu_obj = menu
        self.menu_rect = QRectF(pos, QPointF(pos.x() + size.width(), pos.y() + size.height()))

    def _menu(self, items: list) -> QMenu:
        menu = QMenu()
        for item in items:
            if item is None:
                menu.addSeparator()
                continue
            text, icon, checked, sub = item
            if sub:
                m = menu.addMenu(text)
                m.addAction("…")
                continue
            act = QAction(text, menu)
            self._acts = getattr(self, "_acts", {})
            self._acts[text] = act
            if icon:
                act.setIcon(QIcon(str(assets_dir() / "props" / f"{icon}.png")))
            if checked is not None:
                act.setCheckable(True)
                act.setChecked(checked)
            menu.addAction(act)
        self._keep = getattr(self, "_keep", []) + [menu]
        return menu

    def cat_menu(self) -> QMenu:
        return self._menu([("Pet", "heart", None, False), ("Feed", "food_bowl", None, False),
                           ("Play with yarn", "sparkle", None, False), ("Jump", None, None, False),
                           ("Sit", None, None, False), ("Go to sleep", "emote_sweat", None, False), None,
                           ("Follow cursor", None, False, False), ("Wander around", None, True, False),
                           ("Stay on the taskbar (gravity)", None, True, False),
                           ("Animation speed", None, None, True), ("Cat size", None, None, True),
                           ("Sound", None, None, True), None, ("Hide cat", None, None, False),
                           ("Exit", None, None, False)])

    def tray_menu(self) -> QMenu:
        return self._menu([("Hide cat", None, None, False), ("Go to sleep", "emote_sweat", None, False),
                           ("Pet", "heart", None, False), ("Feed", "food_bowl", None, False),
                           ("Play with yarn", "sparkle", None, False), None,
                           ("Follow cursor", None, False, False), ("Wander around", None, True, False),
                           ("Stay on the taskbar (gravity)", None, True, False),
                           ("Animation speed", None, None, True), ("Cat size", None, None, True),
                           ("Sound", None, None, True), None, ("Bring cat back to screen", None, None, False),
                           ("Open log folder", None, None, False), ("Exit", None, None, False)])

    # --------------------------------------------------------------- timeline
    def _build_timeline(self) -> None:
        W, H = self.W, self.H
        icon_pos = QPointF(W / 2 - 5 * 22 - 30, H - TASKBAR / 2)   # pinned on the taskbar
        self.icon_pos = icon_pos
        tray = QPointF(W - 128, H - TASKBAR / 2)
        self.tray_pos = tray

        # 1. turn on, pick a cat
        self.caption(1.2, 3.0, "One click on the cat logo in your taskbar turns it on")
        self.move(1.0, 2.0, icon_pos.x() + 2, icon_pos.y() + 2)
        self.click(2.2)
        self.at(2.4, self._show_picker)
        self.caption(3.0, 7.4, "Pick your cat – five to choose from")
        self.move_to(3.4, 4.4, lambda: self._card_center(1))
        self.move_to(4.6, 5.4, lambda: self._card_center(0))
        self.click(5.6)
        self.move_to(6.0, 6.6, self._start_center)
        self.click(6.8)
        self.at(7.0, self._hide_picker)
        self.at(7.1, self._appear)
        self.move(7.6, 8.4, W * 0.5, H * 0.42)
        self.off = 4.6                       # everything below happens 4.6 s later

        # 2. wander
        self.caption(5.0, 12.0, "It walks, runs, sits and looks around on its own")
        self.at(5.0, lambda: self.walk_to(W * 0.3))
        self.at(8.2, lambda: self.walk_to(W * 0.72, run=True))
        self.at(11.0, self.brain.jump)

        # 3. pet
        self.caption(12.0, 16.0, "Click the cat to pet it – it purrs")
        self.move_to(12.0, 13.0, self.head)
        for t in (13.2, 14.4):
            self.click(t)
            self.at(t, self.brain.pet)

        # 4. menu + feed
        self.caption(16.0, 22.0, "Right-click for the menu: feed, play, sleep and more")
        self.move_to(16.0, 16.6, self.head)
        self.click(16.8, right=True)
        self.at(16.8, lambda: self.show_menu(self.cat_menu(), self.cursor))
        self.move_to(17.2, 18.0, lambda: self._item_center("Feed"))
        self.click(18.3)
        self.at(18.5, self._hide_menu)
        self.at(18.5, self.brain.feed)
        self.move(19.0, 19.8, W * 0.45, H * 0.35)

        # 5. play
        self.caption(22.0, 26.0, "Play with a ball of yarn")
        self.at(22.0, self._play)

        # 6. drag & drop
        self.caption(26.0, 32.0, "Drag it anywhere – let go and it lands on its feet")
        self.move_to(26.0, 26.8, self.grab_point)
        self.at(27.0, self._pick_up)
        self.move(27.1, 28.4, W * 0.36, H * 0.32)
        self.move(29.0, 29.6, W * 0.58, H * 0.28)
        self.at(29.9, self._drop)

        # 7. follow cursor
        self.caption(32.0, 40.0, "Turn on “Follow cursor” and it chases your mouse")
        self.at(32.4, lambda: setattr(self, "chase", True))
        self.move(32.5, 33.6, W * 0.88, H * 0.5)
        self.move(36.0, 37.0, W * 0.16, H * 0.45)
        self.at(39.6, lambda: setattr(self, "chase", False))

        # 8. sleep
        self.caption(40.0, 45.0, "When it gets sleepy it curls up for a nap")
        self.at(40.2, lambda: self.brain.go_to_sleep(manual=True))
        self.move(40.5, 41.5, W * 0.62, H * 0.3)

        # 9. tray
        self.caption(45.0, 49.0, "Tray icon: show/hide, speed, size, sound, exit")
        self.move(45.0, 45.8, tray.x(), tray.y())
        self.click(46.0, right=True)
        self.at(46.0, lambda: self.show_menu(self.tray_menu(), self.tray_pos, above=True))
        self.at(48.4, self._hide_menu)
        self.at(48.4, self.brain.wake_up)

        # 10. turn off
        self.caption(49.0, 53.0, "Click the logo again to turn it off")
        self.move(49.2, 50.2, icon_pos.x() + 2, icon_pos.y() + 2)
        self.click(50.4)
        self.at(50.7, self._disappear)

        self.duration = 57.0 + self.off
        self.end_card = 53.0 + self.off
        self.events.sort(key=lambda e: e[0])

    def _show_picker(self) -> None:
        self.picker = CatPicker(assets_dir(), self.skins, "orange", ask_again=True)
        self.picker.adjustSize()
        self._grab_picker()

    def _grab_picker(self) -> None:
        self.picker_pix = self.picker.grab()
        logical = self.picker.size()
        self.picker_k = min((self.W - 40) / logical.width(), 1.25)
        w, h = logical.width() * self.picker_k, logical.height() * self.picker_k
        self.picker_rect = QRectF((self.W - w) / 2, max(20.0, (self.floor - h) / 2), w, h)
        self.picker_pos = self.picker_rect.topLeft()

    def _to_screen(self, widget, local) -> QPointF:
        c = widget.mapTo(self.picker, local)
        k = self.picker_k
        return QPointF(self.picker_pos.x() + c.x() * k, self.picker_pos.y() + c.y() * k)

    def _card_center(self, i: int) -> QPointF:
        card = self.picker.cards[i]
        return self._to_screen(card, card.rect().center())

    def _start_center(self) -> QPointF:
        from PySide6.QtWidgets import QPushButton
        btn = self.picker.findChild(QPushButton, "start")
        return self._to_screen(btn, btn.rect().center())

    def _hide_picker(self) -> None:
        self.picker = None
        self.picker_pix = None

    def _appear(self) -> None:
        self.cat_fade = 1.0
        for _ in range(4):
            self.effects.spawn("sparkle", self.win.foot.x(), self.win.foot.y() - 60 * self.scale,
                               self.scale, 1)

    def _disappear(self) -> None:
        self.cat_fade = -1.0
        for _ in range(4):
            self.effects.spawn("sparkle", self.win.foot.x(), self.win.foot.y() - 60 * self.scale,
                               self.scale, 1)

    def _item_center(self, text: str) -> QPointF:
        geo = self.menu_obj.actionGeometry(self._acts[text])
        return QPointF(self.menu_rect.left() + geo.left() + 120, self.menu_rect.top() + geo.center().y())

    def _hide_menu(self) -> None:
        self.menu_img = None

    def _play(self) -> None:
        self.brain.play()
        self.brain.duration = 4.0

    def _pick_up(self) -> None:
        self.brain.begin_carry()
        self.brain.drain_events()
        self.carrying = True

    def _drop(self) -> None:
        self.carrying = False
        self.brain.release(260.0, -120.0, self.world())

    # ------------------------------------------------------------------ frame
    def step(self, t: float, dt: float) -> None:
        self.t = t
        while self.events and self.events[0][0] <= t:
            self.events.pop(0)[1]()
        for i, (t0, t1, start, end) in enumerate(self.moves):
            if t0 <= t <= t1 + 1 / FPS:
                if start is None:
                    start = QPointF(self.cursor)
                    self.moves[i] = (t0, t1, start, end)
                u = ease((t - t0) / max(1e-6, t1 - t0))
                self.cursor = start + (end - start) * u
        if self.picker is not None:
            for card in self.picker.cards:
                card.tick(1 / FPS)
                a = self._to_screen(card, card.rect().topLeft())
                b = self._to_screen(card, card.rect().bottomRight())
                inside = a.x() <= self.cursor.x() <= b.x() and a.y() <= self.cursor.y() <= b.y()
                if inside and any(abs(t - t0) < 1e-6 for t0, _p, _c in self.ripples):
                    self.picker._select(card.skin_id)
            if int(t * FPS) % 2 == 0:
                self._grab_picker()
        if self.carrying:
            off = self.win.carry_offset
            self.brain.carry_to(self.cursor.x() + off.x(), self.cursor.y() + off.y())
        self.brain.update(dt, self.world())
        s = self.scale
        f = self.brain.facing
        for kind, name in self.brain.drain_events():
            if kind != "particle":
                continue
            foot = self.win.foot
            if name == "zzz":
                x, y = foot.x() + f * 34 * s, foot.y() - 58 * s
            else:
                x, y = foot.x() + f * 14 * s, foot.y() - 98 * s
            self.effects.spawn(name, x, y, s, f)
        self.effects.update(dt)
        if self.cat_fade:
            self.cat_alpha = max(0.0, min(1.0, self.cat_alpha + self.cat_fade * dt / 0.45))

    def draw(self, img: QImage) -> None:
        W, H = self.W, self.H
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._wallpaper(p)
        self._desktop_icon(p)
        self._taskbar(p)
        if self.cat_alpha > 0 or self.effects.active:
            self._cat(p)
        if self.picker_pix is not None:
            r = self.picker_rect
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(10, 0, -1):
                p.setBrush(QColor(0, 0, 0, 10))
                p.drawRoundedRect(r.adjusted(-k, -k + 6, k, k + 6), 12 + k, 12 + k)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            p.drawPixmap(r, self.picker_pix, QRectF(self.picker_pix.rect()))
        if self.menu_img:
            pix, pos = self.menu_img
            p.setPen(Qt.PenStyle.NoPen)
            size = pix.deviceIndependentSize()
            for k in range(6, 0, -1):          # soft drop shadow
                p.setBrush(QColor(0, 0, 0, 14))
                p.drawRoundedRect(QRectF(pos.x() - k + 2, pos.y() - k + 5, size.width() + 2 * k,
                                         size.height() + 2 * k), 8 + k, 8 + k)
            p.drawPixmap(pos, pix)
            local = self.cursor - pos
            for act in self.menu_obj.actions():
                geo = self.menu_obj.actionGeometry(act)
                if not act.isSeparator() and geo.contains(local.toPoint()):
                    p.setBrush(QColor(255, 255, 255, 30))
                    p.drawRoundedRect(QRectF(geo).translated(pos).adjusted(4, 1, -4, -1), 4, 4)
        self._ripples(p)
        self._cursor(p)
        self._captions(p)
        self._title_cards(p)
        p.end()

    # ----------------------------------------------------------------- layers
    def _wallpaper(self, p: QPainter) -> None:
        g = QLinearGradient(0, 0, self.W, self.H)
        g.setColorAt(0.0, QColor(118, 154, 214))
        g.setColorAt(0.55, QColor(168, 140, 205))
        g.setColorAt(1.0, QColor(242, 170, 168))
        p.fillRect(0, 0, self.W, self.H, g)
        p.setOpacity(0.12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255))
        for cx, cy, r in ((0.82, 0.25, 0.22), (0.2, 0.75, 0.3), (0.6, 0.62, 0.12)):
            p.drawEllipse(QPointF(cx * self.W, cy * self.H), r * self.W, r * self.W)
        p.setOpacity(1.0)

    def _desktop_icon(self, p: QPainter) -> None:
        pass  # the app lives on the taskbar in this demo

    def _taskbar(self, p: QPainter) -> None:
        W, H = self.W, self.H
        p.fillRect(QRectF(0, H - TASKBAR, W, TASKBAR), QColor(32, 32, 40, 235))
        p.setPen(Qt.PenStyle.NoPen)
        colors = [QColor(80, 140, 255), QColor(255, 196, 70), QColor(90, 200, 120),
                  QColor(235, 90, 90), QColor(160, 110, 240)]
        n = len(colors)
        x0 = W / 2 - n * 22
        for i, c in enumerate(colors):
            p.setBrush(c)
            p.drawRoundedRect(QRectF(x0 + i * 44, H - TASKBAR + 10, 28, 28), 7, 7)
        pin = self.icon_pos
        hover = abs(self.cursor.x() - pin.x()) < 20 and abs(self.cursor.y() - pin.y()) < 20
        if hover:
            p.setBrush(QColor(255, 255, 255, 40))
            p.drawRoundedRect(QRectF(pin.x() - 20, pin.y() - 20, 40, 40), 6, 6)
        p.drawPixmap(QRectF(pin.x() - 15, pin.y() - 15, 30, 30), self.icon, QRectF(self.icon.rect()))
        if self.cat_alpha > 0.5:                       # "running" indicator under the pin
            p.setBrush(QColor(120, 180, 255))
            p.drawRoundedRect(QRectF(pin.x() - 7, self.H - 5, 14, 3), 1.5, 1.5)
        tray = self.tray_pos
        p.drawPixmap(QRectF(tray.x() - 11, tray.y() - 11, 22, 22), self.icon, QRectF(self.icon.rect()))
        self._text(p, "12:00", QPointF(W - 50, H - TASKBAR / 2 + 5), 13, QColor(235, 235, 240))

    def _cat(self, p: QPainter) -> None:
        b, win, s = self.brain, self.win, self.scale
        tl = win.top_left_for(b.x, b.y)
        p.save()
        p.translate(tl.x(), tl.y())
        p.setOpacity(self.cat_alpha)
        sheet, idx = b.anim.frame
        pix = self.lib.frame(sheet, idx, s, 1.0)
        rect = win.sprite_rect
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        if b.facing < 0:
            p.save()
            cx = rect.center().x()
            p.translate(cx, 0)
            p.scale(-1, 1)
            p.translate(-cx, 0)
            p.drawPixmap(rect.topLeft(), pix)
            p.restore()
        else:
            p.drawPixmap(rect.topLeft(), pix)
        if b.prop:
            prop = self.lib.prop(b.prop, round(0.6 * s, 3), 1.0)
            p.drawPixmap(QPointF(win.foot.x() + b.facing * 60 * s - prop.width() / 2,
                                 win.foot.y() - prop.height() + 2 * s), prop)
        p.setOpacity(1.0)
        self.effects.paint(p, self.lib, s, 1.0)
        p.restore()

    def _ripples(self, p: QPainter) -> None:
        alive = []
        for t0, pos, color in self.ripples:
            u = (self.t - t0) / 0.45
            if u >= 1:
                continue
            alive.append((t0, pos, color))
            c = QColor(color)
            c.setAlphaF(0.9 * (1 - u))
            p.setPen(QPen(c, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(pos, 6 + 22 * u, 6 + 22 * u)
        self.ripples = alive

    def _cursor(self, p: QPainter) -> None:
        if self.t < 0.6:
            return
        x, y = self.cursor.x(), self.cursor.y()
        k = 1.35
        path = QPainterPath(QPointF(x, y))
        for dx, dy in ((0, 17), (4.5, 13), (8, 20.5), (10.5, 19.5), (7, 12), (12.5, 12)):
            path.lineTo(x + dx * k, y + dy * k)
        path.closeSubpath()
        p.setPen(QPen(QColor(20, 20, 20), 1.6))
        p.setBrush(QColor(255, 255, 255))
        p.drawPath(path)

    def _captions(self, p: QPainter) -> None:
        for t0, t1, text in self.captions:
            if not (t0 <= self.t <= t1):
                continue
            a = min(1.0, (self.t - t0) / 0.3, (t1 - self.t) / 0.3)
            size = 30 if self.vertical else 26
            font = QFont("Segoe UI", 1)
            font.setPixelSize(size)
            font.setBold(True)
            p.setFont(font)
            maxw = self.W - 80
            rect = p.boundingRect(QRectF(0, 0, maxw, 400),
                                  Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text)
            box = QRectF((self.W - rect.width()) / 2 - 24, (self.H * 0.16 if self.vertical else 36),
                         rect.width() + 48, rect.height() + 26)
            p.setOpacity(a)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(28, 24, 40, 215))
            p.drawRoundedRect(box, 18, 18)
            p.setPen(QColor(255, 255, 255))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text)
            p.setOpacity(1.0)

    def _title_cards(self, p: QPainter) -> None:
        t = self.t
        if t < 1.6:
            a = 1.0 if t < 1.1 else 1 - (t - 1.1) / 0.5
            self._card(p, a, "Desktop Cat", "A pixel cat that lives on your Windows desktop")
        elif t > self.end_card:
            a = min(1.0, (t - self.end_card) / 0.5)
            self._card(p, a, "Desktop Cat", f"5 cats · free for Windows\n{REPO_URL}", lineup=True)

    def _card(self, p: QPainter, alpha: float, title: str, sub: str, lineup: bool = False) -> None:
        p.setOpacity(alpha * 0.82)
        p.fillRect(0, 0, self.W, self.H, QColor(24, 20, 36))
        p.setOpacity(alpha)
        if lineup:
            k = (0.55 if self.vertical else 0.8)
            ws = [pix.width() * k * 0.62 for pix in self.lineup]
            x = self.W / 2 - sum(ws) / 2
            for pix, w in zip(self.lineup, ws):
                tw, th = pix.width() * k, pix.height() * k
                p.drawPixmap(QRectF(x + w / 2 - tw / 2, self.H / 2 - th - 30, tw, th), pix,
                             QRectF(pix.rect()))
                x += w
        else:
            side = 150 if self.vertical else 120
            p.drawPixmap(QRectF(self.W / 2 - side / 2, self.H / 2 - side - 40, side, side), self.icon,
                         QRectF(self.icon.rect()))
        self._text(p, title, QPointF(self.W / 2, self.H / 2 + 20), 60 if self.vertical else 56,
                   QColor(255, 255, 255))
        font = QFont("Segoe UI", 1)
        font.setPixelSize(28 if self.vertical else 24)
        p.setFont(font)
        p.setPen(QColor(230, 220, 255))
        p.drawText(QRectF(40, self.H / 2 + 50, self.W - 80, 120),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, sub)
        p.setOpacity(1.0)

    @staticmethod
    def _text(p: QPainter, text: str, center: QPointF, size: int, color: QColor, shadow: bool = False) -> None:
        font = QFont("Segoe UI", 1)
        font.setPixelSize(size)
        font.setBold(True)
        p.setFont(font)
        rect = QRectF(center.x() - 400, center.y() - size, 800, size * 1.4)
        if shadow:
            p.setPen(QColor(0, 0, 0, 160))
            p.drawText(rect.translated(1, 1), Qt.AlignmentFlag.AlignCenter, text)
        p.setPen(color)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


def render(width: int, height: int, scale: float, out: Path, frames_dir: Path) -> None:
    demo = Demo(width, height, scale)
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)
    total = int(demo.duration * FPS)
    img = QImage(width, height, QImage.Format.Format_RGB32)
    for i in range(total):
        t = i / FPS
        demo.step(t, 1 / FPS)
        demo.draw(img)
        img.save(str(frames_dir / f"f{i:05d}.png"))
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                    "-i", str(frames_dir / "f%05d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-crf", "20", "-preset", "slow", "-movflags", "+faststart", str(out)], check=True)
    print(f"Wrote {out} ({total} frames)")


def make_gif(frames_dir: Path, out: Path, start: float, end: float) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    vf = "fps=12,scale=640:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                    "-start_number", str(int(start * FPS)), "-i", str(frames_dir / "f%05d.png"),
                    "-frames:v", str(int((end - start) * FPS)), "-vf", vf, str(out)], check=True)
    print(f"Wrote {out}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vertical", action="store_true", help="9:16 for TikTok/Reels/Shorts")
    ap.add_argument("--gif", action="store_true", help="also write docs/demo.gif")
    args = ap.parse_args()
    if shutil.which("ffmpeg") is None:
        print("ffmpeg not found on PATH", file=sys.stderr)
        return 1
    _app = QApplication([])  # noqa: F841
    frames = ROOT / "_work" / ("frames_v" if args.vertical else "frames")
    if args.vertical:
        render(720, 1280, 2.0, ROOT / "media" / "desktop-cat-demo-vertical.mp4", frames)
    else:
        render(1280, 720, 1.5, ROOT / "media" / "desktop-cat-demo.mp4", frames)
        if args.gif:
            make_gif(frames, ROOT / "docs" / "demo.gif", 2.0, 32.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
