"""Statistikseite des Spiels (Charakter → Overall, englische Oberfläche) aus einem Screenshot lesen."""
from __future__ import annotations

import itertools
import re

from PIL import Image, ImageOps

import extract_scan

FIELDS = ("raids", "ok", "dead", "mia", "left", "run")   # Raids, Survived, KIA, Missing in Action, AWOL, Run-throughs
GRID = (12, 16)
DIGITS = {   # Ziffern der Tarkov-Schrift im Raster, 0 = leer bis 9 = voll
    "0": "028999998200299877789920993000039980960000089990970000497790970001991790970007940790970049700790970099300790970596000790971980000790988930000790999600000790899200004980299877789810028999998100",
    "1": "000059400000000599500000005999500000008849500000001129500000000029500000000029500000000029500000000029500000000029500000000029500000000029500000000029500000000029500000005899977000005999997000",
    "2": "269999998100798777789810110000004980000000000890000000000790000000000890000000005970000000169810000001898100000049961000002798300000049961000000798300000000981000000000998777777760899999999960",
    "3": "999999999980777777789980000000069810000001796100000008960000000079600000000799654000000999999500000222228950000000000890000000000790000000000790000000000790100000003980997677769920589999999200",
    "4": "000003300000000008600000000039300000000078000000000195000000000592000000000870034000003930068000007800068000029400068000069100068000079999999980034444478440000000068000000000068000000000068000",
    "5": "899999999980998777777760990000000000990000000000990000000000990000000000998777775000999999999600000000018960000000001990000000000990000000000990000000000990220000005980999777789810368999996000",
    "6": "028999999630299777778970894000000110970000000000970000000000970000000000985555555000999999999700982222227960970000000890970000000790970000000790970000000690893000002990299777779920028999999200",
    "7": "899999999980777777777990000000000890000000004970000000019910000000069500000000298100000000892000000003960000000008910000000049500000000098000000000097000000000097000000000097000000000086000000",
    "8": "018999998100189877789810694000004980780000000890790000000890791000000990597222227960079999999700399777779930894000003980970000000790970000000790970000000790894000004980189877789820017999997100",
    "9": "018999998200189777779920894000002990970000000690970000000590970000000590980000000590894000000690189777777990018999999990000000000590000000000590000000000690110000001990697657779940369999999400",
}
_LABELS = {"raids": r"^raids$", "ok": r"^survived$", "dead": r"^kia$", "mia": r"^missing$", "left": r"^awol$", "run": r"^run.?throughs?$"}


def fits(v: dict) -> bool:
    """Im Spiel ergibt die Summe aller Ausgänge immer die Zahl der Raids."""
    return v.get("raids", 0) > 0 and v["raids"] == sum(v.get(k, 0) for k in FIELDS[1:])


def read(img: Image.Image) -> dict:
    """Werte der Statistikseite; leer, wenn sie nicht zu erkennen ist. "sure" = die Summe geht auf."""
    extract_scan._ensure_tesseract_configured()
    ocr = extract_scan.pytesseract
    g = img.convert("L")
    f = 2 if g.width < 2600 else 1
    big = ImageOps.invert(g.resize((g.width * f, g.height * f), Image.Resampling.LANCZOS))
    d = ocr.image_to_data(big, lang="eng", config="--psm 11", output_type=ocr.Output.DICT)
    where: dict[str, tuple] = {}
    for i, w in enumerate(d["text"]):
        for k, pat in _LABELS.items():
            if k not in where and re.match(pat, w.strip().lower()):
                where[k] = tuple(d[n][i] for n in ("left", "top", "width", "height"))
    if not {"raids", "ok"} <= where.keys():
        return {}
    gap = where["ok"][0] - where["raids"][0]   # Spaltenabstand als Maßstab
    seen = {k: _number(big, where[k], gap, k) if k in where else [(0, 0)] for k in FIELDS}
    if not all(seen.values()):
        return {}
    gone = [k for k in FIELDS if k not in where]
    best: tuple = ()
    for combo in itertools.product(*(seen[k] for k in FIELDS)):   # knappe Ziffern (8/9) entscheidet die Summe
        v = {k: n for k, (_, n) in zip(FIELDS, combo)}
        if len(gone) == 1:   # eine Beschriftung nicht erkannt: ihr Wert ergibt sich aus der Summe
            v[gone[0]] = max(0, v["raids"] - sum(v[k] for k in FIELDS[1:]))
        rank = (not fits(v), sum(c for c, _ in combo))
        if not best or rank < best[0]:
            best = (rank, v)
    return best[1] | {"sure": not best[0][0]}


def glyphs(cell: Image.Image) -> list[Image.Image]:
    """Einzelne Ziffern (schwarz auf weiß) von links nach rechts."""
    w, h = cell.size
    px, seen, boxes = cell.load(), set(), []
    for x in range(w):
        for y in range(h):
            if px[x, y] or (x, y) in seen:
                continue
            todo, box = [(x, y)], [x, y, x, y]
            seen.add((x, y))
            while todo:
                a, b = todo.pop()
                box = [min(box[0], a), min(box[1], b), max(box[2], a), max(box[3], b)]
                for q in ((a + i, b + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
                    if 0 <= q[0] < w and 0 <= q[1] < h and q not in seen and not px[q]:
                        seen.add(q)
                        todo.append(q)
            boxes.append(box)
    tall = max((b[3] - b[1] for b in boxes), default=0)
    return [cell.crop((b[0], b[1], b[2] + 1, b[3] + 1)) for b in boxes if tall > 12 and b[3] - b[1] > 0.8 * tall]


def shape(g: Image.Image) -> list[int]:
    """Ziffer auf ein kleines Raster bringen; das Seitenverhältnis bleibt erhalten."""
    wide = max(1, min(GRID[0], round(GRID[1] * g.width / g.height)))
    base = Image.new("L", GRID, 255)
    base.paste(g.resize((wide, GRID[1]), Image.Resampling.BOX), ((GRID[0] - wide) // 2, 0))
    return [9 - round(v / 255 * 9) for v in base.getdata()]


def _number(big: Image.Image, box: tuple, gap: float, k: str) -> list[tuple[int, int]]:
    """Mögliche Zahlen über einer Beschriftung mit ihrer Abweichung, beste zuerst."""
    x, y, w, _h = box
    mid = x + w / 2 + (gap * 0.12 if k == "mia" else -gap * 0.05)
    cell = big.crop((round(mid - gap * 0.32), round(y - gap * 0.2), round(mid + gap * 0.32), round(y - gap * 0.03)))
    size = 140 / cell.height
    cell = ImageOps.autocontrast(cell.resize((round(cell.width * size), 140), Image.Resampling.LANCZOS)).point(lambda v: 0 if v < 130 else 255)
    rows = [(0, "")]
    for g in glyphs(cell):
        s = shape(g)
        near = sorted((sum(abs(a - int(b)) for a, b in zip(s, t)), d) for d, t in DIGITS.items())[:2]
        if near[0][0] > 2.6 * len(s):
            return []
        rows = [(c + score, n + d) for c, n in rows for score, d in near if score < 1.6 * near[0][0] + 40]
    return [(c, int(n)) for c, n in sorted(rows)[:4] if 0 < len(n) < 6]
