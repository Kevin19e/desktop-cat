"""Asset, settings, sound and Qt smoke tests (runs headless)."""

import io
import json
import os
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from desktop_cat.animation import SPECS  # noqa: E402
from desktop_cat.paths import assets_dir  # noqa: E402
from desktop_cat.settings import Settings  # noqa: E402
from desktop_cat.sound import GENERATORS, render_wav  # noqa: E402

ASSETS = assets_dir()


def png_size(path: Path) -> tuple[int, int]:
    with open(path, "rb") as fh:
        head = fh.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", path
    return struct.unpack(">II", head[16:24])


SKINS = json.loads((ASSETS / "cats" / "skins.json").read_text(encoding="utf-8"))


class AssetTests(unittest.TestCase):
    def manifests(self):
        for skin in SKINS:
            folder = ASSETS / "cats" / skin["id"]
            yield folder, json.loads((folder / "manifest.json").read_text(encoding="utf-8"))

    def test_five_cats(self):
        self.assertEqual([s["id"] for s in SKINS], ["tabby", "orange", "tuxedo", "siamese", "fluffy"])

    def test_every_frame_exists_with_same_size(self):
        for folder, manifest in self.manifests():
            size = tuple(manifest["frame_size"])
            for info in manifest["animations"].values():
                for fn in info["frames"]:
                    self.assertEqual(png_size(folder / fn), size, f"{folder.name}/{fn}")

    def test_required_animations_present(self):
        for folder, manifest in self.manifests():
            for name in ("idle", "walk", "run", "sleep", "sit", "jump", "play", "carry",
                         "wake", "happy", "follow", "look_around"):
                self.assertIn(name, manifest["animations"], folder.name)

    def test_specs_reference_existing_frames(self):
        for folder, manifest in self.manifests():
            anims = manifest["animations"]
            for name, spec in SPECS.items():
                self.assertLess(max(spec.frames), len(anims[spec.sheet]["frames"]), f"{folder.name}:{name}")

    def test_props_and_icons(self):
        for name in ("food_bowl", "heart", "sparkle", "fish"):
            self.assertTrue((ASSETS / "props" / f"{name}.png").exists(), name)
        self.assertTrue((ASSETS / "icons" / "cat.ico").exists())


class SettingsTests(unittest.TestCase):
    def test_roundtrip_and_sanitize(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "settings.json"
            s = Settings(chase=True, speed=1.5, scale=2.0, pos_x=10.0, pos_y=20.0)
            s.save(path)
            self.assertEqual(Settings.load(path), s)
            path.write_text(json.dumps({"speed": "fast", "scale": 99, "chase": "yes"}), encoding="utf-8")
            loaded = Settings.load(path)
            self.assertEqual(loaded.speed, 1.0)
            self.assertEqual(loaded.scale, 3.0)
            self.assertFalse(loaded.chase)

    def test_corrupt_file_gives_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "settings.json"
            path.write_text("{not json", encoding="utf-8")
            self.assertEqual(Settings.load(path), Settings())


class DamagedSettingsTests(unittest.TestCase):
    def test_impossible_numbers_are_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "s.json"
            path.write_text('{"pos_x": NaN, "pos_y": 1e999, "speed": NaN, "last_update_check": -Infinity}')
            s = Settings.load(path)
        self.assertEqual((s.pos_x, s.pos_y, s.speed, s.last_update_check), (None, None, 1.0, 0.0))


class SoundTests(unittest.TestCase):
    def test_all_sounds_render_valid_wav(self):
        for name in GENERATORS:
            data = render_wav(name, 0.5)
            with wave.open(io.BytesIO(data)) as w:
                self.assertEqual(w.getframerate(), 22050)
                self.assertGreater(w.getnframes(), 1000, name)

    @unittest.skipUnless(sys.platform in ("win32", "darwin"), "Windows and macOS always have a player")
    def test_player_found_on_windows_and_mac(self):
        from desktop_cat.sound import SoundPlayer
        player = SoundPlayer(enabled=False)
        self.assertTrue(player.available)
        self.assertEqual(player.backend == "winsound", sys.platform == "win32")

    def test_command_line_players_get_a_wav_file(self):
        from desktop_cat.sound import SoundPlayer
        player = SoundPlayer(enabled=False)
        path = player._wav_file(("hop", 0.5), render_wav("hop", 0.5))
        with wave.open(str(path)) as w:
            self.assertEqual(w.getframerate(), 22050)


class PlatformTests(unittest.TestCase):
    def test_settings_live_in_the_usual_place(self):
        from desktop_cat.paths import user_data_dir
        folder = str(user_data_dir())
        expected = {"win32": "DesktopCat", "darwin": "Library/Application Support/DesktopCat"}
        self.assertTrue(folder.replace("\\", "/").endswith(expected.get(sys.platform, ".config/DesktopCat")), folder)


@unittest.skipUnless(os.name == "nt", "Windows only")
class ShortcutTests(unittest.TestCase):
    def test_shortcut_points_at_the_app_with_logo(self):
        import subprocess
        from desktop_cat.shortcuts import create_shortcuts
        with tempfile.TemporaryDirectory() as d:
            lnk = create_shortcuts([Path(d)])[0]
            self.assertTrue(lnk.exists())
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "$l=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);"
                 "$l.TargetPath; $l.Arguments; $l.IconLocation"],
                capture_output=True, text=True, env=dict(os.environ, LNK=str(lnk))).stdout
            self.assertIn("python", out.lower())
            self.assertIn("main.py", out)
            self.assertIn("cat.ico", out)


class QtSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.qapp = QApplication.instance() or QApplication([])

    def test_app_runs_every_behaviour(self):
        from desktop_cat.app import DesktopCat
        from desktop_cat.sprites import SpriteLibrary

        with tempfile.TemporaryDirectory() as d:
            settings = Settings(sound=False, climb=False)      # real windows would interfere
            cat = DesktopCat(self.qapp, SpriteLibrary(ASSETS), settings, Path(d) / "s.json")
            cat.start()
            for action in (cat.pet, cat.feed, cat.play, cat.jump, cat.sit, cat.toggle_sleep, cat.toggle_sleep):
                action()
                for _ in range(20):
                    cat._tick()
            for scale in (0.75, 2.0, 1.0):
                cat.set_scale(scale)
                cat._tick()
            cat.set_mode("follow")
            for _ in range(30):
                cat._tick()
            # drag across the screen and drop
            from PySide6.QtCore import QPointF
            cat._on_drag_started(QPointF(300, 200))
            cat._on_drag_moved(QPointF(400, 250))
            self.assertEqual(cat.brain.state, "carry")
            cat._on_drag_finished(100.0, 0.0)
            self.assertEqual(cat.brain.state, "fall")
            cat.toggle_visible()
            self.assertFalse(cat.window.isVisible())
            cat.toggle_visible()
            self.assertTrue(cat.window.isVisible())
            self.assertEqual(cat._error_count, 0)
            cat.context_menu.aboutToShow.emit()
            self.assertEqual(cat.controls.shortcut.isVisible(), sys.platform == "win32")
            for skin in SKINS:                     # switch through every cat live
                cat.set_skin(skin["id"])
                for _ in range(5):
                    cat._tick()
                self.assertEqual(cat.library.skin, skin["id"])
            self.assertEqual(cat._error_count, 0)
            cat.shutdown()
            cat.window.close()
            self.assertTrue((Path(d) / "s.json").exists())


class FriendshipTests(unittest.TestCase):
    def test_levels_and_daily_limit(self):
        from desktop_cat.friendship import PER_DAY, Friend
        f = Friend()
        self.assertEqual((f.title, f.missing, f.affection), ("New friends", 30, 0.0))
        better = [f.add("feed", "day 1") for _ in range(50)]
        self.assertEqual((f.points, better.count(True), f.title), (PER_DAY, 1, "Good friends"))
        for day in range(2, 30):
            for _ in range(50):
                f.add("play", f"day {day}")
        self.assertEqual((f.title, f.missing), ("Inseparable", 0))

    def test_names_and_points_survive_and_nonsense_does_not(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "s.json"
            s = Settings(skin="fluffy")
            s.friend.name, s.friend.points = "Mimi", 120
            s.mode = "stay"
            s.save(path)
            again = Settings.load(path)
            self.assertEqual((again.friend.name, again.friend.points, again.mode), ("Mimi", 120, "stay"))
            for bad in ([], "x", {"tabby": 3}, {"tabby": {"name": 5, "points": "many", "today": -4}},
                        {"tabby": {"points": True, "name": "  a   b " + "c" * 99}}):
                path.write_text(json.dumps({"friends": bad}), encoding="utf-8")
                f = Settings.load(path).friend
                self.assertEqual(f.points, 0)
                self.assertLessEqual(len(f.name), 20)
                f.add("pet", "today")

    def test_follow_keeps_what_was_chosen_before(self):
        s = Settings()
        self.assertEqual(s.mode, "walk")
        for mode in ("stay", "follow", "walk", "follow", "stay"):
            s.mode = mode
            self.assertEqual(s.mode, mode)


class FocusAndModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.qapp = QApplication.instance() or QApplication([])

    def setUp(self):
        from desktop_cat.app import DesktopCat
        from desktop_cat.sprites import SpriteLibrary
        self.folder = tempfile.TemporaryDirectory()
        self.cat = DesktopCat(self.qapp, SpriteLibrary(ASSETS), Settings(sound=False, climb=False),
                              Path(self.folder.name) / "s.json")
        self.said = []
        self.cat.notify = lambda title, text, error=False: self.said.append(text)
        self.cat.start()
        self.cat._tick()

    def tearDown(self):
        self.cat.shutdown()
        self.cat.window.close()
        self.folder.cleanup()

    def test_focus_timer(self):
        cat = self.cat
        cat.settings.friend.name = "Mimi"
        cat.start_focus(25)
        self.assertEqual((cat.brain.state, cat.focus_minutes_left), ("sleep", 25))
        cat.controls.refresh()
        self.assertIn("25 min left", cat.controls.focus_menus[0].title())
        cat._check_focus()
        self.assertEqual(self.said, [])
        cat._focus_until = 0
        cat._check_focus()
        self.assertEqual(cat.brain.state, "wake")
        self.assertIn("Mimi napped next to you for 25 minutes", self.said[0])
        self.assertEqual((cat.focus_minutes_left, cat.settings.friend.points), (0, 10))
        cat.start_focus(15)
        cat.stop_focus()
        self.assertEqual((cat.brain.focusing, cat.settings.friend.points), (False, 10))

    def test_modes(self):
        cat = self.cat
        cat.set_mode("stay")
        cat.set_mode("walk")
        self.assertIn(cat.brain.state, ("walk", "look"))
        cat.set_mode("stay")
        self.assertIn(cat.brain.state, ("sit", "look"))
        self.assertFalse(cat.settings.wander)
        cat.controls.refresh()
        self.assertTrue(cat.controls.modes["stay"].isChecked())

    def test_petting_makes_friends(self):
        cat = self.cat
        cat.settings.friend.points = 29
        cat.pet()
        self.assertEqual(cat.settings.friend.title, "Good friends")
        self.assertEqual(self.said, ["You and Grey Tabby are now good friends!"])
        self.assertGreater(cat.brain.affection, 0)
        cat.set_skin("orange")
        self.assertEqual((cat.settings.friend.points, cat.brain.affection), (0, 0))

    def test_the_menu_shows_name_and_friendship(self):
        from desktop_cat.app import with_names
        self.cat.settings.friend.name = "Mimi"
        self.cat.controls.refresh()
        self.assertEqual(self.cat.controls.who.text(), "Mimi  ·  New friends")
        self.assertEqual([s["name"] for s in with_names(SKINS, self.cat.settings)][:2], ["Mimi", "Orange Tabby"])


class SurroundingsTests(unittest.TestCase):
    def test_only_uncovered_edges_count(self):
        from desktop_cat.surroundings import Box, open_stretches
        front = Box(1, 300, 100, 600, 500)
        back = Box(2, 100, 200, 1000, 700)
        found = [(w.id, a, b) for w, a, b in open_stretches([front, back])]
        self.assertEqual(found, [(1, 300, 600), (2, 100, 300), (2, 600, 1000)])
        maximised = Box(3, 0, 0, 1920, 1020)
        self.assertEqual([w.id for w, _a, _b in open_stretches([maximised, front, back])], [3])

    def test_asking_the_system_works(self):
        from desktop_cat import surroundings
        self.assertIsInstance(surroundings.list_windows(), list)
        surroundings.fullscreen_box()
        idle = surroundings.idle_seconds()
        if sys.platform in ("win32", "darwin"):
            self.assertGreaterEqual(idle, 0.0)

    def test_newer_versions(self):
        from desktop_cat.updates import newer_version
        self.assertEqual(newer_version(b'{"tag_name": "v2.1.0"}', "2.0.0"), "2.1.0")
        self.assertEqual(newer_version(b'{"tag_name": "v2.0.10"}', "2.0.9"), "2.0.10")
        for reply in (b'{"tag_name": "v2.0.0"}', b'{"tag_name": "v1.9"}', b"[]", b"oops",
                      b'{"tag_name": "https://evil.example"}', b'{"tag_name": 7}'):
            self.assertIsNone(newer_version(reply, "2.0.0"))

    @unittest.skipUnless(sys.platform == "win32", "Windows start-up folder")
    def test_start_with_windows(self):
        from unittest import mock
        from desktop_cat import shortcuts
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, APPDATA=d):
            self.assertFalse(shortcuts.starts_with_windows())
            shortcuts.set_start_with_windows(True)
            self.assertTrue(shortcuts.starts_with_windows())
            shortcuts.set_start_with_windows(False)
            self.assertFalse(shortcuts.starts_with_windows())


class LivingOnWindowsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.qapp = QApplication.instance() or QApplication([])

    def make(self, folder, skin="tabby", **kw):
        from desktop_cat.app import DesktopCat
        from desktop_cat.sprites import SpriteLibrary
        cat = DesktopCat(self.qapp, SpriteLibrary(ASSETS, skin), Settings(sound=False, skin=skin, **kw),
                         Path(folder) / "s.json")
        self.addCleanup(cat.window.close)
        return cat

    def test_steps_aside_for_full_screen_and_comes_back(self):
        from unittest import mock
        from desktop_cat import surroundings
        with tempfile.TemporaryDirectory() as d:
            cat = self.make(d, climb=False)
            cat.start()
            film = surroundings.Box(9, -10, -10, 9000, 9000)
            with mock.patch.object(surroundings, "fullscreen_box", return_value=film):
                for expected in (True, False):           # not for a brief flash, but soon after
                    cat._looked_at = -1e9
                    cat._tick()
                    self.assertEqual(cat.window.isVisible(), expected)
            with mock.patch.object(surroundings, "fullscreen_box", return_value=None):
                cat._looked_at = -1e9
                cat._tick()
            self.assertTrue(cat.window.isVisible())
            self.assertTrue(cat.settings.visible)
            self.assertEqual(cat._error_count, 0)
            cat.shutdown()

    def test_effects_float_above_every_head(self):
        with tempfile.TemporaryDirectory() as d:
            for skin in SKINS:
                cat = self.make(d, skin["id"])
                cat.brain._enter("happy", "happy", 5)
                cat.window.show()
                cat.brain._emit("particle", "heart")
                cat._handle_events()
                ears = cat.window.foot.y() - cat.library.height("happy", 0)
                self.assertLessEqual(cat.effects.items[0].y, ears, skin["id"])
                self.assertAlmostEqual(cat.library.height("idle", 0), 115, delta=6)


class PickerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.qapp = QApplication.instance() or QApplication([])

    def test_picker_lists_all_cats_and_selects(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtCore import QEvent
        from desktop_cat.picker import CatPicker, available_skins
        skins = available_skins(ASSETS)
        dlg = CatPicker(ASSETS, skins, "tuxedo", ask_again=True)
        self.assertEqual(len(dlg.cards), 5)
        self.assertEqual(dlg.selected, "tuxedo")
        dlg.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(dlg.selected, "siamese")
        dlg.cards[0].clicked.emit("tabby")
        self.assertEqual(dlg.selected, "tabby")
        for card in dlg.cards:
            card.tick(0.5)
        self.assertFalse(dlg.dont_ask.isChecked())
        dlg.close()


if __name__ == "__main__":
    unittest.main()
