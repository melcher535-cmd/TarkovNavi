"""Kartenbilder: SVG-Karten im Apple-Karten-Farbschema rastern bzw. Kachelkarten zusammensetzen.

Quelle: tarkov.dev (SVG: Shebuka, CC BY-NC-SA 4.0). Das Umfärben über die gemeinsamen
CSS-Klassen ist in deren README ausdrücklich vorgesehen.
"""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET

LONG_SIDE = 6000   # Pixel der langen Bildseite bei SVG-Karten
TILE_ZOOM = 4

_STROKES = """
.map_border{fill:none;stroke:%(border)s;stroke-width:1.2}
.fence{fill:none;stroke:%(fence)s;stroke-width:.7}
.road_tarmac{fill:none;stroke:%(road)s}
.road_gravel{fill:none;stroke:%(path)s}
.road_small{stroke-width:5}.road_medium{stroke-width:8}.road_large{stroke-width:12}
.railroad{fill:none;stroke:%(rail)s;stroke-dasharray:6;stroke-width:2.4}
.powerline{fill:none;stroke:%(power)s;stroke-width:1.2;stroke-miterlimit:10;stroke-dasharray:6,6}
.danger{fill:#ff453a;fill-opacity:.16;stroke:#ff453a;stroke-dasharray:4,2;stroke-width:1.2}
.danger_small{fill:#ff453a;fill-opacity:.16;stroke:#ff453a;stroke-dasharray:1,.5;stroke-width:.3}
"""
_FILLS = ("trees", "cement", "land", "rock", "water", "wood", "tarmac", "gravel", "building",
          "floor", "locked", "task", "stairs")

PALETTES = {
    "dark": dict(trees="#25392d", cement="#44464b", land="#2b322e", rock="#4b4a45", water="#1d4060",
                 wood="#6b5136", tarmac="#3b3d43", gravel="#4d4638", building="#5d616a", floor="#7a7f89",
                 locked="#8d6a3a", task="#0a84ff", stairs="#ffd60a", border="#55585f", fence="#6d7a70",
                 road="#575b64", path="#5b5141", rail="#7d6a62", power="#8a7a35", bg="#1c1c1e"),
    "light": dict(trees="#bfe0b4", cement="#e4e3df", land="#dcebd2", rock="#d8d3c4", water="#9fd0f0",
                  wood="#c9a77c", tarmac="#d3d6db", gravel="#e8dcc0", building="#b4b9c4", floor="#d9dce2",
                  locked="#e3b778", task="#007aff", stairs="#f5b800", border="#b9bcc4", fence="#a9b8a6",
                  road="#ffffff", path="#efe2c2", rail="#b39b90", power="#d8c36a", bg="#f2f2f7"),
}
PALETTES["blueprint"] = dict(trees="#1b4a7e", cement="#2a62a0", land="#174273", rock="#235790", water="#0d2c52", wood="#4f8ac4", tarmac="#205289", gravel="#1f4f84",
                             building="#6ea5da", floor="#a6cbef", locked="#ffd166", task="#ffffff", stairs="#ffd166", border="#8fbbe6", fence="#5f96cd", road="#9cc4ec",
                             path="#5487bd", rail="#8fbbe6", power="#ffd166", bg="#12355f")
PALETTES["night"] = dict(trees="#0f2a12", cement="#1c4a20", land="#0c200e", rock="#173c1a", water="#051407", wood="#2b6a2f", tarmac="#173d1a", gravel="#15371a",
                         building="#3f9a45", floor="#6fd276", locked="#d8ff6b", task="#eaffea", stairs="#d8ff6b", border="#4fb556", fence="#2d7332", road="#2f7d35",
                         path="#235c27", rail="#4fb556", power="#a5e05a", bg="#060f07")
PALETTES["paper"] = dict(trees="#c9cf9f", cement="#e0d3b4", land="#ebe0c2", rock="#d2c09a", water="#a9c4bd", wood="#b98f60", tarmac="#d8c8a4", gravel="#e2cf9f",
                         building="#a58a63", floor="#cdb78d", locked="#b5532f", task="#8c2f1b", stairs="#8c2f1b", border="#8f7a55", fence="#b09c74", road="#fbf3dc",
                         path="#d9bf8a", rail="#8f6f4d", power="#b5532f", bg="#f3ead2")
STYLES = ("auto", "blueprint", "night", "paper", "satellite")
_NS = "{http://www.w3.org/2000/svg}"


def _css(theme: str) -> str:
    p = PALETTES[theme]
    return "".join(f".{k}{{fill:{p[k]}}}" for k in _FILLS) + _STROKES % p


def styled_svg(svg: str, cfg: dict, layer: int, theme: str) -> bytes:
    """layer 0 = Grundebene, sonst Index+1 in cfg['layers'] (Grundebene bleibt gedimmt sichtbar)."""
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    root = ET.fromstring(svg)
    for st in root.iter(_NS + "style"):
        if st.get("id") == "style_common":
            st.text = _css(theme)
    layers = cfg.get("layers") or []
    floors = {l["svgLayer"] for l in layers if l.get("svgLayer")}
    active = layers[layer - 1].get("svgLayer") if layer else None
    for g in list(root):
        gid = g.get("id")
        if gid in floors and gid != active:
            root.remove(g)
        elif active and g.tag == _NS + "g" and gid != active:
            g.set("opacity", "0.3")
    return ET.tostring(root)


# ---------- Koordinaten ----------
def _rot(cfg: dict, x: float, z: float) -> tuple[float, float]:
    a = math.radians(cfg.get("coordinateRotation") or 0)
    return x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)


def _plane(cfg: dict, x: float, z: float) -> tuple[float, float]:
    """Spielkoordinate -> Leaflet-Ebene (Zoom 0) wie auf tarkov.dev."""
    rx, rz = _rot(cfg, x, z)
    sx, mx, sy, my = cfg["transform"]
    return sx * rx + mx, -sy * rz + my


def geometry(cfg: dict) -> dict:
    """Bildgröße (w, h) sowie Nullpunkt und Faktor Ebene -> Bildpixel."""
    vector = bool(cfg.get("svgPath"))
    b = (cfg.get("svgBounds") if vector else None) or cfg["bounds"]
    c = [_plane(cfg, x, z) for x in (b[0][0], b[1][0]) for z in (b[0][1], b[1][1])]
    x0, y0 = min(p[0] for p in c), min(p[1] for p in c)
    w, h = max(p[0] for p in c) - x0, max(p[1] for p in c) - y0
    if vector:
        k = LONG_SIDE / max(w, h)
    else:
        k = float(2 ** TILE_ZOOM)
        pad = 0.04 * max(w, h)
        x0, y0, w, h = max(x0 - pad, 0), max(y0 - pad, 0), w + 2 * pad, h + 2 * pad
        k *= 1.0
    return {"x0": x0, "y0": y0, "k": k, "w": round(w * k), "h": round(h * k),
            "ppm": k * abs(cfg["transform"][0])}


def to_px(cfg: dict, geo: dict, x: float, z: float) -> tuple[float, float]:
    px, py = _plane(cfg, x, z)
    return (px - geo["x0"]) * geo["k"], (py - geo["y0"]) * geo["k"]


def floor_of(cfg: dict, pos: dict) -> int:
    """Stockwerk (Layer-Index, 0 = Grundebene) anhand der Höhe und der Gebäudegrenzen."""
    y = pos.get("y")
    if y is None:
        return 0
    base = cfg.get("heightRange")
    for i, layer in enumerate(cfg.get("layers") or []):
        for ext in layer.get("extents") or []:
            lo, hi = ext["height"]
            if not lo <= y < hi:
                continue
            boxes = ext.get("bounds")
            if not boxes:
                if base and base[0] <= y < base[1]:
                    continue
                return i + 1
            for box in boxes:
                (ax, az), (bx, bz) = box[0], box[1]
                if min(ax, bx) <= pos["x"] <= max(ax, bx) and min(az, bz) <= pos["z"] <= max(az, bz):
                    return i + 1
    return 0


def render_svg(svg: str, cfg: dict, layer: int, theme: str, out_path: str) -> None:
    from PySide6.QtCore import QByteArray
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    geo = geometry(cfg)
    r = QSvgRenderer(QByteArray(styled_svg(svg, cfg, layer, theme)))
    if not r.isValid():
        raise ValueError("SVG-Karte ist beschädigt")
    from PySide6.QtCore import Qt
    r.setAspectRatioMode(Qt.AspectRatioMode.IgnoreAspectRatio)
    img = QImage(geo["w"], geo["h"], QImage.Format.Format_RGB32)
    img.fill(QColor(PALETTES[theme]["bg"]))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r.render(p)
    p.end()
    if not img.save(out_path, "JPG", 90):
        raise OSError(f"Kartenbild konnte nicht gespeichert werden: {out_path}")


def render_sketch(cfg: dict, theme: str, out_path) -> None:
    """Schematischer Grundriss: wo es bekannte Punkte gibt, ist begehbarer Raum. Mit Raster zur Orientierung."""
    from PIL import Image, ImageDraw, ImageFilter
    p, geo = PALETTES.get(theme, PALETTES["dark"]), geometry(cfg)
    pts = [to_px(cfg, geo, x, z) for x, z in cfg["sketch"]]
    r = 9 * geo["ppm"]
    mask = Image.new("L", (geo["w"], geo["h"]))
    d = ImageDraw.Draw(mask)
    for i, a in enumerate(pts):
        d.ellipse((a[0] - r, a[1] - r, a[0] + r, a[1] + r), fill=255)
        for b in pts[i + 1:]:
            if math.dist(a, b) < 3.2 * r:
                d.line((*a, *b), fill=255, width=round(r * 1.1))
    mask = mask.filter(ImageFilter.GaussianBlur(r / 4)).point(lambda v: 255 if v > 120 else 0).filter(ImageFilter.GaussianBlur(1.5))
    edge = mask.filter(ImageFilter.MaxFilter(9))
    im = Image.new("RGB", mask.size, p["bg"])
    g = ImageDraw.Draw(im)
    step = 25 * geo["ppm"]
    for k in range(int(geo["w"] / step) + 1):
        g.line((k * step, 0, k * step, geo["h"]), fill=p["land"], width=2)
    for k in range(int(geo["h"] / step) + 1):
        g.line((0, k * step, geo["w"], k * step), fill=p["land"], width=2)
    im.paste(p["border"], mask=edge)
    im.paste(p["cement"], mask=mask)
    im.save(out_path, "JPEG", quality=90)


def tile_list(cfg: dict, layer: int) -> list[tuple[str, int, int]]:
    """(URL, Zielposition x, y) aller Kacheln, die den Kartenausschnitt abdecken."""
    path = (cfg["layers"][layer - 1] if layer else cfg)["tilePath"]
    ts = cfg.get("tileSize") or 256
    g = geometry(cfg)
    ox, oy = g["x0"] * g["k"], g["y0"] * g["k"]
    out = []
    for tx in range(int(ox // ts), int((ox + g["w"]) // ts) + 1):
        for ty in range(int(oy // ts), int((oy + g["h"]) // ts) + 1):
            if tx >= 0 and ty >= 0:
                out.append((re.sub(r"\{(\w)\}", lambda m: str({"z": TILE_ZOOM, "x": tx, "y": ty}[m[1]]), path),
                            round(tx * ts - ox), round(ty * ts - oy)))
    return out


def detail(cfg: dict, geo: dict, layer: int, max_zoom: int, box: tuple[float, float, float, float], scale: float, limit=60) -> list[dict]:
    """Schärfere Kacheln für den sichtbaren Ausschnitt (box in Bildpixeln), wenn das Grundbild nicht mehr reicht."""
    lay = layer if layer and cfg["layers"][layer - 1].get("tilePath") else 0
    path = (cfg["layers"][lay - 1] if lay else cfg).get("tilePath")
    need = scale * geo["k"]   # Bildschirmpixel je Planeinheit; Zoomstufe z liefert 2^z
    if not path or need <= 2 ** TILE_ZOOM * 1.05:
        return []
    ts, z = cfg.get("tileSize") or 256, min(max_zoom, math.ceil(math.log2(need) - 0.2))
    x0, y0, x1, y1 = max(0, box[0]), max(0, box[1]), min(geo["w"], box[2]), min(geo["h"], box[3])
    while z > TILE_ZOOM:
        side = ts / 2 ** z
        cols = range(max(0, int((x0 / geo["k"] + geo["x0"]) // side)), int((x1 / geo["k"] + geo["x0"]) // side) + 1)
        rows = range(max(0, int((y0 / geo["k"] + geo["y0"]) // side)), int((y1 / geo["k"] + geo["y0"]) // side) + 1)
        if len(cols) * len(rows) <= limit:
            break
        z -= 1
    if z <= TILE_ZOOM or x1 <= x0 or y1 <= y0:
        return []
    size = side * geo["k"]
    mx, my = (x0 / geo["k"] + geo["x0"] + x1 / geo["k"] + geo["x0"]) / 2 / side, (y0 / geo["k"] + geo["y0"] + y1 / geo["k"] + geo["y0"]) / 2 / side
    out = [{"url": re.sub(r"\{(\w)\}", lambda m, x=tx, y=ty: str({"z": z, "x": x, "y": y}[m[1]]), path), "level": z, "x": (tx * side - geo["x0"]) * geo["k"], "y": (ty * side - geo["y0"]) * geo["k"], "size": size,
            "far": abs(tx + 0.5 - mx) + abs(ty + 0.5 - my)} for tx in cols for ty in rows]
    return sorted(out, key=lambda t: t["far"])


def from_px(cfg: dict, geo: dict, px: float, py: float) -> tuple[float, float]:
    """Umkehrung von to_px."""
    sx, mx, sy, my = cfg["transform"]
    rx, rz = (px / geo["k"] + geo["x0"] - mx) / sx, -(py / geo["k"] + geo["y0"] - my) / sy
    a = math.radians(cfg.get("coordinateRotation") or 0)
    return rx * math.cos(a) + rz * math.sin(a), -rx * math.sin(a) + rz * math.cos(a)
