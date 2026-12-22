"""Behaviour tests (pure Python, no display needed)."""

import random
import unittest

from desktop_cat.animation import SPECS, Animator
from desktop_cat.behavior import BODY_HALF_WIDTH, WEIGHTS, CatBrain, Ledge, World
from desktop_cat.personality import PERSONALITIES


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

    def test_stay_stops_it_and_stroll_starts_it(self):
        brain = CatBrain(random.Random(3))
        brain.place(900, 1040)
        w = world()
        run(brain, w, 1)
        brain.stroll()
        self.assertIn(brain.state, ("walk", "look"))
        brain.stay()
        self.assertIn(brain.state, ("sit", "look"))
        x = brain.x
        run(brain, world(wander=False), 600)
        self.assertEqual(brain.x, x)

    def test_focus_naps_again_after_petting(self):
        brain = CatBrain(random.Random(3))
        brain.place(900, 1040)
        w = world(chase=True, cursor=(100, 900))
        run(brain, w, 1)
        brain.start_focus()
        run(brain, w, 5)
        self.assertEqual(brain.state, "sleep")
        brain.pet()
        run(brain, w, 4)
        self.assertEqual(brain.state, "happy")
        run(brain, w, 60)
        self.assertEqual(brain.state, "sleep")
        brain.stop_focus()
        run(brain, w, 4)
        self.assertNotEqual(brain.state, "sleep")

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


def edge(id=1, left=400.0, right=1100.0, y=600.0) -> Ledge:
    return Ledge(id, left, right, y, left, right - left)


class ClimbTests(unittest.TestCase):
    def setUp(self):
        self.brain = CatBrain(random.Random(3))
        self.brain.place(300, 1040)

    def climb_up(self, *ledges):
        w = world(ledges=ledges)
        self.brain.update(0.03, w)
        self.brain.climb()
        for _ in range(900):
            self.brain.update(1 / 30, w)
            if self.brain.perch and self.brain.state == "land":
                return w
        self.fail(f"never got up: {self.brain.state}")

    def test_climbs_onto_a_window_and_stands_on_its_edge(self):
        self.climb_up(edge())
        self.assertEqual(self.brain.y, 600)
        self.assertTrue(400 <= self.brain.x <= 1100)

    def test_lives_on_the_window_without_walking_off(self):
        w = self.climb_up(edge())
        for _ in range(20000):
            self.brain.update(0.05, w)
            if self.brain.perch and self.brain.state not in ("jump", "leap"):
                self.assertEqual(self.brain.y, 600)
                self.assertTrue(400 + BODY_HALF_WIDTH <= self.brain.x <= 1100 - BODY_HALF_WIDTH)

    def test_falls_when_the_window_closes(self):
        self.climb_up(edge())
        self.brain.update(0.03, world())
        self.assertEqual(self.brain.state, "fall")
        run(self.brain, world(), 2)
        self.assertEqual(self.brain.y, 1040)

    def test_sleeping_cat_falls_too_when_the_window_closes(self):
        w = self.climb_up(edge())
        self.brain.go_to_sleep()
        run(self.brain, w, 2)
        self.assertEqual((self.brain.state, self.brain.y), ("sleep", 600))
        run(self.brain, world(), 2)
        self.assertEqual(self.brain.y, 1040)

    def test_falls_when_another_window_covers_the_spot(self):
        self.climb_up(edge())
        self.brain.x = 900
        self.brain.update(0.03, world(ledges=(edge(right=700),)))
        self.assertEqual(self.brain.state, "fall")

    def test_rides_a_slowly_moved_window(self):
        self.climb_up(edge())
        x = self.brain.x
        for step in range(1, 21):
            self.brain.update(0.033, world(ledges=(edge(left=400 + 10 * step, right=1100 + 10 * step,
                                                        y=600 + 5 * step),)))
        self.assertIsNotNone(self.brain.perch)
        self.assertEqual(self.brain.y, 700)
        self.assertAlmostEqual(self.brain.x, x + 200, delta=5)

    def test_is_shaken_off_by_a_fast_move(self):
        self.climb_up(edge())
        self.brain.update(0.033, world(ledges=(edge(left=100, right=800),)))
        self.assertEqual(self.brain.state, "fall")

    def test_resizing_the_window_does_not_drag_the_cat(self):
        self.climb_up(edge())
        self.brain.x = x = 900
        self.brain._enter("sit", "sit", 99)
        self.brain.update(0.033, world(ledges=(edge(left=380),)))
        self.assertEqual(self.brain.x, x)

    def test_maximised_window_gives_no_room(self):
        self.climb_up(edge())
        self.brain.update(0.033, world(ledges=(edge(left=0, right=1920, y=0),)))
        run(self.brain, world(ledges=(edge(left=0, right=1920, y=0),)), 2)
        self.assertEqual(self.brain.y, 1040)

    def test_dropped_onto_a_window_it_stays_there(self):
        w = world(ledges=(edge(),))
        for y in (200, 620):                      # above the edge, and just below it
            self.brain.begin_carry()
            self.brain.carry_to(700, y)
            self.brain.release(0, 0, w)
            run(self.brain, w, 1)
            self.assertEqual(self.brain.y, 600)

    def test_target_window_closing_mid_leap(self):
        w = world(ledges=(edge(),))
        self.brain.update(0.03, w)
        self.brain.climb()
        while self.brain.state != "leap":
            self.brain.update(0.03, w)
        run(self.brain, w, 0.4)
        run(self.brain, world(), 3)
        self.assertEqual(self.brain.y, 1040)
        self.assertIsNone(self.brain.perch)

    def test_nothing_to_climb_shows_a_question_mark(self):
        self.brain.update(0.03, world())
        self.brain.drain_events()
        self.brain.climb()
        self.assertIn(("particle", "emote_question"), self.brain.drain_events())

    def test_switched_off_means_off(self):
        w = world(ledges=(edge(),), climb=False)
        for _ in range(20000):
            self.brain.update(0.1, w)
            self.assertIsNone(self.brain.perch)

    def test_chasing_from_a_window_hops_down(self):
        self.climb_up(edge())
        w = world(ledges=(edge(),), chase=True, cursor=(1700.0, 900.0))
        run(self.brain, w, 0.6)
        self.brain._enter("idle", "idle", 0.1)
        run(self.brain, w, 15)
        self.assertEqual(self.brain.y, 1040)
        self.assertLess(abs(self.brain.x - 1700), 70)

    def test_cursor_on_another_screen_does_not_make_it_run_on_the_spot(self):
        w = world(chase=True, cursor=(3500.0, 500.0))
        run(self.brain, w, 30)
        self.assertEqual(self.brain.state, "follow")


class CharacterTests(unittest.TestCase):
    def test_naps_when_nobody_is_there_and_greets_you_back(self):
        brain = CatBrain(random.Random(1))
        brain.place(300, 1040)
        brain._enter("idle", "idle", 5)
        brain.update(0.1, world(away=400.0))
        self.assertEqual(brain.state, "sleep")
        run(brain, world(away=4000.0), 1500)
        self.assertEqual(brain.state, "sleep")
        brain.drain_events()
        run(brain, world(away=0.0, cursor=(1500.0, 500.0)), 12)
        self.assertGreater(brain.x, 1300)                # came running
        self.assertIn(("particle", "heart"), brain.drain_events())

    def test_a_cat_you_put_to_bed_stays_asleep(self):
        brain = CatBrain(random.Random(1))
        brain.place(300, 1040)
        brain.go_to_sleep()
        run(brain, world(away=900.0), 5)
        run(brain, world(away=0.0), 5)
        self.assertEqual(brain.state, "sleep")

    def test_tuxedo_has_limited_patience(self):
        brain = CatBrain(random.Random(1), PERSONALITIES["tuxedo"])
        for _ in range(5):
            brain.pet()
        self.assertEqual(brain.state, "look")
        self.assertIn(("particle", "emote_angry"), brain.drain_events())

    def test_every_cat_has_a_personality(self):
        self.assertEqual(set(PERSONALITIES), {"tabby", "orange", "tuxedo", "siamese", "fluffy"})
        for p in PERSONALITIES.values():
            self.assertTrue(p.motto)
            self.assertLessEqual(set(p.likes), set(WEIGHTS))


if __name__ == "__main__":
    unittest.main()
