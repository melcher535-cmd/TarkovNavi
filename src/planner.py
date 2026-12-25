"""Reine Rechenlogik für Raid-Werkzeuge und Planung (ohne Oberfläche, gut testbar)."""
from __future__ import annotations

import math
import time

WALK = 3.2          # Meter je Sekunde: zügiges Laufen mit Umwegen gegenüber der Luftlinie
STOP = 40           # Sekunden je Stopp


def route_minutes(metres: float, stops: int) -> int:
    return max(1, round((metres / WALK + stops * STOP) / 60))


def trim(start, steps: list[dict], end: dict | None, minutes: float) -> tuple[list[str], int]:
    """Stopps weglassen, bis die Zeit reicht: jeweils den, der am meisten spart. (IDs, neue Dauer)."""
    left, out = list(steps), []

    def total(rows):
        pts = [start] + [(s["wx"], s["wz"]) for s in rows] + ([(end["wx"], end["wz"])] if end else [])
        return route_minutes(sum(math.dist(a, b) for a, b in zip(pts, pts[1:])), len(rows))
    while left and total(left) > minutes:
        k = min(range(len(left)), key=lambda i: (total(left[:i] + left[i + 1:]), left[i].get("optional") is not True))
        out.append(left.pop(k)["id"])
    return out, total(left)


def day_plan(raids: list[dict], hours: float, average: dict[str, float], overhead=7) -> list[dict]:
    """So viele Raids aus dem Raid-Plan, wie in die Zeit passen (Dauer aus dem Tagebuch, sonst Schätzung)."""
    out, left = [], hours * 60
    for r in raids:
        need = round(average.get(r["map"]) or max(12, (r.get("duration") or 35) * 0.65)) + overhead
        if need <= left:
            out.append({**r, "minutes": need})
            left -= need
    return out


class Prices:
    """Günstigster Kauf und bester Verkauf je Item."""

    def __init__(self, check: dict, market: str, level: int, trader: int = 4):
        self.c, self.m, self.lv, self.flea = check, market, trader, level >= 15

    def buy(self, i: str) -> int:
        it = self.c.get(i)
        if not it:
            return 0
        offers = ([it["buy"][0]] if it.get("buy") and it["buy"][2] <= self.lv else []) + ([it[self.m]] if self.flea and it[self.m] else [])
        return min(offers, default=0)

    def sell(self, i: str) -> int:
        it = self.c.get(i)
        return max(it["tp"], it[self.m] if self.flea else 0) if it else 0


def trades(rows: list[dict], p: Prices, crafts=False, level=4, stations: dict | None = None) -> list[dict]:
    """Tausch bzw. Herstellung mit Kosten, Wert und Gewinn; unbekannte Preise fallen heraus."""
    out = []
    for t in rows:
        if t["quest"] or (not crafts and t["lv"] > level) or (crafts and stations is not None and stations.get(t["who"], 0) < t["lv"]):
            continue
        parts = [p.buy(i) * n for i, n in t["in"] if n]
        i, n = t["out"]
        value, direct = p.sell(i) * n, p.buy(i) * n
        if not parts or not all(parts) or not value:
            continue
        cost = sum(parts)
        out.append({"t": t, "cost": cost, "value": value, "profit": value - cost, "save": direct - cost if direct else 0,
                    "hour": round((value - cost) / max(t["time"] / 3600, 0.25)) if crafts else 0})
    return sorted(out, key=lambda r: -(r["hour"] if crafts else r["profit"]))


def hideout(stations: list[dict], levels: dict[str, int], have: dict[str, int], p: Prices) -> list[dict]:
    """Nächste Ausbaustufe je Station: Kosten der fehlenden Items und was noch blockiert."""
    out = []
    for s in stations:
        cur = levels.get(s["id"], 0)
        if cur >= len(s["levels"]):
            continue
        info = s["info"][cur] if cur < len(s.get("info", [])) else {"stations": [], "traders": [], "money": 0, "time": 0}
        miss = [(r["id"], r["count"] - have.get(r["id"], 0), r["fir"]) for r in s["levels"][cur] if r["count"] > have.get(r["id"], 0)]
        out.append({"id": s["id"], "level": cur + 1, "missing": miss, "cost": info["money"] + sum(p.buy(i) * n for i, n, _ in miss), "time": info["time"],
                    "blocked": [(i, lv) for i, lv in info["stations"] if levels.get(i, 0) < lv], "traders": info["traders"]})
    return sorted(out, key=lambda r: (bool(r["blocked"]), r["cost"]))


# ---------- Erfolge ----------
def _raids(d, **kw):
    return sum(all(r.get(k) == v for k, v in kw.items()) for r in d["raids"])


def _streak(rows):
    best = cur = 0
    for r in rows:
        cur = cur + 1 if r.get("result") in ("ok", "run") else 0 if r.get("result") == "dead" else cur
        best = max(best, cur)
    return best


ACHIEVEMENTS = [  # (Schlüssel, Symbol, Ziel, Zähler)
    ("first", "flag", 1, lambda d: len(d["raids"])), ("raids50", "map", 50, lambda d: len(d["raids"])), ("raids200", "map", 200, lambda d: len(d["raids"])),
    ("hours24", "clock", 24, lambda d: sum(r["minutes"] for r in d["raids"]) // 60), ("customs", "building-2", 10, lambda d: _raids(d, map="customs")),
    ("woods", "compass", 10, lambda d: _raids(d, map="woods")), ("ice", "ship", 5, lambda d: _raids(d, map="icebreaker")),
    ("allmaps", "layers", 10, lambda d: len({r["map"] for r in d["raids"]})), ("stops25", "route", 25, lambda d: sum(r.get("stops", 0) for r in d["raids"])),
    ("stops200", "route", 200, lambda d: sum(r.get("stops", 0) for r in d["raids"])), ("big", "footprints", 6, lambda d: max((r.get("stops", 0) for r in d["raids"]), default=0)),
    ("streak5", "sparkles", 5, lambda d: _streak(d["raids"])), ("quests25", "list-checks", 25, lambda d: d["quests"]), ("quests100", "list-checks", 100, lambda d: d["quests"]),
    ("quests300", "star", 300, lambda d: d["quests"]), ("kappa", "trophy", 1, lambda d: d["kappa"]), ("chapter", "book-open", 1, lambda d: d["chapters"]),
    ("story", "book-open", 10, lambda d: d["chapters"]), ("hideout", "hammer", 1, lambda d: d["hideout"]), ("gunsmith", "crosshair", 5, lambda d: d["builds"]),
    ("squad", "users", 1, lambda d: d["squad"]), ("night", "moon", 5, lambda d: sum(time.localtime(r["start"]).tm_hour < 5 for r in d["raids"])),
]


def achievements(d: dict) -> list[dict]:
    return [{"key": k, "icon": icon, "goal": goal, "value": min(goal, v := int(count(d))), "on": v >= goal} for k, icon, goal, count in ACHIEVEMENTS]


def week(raids: list[dict], now: float | None = None) -> dict:
    """Zusammenfassung der letzten sieben Tage."""
    since = (now or time.time()) - 7 * 86400
    rows = [r for r in raids if r["start"] >= since]
    maps: dict[str, int] = {}
    for r in rows:
        maps[r["map"]] = maps.get(r["map"], 0) + 1
    marked = [r["result"] for r in rows if r.get("result")]
    return {"raids": len(rows), "minutes": sum(r["minutes"] for r in rows), "stops": sum(r.get("stops", 0) for r in rows), "quests": sum(len(r.get("quests", [])) for r in rows),
            "map": max(sorted(maps), key=maps.get, default=""), "mapCount": max(maps.values(), default=0), "longest": max((r["minutes"] for r in rows), default=0),
            "rate": round(100 * sum(m != "dead" for m in marked) / len(marked)) if marked else -1}
