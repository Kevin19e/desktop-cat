"""What makes each cat different: how often it does what, and how it feels about you."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Personality:
    motto: str = ""
    # multipliers for the behaviour weights in behavior.WEIGHTS (missing = 1)
    likes: dict[str, float] = field(default_factory=dict)
    pace: float = 1.0          # how long it stays with one thing (below 1 = restless)
    sleepy: float = 1.0        # how fast it gets tired
    nap: float = 1.0           # how long naps last
    chatty: float = 0.03       # chance of a little meow each time it picks something to do
    curious: float = 0.0       # chance of a "?" while looking around
    patience: int = 99         # pets in a row before it has had enough


DEFAULT = Personality()

PERSONALITIES: dict[str, Personality] = {
    "tabby": Personality(
        "Curious explorer", likes={"look": 2.5, "climb": 2.0, "walk": 1.3}, curious=0.5),
    "orange": Personality(
        "Pure chaos", likes={"run": 5.0, "play": 3.0, "jump": 4.0, "climb": 1.5, "sit": 0.5},
        pace=0.6, sleepy=0.7, nap=0.7),
    "tuxedo": Personality(
        "Very dignified", likes={"sit": 2.5, "run": 0.15, "jump": 0.3, "play": 0.4},
        pace=1.4, patience=4),
    "siamese": Personality(
        "Never stops talking", likes={"look": 1.5, "walk": 1.2}, chatty=0.4),
    "fluffy": Personality(
        "Professional napper", likes={"walk": 0.6, "run": 0.3, "jump": 0.4, "climb": 0.7},
        pace=1.5, sleepy=2.5, nap=1.6),
}


def personality_of(skin: str) -> Personality:
    return PERSONALITIES.get(skin, DEFAULT)
