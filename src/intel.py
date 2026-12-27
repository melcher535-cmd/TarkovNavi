"""Daten und Rechenlogik ab Version 4: Loot-Runde, Trefferrechner, Ausrüstung, Bosse, Level-Planer, Neuigkeiten.

Alles ohne Oberfläche. Schätzwerte (Behälter, Rüstungsformel) sind als solche benannt.
"""
from __future__ import annotations

import math
import random
import re

# Geschätzter Ertrag je Behälter in Rubel und wofür er gut ist. Die Spieldaten nennen nur Art und Ort.
CONTAINERS = {
    "safe": (38, "money"), "bank-safe": (45, "money"), "cash-register": (16, "money"), "bank-cash-register": (18, "money"), "drawer": (12, "money"),
    "jacket": (15, "money keys"), "duffle-bag": (22, "money gear"), "plastic-suitcase": (18, "money"), "pc-block": (26, "tech"), "toolbox": (15, "tech"),
    "technical-supply-crate": (34, "tech"), "weapon-box": (30, "gear"), "wooden-crate": (10, "tech"), "grenade-box": (12, "gear"), "wooden-ammo-box": (14, "gear"),
    "medbag-smu06": (18, "med"), "medcase": (18, "med"), "medical-supply-crate": (30, "med"), "ration-supply-crate": (12, "med"), "buried-barrel-cache": (24, "money gear"),
    "ground-cache": (22, "money gear"), "dead-scav": (14, "gear"), "scav-body": (14, "gear"), "pmc-body": (26, "gear"), "civilian-body": (14, "money keys"), "lab-technician-body": (24, "keys tech")}
MEDS = re.compile(r"med", re.I)
MAX_LOOSE = 90
LOOSE_CHANCE = 0.12   # loser Loot liegt nur manchmal da


# ---------- Daten aufbereiten ----------
def _price(d) -> int:
    if not d:
        return 0
    best = max((s.get("priceRUB") or 0 for s in d.get("sellToTrader") or []), default=0)
    return max(best, 0 if "noFlea" in d.get("types", []) else d.get("avg24hPrice") or d.get("lastLowPrice") or 0)


def build(src: dict, lang, merge: dict) -> dict:
    """lang(en, de) liefert eine Übersetzungsfunktion wie in data_fetch."""
    raw, items = src["maps"], src["regular/items"]["items"]
    pve, season, t, names = src["pve/items"]["items"], src.get("pvp-season/items", {}).get("items", {}), lang(src["maps_en"], src["maps_de"]), lang(src["items_en"], src["items_de"])
    traders = lang(src["traders_en"])
    kinds, index = [], {}
    for k in (raw.get("lootContainers") or {}).values():
        slug = k.get("normalizedName") or ""
        value, tags = CONTAINERS.get(slug, (18, "med") if MEDS.search(slug) else (12, "money"))
        index[k["id"]] = len(kinds)
        kinds.append({"name": t(k["name"], slug), "value": value * 1000, "tags": tags.split()})
    boxes: dict[str, list] = {}
    loose: dict[str, list] = {}
    for m in raw["maps"].values():
        mid = merge.get(m["normalizedName"], m["normalizedName"])
        if mid in boxes and m["normalizedName"] != mid and m["normalizedName"] != "ground-zero-21":
            continue   # Nacht- und Einsteigerfassung derselben Karte
        boxes[mid] = [[index[c["lootContainer"]], *(round(c["position"][a], 1) for a in "xyz")] for c in m.get("lootContainers") or [] if c.get("lootContainer") in index and c.get("position")]
        spots = []
        for l in m.get("lootLoose") or []:
            ids = [i for i in l.get("items") or [] if i in items]
            if ids and l.get("position"):
                values = sorted((_price(items[i]) for i in ids), reverse=True)
                spots.append((round(sum(values) / len(values)), max(ids, key=lambda i: _price(items[i])), len(ids), *(round(l["position"][a], 1) for a in "xyz")))
        loose[mid] = [[v, i, n, x, y, z] for v, i, n, x, y, z in sorted(spots, reverse=True)[:MAX_LOOSE] if v >= 15000]
    return {"kinds": kinds, "boxes": boxes, "loose": loose, "mobs": _mobs(raw, items, t), "gear": _gear(items, (pve, season), names, src["items_en"], traders),
            "levels": [r["exp"] for r in src["regular/items"].get("playerLevels") or []]}


def _mobs(raw, items, t) -> dict:
    out = {}
    for b in (raw.get("mobs") or {}).values():
        health = {h.get("id") or h.get("bodyPart"): h["max"] for h in b.get("health") or []}
        if not health:
            continue
        chest, head = [], []
        for e in b.get("equipment") or []:
            for i in [e["item"]] + [c["item"] for c in e.get("contains") or []]:
                p = (items.get(i) or {}).get("properties") or {}
                kind, cls = p.get("propertiesType"), p.get("class") or 0
                if cls and kind == "ItemPropertiesHelmet":
                    head.append(cls)
                elif cls and kind in ("ItemPropertiesArmor", "ItemPropertiesChestRig"):
                    chest.append(cls)
        loot = sorted({i["id"]: (i.get("attributes") or {}).get("prevalence") or 0 for i in b.get("items") or []}.items(), key=lambda x: -x[1] * _price(items.get(x[0])))[:5]
        out[t(b["name"])["en"]] = {"hp": sum(health.values()), "chest": health.get("Chest", 85), "head": health.get("Head", 35), "armor": max(set(chest), key=chest.count) if chest else 0,
                                   "helmet": max(set(head), key=head.count) if head else 0, "pic": b.get("imagePortraitLink") or "", "loot": [[i, round(p)] for i, p in loot if p and _price(items.get(i))]}
    return out


def _gear(items, others, names, en, traders) -> list[dict]:
    sets = {}
    for d in items.values():   # Rüstungen verkaufen die Händler als fertiges Set mit Platten
        p = d.get("properties") or {}
        if p.get("propertiesType") == "ItemPropertiesPreset" and p.get("default"):
            sets[p.get("baseItem")] = d
    kinds = {"ItemPropertiesArmor": "armor", "ItemPropertiesChestRig": "armor", "ItemPropertiesHelmet": "helmet"}
    out = []
    for i, d in items.items():
        p = d.get("properties") or {}
        kind = kinds.get(p.get("propertiesType"))
        if not kind or not p.get("class") or f"{i} Name" not in en:
            continue
        offers = [[traders(f"{b['trader']} Nickname", "?")["en"], b.get("minTraderLevel") or 1, b["priceRUB"]] for q in (d, sets.get(i) or {}) for b in q.get("buyFromTrader") or [] if b.get("priceRUB") and not b.get("taskUnlock")]
        flea = [0 if "noFlea" in x.get("types", []) else x.get("avg24hPrice") or 0 for x in (d, *(o.get(i) or {} for o in others))]
        if offers or any(flea):
            out.append({"id": i, "n": names(f"{i} Name"), "s": en.get(f"{i} ShortName", ""), "kind": kind, "cls": p["class"], "dur": p.get("durability") or 0, "w": d.get("weight") or 0,
                        "speed": round((p.get("speedPenalty") or 0) * 100), "ergo": round((p.get("ergoPenalty") or 0) * 100), "rig": p["propertiesType"] == "ItemPropertiesChestRig", "b": offers, "f": flea})
    return out


def changes(old: dict | None, new: dict) -> dict:
    """Was sich seit dem letzten Datenstand geändert hat."""
    if not old or not old.get("tasks"):
        return {}
    a, b = {t["id"]: t for t in old["tasks"]}, {t["id"]: t for t in new["tasks"]}

    def goals(t):
        return [(o["id"], o["text"]["en"], o.get("count", 1)) for o in t["objectives"]]
    out = {"time": new["time"], "new": [i for i in b if i not in a], "gone": [a[i]["name"]["en"] for i in a if i not in b][:40], "changed": [], "prices": []}
    for i in b:
        if i in a:
            what = [k for k, x, y in (("goals", goals(a[i]), goals(b[i])), ("level", a[i]["level"], b[i]["level"]), ("needs", sorted(a[i]["requires"]), sorted(b[i]["requires"]))) if x != y]
            if what:
                out["changed"].append([i, what])
    rows = []
    for i, it in new.get("check", {}).items():
        was = old.get("check", {}).get(i)
        for m in ("pvp", "pve", "season"):
            if was and was.get(m) and it.get(m) and abs(it[m] - was[m]) > max(15000, was[m] * 0.25):
                rows.append([i, m, was[m], it[m]])
    out["prices"] = sorted(rows, key=lambda r: -abs(r[3] - r[2]))[:40]
    return out if out["new"] or out["gone"] or out["changed"] or out["prices"] else {}


# ---------- Loot-Runde ----------
def spots(info: dict, mid: str, kind: str) -> list[dict]:
    """Loot der Karte zu Haltepunkten zusammenfassen (alles im Umkreis von zwölf Metern auf einer Höhe)."""
    rows = []
    for k, x, y, z in info.get("boxes", {}).get(mid, []):
        c = info["kinds"][k]
        if kind == "all" or kind in c["tags"]:
            rows.append((c["value"], x, y, z, ("box", k)))
    if kind in ("all", "money"):
        rows += [(v * LOOSE_CHANCE, x, y, z, ("item", i)) for v, i, _n, x, y, z in info.get("loose", {}).get(mid, [])]
    out: list[dict] = []
    grid: dict[tuple, list[dict]] = {}
    for v, x, y, z, what in sorted(rows, key=lambda r: -r[0]):
        cell = (int(x // 12), int(z // 12))
        near = next((s for a in (-1, 0, 1) for b in (-1, 0, 1) for s in grid.get((cell[0] + a, cell[1] + b), []) if abs(s["y"] - y) < 4 and math.dist((s["x"], s["z"]), (x, z)) < 12), None)
        if near:
            near["value"] += v
            near["what"].append(what)
        else:
            s = {"id": f"loot:{len(out)}", "x": x, "y": y, "z": z, "value": v, "what": [what]}
            grid.setdefault(cell, []).append(s)
            out.append(s)
    return out


def tour(start, rows: list[dict], ends: list, minutes: float, walk: float, stop: float = 9) -> tuple[list[dict], float]:
    """Lohnendste Runde in der Zeit: gierig einfügen nach Wert je Minute, danach die Reihenfolge glätten."""
    def leg(a, b):
        return math.dist(a, b) / walk

    def near_end(p):
        return min((leg(p, e) for e in ends), default=0)

    def take(s):
        return stop * min(5, len(s["what"]))
    path, budget = [], minutes * 60
    pool = sorted(rows, key=lambda s: -s["value"])[:260]
    used = near_end(start)
    while pool:
        best = None
        pts = [start] + [(s["x"], s["z"]) for s in path]
        for s in pool:
            p = (s["x"], s["z"])
            for k in range(len(pts)):
                nxt = pts[k + 1] if k + 1 < len(pts) else None
                add = leg(pts[k], p) + (leg(p, nxt) - leg(pts[k], nxt) if nxt else near_end(p) - near_end(pts[k])) + take(s)
                if used + add <= budget and (best is None or s["value"] / max(add, 4) > best[0]):
                    best = (s["value"] / max(add, 4), s, k, add)
        if not best or len(path) >= 24:
            break
        path.insert(best[2], best[1])
        pool.remove(best[1])
        used += best[3]
    return path, used


def best_start(starts: list, rows, ends, minutes, walk) -> int:
    """Spawn mit der lohnendsten Runde (grob mit den wertvollsten Punkten geschätzt)."""
    top = sorted(rows, key=lambda s: -s["value"])[:70]
    return max(range(len(starts)), key=lambda i: sum(s["value"] for s in tour(starts[i], top, ends, minutes, walk)[0]), default=-1)


# ---------- Trefferrechner ----------
PLATE = {0: 0, 1: 35, 2: 40, 3: 45, 4: 50, 5: 50, 6: 55}   # übliche Haltbarkeit einer Platte je Klasse


def _resist(cls: int, f: float) -> float:
    return (121 - 5000 / (45 + 200 * f)) * cls * 10 * 0.01


def pen_chance(pen: float, cls: int, f: float) -> float:
    a = _resist(cls, f)
    if not cls or f <= 0:
        return 1.0
    if a >= pen + 15:
        return 0.0
    return max(0.0, min(1.0, (100 + pen / (0.9 * a - pen)) / 100 if a <= pen else 0.4 * (a - pen - 15) ** 2 / 100))


def shots(dmg: float, pen: float, ad: float, num: int, cls: int, hp: float, state: float = 1.0, runs: int = 240, blunt: float = 0.2) -> dict:
    """Treffer bis zum Ausschalten, mit der in der Community üblichen Formel geschätzt."""
    rnd, res = random.Random(7), []
    full = PLATE.get(cls, 50)
    for _ in range(runs):
        left, dur, n = hp, full * state, 0
        while left > 0 and n < 80:
            n += 1
            for _p in range(max(1, num)):
                f = dur / full if full else 0
                if cls and dur > 0:
                    a = _resist(cls, f)
                    through = rnd.random() < pen_chance(pen, cls, f)
                    left -= dmg * min(1.0, max(0.6, pen / (a + 12))) if through else dmg * blunt * min(1.0, max(0.2, 1 - 0.03 * (a - pen)))
                    ratio = pen / (cls * 10)
                    dur = max(0.0, dur - max(1.0, pen * ad / 100 * (min(0.9, max(0.5, ratio)) if through else min(1.1, max(0.6, ratio))) * 0.5))
                else:
                    left -= dmg
        res.append(n)
    res.sort()
    return {"typical": res[len(res) // 2], "best": res[len(res) // 20], "worst": res[-1 - len(res) // 20], "average": round(sum(res) / len(res), 1), "chance": round(100 * pen_chance(pen, cls, state))}


# ---------- Ausrüstungs-Planer ----------
STYLES = {"balanced": (1.0, 0.9, 0.5), "attack": (1.5, 0.6, 0.3), "defence": (0.8, 1.4, 0.8)}


def front(rows: list[dict], limit=60) -> list[dict]:
    """Nur Angebote behalten, zu denen es nichts Besseres für weniger Geld gibt."""
    out, top = [], -1e9
    for r in sorted(rows, key=lambda r: (r["price"], -r["score"])):
        if r["score"] > top + 1e-6:
            out.append(r)
            top = r["score"]
    return out[-limit:]


def outfit(budget: int, guns: list[dict], armor: list[dict], helmets: list[dict], style: str) -> dict | None:
    """Beste Kombination im Budget. score je Teil: 0..1."""
    wg, wa, wh = STYLES[style]
    guns, armor, helmets, best = front(guns), front(armor), front(helmets), None
    none = {"price": 0, "score": 0, "id": ""}
    for g in guns:
        if g["price"] > budget:
            continue
        for a in [none, *armor]:
            rest = budget - g["price"] - a["price"]
            if rest < 0:
                break
            h = max((h for h in [none, *helmets] if h["price"] <= rest), key=lambda h: h["score"])
            v = wg * math.sqrt(g["score"]) + wa * math.sqrt(a["score"]) + wh * math.sqrt(h["score"])
            total = g["price"] + a["price"] + h["price"]
            if best is None or (v, -total) > (best["value"], -best["total"]):
                best = {"gun": g, "armor": a, "helmet": h, "value": v, "total": total}
    return best


# ---------- Level-Planer ----------
EFFORT = {"giveItem": 1.0, "findItem": 0.6, "shoot": 1.6, "visit": 0.8, "mark": 1.1, "plantItem": 1.1, "plantQuestItem": 1.0, "findQuestItem": 1.0, "giveQuestItem": 0.2, "extract": 0.8,
          "buildWeapon": 0.5, "skill": 5.0, "traderLevel": 3.0, "traderStanding": 3.0, "experience": 2.0, "sellItem": 0.6, "useItem": 0.6, "taskStatus": 0.0}


def effort(q: dict) -> float:
    """Grober Aufwand einer Quest in Raids: Art, Menge und Zahl der Karten."""
    total = 0.4
    for o in q["objectives"]:
        if not o.get("optional"):
            many = math.log2(1 + max(1, o.get("count") or 1)) if o["type"] in ("shoot", "giveItem", "findItem") else 1
            total += EFFORT.get(o["type"], 1.0) * many * 0.45
    return total + 0.4 * max(0, len({m for o in q["objectives"] if len(o["maps"]) == 1 for m in o["maps"]}) - 1)


def total_exp(levels: list[int], level: int) -> int:
    return sum(levels[:max(0, level)])


def level_of(levels: list[int], exp: int) -> int:
    n = 0
    for need in levels:
        exp -= need
        if exp < 0:
            break
        n += 1
    return max(1, n)


def climb(tasks: list[dict], done: set, levels: list[int], exp: int, goal: int, fits, limit=40) -> tuple[list[dict], int]:
    """Quests in der Reihenfolge, die je Aufwand am meisten Erfahrung bringt, bis das Ziellevel erreicht ist."""
    have, need, out = set(done), total_exp(levels, goal), []
    open_ = [t for t in tasks if t["id"] not in have and t.get("xp") and fits(t)]
    while exp < need and len(out) < limit:
        lv = level_of(levels, exp)
        can = [t for t in open_ if t["level"] <= lv and all(r in have for r in t["requires"])]
        if not can:
            break
        t = max(can, key=lambda t: (t["xp"] / effort(t), t["id"]))
        open_.remove(t)
        have.add(t["id"])
        exp += t["xp"]
        out.append({"id": t["id"], "xp": t["xp"], "effort": effort(t), "level": level_of(levels, exp)})
    return out, exp
