"""Tiny synthesized sound effects (no audio files, no extra dependencies).

Sounds are generated on first use with the standard library and played on a
background thread, so the UI never blocks: with ``winsound`` on Windows,
``afplay`` on macOS and ``paplay``/``aplay`` on Linux.  If none of these is
available the player silently does nothing.
"""

from __future__ import annotations

import io
import logging
import math
import queue
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import wave
from pathlib import Path

log = logging.getLogger(__name__)

try:
    import winsound
except ImportError:  # not Windows
    winsound = None

RATE = 22050
SOUNDS = ("meow", "mew", "purr", "crunch", "chirp", "hop")


def find_backend() -> str | None:
    """How this system plays a WAV: "winsound", or the path of a command-line player."""
    if winsound is not None:
        return "winsound"
    candidates = ("afplay",) if sys.platform == "darwin" else ("paplay", "aplay")
    for name in candidates:
        path = shutil.which(name)
        if path:
            return path
    return None


def _envelope(i: int, n: int, attack: float, release: float) -> float:
    t = i / RATE
    end = n / RATE
    a = min(1.0, t / attack) if attack > 0 else 1.0
    r = min(1.0, (end - t) / release) if release > 0 else 1.0
    return max(0.0, a * r)


def _meow(dur: float = 0.62, pitch: float = 1.0) -> list[float]:
    n = int(RATE * dur)
    out, phase = [], 0.0
    for i in range(n):
        u = i / n
        f0 = 430 + 330 * math.sin(math.pi * u ** 0.75) * (1 - 0.35 * u)
        f0 *= pitch
        f0 += 9 * math.sin(2 * math.pi * 6 * i / RATE)
        formant = 800 + 900 * math.sin(math.pi * min(1.0, u * 1.3))   # "mi-a-ow"
        phase += 2 * math.pi * f0 / RATE
        s = 0.0
        for k in range(1, 8):
            weight = math.exp(-((k * f0 - formant) / 650) ** 2) + 0.35 / k
            s += weight * math.sin(k * phase)
        out.append(s * _envelope(i, n, 0.05, 0.22))
    return out


def _purr() -> list[float]:
    dur = 1.5
    n = int(RATE * dur)
    rng = random.Random(7)
    out, lp = [], 0.0
    for i in range(n):
        t = i / RATE
        lp += 0.05 * (rng.uniform(-1, 1) - lp)                  # rumbly noise
        pulse = (0.5 + 0.5 * math.sin(2 * math.pi * 24 * t)) ** 3
        breath = 0.65 + 0.35 * math.sin(2 * math.pi * 0.9 * t)
        tone = 0.25 * math.sin(2 * math.pi * 110 * t) + 0.12 * math.sin(2 * math.pi * 165 * t)
        out.append((lp * 6 + tone) * pulse * breath * _envelope(i, n, 0.2, 0.3))
    return out


def _crunch() -> list[float]:
    rng = random.Random(3)
    n = int(RATE * 0.42)
    out = [0.0] * n
    for start in (0.0, 0.14, 0.27):
        s0 = int(start * RATE)
        prev = 0.0
        for j in range(int(0.07 * RATE)):
            if s0 + j >= n:
                break
            noise = rng.uniform(-1, 1)
            hp = noise - prev                                    # crispy high-pass
            prev = noise
            out[s0 + j] += hp * math.exp(-j / RATE * 55)
    return out


def _sweep(f_start: float, f_end: float, dur: float, harmonic: float) -> list[float]:
    n = int(RATE * dur)
    out, phase = [], 0.0
    for i in range(n):
        u = i / n
        f = f_start + (f_end - f_start) * u * u
        phase += 2 * math.pi * f / RATE
        s = math.sin(phase) + harmonic * math.sin(2 * phase)
        out.append(s * _envelope(i, n, 0.01, dur * 0.5))
    return out


GENERATORS = {
    "meow": _meow,
    "mew": lambda: _meow(0.34, 1.35),
    "purr": _purr,
    "crunch": _crunch,
    "chirp": lambda: _sweep(700, 1500, 0.18, 0.3),
    "hop": lambda: _sweep(260, 540, 0.13, 0.15),
}


LOUDNESS = {"mew": 0.4}      # said to itself, not to you; the others are 1.0


def render_wav(name: str, volume: float) -> bytes:
    samples = GENERATORS[name]()
    peak = max(1e-9, max(abs(s) for s in samples))
    gain = 0.9 * LOUDNESS.get(name, 1.0) * max(0.0, min(1.0, volume)) / peak
    data = struct.pack(f"<{len(samples)}h", *(int(s * gain * 32767) for s in samples))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)
    return buf.getvalue()


class SoundPlayer:
    """Plays one sound at a time on a worker thread; extra requests are dropped."""

    def __init__(self, enabled: bool = True, volume: float = 0.55) -> None:
        self.enabled = enabled
        self.volume = volume
        self._cache: dict[tuple[str, float], bytes] = {}
        self._files: dict[tuple[str, float], Path] = {}
        self._queue: queue.Queue[str | None] = queue.Queue(maxsize=1)
        self._thread: threading.Thread | None = None
        self.backend = find_backend()
        if self.backend is None:
            log.warning("No audio player found; sounds are disabled")

    @property
    def available(self) -> bool:
        return self.backend is not None

    def play(self, name: str) -> None:
        if not (self.enabled and self.available) or name not in GENERATORS:
            return
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="sound", daemon=True)
            self._thread.start()
        try:
            self._queue.put_nowait(name)
        except queue.Full:
            pass

    def _run(self) -> None:
        while True:
            name = self._queue.get()
            if name is None:
                return
            try:
                key = (name, round(self.volume, 2))
                data = self._cache.get(key)
                if data is None:
                    data = render_wav(name, self.volume)
                    self._cache[key] = data
                if self.backend == "winsound":
                    winsound.PlaySound(data, winsound.SND_MEMORY | winsound.SND_NODEFAULT)
                else:
                    subprocess.run([self.backend, str(self._wav_file(key, data))], timeout=15,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:  # never let audio problems kill the thread
                log.exception("Could not play sound %r", name)

    def _wav_file(self, key: tuple[str, float], data: bytes) -> Path:
        """Command-line players need a file; each sound/volume is written once per run."""
        path = self._files.get(key)
        if path is None or not path.exists():
            folder = Path(tempfile.gettempdir()) / "DesktopCat-sounds"
            folder.mkdir(exist_ok=True)
            path = folder / f"{key[0]}-{int(key[1] * 100)}.wav"
            path.write_bytes(data)
            self._files[key] = path
        return path

    def shutdown(self) -> None:
        if self._thread is not None:
            try:
                self._queue.put_nowait(None)
            except queue.Full:
                pass
