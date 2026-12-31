"""Datenbeschaffung und lokaler Cache.

- json.tarkov.dev: Quests, Karten, Extracts, Transits, Spawns, Bosse, Schlüssel, Items (DE + EN)
- tarkov.dev-Kartenprojekt: Kartenbilder samt Koordinatensystem und Stockwerken
- Fandom-Wiki (offizielle API): Story-Kapitel, Zugangshinweise der Karten, Quest-Bildergalerien

Der aufbereitete Stand liegt als eine Datei im Cache. Schlägt eine Aktualisierung fehl, bleibt
der letzte funktionierende Stand erhalten.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import intel
import mapimage
import newquests
import story
import weapons
import wiki

JSON_API = "https://json.tarkov.dev"
MAPS_CFG_URL = "https://raw.githubusercontent.com/the-hideout/tarkov-dev/main/src/data/maps.json"
SCHEMA = 10
MARKETS = {"pvp": "regular", "pve": "pve", "season": "pvp-season"}   # Spielmodus -> Bereich bei tarkov.dev
MAX_ITEM_SPOTS = 8  # mehr Fundorte sind kein sinnvolles Routenziel

MERGE = {"night-factory": "factory", "ground-zero-21": "ground-zero", "ground-zero-tutorial": "ground-zero",
         "the-lab-dark": "the-lab"}
WIKI_TITLES = {"streets-of-tarkov": "Streets of Tarkov", "ground-zero": "Ground Zero", "the-lab": "The Lab",
               "the-labyrinth": "The Labyrinth"}


def cache_dir() -> Path:
    base = os.getenv("TARKOVNAV_CACHE") or (
        Path(os.environ["LOCALAPPDATA"]) / "TarkovNav" / "v2" if os.getenv("LOCALAPPDATA")
        else Path(__file__).resolve().parent.parent / "cache")
    d = Path(base)
    d.mkdir(parents=True, exist_ok=True)
    return d


def resource_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


# ---------- Laden ----------
def _json(name: str) -> dict:
    path = name if "/" in name else f"regular/{name}"
    d = json.loads(wiki.http_get(f"{JSON_API}/{path}", timeout=90))
    return d.get("data", d)


def _map_configs() -> dict[str, dict]:
    try:
        raw = json.loads(wiki.http_get(MAPS_CFG_URL, attempts=2))
        cfg = {g["normalizedName"]: m for g in raw for m in g["maps"] if m.get("projection") == "interactive"}
        if len(cfg) >= 10:
            return cfg
    except (wiki.FetchError, ValueError, KeyError, TypeError):
        pass
    return json.loads((resource_dir() / "assets" / "maps_fallback.json").read_text(encoding="utf-8"))


def _load_sources(progress) -> dict:
    names = [f"{m}/{n}" for m in ("pve", "pvp-season") for n in ("tasks", "tasks_en", "tasks_de")] + ["pvp-season/items"] + ["tasks", "tasks_en", "tasks_de", "maps", "maps_en", "maps_de", "traders", "traders_en",
             "items_en", "items_de", "hideout", "hideout_en", "hideout_de", "regular/items", "pve/items", "barters", "crafts"]
    out: dict = {}
    total = len(names) + 2
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        jobs = {pool.submit(_json, n): n for n in names}
        jobs[pool.submit(_map_configs)] = "cfg"
        jobs[pool.submit(_wiki_part)] = "wiki"
        for i, f in enumerate(concurrent.futures.as_completed(jobs), 1):
            try:
                out[jobs[f]] = f.result()
            except (wiki.FetchError, ValueError):
                if not jobs[f].startswith("pvp-season/"):   # zwischen zwei Seasons kann der Bereich fehlen
                    raise
            progress(i / total)
    return out


def _wiki_part() -> dict:
    """Das Wiki ist Ergänzung: fällt es aus, laufen Quests und Karten trotzdem."""
    part: dict = {"story": [], "maps": {}, "error": "", "new": {}, "season": {}}
    try:
        part["story"] = story.fetch_chapters()
        titles = ["Customs", "Factory", "Ground Zero", "Icebreaker", "Interchange", "Lighthouse", "Reserve",
                  "Shoreline", "Streets of Tarkov", "Terminal", "The Lab", "The Labyrinth", "Woods", "End of the Line"]
        part["maps"] = wiki.raw_pages(titles + [f"Map:{t}" for t in titles])
    except (wiki.FetchError, KeyError, ValueError) as e:
        part["error"] = str(e)
    try:
        part["season"], part["new"] = newquests.fetch()
    except (wiki.FetchError, KeyError, ValueError) as e:
        part["error"] = part["error"] or str(e)
    return part


# ---------- Aufbereitung ----------
class _Lang:
    def __init__(self, en: dict, de: dict | None = None):
        self.en, self.de = en, de or {}

    def __call__(self, key: str | None, fallback: str = "") -> dict:
        en = self.en.get(key) or fallback or key or ""
        return {"en": en, "de": self.de.get(key) or en}


def _spot(pos: dict | None) -> dict | None:
    if not pos or pos.get("x") is None or pos.get("z") is None:
        return None
    return {"x": pos["x"], "y": pos.get("y"), "z": pos["z"]}


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"\(.*?\)", "", name.lower())).strip()


def _wiki_map_info(raw: dict[str, str], title: str) -> dict:
    page = raw.get(title, "")
    notes = re.search(r"^==\s*Notes\s*==\s*$(.*?)^==[^=]", page, re.S | re.M)
    out = {"notes": wiki.prose(notes[1]) if notes else "", "extractNotes": {}, "extraExtracts": []}
    try:
        marks = json.loads(raw.get(f"Map:{title}", "{}"))
    except ValueError:
        return out
    groups = {c["id"]: c.get("group") for c in marks.get("categories", [])}
    for m in marks.get("markers", []):
        if groups.get(m.get("categoryId")) != "Extractions":
            continue
        pop = m.get("popup") or {}
        name, desc = pop.get("title") or "", wiki.clean(pop.get("description") or "").replace("\n", " ")
        out["extraExtracts"].append(name)
        if desc:
            out["extractNotes"].setdefault(_norm(name), desc)
    return out


def _sketch_cfg(m: dict) -> dict:
    """Ersatz für Karten, zu denen es noch kein Kartenbild gibt: Maßstab und Grundriss aus den bekannten Punkten."""
    pts = [p for s in m.get("spawns") or [] if (p := _spot(s.get("position")))]
    pts += [p for k in ("extracts", "transits") for e in m.get(k) or [] if (p := _spot(e.get("position")))]
    if len(pts) < 8:
        return {}
    turn = m.get("coordinateToCardinalRotation") or 0
    flat = [mapimage._rot({"coordinateRotation": turn}, p["x"], p["z"]) for p in pts]
    xs, zs = [p[0] for p in flat], [p[1] for p in flat]
    f = 200 / max(max(xs) - min(xs), max(zs) - min(zs), 1)
    return {"transform": [f, 28 - f * min(xs), f, 28 + f * max(zs)], "coordinateRotation": turn, "sketch": [[round(p["x"], 1), round(p["z"], 1)] for p in pts],
            "bounds": [[max(p["x"] for p in pts), min(p["z"] for p in pts)], [min(p["x"] for p in pts), max(p["z"] for p in pts)]]}


# Zusätzliche Kartenbilder für Karten, die tarkov.dev (noch) ohne Bild liefert: normalizedName -> Einstellungen.
# Ohne Eintrag zeigt die App den geschätzten Grundriss.
EXTRA_MAPS: dict[str, dict] = {}


def _build_maps(src: dict) -> list[dict]:
    t, items = _Lang(src["maps_en"], src["maps_de"]), _Lang(src["items_en"], src["items_de"])
    raw = src["maps"]["maps"]
    mobs = src["maps"].get("mobs") or {}
    by_name = {m["normalizedName"]: m for m in raw.values()}
    out = []
    configs = dict(src["cfg"])
    for m in raw.values():
        if m["normalizedName"] not in configs and m["normalizedName"] not in MERGE and (sketch := _sketch_cfg(m)):
            configs[m["normalizedName"]] = {**sketch, **EXTRA_MAPS.get(m["normalizedName"], {})}
    for name, cfg in configs.items():
        cfg = {k: v for k, v in cfg.items() if k in (
            "transform", "coordinateRotation", "bounds", "svgBounds", "svgPath", "svgLayer", "tilePath",
            "tileSize", "heightRange", "layers", "layerLabel", "labels", "author", "authorLink", "sketch")}
        m = by_name.get("ground-zero-21" if name == "ground-zero" else name) or by_name.get(name)
        if not m:
            continue
        title = WIKI_TITLES.get(name) or t(f"{m['id']} Name", name.title())["en"]
        info = _wiki_map_info(src["wiki"]["maps"], title)

        extracts = []
        sources = [m] + ([by_name["ground-zero"]] if name == "ground-zero" and "ground-zero" in by_name else [])
        for part in sources:
            for e in part.get("extracts") or []:
                pos = _spot(e.get("position"))
                label = t(e["name"])
                if not pos or any(x["name"]["en"] == label["en"] and x["faction"] == e.get("faction") for x in extracts):
                    continue
                extracts.append({"name": label, "key": e["name"], "faction": {"shared": "all"}.get(e.get("faction"), e.get("faction") or "all"),
                                 "pos": pos, "note": info["extractNotes"].get(_norm(label["en"]), "")})
        transits = []
        for tr in m.get("transits") or []:
            if pos := _spot(tr.get("position")):
                label = t(tr["description"])
                transits.append({"name": label, "pos": pos, "note": info["extractNotes"].get(_norm(label["en"]), "")})

        spawns, seen = [], []
        for s in m.get("spawns") or []:
            pos, cats = _spot(s.get("position")), s.get("categories") or []
            if not pos or "player" not in cats:
                continue
            sides = s.get("sides") or []
            for side in ("pmc", "scav"):
                if side in sides or "all" in sides:
                    # Spawnpunkte einer Gruppe liegen wenige Meter auseinander: zu einem zusammenfassen
                    if any(q[0] == side and abs(q[1] - pos["x"]) + abs(q[2] - pos["z"]) < 14 for q in seen):
                        continue
                    seen.append((side, pos["x"], pos["z"]))
                    spawns.append({"side": side, "pos": pos})
        bosses: dict[str, dict] = {}
        for b in m.get("bosses") or []:
            mob = mobs.get(b.get("mob")) or {}
            label = t(mob.get("name") or b.get("mob"))
            e = bosses.setdefault(label["en"], {"name": label, "chance": 0, "spots": []})
            e["chance"] = max(e["chance"], b.get("spawnChance") or 0)
            for loc in b.get("spawnLocations") or []:
                ps = [q for q in map(_spot, loc.get("positions") or []) if q]
                if ps:
                    e["spots"].append(ps[0])
        locks = []
        for l in m.get("locks") or []:
            if (pos := _spot(l.get("position"))) and l.get("key"):
                locks.append({"item": l["key"], "name": items(f"{l['key']} Name"), "pos": pos})
        loot: dict[str, list] = {}
        for l in m.get("lootLoose") or []:
            if pos := _spot(l.get("position")):
                for it in l.get("items") or []:
                    loot.setdefault(it, []).append(pos)
        known = {_norm(e["name"]["en"]) for e in extracts}
        out.append({
            "id": name, "name": title, "wiki": wiki.page_url(title),
            "description": t(f"{m['id']} Description", " "), "duration": m.get("raidDuration"),
            "players": m.get("players") or "", "maxZoom": configs[name].get("maxZoom") or 0, "cfg": cfg, "extracts": extracts, "transits": transits,
            "spawns": spawns, "bosses": list(bosses.values()), "locks": locks,
            "loot": {k: v for k, v in loot.items() if len(v) <= MAX_ITEM_SPOTS},
            "access": [items(f"{k} Name") for k in m.get("accessKeys") or [] if f"{k} Name" in src["items_en"]],
            "labels": [{"text": l["text"], "pos": {"x": l["position"][0], "z": l["position"][1]},
                        "size": l.get("size") or 100}
                       for l in cfg.get("labels") or [] if l.get("text") and l.get("position")],
            "notes": info["notes"],
            "unplaced": [n for n in dict.fromkeys(info["extraExtracts"])
                         if _norm(n) not in known and not n.lower().startswith("transit")] if not extracts else [],
        })
    order = ["ground-zero", "factory", "customs", "woods", "interchange", "shoreline", "reserve", "lighthouse",
             "streets-of-tarkov", "the-lab", "the-labyrinth", "icebreaker", "end-of-the-line", "terminal"]
    out.sort(key=lambda x: order.index(x["id"]) if x["id"] in order else 99)
    return out


def _all_tasks(src: dict, maps: list[dict]) -> list[dict]:
    """Quests aller Spielmodi. "modes" sagt, wo ein Eintrag gilt; weicht eine Quest je Modus ab, gibt es sie mehrfach."""
    out: list[dict] = []
    known: dict[str, list[dict]] = {}
    for mode, part in MARKETS.items():
        pre = "" if mode == "pvp" else f"{part}/"
        if pre + "tasks" not in src:
            continue
        sub = src | {n: src.get(pre + n) or src[n] for n in ("tasks", "tasks_en", "tasks_de")}
        for q in _build_tasks(sub):
            twin = next((o for o in known.get(q["id"], []) if {k: v for k, v in o.items() if k != "modes"} == q), None)
            if twin:
                twin["modes"].append(mode)
            else:
                known.setdefault(q["id"], []).append(q | {"modes": [mode]})
                out.append(known[q["id"]][-1])
    out += newquests.build(src["wiki"].get("new") or {}, src["wiki"].get("season") or {}, out, maps, src["items_en"], src["items_de"])
    out.sort(key=lambda q: q["name"]["en"])
    return out


def _build_tasks(src: dict) -> list[dict]:
    t, items = _Lang(src["tasks_en"], src["tasks_de"]), _Lang(src["items_en"], src["items_de"])
    traders = _Lang(src["traders_en"])
    ids = {m["id"]: MERGE.get(m["normalizedName"], m["normalizedName"]) for m in src["maps"]["maps"].values()}
    exits = src["maps_en"]
    out = []
    for q in src["tasks"]["tasks"].values():
        objectives, needed = [], {}
        for o in q.get("objectives") or []:
            maps = list(dict.fromkeys(ids[x] for x in o.get("maps") or [] if x in ids))
            spots: dict[str, list] = {}
            for z in o.get("zones") or []:
                if (pos := _spot(z.get("position"))) and z.get("map") in ids:
                    spots.setdefault(ids[z["map"]], []).append(pos)
            for loc in o.get("possibleLocations") or []:
                if loc.get("map") in ids:
                    spots.setdefault(ids[loc["map"]], []).extend(p for p in map(_spot, loc.get("positions") or []) if p)
            for k, v in spots.items():  # Tag/Nacht- bzw. Level-Varianten derselben Karte
                spots[k] = list({(round(p["x"]), round(p["z"])): p for p in v}.values())
                if k not in maps:
                    maps.append(k)
            objectives.append({"id": o["id"], "type": o["type"], "text": t(o.get("description")),
                               "optional": bool(o.get("optional")), "maps": maps, "spots": spots,
                               "count": o.get("count") or 1,
                               "time": [o["timeFromHour"], o["timeUntilHour"]]
                               if o.get("timeFromHour") or o.get("timeUntilHour") else [],
                               "exit": (exits.get(o["exitName"]) or o["exitName"]) if o.get("exitName") else ""})
            # Abzugebende/zu platzierende Items; findItem ist nur das Gegenstück zur Abgabe.
            if o["type"] in ("giveItem", "plantItem", "mark", "useItem", "sellItem"):
                opts = o.get("items") or ([o["markerItem"]] if o.get("markerItem") else [])
                if opts:
                    many = len(opts) > 3
                    names = t(o.get("description")) if many else {
                        lang: " / ".join(items(f"{i} Name")[lang] for i in opts) for lang in ("en", "de")}
                    e = needed.setdefault(names["en"], {"name": names, "count": 0, "fir": False,
                                                        "bring": o["type"] != "giveItem",
                                                        "id": "" if many else opts[0]})
                    e["count"] += o.get("count") or 1
                    e["fir"] = e["fir"] or bool(o.get("foundInRaid"))
        keys = []
        for nk in q.get("neededKeys") or []:
            if nk.get("map") in ids and nk.get("keys"):
                keys.append({"map": ids[nk["map"]], "ids": nk["keys"], "name": {
                    lang: " / ".join(items(f"{k} Name")[lang] for k in nk["keys"]) for lang in ("en", "de")}})
        maps = list(dict.fromkeys(x for o in objectives for x in o["maps"]))
        if not maps and q.get("map") in ids:
            maps = [ids[q["map"]]]
        out.append({
            "id": q["id"], "name": t(q["name"]), "trader": traders(f"{q['trader']} Nickname", "?")["en"],
            "wiki": q.get("wikiLink") or "", "level": q.get("minPlayerLevel") or 0,
            "xp": q.get("experience") or 0, "gate": bool(q.get("otherRequirements")),
            "tl": max((r.get("value") or 0 for r in q.get("traderRequirements") or [] if r.get("requirementType") == "level" and str(r.get("compareMethod")) == ">="), default=0), "kappa": bool(q.get("kappaRequired")), "lightkeeper": bool(q.get("lightkeeperRequired")),
            "faction": q["factionName"] if q.get("factionName") in ("BEAR", "USEC") else "",
            "requires": [r["task"] for r in q.get("taskRequirements") or []
                         if r.get("task") and "complete" in (r.get("status") or ["complete"])],
            "maps": maps, "objectives": objectives, "items": list(needed.values()), "keys": keys,
        })
    out.sort(key=lambda q: q["name"]["en"])
    return out


MONEY = {"5449016a4bdc2d6f028b456f", "5696686a4bdc2da3298b456a", "569668774bdc2da2298b4568"}


def _build_hideout(src: dict) -> list[dict]:
    t, out, who = _Lang(src["hideout_en"], src["hideout_de"]), [], src["traders_en"]
    for st in src["hideout"].values():
        levels = [[{"id": r["item"], "count": r["count"], "fir": bool((r.get("attributes") or {}).get("foundInRaid"))}
                   for r in lv.get("itemRequirements") or [] if r["item"] not in MONEY] for lv in st.get("levels") or []]
        if any(levels):
            info = [{"time": lv.get("constructionTime") or 0, "stations": [[r["station"], r["level"]] for r in lv.get("stationLevelRequirements") or [] if r["station"] != st["id"]],
                     "traders": [[who.get(f"{r.get('trader')} Nickname", "?"), r.get("value") or r.get("level") or 1] for r in lv.get("traderRequirements") or []],
                     "money": sum(r["count"] for r in lv.get("itemRequirements") or [] if r["item"] in MONEY)} for lv in st.get("levels") or []]
            out.append({"id": st["id"], "name": t(st["name"], st["normalizedName"]), "levels": levels, "info": info})
    out.sort(key=lambda s: s["name"]["en"])
    return out


def _build_items(src: dict, tasks: list[dict], hideout: list[dict]) -> dict:
    """Namen, Größe und Flohmarktpreise (PvP/PvE) nur für Items, die irgendwo gebraucht werden."""
    names = _Lang(src["items_en"], src["items_de"])
    used = {i["id"] for q in tasks for i in q["items"] if i["id"]} | {r["id"] for s in hideout for lv in s["levels"] for r in lv}
    pvp, pve, season = (src.get(f"{m}/items", {}).get("items", {}) for m in MARKETS.values())

    def price(d):
        return (d.get("avg24hPrice") or d.get("lastLowPrice") or 0) if d else 0
    return {i: {"name": names(f"{i} Name"), "pvp": price(pvp.get(i)), "pve": price(pve.get(i)), "season": price(season.get(i)),
                "slots": pvp[i].get("width", 1) * pvp[i].get("height", 1) if i in pvp else 1}
            for i in used - MONEY if f"{i} Name" in src["items_en"]}


def _build_check(src: dict) -> dict:
    """Alle handelbaren Items für den Item-Prüfer: Name, Felder, Flohmarkt je Spielmodus, bester Händler."""
    names, traders = _Lang(src["items_en"], src["items_de"]), _Lang(src["traders_en"])
    pvp, pve, season = (src.get(f"{m}/items", {}).get("items", {}) for m in MARKETS.values())
    out = {}

    def flea(d):
        return 0 if not d or "noFlea" in d.get("types", []) else d.get("avg24hPrice") or d.get("lastLowPrice") or 0
    for i, d in pvp.items():
        if "preset" in d.get("types", []) or i in MONEY or f"{i} Name" not in src["items_en"]:
            continue
        best = max(d.get("sellToTrader") or [], key=lambda s: s.get("priceRUB") or 0, default=None)
        n = names(f"{i} Name")
        out[i] = {"name": n if n["de"] != n["en"] else {"en": n["en"]}, "short": src["items_en"].get(f"{i} ShortName", ""),
                  "slots": d.get("width", 1) * d.get("height", 1), "pvp": flea(d), "pve": flea(pve.get(i)), "season": flea(season.get(i)),
                  "trader": traders(f"{best['trader']} Nickname", "?")["en"] if best else "", "tp": (best.get("priceRUB") or 0) if best else 0}
        buy = min((b for b in d.get("buyFromTrader") or [] if b.get("priceRUB") and not b.get("taskUnlock")), key=lambda b: b["priceRUB"], default=None)
        if buy:
            out[i]["buy"] = [buy["priceRUB"], traders(f"{buy['trader']} Nickname", "?")["en"], buy.get("minTraderLevel") or 1]
        if (d.get("properties") or {}).get("propertiesType") == "ItemPropertiesKey":
            out[i]["key"] = d["properties"].get("uses") or 0
    return out


def _build_trades(src: dict) -> dict:
    """Tauschangebote der Händler und Herstellungen im Versteck in Kurzform."""
    who, st = src["traders_en"], _Lang(src["hideout_en"], src["hideout_de"])
    names = {s["id"]: st(s["name"], s["normalizedName"]) for s in src["hideout"].values()}

    def rows(d):
        return [[r["item"], r["count"]] for r in d]
    barters = [{"id": b["id"], "who": who.get(f"{b['trader']} Nickname", "?"), "lv": b.get("minTraderLevel") or 1, "quest": b.get("taskUnlock") or "",
                "in": rows(b["requiredItems"]), "out": [b["offeredItem"]["item"], b["offeredItem"]["count"]]} for b in src["barters"]]
    crafts = [{"id": c["id"], "who": c["station"], "name": names.get(c["station"], {"en": "?", "de": "?"}), "lv": c.get("level") or 1, "time": c.get("duration") or 0,
               "quest": "x" if c.get("requiredQuestItems") else "", "in": [[r["item"], 0 if (r.get("attributes") or {}).get("tool") else r["count"]] for r in c["requiredItems"]],
               "out": [c["productItem"]["item"], c["productItem"]["count"]]} for c in src["crafts"]]
    return {"barters": barters, "crafts": crafts}


_GENERIC_ITEMS = {"found in raid", "roubles", "dollars", "euros", "transits", "scavs"}


def _place_story(chapters: list[dict], maps: list[dict], src: dict) -> None:
    """Story-Ziele verorten: die im Ziel verlinkten Schlüssel/Gegenstände haben bekannte Türen/Fundorte."""
    names: dict[str, list[str]] = {}
    for k, v in src["items_en"].items():
        if k.endswith(" Name"):
            names.setdefault(_norm(v), []).append(k[:-5])
    for k, q in (src["tasks"].get("questItems") or {}).items():
        names.setdefault(_norm(src["tasks_en"].get(q["name"]) or q["name"]), []).append(k)
    by_id = {m["id"]: m for m in maps}
    for ch in chapters:
        for o in ch["objectives"]:
            o["spots"] = {}
            wants_item = bool(re.search(r"\b(obtain|find|retrieve|collect|search)\b", o["text"], re.I))
            for mid in o["maps"]:
                m = by_id.get(mid)
                if not m:
                    continue
                item_ids = [i for l in o["links"] if _norm(l) not in _GENERIC_ITEMS for i in names.get(_norm(l), [])]
                doors = [l["pos"] for l in m["locks"] if l["item"] in item_ids]
                loot = [p for i in item_ids for p in m["loot"].get(i, [])]
                spots = (loot or doors) if wants_item else doors
                if spots and len(spots) <= MAX_ITEM_SPOTS:
                    o["spots"][mid] = spots


def build(src: dict) -> dict:
    maps = _build_maps(src)
    chapters = src["wiki"]["story"]
    _place_story(chapters, maps, src)
    for m in maps:
        m.pop("loot")
        m["cfg"].pop("labels", None)
    tasks, hideout = _all_tasks(src, maps), _build_hideout(src)
    presets = {}  # Kartendatei aus dem Spiel-Log -> Karte
    for m in src["maps"]["maps"].values():
        if m.get("scenePath"):
            presets[re.sub(r"^maps/|\.bundle$", "", m["scenePath"])] = MERGE.get(m["normalizedName"], m["normalizedName"])
    try:
        german = json.loads((resource_dir() / "assets" / "story_de.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        german = {}
    for c in chapters:
        for o in c["objectives"]:
            for k in ("text", "branch", "group", "note"):  # neue Wiki-Texte bleiben Englisch
                o[k] = {"en": o[k], "de": german.get(o[k], o[k])}
    return {"schema": SCHEMA, "time": time.time(), "maps": maps, "tasks": tasks, "story": chapters,
            "hideout": hideout, "items": _build_items(src, tasks, hideout), "check": _build_check(src), "trades": _build_trades(src), "presets": presets,
            "intel": intel.build(src, _Lang, MERGE), "season": src["wiki"].get("season") or {}, "wikiError": src["wiki"]["error"]}


def load_cached() -> dict | None:
    try:
        d = json.loads((cache_dir() / "data.json").read_text(encoding="utf-8"))
        return d if d.get("schema") == SCHEMA and d.get("maps") and d.get("tasks") else None
    except (OSError, ValueError):
        return None


def refresh(progress=lambda f: None) -> dict:
    src = _load_sources(progress)
    data, guns = build(src), weapons.build_data(src)
    if len(data["maps"]) < 5 or len(data["tasks"]) < 50:
        raise wiki.FetchError("tarkov.dev hat unvollständige Daten geliefert")
    old = load_cached() if data["wikiError"] or not data["story"] else None
    if old and not data["story"]:
        data["story"] = old["story"]
    if old and not data["season"]:   # Wiki war nicht erreichbar: Season und Wiki-Quests vom letzten Stand behalten
        have = {newquests.key(t["name"]["en"]) for t in data["tasks"]}
        data["season"] = old.get("season") or {}
        data["tasks"] += [t for t in old["tasks"] if t.get("fromWiki") and newquests.key(t["name"]["en"]) not in have]
    _note_changes(data)
    write_atomic(cache_dir() / "weapons.json", json.dumps(guns, ensure_ascii=False).encode("utf-8"))
    write_atomic(cache_dir() / "data.json", json.dumps(data, ensure_ascii=False).encode("utf-8"))
    return data


def _note_changes(data: dict) -> None:
    """Unterschiede zum vorigen Stand für die Seite „Neu" festhalten."""
    try:
        old = json.loads((cache_dir() / "data.json").read_text(encoding="utf-8"))
        new = intel.changes(old, data)
        if new:
            write_atomic(cache_dir() / "changes.json", json.dumps([new, *load_changes()][:12], ensure_ascii=False).encode("utf-8"))
    except (OSError, ValueError, KeyError, TypeError):
        pass


def load_changes() -> list[dict]:
    try:
        rows = json.loads((cache_dir() / "changes.json").read_text(encoding="utf-8"))
        return [r for r in rows if isinstance(r, dict) and {"time", "new", "gone", "changed", "prices"} <= r.keys()]
    except (OSError, ValueError, TypeError):
        return []


# ---------- Bilder ----------
def map_image(m: dict, layer: int, theme: str, wanted=lambda: True) -> Path:
    """Fertiges Kartenbild für Stockwerk und Farbschema, bei Bedarf erzeugt."""
    cfg = m["cfg"]
    if theme == "satellite" and not cfg.get("sketch"):
        return _satellite(m, layer, wanted)
    base = cache_dir() / "maps"
    base.mkdir(exist_ok=True)
    if cfg.get("sketch") and cfg.get("tilePath"):
        try:
            return _tiled(m, {k: v for k, v in cfg.items() if k != "sketch"}, layer, wanted)
        except wiki.FetchError:   # Kartenserver nicht erreichbar: lieber der geschätzte Grundriss als gar nichts
            if not wanted():
                raise
    if cfg.get("sketch"):
        out = base / f"{m['id']}-skizze-{theme}-{hashlib.sha1(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:8]}.jpg"
        if not out.exists():
            mapimage.render_sketch(cfg, theme, out)
        return out
    vector = bool(cfg.get("svgPath"))
    if vector and layer and not cfg["layers"][layer - 1].get("svgLayer"):
        layer = 0
    tag = hashlib.sha1(json.dumps([cfg, mapimage.LONG_SIDE, mapimage.PALETTES[theme]] if vector else [cfg, mapimage.TILE_ZOOM], sort_keys=True).encode()).hexdigest()[:8]
    out = base / f"{m['id']}-{layer}-{theme if vector else 'tiles'}-{tag}.{'jpg' if vector else 'png'}"
    if out.exists():
        return out
    tmp = out.with_suffix(".tmp" + out.suffix)
    if vector:
        svg = base / f"{m['id']}.svg"
        if not svg.exists():
            write_atomic(svg, wiki.http_get(cfg["svgPath"]))
        mapimage.render_svg(svg.read_text(encoding="utf-8"), cfg, layer, theme, str(tmp))
    else:
        _compose_tiles(cfg, layer, tmp, wanted)
    os.replace(tmp, out)
    return out


def _tiled(m: dict, cfg: dict, layer: int, wanted) -> Path:
    tag = hashlib.sha1(json.dumps([cfg, mapimage.TILE_ZOOM], sort_keys=True).encode()).hexdigest()[:8]
    out = cache_dir() / "maps" / f"{m['id']}-{layer}-tiles-{tag}.png"
    if not out.exists():
        tmp = out.with_suffix(".tmp.png")
        _compose_tiles(cfg, layer, tmp, wanted)
        os.replace(tmp, out)
    return out


def _satellite(m: dict, layer: int, wanted) -> Path:
    """Luftbild-Kacheln, auf den Ausschnitt der SVG-Karte gebracht: gleiche Koordinaten wie die anderen Stile."""
    from PIL import Image
    cfg = m["cfg"]
    src = {k: v for k, v in cfg.items() if k != "svgPath"} | {"bounds": cfg.get("svgBounds") or cfg["bounds"]}
    lay = layer if layer and cfg["layers"][layer - 1].get("tilePath") else 0
    tag = hashlib.sha1(json.dumps([cfg, mapimage.TILE_ZOOM], sort_keys=True).encode()).hexdigest()[:8]
    out = cache_dir() / "maps" / f"{m['id']}-{lay}-satellite-{tag}.jpg"
    out.parent.mkdir(exist_ok=True)
    if out.exists():
        return out
    raw = out.with_suffix(".tmp.png")
    _compose_tiles(src, lay, raw, wanted)
    g, t = mapimage.geometry(cfg), mapimage.geometry(src)
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(raw).convert("RGBA")
    x, y = (g["x0"] - t["x0"]) * t["k"], (g["y0"] - t["y0"]) * t["k"]
    size = (g["w"] / g["k"] * t["k"], g["h"] / g["k"] * t["k"])
    im = im.transform((round(size[0]), round(size[1])), Image.Transform.EXTENT, (x, y, x + size[0], y + size[1]), Image.Resampling.BICUBIC)
    bg = Image.new("RGB", im.size, "#1c1c1e")
    bg.paste(im, mask=im)
    tmp = out.with_suffix(".tmp.jpg")
    bg.save(tmp, "JPEG", quality=88)
    raw.unlink(missing_ok=True)
    os.replace(tmp, out)
    return out


def tile(url: str) -> Path:
    """Einzelne Kachel für scharfe Luftbilder beim Hineinzoomen; bleibt im Cache."""
    out = cache_dir() / "maps" / "kacheln" / f"{hashlib.sha1(url.encode()).hexdigest()[:20]}.png"
    if not out.exists():
        write_atomic(out, wiki.http_get(url, attempts=2, timeout=20))
    return out


def _compose_tiles(cfg: dict, layer: int, out: Path, wanted) -> None:
    import io

    from PIL import Image
    geo = mapimage.geometry(cfg)
    tiles = mapimage.tile_list(cfg, layer)
    ts = cfg.get("tileSize") or 256

    broken = []

    def load(t):
        if not wanted() or len(broken) >= 8:  # Karte gewechselt bzw. Server antwortet nicht
            return t, None
        try:
            return t, wiki.http_get(t[0], attempts=2, timeout=15)
        except wiki.FetchError as e:
            if "404" not in str(e):  # Randkacheln fehlen regulär
                broken.append(t)
            return t, None

    img = Image.new("RGBA", (geo["w"], geo["h"]))
    ok = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for (url, x, y), data in pool.map(load, tiles):
            if data:
                tile = Image.open(io.BytesIO(data)).convert("RGBA")
                if tile.width == tile.height != ts:   # angeschnittene Randkacheln behalten ihre Größe
                    tile = tile.resize((ts, ts), Image.Resampling.LANCZOS)
                img.paste(tile, (x, y), tile)
                ok += 1
    if not ok or broken or not wanted():  # nie ein lückenhaftes Bild in den Cache legen
        raise wiki.FetchError("Kartenkacheln unvollständig")
    img.save(out, "PNG", compress_level=3)


def item_icon_path(item_id: str, kind: str = "icon") -> Path:
    return cache_dir() / "items" / f"{item_id}{'' if kind == 'icon' else '-' + kind}.png"


def item_icon(item_id: str, kind: str = "icon") -> Path:
    """Item-Bild von tarkov.dev, einmal geladen und dann lokal gespeichert (kind "base-image": freigestellt)."""
    import io

    from PIL import Image
    if not re.fullmatch(r"[0-9a-f]{24}", item_id):
        raise ValueError(item_id)
    out = item_icon_path(item_id, kind)
    if not out.exists():
        raw = wiki.http_get(f"https://assets.tarkov.dev/{item_id}-{kind}.webp", attempts=2, timeout=12)
        buf = io.BytesIO()
        Image.open(io.BytesIO(raw)).convert("RGBA").save(buf, "PNG")
        write_atomic(out, buf.getvalue())
    return out


def quest_images(wiki_link: str) -> list[dict]:
    """Bildergalerie einer Quest-Seite (nur bei Bedarf, dann gecacht)."""
    from urllib.parse import unquote
    title = unquote(wiki_link.rsplit("/wiki/", 1)[-1]).replace("_", " ")
    if not title or "://" in title:
        return []
    f = cache_dir() / "galleries" / f"{hashlib.sha1(title.encode()).hexdigest()}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    text = next(iter(wiki.raw_pages([title]).values()), "")
    images = wiki.gallery_images(text)
    write_atomic(f, json.dumps(images, ensure_ascii=False).encode("utf-8"))
    return images


def place_picture(m: dict, pos: dict, layer: int, metres=95) -> Path:
    """Luftbild (oder Kartenausschnitt) rund um ein Ziel, mit Markierung in der Mitte. Unabhängig vom Wiki."""
    import io

    from PIL import Image, ImageDraw
    cfg, geo = m["cfg"], mapimage.geometry(m["cfg"])
    tag = hashlib.sha1(json.dumps([m["id"], round(pos["x"]), round(pos["z"]), layer, metres, 2]).encode()).hexdigest()[:16]
    out = cache_dir() / "orte" / f"{tag}.jpg"
    if out.exists():
        return out
    cx, cy = mapimage.to_px(cfg, geo, pos["x"], pos["z"])
    w, h = metres * geo["ppm"], metres * 0.6 * geo["ppm"]
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    im = None
    for lay in dict.fromkeys((layer, 0)):
        rows = mapimage.detail(cfg, geo, lay, m.get("maxZoom", 0), box, 2 ** max(5, m.get("maxZoom", 0)) / geo["k"], 80)
        if not rows:
            break
        ts = cfg.get("tileSize") or 256
        f = ts / rows[0]["size"]
        im, hit = Image.new("RGB", (round(w * f), round(h * f)), "#1c1c1e"), 0
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            def load(r):
                try:
                    return r, tile(r["url"]).read_bytes()
                except wiki.FetchError:
                    return r, None
            for r, data in pool.map(load, rows):
                if data:
                    t = Image.open(io.BytesIO(data)).convert("RGBA")
                    t = t if t.width == ts else t.resize((ts, ts), Image.Resampling.LANCZOS)
                    im.paste(t, (round((r["x"] - box[0]) * f), round((r["y"] - box[1]) * f)), t)
                    hit += t.getchannel("A").getextrema()[1] > 0
        if hit:
            break
        im = None
    if im is None:
        Image.MAX_IMAGE_PIXELS = None
        im = Image.open(map_image(m, layer, "dark")).convert("RGB").crop(tuple(map(round, box)))
    im = im.resize((1200, 720), Image.Resampling.LANCZOS)
    big = Image.new("RGBA", (360, 360))   # Markierung größer zeichnen und verkleinern: glatte Kanten
    d = ImageDraw.Draw(big)
    d.ellipse((18, 18, 342, 342), outline="#ffffff", width=26)
    d.ellipse((26, 26, 334, 334), outline="#ff9f0a", width=14)
    d.ellipse((160, 160, 200, 200), fill="#ff9f0a", outline="#ffffff", width=6)
    ring = big.resize((120, 120), Image.Resampling.LANCZOS)
    im.paste(ring, (540, 300), ring)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    write_atomic(out, buf.getvalue())
    return out


def picture(file_title: str) -> Path:
    """Einzelnes Wiki-Bild, verkleinert im Cache. Wirft FetchError, wenn das Wiki es nicht ausliefert."""
    import io

    from PIL import Image
    out = cache_dir() / "pictures" / f"{hashlib.sha1(file_title.encode()).hexdigest()}.jpg"
    if out.exists():
        return out
    url = wiki.image_urls([file_title]).get(file_title)
    if not url:
        raise wiki.FetchError(f"Bild nicht gefunden: {file_title}")
    img = Image.open(io.BytesIO(wiki.http_get(url, attempts=1))).convert("RGB")
    img.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88)
    write_atomic(out, buf.getvalue())
    return out


if __name__ == "__main__":
    d = refresh(lambda f: print(f"\r{f:4.0%}", end=""))
    print(f"\n{len(d['maps'])} Karten, {len(d['tasks'])} Quests, {len(d['story'])} Story-Kapitel", d["wikiError"])
