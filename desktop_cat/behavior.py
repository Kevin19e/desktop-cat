"""What the cat does: a small state machine with no Qt dependency.

Positions are the cat's *foot point* (centre of its feet) in global logical
screen pixels.  The brain never touches windows; the app reads ``x``, ``y``,
``facing``, ``anim.frame`` and ``prop`` after each ``update`` and drains
``events`` (sounds and particle effects).
"""

from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass

from .animation import Animator

log = logging.getLogger(__name__)

WALK_SPEED = 55.0        # px/s at scale 1 (matches the 6-frame walk cycle)
RUN_SPEED = 190.0
GRAVITY = 2400.0         # px/s^2 at scale 1
JUMP_HEIGHT = 70.0
BODY_HALF_WIDTH = 55.0   # keeps the whole cat on screen
NEAR_CURSOR = 60.0       # chase: stop this far from the cursor (never covers it)
LEAVE_FOLLOW = 140.0     # chase: start moving again past this distance
RUN_DISTANCE = 300.0     # chase: run instead of walk past this distance
MAX_DT = 0.25            # ignore long gaps (sleep/suspend) instead of teleporting

# States the cursor chase is allowed to interrupt.
CHASEABLE = {"idle", "sit", "look", "follow", "walk", "run"}
# States driven by the user (dragging) that commands must not interrupt.
BUSY = {"carry", "fall"}


@dataclass
class World:
    """Everything the brain needs to know about the outside, for one tick."""
    left: float
    top: float
    right: float
    floor: float                       # y of the taskbar top / screen bottom
    cursor: tuple[float, float] | None = None
    chase: bool = False
    wander: bool = True
    gravity: bool = True
    speed: float = 1.0
    scale: float = 1.0


class CatBrain:
    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.x = 0.0
        self.y = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1                # +1 right, -1 left (sprites face right)
        self.anim = Animator()
        self.events: list[tuple[str, str]] = []
        self.prop: str | None = None   # e.g. "food_bowl", drawn by the window
        self.tiredness = 0.0           # 0..1, makes sleep more likely
        self.state = ""
        self.timer = 0.0
        self.duration: float | None = None
        self.effect_timer = 0.0
        self.target: tuple[float, float] | None = None
        self.chasing = False
        self.manual_sleep = False
        self.after_wake: str | None = None
        self.jump_phase = 0
        self.jump_base = 0.0
        self._enter("idle", "idle", 3.0)

    # ------------------------------------------------------------------ helpers
    def place(self, x: float, y: float) -> None:
        self.x, self.y = float(x), float(y)

    def _enter(self, state: str, anim: str | None, duration: float | None = None) -> None:
        if state != self.state:
            log.debug("state %s -> %s", self.state or "-", state)
        self.state = state
        self.timer = 0.0
        self.effect_timer = 0.0
        self.duration = duration
        if anim:
            self.anim.play(anim)

    def _emit(self, kind: str, name: str) -> None:
        self.events.append((kind, name))

    def drain_events(self) -> list[tuple[str, str]]:
        events, self.events = self.events, []
        return events

    @property
    def busy(self) -> bool:
        return self.state in BUSY

    @property
    def sleeping(self) -> bool:
        return self.state == "sleep"

    # ----------------------------------------------------------------- commands
    def pet(self) -> None:
        if self.busy:
            return
        if self.state in ("sleep", "wake"):
            self.after_wake = "pet"
            self.wake_up()
            return
        if self.state == "happy":
            self.duration = (self.duration or 0) + 1.5
        else:
            self._enter("happy", "happy", 3.5)
            self._emit("sound", "purr")
        self._emit("particle", "heart")

    def feed(self) -> None:
        if self.busy:
            return
        if self.state in ("sleep", "wake"):
            self.after_wake = "feed"
            self.wake_up()
            return
        # There are no eating frames on the sheet: the cat sits content by its
        # bowl using the "happy" frames (see README, "Sprite notes").
        self._enter("eat", "happy", 4.5)
        self.prop = "food_bowl"
        self._emit("sound", "meow")

    def play(self) -> None:
        if self.busy:
            return
        if self.state in ("sleep", "wake"):
            self.after_wake = "play"
            self.wake_up()
            return
        self._enter("play", "play", self.rng.uniform(4.0, 6.0))
        self.prop = None
        self._emit("sound", "chirp")

    def sit(self) -> None:
        if not self.busy and self.state not in ("sleep", "wake"):
            self._enter("sit", "sit", self.rng.uniform(5.0, 9.0))

    def jump(self) -> None:
        if self.busy or self.state in ("sleep", "wake", "jump"):
            return
        moving = self.state in ("walk", "run")
        self.vx = self.facing * (90.0 if moving else 25.0)
        self.jump_base = self.y
        self.jump_phase = 0
        self._enter("jump", None)
        self.anim.show("jump", 0)

    def go_to_sleep(self, manual: bool = True) -> None:
        if self.busy or self.state == "sleep":
            return
        self.prop = None
        self.chasing = False
        self.manual_sleep = manual
        duration = 1e9 if manual else self.rng.uniform(40.0, 120.0)
        self._enter("sleep", "sleep", duration)

    def wake_up(self) -> None:
        if self.state == "sleep":
            self._enter("wake", "wake")
            self._emit("sound", "meow")

    def toggle_sleep(self) -> None:
        if self.state == "sleep":
            self.wake_up()
        else:
            self.go_to_sleep(manual=True)

    def begin_carry(self) -> None:
        self.prop = None
        self.after_wake = None
        self.chasing = False
        self.vx = self.vy = 0.0
        self._enter("carry", "carry")
        self._emit("sound", "meow")

    def carry_to(self, x: float, y: float) -> None:
        if self.state == "carry":
            self.place(x, y)

    def release(self, vx: float, vy: float, world: World) -> None:
        if self.state != "carry":
            return
        if world.gravity and self.y < world.floor - 1:
            self.vx = max(-700.0, min(700.0, vx)) * 0.6
            self.vy = max(-600.0, min(300.0, vy)) * 0.5
            self._enter("fall", None)
            self.anim.show("jump", 1)
        else:
            self._land()

    # ------------------------------------------------------------------- update
    def update(self, dt: float, world: World) -> None:
        dt = max(0.0, min(dt, MAX_DT))
        ds = dt * world.speed            # "animation speed" scales everything
        self.anim.update(ds)
        self.timer += ds
        self.effect_timer += ds
        if self.state == "sleep":
            self.tiredness = max(0.0, self.tiredness - dt / 90.0)
        else:
            self.tiredness = min(1.0, self.tiredness + dt / 1200.0)

        if world.gravity and self.state not in ("carry", "fall", "jump") and self.y < world.floor - 1:
            self._enter("fall", None)         # e.g. gravity switched on mid-air
            self.anim.show("jump", 1)
            self.vx = self.vy = 0.0

        getattr(self, f"_tick_{self.state}")(ds, world)
        if self.state != "carry":
            self._clamp(world)

    def _clamp(self, w: World) -> None:
        half = BODY_HALF_WIDTH * w.scale
        lo, hi = w.left + half, w.right - half
        if lo > hi:
            lo = hi = (w.left + w.right) / 2
        if self.x < lo or self.x > hi:
            self.x = min(hi, max(lo, self.x))
            if self.state == "fall":
                self.vx = 0.0
        min_y = w.top + 110 * w.scale
        if self.state not in ("fall", "jump"):
            if w.gravity:
                self.y = w.floor
            else:
                self.y = min(w.floor, max(min_y, self.y))
        elif self.y > w.floor:
            self.y = w.floor

    # ------------------------------------------------------------ chase / wander
    def _chase(self, w: World) -> bool:
        """Take over movement when cursor chasing is on.  True = handled."""
        if not (w.chase and w.cursor is not None) or self.state not in CHASEABLE:
            self.chasing = False
            return False
        s = w.scale
        cx, cy = w.cursor
        ty = w.floor if w.gravity else min(w.floor, cy + 40 * s)
        dx, dy = cx - self.x, ty - self.y
        dist = math.hypot(dx, dy)
        settle = LEAVE_FOLLOW * s if self.state == "follow" else NEAR_CURSOR * s
        if abs(dx) > 2:
            self.facing = 1 if dx > 0 else -1
        if dist <= settle:
            self.chasing = False
            self.target = None
            if self.state != "follow":
                self._enter("follow", "follow")
                self._emit("particle", "sparkle")
            return True
        running = self.state == "run" and dist > 120 * s
        desired = "run" if (dist > RUN_DISTANCE * s or running) else "walk"
        # stop beside the cursor rather than underneath it
        stop_x = cx - self.facing * NEAR_CURSOR * s * 0.8
        self.target = (stop_x, ty)
        self.chasing = True
        if self.state != desired:
            self._enter(desired, desired)
        return True

    def _next(self, w: World) -> None:
        """Pick the next random behaviour."""
        self.chasing = False
        self.target = None
        if w.chase and w.cursor is not None:
            self._enter("idle", "idle", 0.3)
            return
        options: list[tuple[str, float]] = [("idle", 3.0), ("sit", 2.0), ("look", 1.5)]
        if w.wander:
            options += [("walk", 3.5), ("run", 0.6), ("play", 0.8), ("jump", 0.4)]
        if self.tiredness > 0.35:
            options.append(("sleep", self.tiredness * 4.0))
        total = sum(weight for _, weight in options)
        pick = self.rng.uniform(0, total)
        for choice, weight in options:
            pick -= weight
            if pick <= 0:
                break
        self._start(choice, w)

    def _start(self, choice: str, w: World) -> None:
        s = w.scale
        if choice in ("walk", "run"):
            lo, hi = (25, 500) if choice == "walk" else (250, 900)
            direction = self.rng.choice((-1, 1))
            half = BODY_HALF_WIDTH * s
            tx = self.x + direction * self.rng.uniform(lo, hi) * s
            if tx < w.left + half or tx > w.right - half:   # bounce off edges
                tx = self.x - direction * self.rng.uniform(lo, hi) * s
            tx = min(w.right - half, max(w.left + half, tx))
            if abs(tx - self.x) < 20 * s:
                self._enter("look", "look")
                return
            self.target = (tx, w.floor if w.gravity else self.y)
            self.facing = 1 if tx > self.x else -1
            self._enter(choice, choice)
        elif choice == "idle":
            self._enter("idle", "idle", self.rng.uniform(3.0, 7.0))
        elif choice == "sit":
            self._enter("sit", "sit", self.rng.uniform(4.0, 9.0))
        elif choice == "look":
            self._enter("look", "look")
        elif choice == "play":
            self.play()
        elif choice == "jump":
            self.jump()
        elif choice == "sleep":
            self.go_to_sleep(manual=False)

    def _move_towards(self, ds: float, speed: float, w: World) -> bool:
        """Move toward ``target``; True once arrived."""
        if self.target is None:
            return True
        tx, ty = self.target
        dx, dy = tx - self.x, (0.0 if w.gravity else ty - self.y)
        dist = math.hypot(dx, dy)
        step = speed * w.scale * ds
        if dist <= step or dist < 1.0:
            self.x, self.y = tx, (self.y if w.gravity else ty)
            return True
        self.x += dx / dist * step
        if not w.gravity:
            self.y += dy / dist * step
        if abs(dx) > 1:
            self.facing = 1 if dx > 0 else -1
        return False

    def _land(self) -> None:
        self.vx = self.vy = 0.0
        self._enter("land", None, 0.25)
        self.anim.show("jump", 3)

    # ------------------------------------------------------------------- states
    def _tick_idle(self, ds: float, w: World) -> None:
        if self._chase(w):
            return
        if self.duration is not None and self.timer >= self.duration:
            self._next(w)

    _tick_sit = _tick_idle

    def _tick_look(self, ds: float, w: World) -> None:
        if self._chase(w):
            return
        if self.anim.finished:
            self._next(w)

    def _tick_follow(self, ds: float, w: World) -> None:
        if not self._chase(w):
            self._next(w)

    def _tick_walk(self, ds: float, w: World) -> None:
        if self.chasing or (w.chase and w.cursor is not None):
            if not self._chase(w):
                self._next(w)
                return
            if self.state not in ("walk", "run"):
                return
        speed = RUN_SPEED if self.state == "run" else WALK_SPEED
        if self._move_towards(ds, speed, w):
            if self.chasing:
                return  # the next tick re-evaluates against the cursor
            if self.rng.random() < 0.15:
                self.jump()
            else:
                self._start(self.rng.choice(("idle", "sit", "look")), w)

    _tick_run = _tick_walk

    def _tick_play(self, ds: float, w: World) -> None:
        if self.effect_timer >= 1.4:
            self.effect_timer = 0.0
            self._emit("particle", "sparkle")
        if self.duration is not None and self.timer >= self.duration:
            self._start("sit", w)

    def _tick_happy(self, ds: float, w: World) -> None:
        if self.effect_timer >= 0.6:
            self.effect_timer = 0.0
            self._emit("particle", "heart")
        if self.duration is not None and self.timer >= self.duration:
            self._start("sit", w)

    def _tick_eat(self, ds: float, w: World) -> None:
        if self.effect_timer >= 1.2:
            self.effect_timer = 0.0
            self._emit("sound", "crunch")
        if self.duration is not None and self.timer >= self.duration:
            self.prop = None
            self._enter("happy", "happy", 2.0)
            self._emit("particle", "sparkle")
            self._emit("sound", "purr")

    def _tick_sleep(self, ds: float, w: World) -> None:
        if self.effect_timer >= 1.8:
            self.effect_timer = 0.0
            self._emit("particle", "zzz")
        if self.duration is not None and self.timer >= self.duration:
            self.wake_up()

    def _tick_wake(self, ds: float, w: World) -> None:
        if not self.anim.finished:
            return
        action, self.after_wake = self.after_wake, None
        self._enter("idle", "idle", 2.0)
        if action:
            getattr(self, action)()

    def _tick_jump(self, ds: float, w: World) -> None:
        s = w.scale
        if self.jump_phase == 0:                      # crouch
            if self.timer >= 0.12:
                self.jump_phase = 1
                self.vy = -math.sqrt(2 * GRAVITY * s * JUMP_HEIGHT * s)
                self.anim.show("jump", 1)
                self._emit("sound", "hop")
        elif self.jump_phase == 1:                    # airborne
            self.vy += GRAVITY * s * ds
            self.y += self.vy * ds
            self.x += self.vx * s * ds
            self.anim.show("jump", 1 if self.vy < 0 else 2)
            if self.y >= self.jump_base:
                self.y = self.jump_base
                self.jump_phase = 2
                self.timer = 0.0
                self.anim.show("jump", 3)
        elif self.timer >= 0.22:                      # landed
            self.vx = 0.0
            self._next(w)

    def _tick_carry(self, ds: float, w: World) -> None:
        pass  # position comes from the mouse via carry_to()

    def _tick_fall(self, ds: float, w: World) -> None:
        s = w.scale
        self.vy += GRAVITY * s * ds
        self.x += self.vx * ds
        self.y += self.vy * ds
        self.vx *= max(0.0, 1.0 - 1.2 * ds)
        self.anim.show("jump", 1 if self.vy < 0 else 2)
        if self.y >= w.floor:
            self.y = w.floor
            hard = self.vy > 1400 * s
            self._land()
            if hard:
                self._emit("particle", "alert")

    def _tick_land(self, ds: float, w: World) -> None:
        if self.duration is not None and self.timer >= self.duration:
            self._start("look", w)
