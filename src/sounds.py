"""Dezente Töne, einmalig berechnet und über winsound abgespielt (kein Zusatzpaket nötig)."""
from __future__ import annotations

import array
import math
import sys
import wave
from pathlib import Path

RATE = 44100
# Name: [(Beginn s, Frequenz Hz, Dauer s, Lautstärke)]
NOTES = {"tick": [(0, 1318, 0.09, 0.5)], "done": [(0, 784, 0.16, 0.6), (0.09, 1175, 0.28, 0.6)], "start": [(0, 392, 0.5, 0.4), (0.12, 587, 0.5, 0.4), (0.26, 880, 0.8, 0.45)],
         "quest": [(0, 659, 0.2, 0.5), (0.1, 831, 0.2, 0.5), (0.2, 988, 0.5, 0.55)], "win": [(0, 523, 0.25, 0.5), (0.13, 659, 0.25, 0.5), (0.26, 784, 0.25, 0.5), (0.39, 1047, 0.9, 0.6)],
         "warn": [(0, 440, 0.18, 0.55), (0.24, 440, 0.18, 0.55)], "ping": [(0, 1568, 0.12, 0.5), (0.1, 2093, 0.3, 0.4)]}


def render(name: str, path: Path) -> None:
    notes = NOTES[name]
    n = int(RATE * (max(t + d for t, _, d, _ in notes) + 0.05))
    buf = array.array("d", bytes(8 * n))
    for t0, f, dur, vol in notes:
        a, k = int(t0 * RATE), int(dur * RATE)
        for i in range(k):
            t = i / RATE
            env = min(1, t / 0.006) * math.exp(-5 * t / dur) * (1 - i / k)
            buf[a + i] += vol * env * (math.sin(2 * math.pi * f * t) + 0.25 * math.sin(4 * math.pi * f * t) + 0.08 * math.sin(6 * math.pi * f * t))
    peak = max(1.0, max(map(abs, buf)))
    data = array.array("h", (int(v / peak * 0.32 * 32767) for v in buf))
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, RATE, n, "NONE", ""))
        w.writeframes(data.tobytes())


def play(name: str, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{name}.wav"
    if not f.exists():
        render(name, f)
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(str(f), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
