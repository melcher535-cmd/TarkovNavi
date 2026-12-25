"""Preis per Taste: liest den Namen des Items unter dem Mauszeiger aus einem Bildausschnitt (Texterkennung)."""
from __future__ import annotations

import difflib
import re
import sys

from PIL import Image, ImageGrab, ImageOps

import extract_scan

KEYS = ("f6", "f7", "f8", "f9", "f10")
_fold = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "b", "é": "e", "0": "o", "1": "l", "|": "l", "i": "l"})


def norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", t.lower().translate(_fold))


def cursor() -> tuple[int, int]:
    if sys.platform != "win32":
        return 0, 0
    import ctypes
    from ctypes import wintypes
    p = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def grab() -> Image.Image:
    """Umgebung des Mauszeigers: Tarkov zeigt den Namen als Tooltip direkt daneben."""
    full, (x, y) = ImageGrab.grab(all_screens=False), cursor()
    k = full.height / 1080
    return full.crop((max(0, int(x - 330 * k)), max(0, int(y - 110 * k)), min(full.width, int(x + 640 * k)), min(full.height, int(y + 110 * k))))


def read(img: Image.Image) -> list[str]:
    extract_scan._ensure_tesseract_configured()
    g = img.convert("L")
    g = g.resize((g.width * 3, g.height * 3), Image.Resampling.LANCZOS)
    out = []
    for limit in (125, 90):   # heller Text auf dunklem Tooltip: hart trennen, dann bleibt vom Hintergrund nichts übrig
        im = ImageOps.invert(g.point(lambda v, t=limit: 255 if v > t else 0))
        out += extract_scan.pytesseract.image_to_string(im, lang="eng", config="--psm 11").splitlines()
    return [t for t in dict.fromkeys(x.strip() for x in out) if len(norm(t)) >= 3]


class Names:
    """Schnelle unscharfe Suche über alle Item-Namen (deutsch und englisch)."""

    def __init__(self, check: dict):
        self.names: dict[str, str] = {}
        for i, it in check.items():
            for n in {it["name"]["en"], it["name"].get("de") or it["name"]["en"]}:
                self.names.setdefault(norm(n), i)
        self.grams: dict[str, set[str]] = {}
        for n in self.names:
            for g in self._grams(n):
                self.grams.setdefault(g, set()).add(n)

    @staticmethod
    def _grams(n):
        return {n[k:k + 3] for k in range(len(n) - 2)}

    def find(self, lines: list[str]) -> str:
        """ID des am besten passenden Items oder leer."""
        best, hit = 0.0, ""
        rows = [norm(t) for t in lines] + [norm(a + b) for a, b in zip(lines, lines[1:])]   # Namen brechen um
        for t in rows:
            if len(t) < 5:
                continue
            count: dict[str, int] = {}
            for g in self._grams(t):
                for n in self.grams.get(g, ()):
                    count[n] = count.get(n, 0) + 1
            for n in sorted(count, key=lambda n: -count[n] / max(len(n), len(t)))[:12]:
                r = difflib.SequenceMatcher(None, t, n, autojunk=False).ratio() + min(len(n), 30) / 1000
                if r > best:
                    best, hit = r, n
        return self.names[hit] if best >= 0.8 else ""
