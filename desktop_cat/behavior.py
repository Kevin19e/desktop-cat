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
from dataclasses import dataclass, replace

from .animation import Animator
from .personality import DEFAULT, Personality

log = logging.getLogger(__name__)

WALK_SPEED = 55.0        # px/s at scale 1 (matches the 6-frame walk cycle)
RUN_SPEED = 190.0
GRAVITY = 2400.0         # px/s^2 at scale 1
JUMP_HEIGHT = 70.0
BODY_HALF_WIDTH = 60.0   # keeps the whole cat on screen
NEAR_CURSOR = 60.0       # chase: stop this far from the cursor (never covers it)
LEAVE_FOLLOW = 140.0     # chase: start moving again past this distance
RUN_DISTANCE = 300.0     # chase: run instead of walk past this distance
MAX_DT = 0.25            # ignore long gaps (sleep/suspend) instead of teleporting

HEADROOM = 125.0         # a window edge needs this much screen above it for the cat to fit
MIN_LEDGE = 170.0        # narrowest edge worth standing on
MIN_CLIMB = 60.0         # edges closer to the floor than this are not worth a jump
SNAP = 45.0              # dropped this little below an edge, the cat still grabs it
GRIP = 1500.0            # px/s: a window moved faster than this shakes the cat off
AWAY_AFTER = 300.0       # seconds without mouse or keyboard before the cat naps too
TIRED = 0.35             # tiredness from which naps are considered

# How likely each thing is when the cat picks what to do next (see personality.py).
WEIGHTS = {"idle": 3.0, "sit": 2.0, "look": 1.0, "walk": 2.0, "run": 0.3, "play": 0.4,
           "jump": 0.2, "climb": 0.45, "down": 0.3}

# States the cursor chase is allowed to interrupt.
CHASEABLE = {"idle", "sit", "look", "follow", "walk", "run"}
# States driven by the user (dragging) that commands must not interrupt.
BUSY = {"carry", "fall", "leap"}
AIRBORNE = {"carry", "fall", "jump", "leap"}
RESTING = {"idle", "sit", "look", "follow", "walk", "run"}


@dataclass(frozen=True)
class Ledge:
    """A free stretch of a window's top edge, in the same pixels as the cat."""
    id: int                            # which window
    left: float
    right: float
    y: float
    win_left: float = 0.0              # the whole window, to tell moving from resizing
    win_width: float = 0.0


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
    ledges: tuple[Ledge, ...] = ()     # window edges on this screen
    climb: bool = True                 # may use them
    away: float | None = None          # seconds since anybody used the computer
    night: bool = False
    screen: "World | None" = None      # set while standing on a window: the whole screen


def whole_screen(w: World) -> World:
    return w.screen or w


class CatBrain:
    def __init__(self, rng: random.Random | None = None, personality: Personality = DEFAULT) -> None:
        self.rng = rng or random.Random()
        self.personality = personality
        self.world: World | None = None   # as of the last update
        self.perch: Ledge | None = None   # the window edge it stands on (None = floor)
        self.riding = 0.0                 # > 0 while that window is moving
        self.plan: tuple | None = None    # what to do when the current walk ends
        self.leap_from = (0.0, 0.0)
        self.leap_to: tuple[Ledge | None, float] = (None, 0.0)
        self.leap_time = 0.0
        self.away_nap = False             # asleep only because nobody is there
        self.spirits = 1.0                # 1 = just met you (lively) .. 0 = settled in
        self.pets_in_a_row = 0
        self.affection = 0.0              # chance of a heart by itself (good friends)
        self.focusing = False             # you are working: it naps next to you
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
        self.after_wake: str | None = None
        self.jump_phase = 0
        self.jump_base = 0.0
        self._enter("idle", "idle", 3.0)

    # ------------------------------------------------------------------ helpers
    def place(self, x: float, y: float) -> None:
        self.x, self.y = float(x), float(y)
        self.perch = None

    def _enter(self, state: str, anim: str | None, duration: float | None = None) -> None:
        if state != self.state:
            log.debug("state %s -> %s", self.state or "-", state)
        self.state = state
        self.timer = 0.0
        self.effect_timer = 0.0
        self.duration = duration
        self.plan = None
        if state != "sleep":
            self.away_nap = False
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
        self.pets_in_a_row += 1
        if self.pets_in_a_row > self.personality.patience:    # that is quite enough
            self.pets_in_a_row = 0
            self._enter("look", "look")
            self._emit("particle", "emote_angry")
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

    def climb(self) -> None:
        """Go up to a window now, or show that there is none to climb."""
        if self.busy:
            return
        if self.state in ("sleep", "wake"):
            self.after_wake = "climb"
            self.wake_up()
            return
        self.prop = None
        if not self._plan_climb(self.world):
            self._enter("look", "look")
            self._emit("particle", "emote_question")

    def greet(self) -> None:
        """Somebody came back to the computer."""
        self.spirits = 1.0
        w = self.world
        if w is not None and w.cursor is not None and self.perch is None and w.gravity and w.wander:
            half = BODY_HALF_WIDTH * w.scale
            x = min(w.right - half, max(w.left + half, w.cursor[0]))
            if w.left <= w.cursor[0] <= w.right and abs(x - self.x) > 200 * w.scale:
                self._walk_to(x, w, run=True, plan=("greet",))
                return
        self._enter("happy", "happy", 3.0)
        self._emit("particle", "heart")
        self._emit("sound", "mew")

    def stay(self) -> None:
        """Stop here (Stay was chosen)."""
        if self.state in ("walk", "run", "follow"):
            self.chasing = False
            self.target = None
            self.sit()

    def stroll(self) -> None:
        """Go for a walk now (Walk was chosen)."""
        if self.state in RESTING and self.world is not None:
            self._start("walk", self.world)

    def start_focus(self) -> None:
        self.focusing = True
        self.after_wake = None
        self.go_to_sleep()                # if it is busy, it lies down afterwards

    def stop_focus(self, greet: bool = True) -> None:
        self.focusing = False
        if self.state == "sleep":
            self.after_wake = "greet" if greet else None
            self.wake_up()
        elif greet and not self.busy and self.state in RESTING:
            self.greet()

    def go_to_sleep(self, manual: bool = True) -> None:
        if self.busy or self.state == "sleep":
            return
        self.prop = None
        self.chasing = False
        night = self.world is not None and self.world.night
        nap = self.rng.uniform(240.0, 600.0) * self.personality.nap * (3.0 if night else 1.0)
        self._enter("sleep", "sleep", 1e9 if manual else nap)

    def wake_up(self, quiet: bool = False) -> None:
        if self.state == "sleep":
            self._enter("wake", "wake")
            if not quiet:
                self._emit("sound", "meow")

    def toggle_sleep(self) -> None:
        if self.state == "sleep":
            self.wake_up()
        else:
            self.go_to_sleep(manual=True)

    def begin_carry(self) -> None:
        self.prop = None
        self.perch = None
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
        for ledge in self._ledges(world):         # put down on (or just below) a window's edge
            if ledge.left <= self.x <= ledge.right and 0 <= self.y - ledge.y <= SNAP * world.scale:
                self.perch, self.y = ledge, ledge.y
                self._land()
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
        self.riding = max(0.0, self.riding - dt)
        self.spirits = max(0.0, self.spirits - dt / 240.0)
        if self.state == "sleep":
            self.tiredness = max(0.0, self.tiredness - dt / 200.0)
        else:
            tired = self.personality.sleepy * (2.5 if world.night else 1.0)
            self.tiredness = min(1.0, self.tiredness + tired * dt / 2700.0)

        shaken = self._hold_on(dt, world)
        world = self.world = self._local(world)
        if world.gravity and self.state not in AIRBORNE and self.y < world.floor - 1:
            self._fall()                      # the window went away, or gravity was switched on
            self.vx = shaken
            if shaken:
                self.vy = -420.0 * world.scale    # thrown up a little

        self._notice_people(world)
        getattr(self, f"_tick_{self.state}")(ds, world)
        if self.state != "carry":
            self._clamp(self._local(world))

    def _fall(self) -> None:
        self._enter("fall", None)
        self.prop = None
        self.anim.show("jump", 1)
        self.vx = self.vy = 0.0

    def _notice_people(self, w: World) -> None:
        if w.away is None:
            return
        if self.state == "sleep":
            if self.away_nap and w.away < 3.0:
                self.after_wake = "greet"
                self.wake_up(quiet=True)
        elif w.away >= AWAY_AFTER and self.state in RESTING:
            self.go_to_sleep(manual=True)     # until they are back
            self.away_nap = True

    # ------------------------------------------------------------ window edges
    def _ledges(self, w: World) -> list[Ledge]:
        """The edges the cat could stand on, cut to this screen."""
        if not (w.climb and w.gravity):
            return []
        s = w.scale
        found = []
        for ledge in w.ledges:
            left, right = max(ledge.left, w.left), min(ledge.right, w.right)
            if right - left >= MIN_LEDGE * s and w.top + HEADROOM * s <= ledge.y <= w.floor - MIN_CLIMB * s:
                found.append(replace(ledge, left=left, right=right))
        return found

    def _local(self, w: World) -> World:
        """The world as felt from here: on a window, its edge is the whole floor."""
        w = whole_screen(w)
        if self.perch is None:
            return w
        return replace(w, left=self.perch.left, right=self.perch.right, floor=self.perch.y, screen=w)

    def _hold_on(self, dt: float, w: World) -> float:
        """Follow the window the cat stands on.  Lets go when it is closed, covered
        or yanked away; returns the sideways push of that."""
        old = self.perch
        if old is None or self.state in ("carry", "fall", "leap"):
            return 0.0
        self.perch = None
        now = [ledge for ledge in self._ledges(w) if ledge.id == old.id]
        if not now:
            return 0.0
        moved = abs(now[0].win_width - old.win_width) < 1      # else it was resized
        dx = now[0].win_left - old.win_left if moved else 0.0
        dy = now[0].y - old.y
        if math.hypot(dx, dy) > GRIP * w.scale * max(dt, 0.033):
            self._emit("particle", "alert")
            return max(-400.0, min(400.0, dx * 6)) or 1.0
        x = self.x + dx
        here = next((ledge for ledge in now if ledge.left <= x <= ledge.right), None)
        if here is None:
            return 0.0
        if dx or dy:
            self.riding = 0.6
        self.perch = here
        self.x = x
        self.y += dy
        self.jump_base += dy
        if self.target is not None:
            self.target = (self.target[0] + dx, here.y)
        return 0.0

    def _plan_climb(self, w: World | None) -> bool:
        """Pick an edge, walk under it, then leap."""
        if w is None:
            return False
        s = w.scale
        half = BODY_HALF_WIDTH * s
        here = self.perch.id if self.perch else None
        options = [ledge for ledge in self._ledges(whole_screen(w)) if ledge.id != here]
        if not options:
            return False
        # nearer edges are more tempting
        weights = [1.0 / (150 * s + abs(self.y - o.y) + 0.5 * max(0.0, o.left - self.x, self.x - o.right))
                   for o in options]
        ledge = self.rng.choices(options, weights)[0]
        land = min(ledge.right - half, max(ledge.left + half, self.x + self.rng.uniform(-150, 150) * s))
        start = land - self.rng.choice((-1, 1)) * self.rng.uniform(50, 130) * s
        start = min(w.right - half, max(w.left + half, start))
        self._walk_to(start, w, run=abs(start - self.x) > 500 * s, plan=("leap", ledge.id, land))
        return True

    def _walk_to(self, x: float, w: World, run: bool, plan: tuple | None = None) -> None:
        self.chasing = False
        self.target = (x, w.floor if w.gravity else self.y)
        if abs(x - self.x) > 1:
            self.facing = 1 if x > self.x else -1
        self._enter("run" if run else "walk", "run" if run else "walk")
        self.plan = plan

    def _leap(self, ledge: Ledge | None, x: float) -> None:
        """Jump to an edge, or down to the floor (None)."""
        self.leap_from = (self.x, self.y)
        self.leap_to = (ledge, x)
        self.leap_time = 0.0
        self.perch = None
        self.prop = None
        self.target = None
        self.chasing = False
        if abs(x - self.x) > 1:
            self.facing = 1 if x > self.x else -1
        self._enter("leap", None)
        self.anim.show("jump", 0)

    def _hop_down(self, w: World, towards: float | None = None) -> None:
        s, screen = w.scale, whole_screen(w)
        half = BODY_HALF_WIDTH * s
        side = self.rng.choice((-1, 1)) if towards is None else (1 if towards > self.x else -1)
        x = self.x + side * self.rng.uniform(80, 180) * s
        self._leap(None, min(screen.right - half, max(screen.left + half, x)))

    @staticmethod
    def _limits(w: World) -> tuple[float, float]:
        """How far left and right the cat can stand."""
        half = BODY_HALF_WIDTH * w.scale
        lo, hi = w.left + half, w.right - half
        return (lo, hi) if lo <= hi else ((w.left + w.right) / 2,) * 2

    def _clamp(self, w: World) -> None:
        lo, hi = self._limits(w)
        if self.x < lo or self.x > hi:
            self.x = min(hi, max(lo, self.x))
            if self.state == "fall":
                self.vx = 0.0
        min_y = w.top + 110 * w.scale
        if self.state not in ("fall", "jump", "leap"):
            if w.gravity:
                self.y = w.floor
            else:
                self.y = min(w.floor, max(min_y, self.y))
        elif self.y > w.floor:
            self.y = w.floor

    # ------------------------------------------------------------ chase / wander
    def _chase(self, w: World) -> bool:
        """Take over movement when cursor chasing is on.  True = handled."""
        if self.focusing or not (w.chase and w.cursor is not None) or self.state not in CHASEABLE:
            self.chasing = False
            return False
        s = w.scale
        cx, cy = w.cursor
        if self.perch is not None and not (w.left - 30 * s <= cx <= w.right + 30 * s):
            self._hop_down(w, towards=cx)
            return True
        lo, hi = self._limits(w)               # wait at the edge for a cursor out of reach
        cx = min(hi, max(lo, cx))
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
        if self.focusing:
            self.go_to_sleep()
            return
        if w.chase and w.cursor is not None:
            self._enter("idle", "idle", 0.3)
            return
        self.pets_in_a_row = 0
        names = ["idle", "sit", "look"]
        if w.wander:
            names += ["walk", "run", "play", "jump"]
            if self._ledges(whole_screen(w)):
                names.append("climb")
            if self.perch is not None:
                names.append("down")
        options = [(n, WEIGHTS[n] * self.personality.likes.get(n, 1.0)) for n in names]
        if self.tiredness > TIRED:
            options.append(("sleep", self.tiredness * 6.0))
        if self.rng.random() < self.personality.chatty and not w.night:
            self._emit("particle", "emote_meow")
            self._emit("sound", "mew")
        elif self.rng.random() < self.affection:
            self._emit("particle", "heart")
        total = sum(weight for _, weight in options)
        pick = self.rng.uniform(0, total)
        for choice, weight in options:
            pick -= weight
            if pick <= 0:
                break
        self._start(choice, w)

    def _start(self, choice: str, w: World) -> None:
        s = w.scale
        # lively at first and after you come back, then it settles down
        pace = self.personality.pace * (1.0 - 0.6 * self.spirits)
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
            self._walk_to(tx, w, run=choice == "run")
        elif choice == "idle":
            self._enter("idle", "idle", self.rng.uniform(8.0, 20.0) * pace)
        elif choice == "sit":
            self._enter("sit", "sit", self.rng.uniform(12.0, 35.0) * pace)
        elif choice == "look":
            self._enter("look", "look")
            if self.rng.random() < self.personality.curious:
                self._emit("particle", "emote_question")
        elif choice == "climb":
            if not self._plan_climb(w):
                self._enter("look", "look")
        elif choice == "down":
            self._hop_down(w)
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
            plan, self.plan = self.plan, None
            if plan and plan[0] == "leap":
                ledge = next((o for o in self._ledges(whole_screen(w)) if o.id == plan[1]), None)
                if ledge is not None:
                    self._leap(ledge, plan[2])
                    return
            elif plan and plan[0] == "greet":
                self._enter("happy", "happy", 3.0)
                self._emit("particle", "heart")
                self._emit("sound", "mew")
                return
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
            self.wake_up(quiet=True)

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

    def _tick_leap(self, ds: float, w: World) -> None:
        s = w.scale
        if self.timer < 0.18:                         # crouch
            return
        ledge, x1 = self.leap_to
        if ledge is not None:                         # aim at where the window is now
            aim = next((o for o in self._ledges(w) if o.id == ledge.id
                        and o.left <= x1 + o.win_left - ledge.win_left <= o.right), None)
            if aim is None:                           # gone: drop from here
                vx = self.facing * 60.0
                self._fall()
                self.vx = vx
                return
            x1 += aim.win_left - ledge.win_left
            self.leap_to = (ledge, x1) = (aim, x1)
        x0, y0 = self.leap_from
        y1 = ledge.y if ledge is not None else w.floor
        if self.leap_time == 0.0:
            self._emit("sound", "hop")
        up = y1 < y0
        total = 0.38 + math.hypot(x1 - x0, y1 - y0) / (1500.0 * s)
        self.leap_time += ds
        u = min(1.0, self.leap_time / total)
        arc = (55.0 + 0.1 * abs(y1 - y0)) * s
        rise = 1 - (1 - u) ** 2 if up else u * u      # slows down at the top
        y = y0 + (y1 - y0) * rise - arc * 4 * u * (1 - u)
        self.anim.show("jump", 1 if y < self.y else 2)
        self.x, self.y = x0 + (x1 - x0) * u, y
        if u >= 1.0:
            self.y = y1
            self.perch = ledge
            self._land()

    def _tick_carry(self, ds: float, w: World) -> None:
        pass  # position comes from the mouse via carry_to()

    def _tick_fall(self, ds: float, w: World) -> None:
        s, before = w.scale, self.y
        self.vy += GRAVITY * s * ds
        self.x += self.vx * ds
        self.y += self.vy * ds
        for ledge in sorted(self._ledges(w), key=lambda o: o.y):     # caught by a window on the way
            if before <= ledge.y <= self.y and ledge.left <= self.x <= ledge.right:
                self.perch, self.y = ledge, ledge.y
                self._land()
                return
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
