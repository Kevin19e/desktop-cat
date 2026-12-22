"""Each cat's name and how good friends you are.  The same rules as on Android and iPhone."""

from __future__ import annotations

from dataclasses import dataclass

LEVELS = ((0, "New friends"), (30, "Good friends"), (100, "Close friends"),
          (250, "Best friends"), (600, "Inseparable"))
POINTS = {"pet": 1, "feed": 3, "play": 2, "focus": 10}
PER_DAY = 40               # friendship takes time, not a hundred clicks
MAX_NAME = 20


@dataclass
class Friend:
    name: str = ""         # "" = not named yet
    points: int = 0
    day: str = ""          # the day "today" counts for, e.g. "2026-12-22"
    today: int = 0

    @property
    def level(self) -> int:
        return max(i for i, (needed, _) in enumerate(LEVELS) if self.points >= needed)

    @property
    def title(self) -> str:
        return LEVELS[self.level][1]

    @property
    def missing(self) -> int:
        """Points to the next level (0 = there is none)."""
        return LEVELS[self.level + 1][0] - self.points if self.level + 1 < len(LEVELS) else 0

    @property
    def affection(self) -> float:
        """Chance that the cat shows you a heart by itself."""
        return 0.06 * self.level

    def add(self, what: str, day: str) -> bool:
        """You did something nice.  True = you just became better friends."""
        if day != self.day:
            self.day, self.today = day, 0
        before = self.level
        gained = min(POINTS[what], PER_DAY - self.today)
        self.today += gained
        self.points += gained
        return self.level > before


def clean_name(text: str) -> str:
    return " ".join(text.split())[:MAX_NAME].strip()


def load_friends(data) -> dict[str, Friend]:
    """From the settings file, which may contain anything."""
    friends = {}
    for skin, entry in (data.items() if isinstance(data, dict) else ()):
        if not isinstance(entry, dict):
            continue
        name, points, day, today = (entry.get(k) for k in ("name", "points", "day", "today"))
        friends[str(skin)] = Friend(
            clean_name(name) if isinstance(name, str) else "",
            max(0, min(points, 10**6)) if type(points) is int else 0,
            day if isinstance(day, str) else "",
            max(0, min(today, PER_DAY)) if type(today) is int else 0)
    return friends
