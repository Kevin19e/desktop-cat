"""Animation sequences (which sprite frames, in what order, for how long)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AnimSpec:
    sheet: str                    # animation name in assets/sprites/manifest.json
    frames: tuple[int, ...]       # frame indices into that animation
    durations: tuple[float, ...]  # seconds per entry at speed 1.0
    loop: bool = True
    loop_from: int = 0            # where a loop restarts (lets an intro play once)

    def __post_init__(self) -> None:
        if len(self.frames) != len(self.durations) or not self.frames:
            raise ValueError(f"{self.sheet}: frames and durations must match")


def _even(sheet: str, count: int, seconds: float, loop: bool = True) -> AnimSpec:
    return AnimSpec(sheet, tuple(range(count)), (seconds,) * count, loop)


SPECS: dict[str, AnimSpec] = {
    # breathing: open eyes, blink, look, small head turn
    "idle": AnimSpec("idle", (0, 1, 0, 2, 3, 2), (0.9, 0.18, 0.7, 0.8, 0.8, 0.5)),
    "sit": AnimSpec("sit", (0, 1, 2, 1), (1.1, 0.9, 1.4, 0.7)),
    "look": AnimSpec("look_around", (0, 1, 2, 3), (0.7, 0.7, 0.8, 1.0), loop=False),
    "walk": _even("walk", 6, 0.11),
    "run": _even("run", 6, 0.07),
    # frame 0 (eyes still open) plays once, then the sleeping frames breathe
    "sleep": AnimSpec("sleep", (0, 1, 2, 3, 2), (1.4, 1.0, 1.0, 1.2, 1.0), loop_from=1),
    "wake": AnimSpec("wake", (0, 1, 2, 3), (0.5, 0.5, 0.9, 0.6), loop=False),
    "play": AnimSpec("play", (0, 1, 2, 3), (0.22, 0.22, 0.22, 0.3)),
    "follow": AnimSpec("follow", (0, 1, 2, 3), (0.25, 0.25, 0.25, 0.3), loop=False),
    "happy": AnimSpec("happy", (0, 1, 2, 3, 2, 1), (0.4, 0.35, 0.35, 0.5, 0.35, 0.35)),
    "carry": AnimSpec("carry", (0, 1), (0.45, 0.45)),
}


class Animator:
    """Plays one AnimSpec at a time, driven by elapsed time."""

    def __init__(self) -> None:
        self.name = ""
        self.spec: AnimSpec | None = None
        self.pos = 0
        self.elapsed = 0.0
        self.finished = False
        self._static: tuple[str, int] | None = None

    def play(self, name: str, restart: bool = True) -> None:
        if not restart and name == self.name and self._static is None:
            return
        self.name = name
        self.spec = SPECS[name]
        self.pos = 0
        self.elapsed = 0.0
        self.finished = False
        self._static = None

    def show(self, sheet: str, index: int) -> None:
        """Hold one specific frame (used for jumping and falling)."""
        self._static = (sheet, index)
        self.name = f"{sheet}:{index}"
        self.finished = True

    def update(self, dt: float) -> None:
        if self._static is not None or self.finished or self.spec is None:
            return
        spec = self.spec
        self.elapsed += dt
        while self.elapsed >= spec.durations[self.pos]:
            self.elapsed -= spec.durations[self.pos]
            nxt = self.pos + 1
            if nxt >= len(spec.frames):
                if not spec.loop:
                    self.finished = True
                    self.elapsed = 0.0
                    return
                nxt = spec.loop_from
            self.pos = nxt

    @property
    def frame(self) -> tuple[str, int]:
        if self._static is not None:
            return self._static
        assert self.spec is not None, "Animator.play() was never called"
        return self.spec.sheet, self.spec.frames[self.pos]
