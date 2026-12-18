"""Behaviour tests (pure Python, no display needed)."""

import random
import unittest

from desktop_cat.animation import SPECS, Animator
from desktop_cat.behavior import BODY_HALF_WIDTH, CatBrain, World


def world(**kw) -> World:
    base = dict(left=0, top=0, right=1920, floor=1040)
    base.update(kw)
    return World(**base)


def run(brain: CatBrain, w: World, seconds: float, dt: float = 1 / 30) -> None:
    for _ in range(int(seconds / dt)):
        brain.update(dt, w)


class AnimatorTests(unittest.TestCase):
    def test_loop_from_skips_intro(self):
        a = Animator()
        a.play("sleep")
        seen = []
        for _ in range(400):
            a.update(0.05)
            seen.append(a.frame[1])
        self.assertEqual(seen[0], 0)
        self.assertNotIn(0, seen[60:])  # intro frame never repeats

    def test_one_shot_finishes_on_last_frame(self):
        a = Animator()
        a.play("wake")
        a.update(10)
        self.assertTrue(a.finished)
        self.assertEqual(a.frame, ("wake", 3))

    def test_specs_are_valid(self):
        for name, spec in SPECS.items():
            self.assertTrue(all(d > 0 for d in spec.durations), name)
            self.assertLess(spec.loop_from, len(spec.frames), name)


class BrainTests(unittest.TestCase):
    def setUp(self):
        self.brain = CatBrain(random.Random(42))
        self.brain.place(900, 1040)

    def test_wandering_stays_on_screen_for_an_hour(self):
        w = world()
        states = set()
        half = BODY_HALF_WIDTH
        for _ in range(int(3600 * 10)):
            self.brain.update(0.1, w)
            states.add(self.brain.state)
            self.assertGreaterEqual(self.brain.x, half - 1e-6)
            self.assertLessEqual(self.brain.x, 1920 - half + 1e-6)
            self.assertLessEqual(self.brain.y, 1040 + 1e-6)
            self.assertGreater(self.brain.y, 800)  # jumps stay low
        for expected in ("idle", "sit", "look", "walk", "run", "play", "jump", "sleep", "wake"):
            self.assertIn(expected, states)

    def test_no_wander_means_no_walking(self):
        w = world(wander=False)
        for _ in range(3000):
            self.brain.update(0.1, w)
            self.assertNotIn(self.brain.state, ("walk", "run", "play", "jump"))

    def test_drag_and_drop_falls_to_floor(self):
        w = world()
        self.brain.begin_carry()
        self.brain.carry_to(500, 300)
        self.brain.update(0.03, w)
        self.assertEqual((self.brain.x, self.brain.y), (500, 300))
        self.brain.release(0, 0, w)
        self.assertEqual(self.brain.state, "fall")
        run(self.brain, w, 2.0)
        self.assertEqual(self.brain.y, 1040)
        self.assertNotIn(self.brain.state, ("fall", "carry"))

    def test_drop_without_gravity_stays_put(self):
        w = world(gravity=False)
        self.brain.begin_carry()
        self.brain.carry_to(500, 400)
        self.brain.release(0, 0, w)
        run(self.brain, w, 0.5)
        self.assertAlmostEqual(self.brain.y, 400)

    def test_chase_reaches_cursor_and_does_not_cover_it(self):
        w = world(chase=True, cursor=(1600.0, 500.0))
        self.brain.place(200, 1040)
        run(self.brain, w, 0.5)
        self.assertEqual(self.brain.state, "run")
        self.assertEqual(self.brain.facing, 1)
        run(self.brain, w, 15)
        self.assertEqual(self.brain.state, "follow")
        self.assertLess(abs(self.brain.x - 1600), 70)
        self.assertGreater(abs(self.brain.x - 1600), 20)

    def test_chase_switches_off(self):
        w = world(chase=True, cursor=(1800.0, 500.0))
        self.brain.place(200, 1040)
        run(self.brain, w, 1)
        run(self.brain, world(chase=False), 1)
        self.assertFalse(self.brain.chasing)

    def test_pet_makes_happy_with_hearts_and_purr(self):
        self.brain.pet()
        self.assertEqual(self.brain.state, "happy")
        events = self.brain.drain_events()
        self.assertIn(("sound", "purr"), events)
        self.assertIn(("particle", "heart"), events)

    def test_feeding_a_sleeping_cat_wakes_it_first(self):
        w = world()
        self.brain.go_to_sleep()
        run(self.brain, w, 5)
        self.assertEqual(self.brain.state, "sleep")  # manual sleep lasts
        self.brain.feed()
        self.assertEqual(self.brain.state, "wake")
        run(self.brain, w, 3)
        self.assertEqual(self.brain.state, "eat")
        self.assertEqual(self.brain.prop, "food_bowl")
        run(self.brain, w, 6)
        self.assertIsNone(self.brain.prop)

    def test_toggle_sleep(self):
        self.brain.toggle_sleep()
        self.assertTrue(self.brain.sleeping)
        self.brain.toggle_sleep()
        self.assertEqual(self.brain.state, "wake")

    def test_commands_ignored_while_carried(self):
        self.brain.begin_carry()
        for cmd in (self.brain.pet, self.brain.feed, self.brain.play, self.brain.jump):
            cmd()
            self.assertEqual(self.brain.state, "carry")

    def test_animation_speed_scales_movement(self):
        slow, fast = CatBrain(random.Random(1)), CatBrain(random.Random(1))
        for b in (slow, fast):
            b.place(200, 1040)
        run(slow, world(chase=True, cursor=(1800.0, 500.0), speed=0.5), 2)
        run(fast, world(chase=True, cursor=(1800.0, 500.0), speed=2.0), 2)
        self.assertGreater(fast.x - 200, (slow.x - 200) * 3)

    def test_jump_returns_to_ground(self):
        w = world()
        self.brain.jump()
        heights = []
        for _ in range(60):
            self.brain.update(1 / 30, w)
            heights.append(self.brain.y)
        self.assertLess(min(heights), 1040 - 40)
        self.assertEqual(self.brain.y, 1040)

    def test_huge_time_step_is_capped(self):
        self.brain.begin_carry()
        self.brain.carry_to(500, 100)
        self.brain.release(0, 0, world())
        self.brain.update(60.0, world())  # e.g. PC resumed from sleep
        self.assertLess(self.brain.y, 1040)

    def test_smaller_screen_clamps_position(self):
        self.brain.place(3000, 1040)
        self.brain.update(0.01, world(right=1280, floor=680))
        self.assertLessEqual(self.brain.x, 1280 - BODY_HALF_WIDTH)
        self.assertEqual(self.brain.y, 680)


if __name__ == "__main__":
    unittest.main()
