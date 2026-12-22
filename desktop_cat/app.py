"""Application controller: wires the brain, window, tray, sound and settings."""

from __future__ import annotations

import getpass
import logging
import math
import sys
import time
from pathlib import Path

from PySide6.QtCore import QDir, QLockFile, QObject, QPoint, QPointF, QRect, QTimer, QUrl
from PySide6.QtGui import QCursor, QDesktopServices, QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QInputDialog, QLineEdit, QMessageBox, QSystemTrayIcon

from . import APP_DISPLAY_NAME, APP_NAME, __version__, surroundings
from .behavior import AIRBORNE, CatBrain, Ledge, World
from .cat_window import CatWindow
from .effects import Effects
from .friendship import MAX_NAME, clean_name
from .menus import Controls, create_tray
from .paths import assets_dir, log_dir, settings_file
from .personality import personality_of
from .picker import available_skins, pick_cat
from .settings import Settings
from .shortcuts import create_shortcuts, set_start_with_windows
from .sound import SoundPlayer
from .sprites import AssetError, SpriteLibrary
from .updates import DAY, DOWNLOAD_PAGE, UpdateChecker

log = logging.getLogger(__name__)

FAST_TICK_MS = 33     # moving, falling, effects: ~30 fps
SLOW_TICK_MS = 100    # sitting still: frames change at most every ~0.2 s
SLEEP_TICK_MS = 80     # drifting Zzz are slow; no need to redraw more often
HIDDEN_TICK_MS = 1000  # stepped aside for a full-screen app
MOVING_STATES = {"walk", "run", "jump", "fall", "carry", "leap"}
NIGHT = (23, 6)        # sleepy hours


def _distance_to_rect(rect: QRect, pt: QPoint) -> int:
    dx = max(rect.left() - pt.x(), 0, pt.x() - rect.right())
    dy = max(rect.top() - pt.y(), 0, pt.y() - rect.bottom())
    return dx * dx + dy * dy


class DesktopCat(QObject):
    def __init__(self, qapp: QApplication, library: SpriteLibrary, settings: Settings,
                 settings_path: Path) -> None:
        super().__init__()
        self.qapp = qapp
        self.library = library
        self.settings = settings
        self.settings_path = settings_path
        self.brain = CatBrain(personality=personality_of(library.skin))
        self.effects = Effects()
        self.sound = SoundPlayer(settings.sound, settings.volume)
        self.window = CatWindow(library, self.effects)
        self.window.set_scale(settings.scale)

        self.window.clicked.connect(self.pet)
        self.window.drag_started.connect(self._on_drag_started)
        self.window.drag_moved.connect(self._on_drag_moved)
        self.window.drag_finished.connect(self._on_drag_finished)
        self.window.menu_requested.connect(self._show_context_menu)

        self._breeds = {s["id"]: s["name"] for s in available_skins(assets_dir())}
        self._focus_until = 0.0           # clock time, so it also counts while the computer sleeps
        self._focus_minutes = 0
        self._focus_timer = QTimer(self)
        self._focus_timer.setInterval(1000)
        self._focus_timer.timeout.connect(self._check_focus)

        self.controls = Controls(self)
        self.context_menu = self.controls.context_menu()
        self.tray = create_tray(self, self.controls, QIcon(str(library.icon_path())))
        if self.tray is None:
            log.warning("System tray not available; use the right-click menu on the cat")
        self._know_the_cat()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._topmost_timer = QTimer(self)
        self._topmost_timer.setInterval(5000)
        self._topmost_timer.timeout.connect(self._keep_on_top)
        self._last_tick = time.monotonic()
        self._last_render_key: tuple | None = None
        self._menu_open = False
        self._error_count = 0
        self._ledges: tuple[Ledge, ...] = ()
        self._ledges_at = -1e9
        self._looked_at = -1e9
        self._away: float | None = None
        self._night = False
        self._fullscreen_seen = 0
        self._stepped_aside = False       # hidden because of a full-screen app

        self._updates = UpdateChecker(self)
        self._updates.found.connect(self._on_update_found)
        self._updates.up_to_date.connect(lambda: self._on_no_update(True))
        self._updates.failed.connect(lambda: self._on_no_update(False))
        self._asked_for_update = False
        self._new_version = ""
        self._update_timer = QTimer(self)
        self._update_timer.setInterval(3600 * 1000)
        self._update_timer.timeout.connect(self._daily_update_check)
        if self.tray is not None:
            self.tray.messageClicked.connect(self._on_message_clicked)

        QGuiApplication.instance().screenRemoved.connect(lambda _s: self._clamp_to_screens())

    # ---------------------------------------------------------------- lifecycle
    def start(self) -> None:
        self._initial_position()
        if self.settings.visible:
            self._show()
        self._update_timer.start()
        log.info("Desktop Cat %s started", __version__)

    def _initial_position(self) -> None:
        s = self.settings
        if s.pos_x is not None and s.pos_y is not None:
            if QGuiApplication.screenAt(QPoint(round(s.pos_x), round(s.pos_y) - 5)) is not None:
                self.brain.place(s.pos_x, s.pos_y)
                return
        self.reset_position()

    def _show(self) -> None:
        self._last_tick = time.monotonic()
        self._last_render_key = None
        self._render()
        self.window.show()
        self.window.reassert_topmost()
        self._timer.start(FAST_TICK_MS)
        self._topmost_timer.start()

    def _hide(self) -> None:
        self._stepped_aside = False
        self.window.hide()
        self._timer.stop()
        self._topmost_timer.stop()
        self.effects.clear()

    def shutdown(self) -> None:
        self._timer.stop()
        self._focus_timer.stop()
        self._update_timer.stop()
        self._save()
        self.sound.shutdown()
        if self.tray is not None:
            self.tray.hide()

    def _save(self) -> None:
        if self.brain.state not in AIRBORNE:
            self.settings.pos_x, self.settings.pos_y = self.brain.x, self.brain.y
        self.settings.save(self.settings_path)

    # ------------------------------------------------------------------- world
    def _screen_for(self, x: float, y: float):
        pt = QPoint(round(x), round(y) - 5)
        screen = QGuiApplication.screenAt(pt)
        if screen is None:
            screens = QGuiApplication.screens()
            if not screens:
                return None
            screen = min(screens, key=lambda sc: _distance_to_rect(sc.availableGeometry(), pt))
        return screen

    def _world(self) -> World:
        s = self.settings
        if self.brain.state == "carry":
            cur = QCursor.pos()
            screen = self._screen_for(cur.x(), cur.y())
        else:
            screen = self._screen_for(self.brain.x, self.brain.y)
        geo = screen.availableGeometry() if screen is not None else QRect(0, 0, 1280, 720)
        cur = QCursor.pos()
        cursor = (float(cur.x()), float(cur.y()))
        return World(ledges=self._window_edges(), climb=s.climb, away=self._away, night=self._night,
                     left=geo.left(), top=geo.top(), right=geo.left() + geo.width(),
                     floor=geo.top() + geo.height(), cursor=cursor, chase=s.chase,
                     wander=s.wander, gravity=s.gravity, speed=s.speed, scale=s.scale)

    # ------------------------------------------------------------ surroundings
    def _window_edges(self) -> tuple[Ledge, ...]:
        """Window edges the cat can use.  Looked up often only while it matters."""
        s = self.settings
        if not (surroundings.WINDOWS and s.climb and s.gravity):
            return ()
        now = time.monotonic()
        needed = (self.brain.perch is not None or self.brain.state in ("fall", "leap", "carry")
                  or self.brain.plan is not None)
        if now - self._ledges_at >= (0.03 if needed else 1.0):
            self._ledges_at = now
            self._ledges = tuple(self._to_ledges(surroundings.list_windows()))
        return self._ledges

    @staticmethod
    def _to_ledges(windows: list[surroundings.Box]) -> list[Ledge]:
        """Physical window pixels -> the logical pixels the cat lives in, per screen."""
        ledges = []
        screens = [(sc.geometry(), sc.devicePixelRatio()) for sc in QGuiApplication.screens()]
        for win, left, right in surroundings.open_stretches(windows, 100):
            for geo, dpr in screens:
                x0, y0 = geo.left(), geo.top()             # the same in both systems
                a, b = max(left, x0), min(right, x0 + geo.width() * dpr)
                if a < b and y0 <= win.top < y0 + geo.height() * dpr:
                    ledges.append(Ledge(win.id, x0 + (a - x0) / dpr, x0 + (b - x0) / dpr,
                                        y0 + (win.top - y0) / dpr, x0 + (win.left - x0) / dpr,
                                        (win.right - win.left) / dpr))
        return ledges

    def _look_around(self) -> None:
        """Once a second: is anybody there, is it night, is a film running?"""
        now = time.monotonic()
        if now - self._looked_at < 1.0:
            return
        self._looked_at = now
        self._away = surroundings.idle_seconds()
        hour = time.localtime().tm_hour
        self._night = hour >= NIGHT[0] or hour < NIGHT[1]
        box = surroundings.fullscreen_box() if self.settings.hide_fullscreen else None
        if box is not None and not self.window.dragging:
            screen = self._screen_for(self.brain.x, self.brain.y)
            geo = screen.geometry() if screen is not None else QRect()
            mine = box.left <= geo.left() < box.right and box.top <= geo.top() < box.bottom
            self._fullscreen_seen = self._fullscreen_seen + 1 if mine else 0
        else:
            self._fullscreen_seen = 0
        if self._fullscreen_seen >= 2 and not self._stepped_aside:
            log.info("Stepping aside for a full-screen app")
            self._stepped_aside = True
            self.effects.clear()
            self.window.hide()
        elif self._stepped_aside and self._fullscreen_seen == 0:
            log.info("Full-screen app is gone: back again")
            self._stepped_aside = False
            self._last_render_key = None
            self._render()
            self.window.show()
            self.window.reassert_topmost()

    def _clamp_to_screens(self) -> None:
        self.brain.update(0.0, self._world())
        self._render()

    # -------------------------------------------------------------------- loop
    def _tick(self) -> None:
        try:
            now = time.monotonic()
            dt = now - self._last_tick
            self._last_tick = now
            self._look_around()
            if self._stepped_aside:
                self._timer.setInterval(HIDDEN_TICK_MS)
                return
            self.brain.update(dt, self._world())
            self._handle_events()
            self.effects.update(dt)
            self._render()
            busy = self.brain.state in MOVING_STATES or self.brain.riding > 0 or self.effects.active or self.window.dragging
            if self.brain.sleeping and self.brain.riding <= 0 and not self.window.dragging:
                self._timer.setInterval(SLEEP_TICK_MS)
            else:
                self._timer.setInterval(FAST_TICK_MS if busy else SLOW_TICK_MS)
            self._error_count = 0
        except Exception:
            self._error_count += 1
            if self._error_count <= 3 or self._error_count % 300 == 0:
                log.exception("Error in animation loop (#%d)", self._error_count)
            if self._error_count > 3:
                self._new_brain()             # start afresh
                self.reset_position()

    def _handle_events(self) -> None:
        s = self.settings.scale
        w = self.window
        facing = self.brain.facing
        head = w.foot.y() - self.library.height(*self.brain.anim.frame) * s     # top of the ears
        for kind, name in self.brain.drain_events():
            if kind == "sound":
                self.sound.play(name)
            elif kind == "particle" and self.window.isVisible():
                if name == "zzz":
                    x, y = w.foot.x() + facing * 34 * s, head + 6 * s
                elif name == "alert":
                    x, y = w.foot.x() + facing * 20 * s, head + 8 * s
                else:
                    x, y = w.foot.x() + facing * 20 * s, head - 4 * s
                self.effects.spawn(name, x, y, s, facing)

    def _render(self) -> None:
        w = self.window
        brain = self.brain
        dpr = w.devicePixelRatioF()
        scale = self.settings.scale
        sheet, index = brain.anim.frame
        flip = brain.facing < 0
        key = (sheet, index, flip, brain.prop, scale, dpr)
        if key != self._last_render_key or self.effects.active:
            sprite = self.library.frame(sheet, index, scale, dpr)
            prop_pix, prop_pos = None, QPointF()
            if brain.prop:
                prop_pix = self.library.prop(brain.prop, round(0.6 * scale, 3), dpr)
                if prop_pix is not None:
                    pw = prop_pix.width() / prop_pix.devicePixelRatio()
                    ph = prop_pix.height() / prop_pix.devicePixelRatio()
                    prop_pos = QPointF(w.foot.x() + brain.facing * 60 * scale - pw / 2,
                                       w.foot.y() - ph + 2 * scale)
            w.set_content(sprite, flip, prop_pix, prop_pos)
            self._last_render_key = key
        top_left = w.top_left_for(brain.x, brain.y)
        if top_left != w.pos():
            w.move(top_left)

    def _keep_on_top(self) -> None:
        if not self._menu_open and not self._stepped_aside:
            self.window.reassert_topmost()

    # ------------------------------------------------------------------- mouse
    def _on_drag_started(self, pos: QPointF) -> None:
        self.brain.begin_carry()
        self._handle_events()
        self._on_drag_moved(pos)

    def _on_drag_moved(self, pos: QPointF) -> None:
        off = self.window.carry_offset
        self.brain.carry_to(pos.x() + off.x(), pos.y() + off.y())
        self._render()

    def _on_drag_finished(self, vx: float, vy: float) -> None:
        self.brain.release(vx, vy, self._world())
        self._last_tick = time.monotonic()
        self._timer.start(FAST_TICK_MS)
        self._save()

    def _show_context_menu(self, pos: QPoint) -> None:
        self._menu_open = True
        try:
            self.context_menu.exec(pos)
        finally:
            self._menu_open = False

    # ---------------------------------------------------------------- commands
    def _command(self, fn) -> None:
        log.debug("command %s", fn.__name__)
        if not self.settings.visible:
            self.toggle_visible()
        fn()
        self._handle_events()
        self._render()
        self._timer.start(FAST_TICK_MS)

    def pet(self) -> None:
        self._command(self.brain.pet)
        self._befriend("pet", "happy")

    def feed(self) -> None:
        self._command(self.brain.feed)
        self._befriend("feed", "eat")

    def play(self) -> None:
        self._command(self.brain.play)
        self._befriend("play", "play")

    def jump(self) -> None:
        self._command(self.brain.jump)

    def climb(self) -> None:
        self._command(self.brain.climb)

    def sit(self) -> None:
        self._command(self.brain.sit)

    def toggle_sleep(self) -> None:
        self._command(self.brain.toggle_sleep)

    def set_mode(self, mode: str) -> None:
        """ "walk", "stay" or "follow"."""
        self.settings.mode = mode
        self._command({"walk": self.brain.stroll, "stay": self.brain.stay}.get(mode, lambda: None))
        self._save()

    # ---------------------------------------------------- name and friendship
    @property
    def cat_name(self) -> str:
        return self.settings.friend.name or self._breeds.get(self.library.skin, "Your cat")

    def _know_the_cat(self) -> None:
        self.brain.affection = self.settings.friend.affection
        if self.tray is not None:
            self.tray.setToolTip(f"{self.cat_name} – Desktop Cat")

    def _befriend(self, what: str, state: str) -> None:
        """Counts unless the cat did not want to (a sleeping cat wakes up first)."""
        if self.brain.state not in (state, "wake"):
            return
        friend = self.settings.friend
        if friend.add(what, time.strftime("%Y-%m-%d")):
            self._know_the_cat()
            for kind in ("heart", "sparkle", "heart"):
                self.brain.events.append(("particle", kind))
            self._handle_events()
            self.notify(APP_DISPLAY_NAME, f"You and {self.cat_name} are now {friend.title.lower()}!")
        self._save()

    def rename(self) -> None:
        self._menu_open = True
        try:
            text, ok = QInputDialog.getText(None, APP_DISPLAY_NAME, "What is your cat's name?",
                                            QLineEdit.EchoMode.Normal, self.settings.friend.name)
        finally:
            self._menu_open = False
        if ok:
            self.settings.friend.name = clean_name(text)
            self._know_the_cat()
            self._save()

    # ------------------------------------------------------------ focus timer
    @property
    def focus_minutes_left(self) -> int:
        return max(0, math.ceil((self._focus_until - time.time()) / 60)) if self._focus_timer.isActive() else 0

    def start_focus(self, minutes: int) -> None:
        """The cat naps while you work and wakes you for a break."""
        self._focus_minutes = minutes
        self._focus_until = time.time() + minutes * 60
        self._focus_timer.start()
        self._command(self.brain.start_focus)

    def stop_focus(self) -> None:
        self._focus_timer.stop()
        self._command(lambda: self.brain.stop_focus(greet=False))

    def _check_focus(self) -> None:
        if time.time() < self._focus_until:
            return
        self._focus_timer.stop()
        if self.settings.visible:
            self._command(self.brain.stop_focus)
        else:                              # you hid the cat: leave it hidden
            self.brain.stop_focus()
        self.notify(APP_DISPLAY_NAME, f"Break time! {self.cat_name} napped next to you for {self._focus_minutes} minutes.\n"
                                      "Stretch like a cat and drink some water.")
        self._befriend("focus", self.brain.state)

    def set_climb(self, on: bool) -> None:
        self.settings.climb = bool(on)
        self._save()

    def set_hide_fullscreen(self, on: bool) -> None:
        self.settings.hide_fullscreen = bool(on)
        self._save()

    def set_startup(self, on: bool) -> None:
        try:
            set_start_with_windows(bool(on))
        except Exception as exc:
            log.exception("Could not change start-up")
            action = self.controls.startup
            action.blockSignals(True)
            action.setChecked(not on)
            action.blockSignals(False)
            self.notify(APP_DISPLAY_NAME, f"Could not change the start-up setting:\n{exc}", error=True)

    def set_gravity(self, on: bool) -> None:
        self.settings.gravity = bool(on)
        self._save()

    def set_speed(self, value: float) -> None:
        self.settings.speed = value
        self._save()

    def set_scale(self, value: float) -> None:
        self.settings.scale = value
        self.library.clear_cache()
        self.effects.clear()
        self.window.set_scale(value)
        self._last_render_key = None
        self._clamp_to_screens()
        self._save()

    def set_sound(self, on: bool) -> None:
        self.settings.sound = self.sound.enabled = bool(on)
        self._save()

    def set_volume(self, value: float) -> None:
        self.settings.volume = self.sound.volume = value
        self._save()

    def toggle_visible(self) -> None:
        self.settings.visible = not self.settings.visible
        if self.settings.visible:
            self._show()
        else:
            self._hide()
        self._save()

    def _new_brain(self) -> None:
        self.brain = CatBrain(personality=self.brain.personality)
        self.brain.affection = self.settings.friend.affection
        self.brain.focusing = self._focus_timer.isActive()

    def reset_position(self) -> None:
        screen = QGuiApplication.primaryScreen()
        geo = screen.availableGeometry() if screen is not None else QRect(0, 0, 1280, 720)
        if self.brain.busy:
            self._new_brain()
        self.brain.place(geo.left() + geo.width() - 220 * self.settings.scale, geo.top() + geo.height())
        if self.window.isVisible():
            self._render()

    def change_cat(self) -> None:
        skins = with_names(available_skins(assets_dir()), self.settings)
        self._menu_open = True
        try:
            choice = pick_cat(assets_dir(), skins, self.settings.skin, self.settings.ask_skin,
                              QIcon(str(self.library.icon_path())))
        finally:
            self._menu_open = False
        if choice is None:
            return
        skin, dont_ask = choice
        self.settings.ask_skin = not dont_ask
        if skin != self.library.skin:
            self.set_skin(skin)
        self._save()

    def set_skin(self, skin: str) -> None:
        try:
            library = SpriteLibrary(assets_dir(), skin)
        except AssetError as exc:
            log.error("Cannot switch to cat %r: %s", skin, exc)
            self.notify(APP_DISPLAY_NAME, f"Could not load that cat:\n{exc}", error=True)
            return
        self.library = library
        self.window.library = library
        self.window.set_scale(self.settings.scale)
        self.settings.skin = skin
        self.brain.personality = personality_of(skin)
        self.brain.pets_in_a_row = 0
        self._know_the_cat()
        self.effects.clear()
        self._last_render_key = None
        self._clamp_to_screens()
        self.brain.pet()            # say hello
        self._handle_events()
        log.info("Switched to cat %s", skin)

    def notify(self, title: str, text: str, error: bool = False) -> None:
        if "Click here" not in text:
            self._new_version = ""         # a click on this message must not open the browser
        if self.tray is not None and self.tray.supportsMessages():
            icon = QSystemTrayIcon.MessageIcon.Warning if error else QSystemTrayIcon.MessageIcon.Information
            self.tray.showMessage(title, text, icon, 9000)
        elif error:
            QMessageBox.warning(None, title, text)
        else:
            QMessageBox.information(None, title, text)

    # ----------------------------------------------------------------- updates
    def set_check_updates(self, on: bool) -> None:
        self.settings.check_updates = bool(on)
        self._save()

    def _daily_update_check(self) -> None:
        s = self.settings
        if s.check_updates and not 0 <= time.time() - s.last_update_check < DAY:
            s.last_update_check = time.time()
            self._save()
            self._updates.check()

    def check_for_updates(self) -> None:
        self._asked_for_update = True
        self._updates.check()

    def _on_update_found(self, version: str) -> None:
        asked, self._asked_for_update = self._asked_for_update, False
        if asked or version != self.settings.announced_version:       # mention each one once
            self.settings.announced_version = version
            self._save()
            self._new_version = version
            self.notify(APP_DISPLAY_NAME, f"Version {version} is out! Click here to open the download page.")

    def _on_no_update(self, reached: bool) -> None:
        if self._asked_for_update:
            self._asked_for_update = False
            self.notify(APP_DISPLAY_NAME, f"You have the newest version ({__version__})." if reached
                        else "Could not reach GitHub to check for a new version.")

    def _on_message_clicked(self) -> None:
        if self._new_version:
            QDesktopServices.openUrl(QUrl(DOWNLOAD_PAGE))

    def create_shortcuts(self) -> None:
        try:
            create_shortcuts()
        except Exception as exc:
            log.exception("Could not create shortcuts")
            self.notify(APP_DISPLAY_NAME, f"Could not create the shortcut:\n{exc}", error=True)
            return
        self.notify(APP_DISPLAY_NAME,
                    "Shortcut added to your Desktop and Start menu.\n"
                    "Right-click it → Pin to taskbar: then one click turns the cat on or off.")

    def open_log_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(log_dir())))

    def quit(self) -> None:
        log.info("Exit requested")
        self.qapp.quit()


def with_names(skins: list[dict], settings: Settings) -> list[dict]:
    """The cats as you named them."""
    return [{**s, "name": settings.friends[s["id"]].name or s["name"]} if s["id"] in settings.friends else s
            for s in skins]


def _server_name() -> str:
    try:
        user = getpass.getuser()
    except Exception:
        user = "user"
    return f"{APP_NAME}-{''.join(c for c in user if c.isalnum()) or 'user'}"


def _ask_running_instance_to_quit() -> bool:
    """On/off switch: starting the app again turns the running cat off."""
    sock = QLocalSocket()
    sock.connectToServer(_server_name())
    if not sock.waitForConnected(1000):
        return False
    sock.write(b"quit\n")
    sock.flush()
    sock.waitForBytesWritten(1000)
    sock.disconnectFromServer()
    return True


def _listen_for_quit(on_quit, parent: QObject) -> QLocalServer:
    server = QLocalServer(parent)
    QLocalServer.removeServer(_server_name())  # clean up after a crash
    if not server.listen(_server_name()):
        log.warning("Could not start the on/off listener: %s", server.errorString())

    def on_connection() -> None:
        conn = server.nextPendingConnection()
        if conn is None:
            return

        def on_ready() -> None:
            if b"quit" in bytes(conn.readAll()):
                log.info("Turned off by starting the app again")
                on_quit()

        conn.readyRead.connect(on_ready)

    server.newConnection.connect(on_connection)
    return server


def _set_windows_app_id() -> None:
    """Give the process its own taskbar/tray identity instead of python.exe's."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{APP_NAME}.App")
        except Exception:
            log.debug("Could not set AppUserModelID", exc_info=True)


def run(argv: list[str]) -> int:
    _set_windows_app_id()
    QApplication.setApplicationName(APP_NAME)
    QApplication.setApplicationDisplayName(APP_DISPLAY_NAME)
    QApplication.setApplicationVersion(__version__)
    qapp = QApplication(argv)
    qapp.setQuitOnLastWindowClosed(False)  # hiding the cat must not quit

    lock = QLockFile(QDir.temp().absoluteFilePath(f"{APP_NAME}.lock"))
    if not lock.tryLock(100):
        if "--startup" in argv:            # started with Windows while already on: leave it on
            return 0
        if _ask_running_instance_to_quit():
            log.info("Already running: asked it to turn off")
        else:
            log.info("Another instance is already running")
            QMessageBox.information(None, APP_DISPLAY_NAME,
                                    "Desktop Cat is already running.\nLook for the cat icon in the system tray.")
        return 0

    path = settings_file()
    settings = Settings.load(path)
    if "--reset" in argv:
        settings = Settings()
    settings.visible = True  # turning the app on always shows the cat
    icon = QIcon(str(assets_dir() / "icons" / "cat.png"))
    qapp.setWindowIcon(icon)

    holder: dict[str, DesktopCat] = {}

    def turn_off() -> None:  # a second launch turns us off, even while picking
        if "cat" in holder:
            holder["cat"].quit()
        else:
            for w in QApplication.topLevelWidgets():
                if w.isVisible():
                    w.close()
            qapp.quit()

    server = _listen_for_quit(turn_off, qapp)
    try:
        skins = available_skins(assets_dir())
        ids = [s["id"] for s in skins]
        if settings.skin not in ids and ids:
            settings.skin = ids[0]
        ask = settings.ask_skin and "--startup" not in argv      # no questions at log-in
        if len(skins) > 1 and (ask or "--choose" in argv):
            choice = pick_cat(assets_dir(), with_names(skins, settings), settings.skin, settings.ask_skin, icon)
            if choice is None:
                log.info("Cat picker cancelled")
                server.close()
                lock.unlock()
                return 0
            settings.skin, dont_ask = choice
            settings.ask_skin = not dont_ask
            settings.save(path)
        try:
            library = SpriteLibrary(assets_dir(), settings.skin)
        except AssetError as exc:
            log.critical("%s", exc)
            QMessageBox.critical(None, APP_DISPLAY_NAME, f"Could not load the cat sprites:\n\n{exc}")
            server.close()
            lock.unlock()
            return 1
        cat = DesktopCat(qapp, library, settings, path)
        holder["cat"] = cat
        cat.start()
        QTimer.singleShot(20000, cat._daily_update_check)
        if not settings.welcomed and cat.tray is not None:
            if sys.platform == "win32":
                tip = ("Your cat is on! Open Desktop Cat again to turn it off.\n"
                       "Tip: right-click the cat → Create shortcut, then pin it to the "
                       "taskbar for a one-click on/off button.")
            else:
                tip = ("Your cat is on! Right-click it for options, or use the cat icon "
                       "in the menu bar to hide it or quit.")
            cat.notify(APP_DISPLAY_NAME, tip)
            settings.welcomed = True
            settings.save(path)
    except Exception:
        server.close()
        lock.unlock()
        raise
    try:
        return qapp.exec()
    finally:
        cat.shutdown()
        server.close()
        lock.unlock()
        log.info("Desktop Cat stopped")
