"""Actions shared by the right-click menu and the system tray menu."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QActionGroup, QIcon, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from . import shortcuts, surroundings
from .settings import SIZE_CHOICES, SPEED_CHOICES, VOLUME_CHOICES

if TYPE_CHECKING:
    from .app import DesktopCat


class Controls:
    def __init__(self, cat: "DesktopCat") -> None:
        self.cat = cat
        s = cat.settings

        def act(text: str, slot, icon: str | None = None, checkable: bool = False,
                checked: bool = False) -> QAction:
            action = QAction(text, cat)
            if icon:
                action.setIcon(self._prop_icon(icon))
            if checkable:
                action.setCheckable(True)
                action.setChecked(checked)
                action.toggled.connect(slot)
            else:
                action.triggered.connect(lambda _checked=False: slot())
            return action

        self.pet = act("Pet", cat.pet, "heart")
        self.feed = act("Feed", cat.feed, "food_bowl")
        self.play = act("Play with yarn", cat.play, "sparkle")
        self.jump = act("Jump", cat.jump)
        self.climb_now = act("Climb a window", cat.climb)
        self.sit = act("Sit", cat.sit)
        self.sleep = act("Go to sleep", cat.toggle_sleep, "emote_sweat")
        self.chase = act("Follow cursor", cat.set_chase, checkable=True, checked=s.chase)
        self.wander = act("Wander around", cat.set_wander, checkable=True, checked=s.wander)
        self.climb = act("Climb windows by itself", cat.set_climb, checkable=True, checked=s.climb)
        self.fullscreen = act("Hide during full-screen apps", cat.set_hide_fullscreen, checkable=True,
                              checked=s.hide_fullscreen)
        self.startup = act("Start with Windows", cat.set_startup, checkable=True,
                           checked=shortcuts.starts_with_windows())
        self.updates = act("Tell me about new versions", cat.set_check_updates, checkable=True,
                           checked=s.check_updates)
        self.check_now = act("Check for a new version now", cat.check_for_updates)
        for action in (self.climb_now, self.climb, self.fullscreen, self.startup):
            action.setVisible(surroundings.WINDOWS)
        self.gravity = act("Stay on the taskbar (gravity)", cat.set_gravity, checkable=True,
                           checked=s.gravity)
        self.show_hide = act("Hide cat", cat.toggle_visible)
        self.reset = act("Bring cat back to screen", cat.reset_position)
        self.shortcut = act("Create shortcut (one-click on/off)", cat.create_shortcuts)
        self.shortcut.setVisible(sys.platform == "win32")   # Windows shortcuts only
        self.change_cat = act("Change cat…", cat.change_cat, "emote_meow")
        self.open_logs = act("Open log folder", cat.open_log_folder)
        self.quit = act("Exit", cat.quit)

        self.sound_on = act("Sound on", cat.set_sound, checkable=True, checked=s.sound)
        self.test_sound = act("Test sound (meow)", lambda: cat.sound.play("meow"))
        self.speed_group = self._choices(SPEED_CHOICES, s.speed, cat.set_speed)
        self.size_group = self._choices(SIZE_CHOICES, s.scale, cat.set_scale)
        self.volume_group = self._choices(VOLUME_CHOICES, s.volume, cat.set_volume, show_factor=False)
        if not cat.sound.available:
            self.sound_on.setEnabled(False)
            self.sound_on.setText("Sound (not available)")

    def _prop_icon(self, name: str) -> QIcon:
        path = self.cat.library.assets_dir / "props" / f"{name}.png"
        return QIcon(QPixmap(str(path)))

    def _choices(self, choices: dict[str, float], current: float, slot,
                 show_factor: bool = True) -> QActionGroup:
        group = QActionGroup(self.cat)
        group.setExclusive(True)
        closest = min(choices.values(), key=lambda v: abs(v - current))
        for label, value in choices.items():
            action = QAction(f"{label} ({value:g}x)" if show_factor else label, self.cat)
            action.setCheckable(True)
            action.setChecked(value == closest)
            action.triggered.connect(lambda _c=False, v=value: slot(v))
            group.addAction(action)
        return group

    def refresh(self) -> None:
        cat = self.cat
        self.sleep.setText("Wake up" if cat.brain.sleeping else "Go to sleep")
        self.show_hide.setText("Hide cat" if cat.settings.visible else "Show cat")
        awake = not cat.brain.sleeping
        for action in (self.jump, self.sit):
            action.setEnabled(awake)
        self.climb_now.setEnabled(cat.settings.climb and cat.settings.gravity)
        self.volume_group.setEnabled(cat.settings.sound and cat.sound.available)

    # -------------------------------------------------------------------- menus
    def _add_settings(self, menu: QMenu) -> None:
        menu.addAction(self.chase)
        menu.addAction(self.wander)
        menu.addAction(self.climb)
        menu.addAction(self.gravity)
        speed = menu.addMenu("Animation speed")
        speed.addActions(self.speed_group.actions())
        size = menu.addMenu("Cat size")
        size.addActions(self.size_group.actions())
        sound = menu.addMenu("Sound")
        sound.addAction(self.sound_on)
        volume = sound.addMenu("Volume")
        volume.addActions(self.volume_group.actions())
        sound.addAction(self.test_sound)
        more = menu.addMenu("More")
        more.addActions([self.startup, self.fullscreen, self.updates, self.check_now])

    def context_menu(self) -> QMenu:
        menu = QMenu()
        menu.addActions([self.pet, self.feed, self.play, self.jump, self.climb_now, self.sit, self.sleep])
        menu.addSeparator()
        menu.addAction(self.change_cat)
        self._add_settings(menu)
        menu.addSeparator()
        menu.addAction(self.shortcut)
        menu.addAction(self.show_hide)
        menu.addAction(self.quit)
        menu.aboutToShow.connect(self.refresh)
        return menu

    def tray_menu(self) -> QMenu:
        menu = QMenu()
        menu.addAction(self.show_hide)
        menu.addAction(self.sleep)
        menu.addActions([self.pet, self.feed, self.play])
        menu.addSeparator()
        menu.addAction(self.change_cat)
        self._add_settings(menu)
        menu.addSeparator()
        menu.addAction(self.shortcut)
        menu.addAction(self.reset)
        menu.addAction(self.open_logs)
        menu.addAction(self.quit)
        menu.aboutToShow.connect(self.refresh)
        return menu


def create_tray(cat: "DesktopCat", controls: Controls, icon: QIcon) -> QSystemTrayIcon | None:
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return None
    tray = QSystemTrayIcon(icon, cat)
    tray.setToolTip("Desktop Cat")
    tray.setContextMenu(controls.tray_menu())

    def on_activated(reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            cat.toggle_visible()

    tray.activated.connect(on_activated)
    tray.show()
    return tray
