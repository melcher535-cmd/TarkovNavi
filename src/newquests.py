"""Quests, die tarkov.dev noch nicht kennt, übergangsweise aus dem Wiki.

Nach einem Spiel-Update dauert es, bis tarkov.dev neue Quests liefert. Bis dahin kommen Ziele, Karten,
Vorgänger und Items aus den Wiki-Seiten. Sobald tarkov.dev eine Quest gleichen Namens hat, gewinnt diese;
der Fortschritt zieht über `stand_in` mit um. Season-Quests gelten nur für den
Season-Charakter, alle anderen neuen Quests in PvP, PvE und Season.
"""
from __future__ import annotations

import calendar
import hashlib
import re
import time

import story
import wiki

SINCE = "2026-12-25"          # Patch 1.4.0.0; ältere Wiki-Quests ohne Gegenstück sind Events oder abgeschafft
LIVE = ["pvp", "pve", "season"]
_SEASON_RE = re.compile(r"^Season (\d+): (.+)$")


def key(name: str) -> str:
    """Vergleichsform eines Questnamens."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\[pv.*?\]|\(quest\)", "", name.lower()))


def stand_in(name: str) -> str:
    """Feste Kennung einer Wiki-Quest im gleichen Format wie die echten."""
    return hashlib.sha1(f"wiki:{key(name)}".encode()).hexdigest()[:24]


def parse_season(title: str, text: str) -> dict:
    """Nummer, Name, Beginn und Quests der Season aus ihrer Wiki-Seite."""
    m = _SEASON_RE.match(title)
    began = re.search(r"started on (\w+ \d+, \d{4})", text)
    try:
        start = calendar.timegm(time.strptime(began[1], "%B %d, %Y")) if began else 0
    except ValueError:
        start = 0
    part = re.search(r"^==\s*Seasonal Quests\s*==\s*$(.*?)(?=^==[^=]|\Z)", text, re.S | re.M)
    return {"n": int(m[1]), "name": m[2], "start": start, "quests": wiki.links(part[1]) if part else []}


def fetch() -> tuple[dict, dict[str, str]]:
    """Laufende Season und Rohtexte aller seit `SINCE` angelegten Quest-Seiten."""
    pages = [t for t in wiki.category_members("Seasons") if _SEASON_RE.match(t)]
    season: dict = {}
    for title, text in wiki.raw_pages(pages).items():
        s = parse_season(title, text)
        if s["start"] and s["start"] <= time.time() and s["n"] > season.get("n", 0):
            season = s
    titles = list(dict.fromkeys(wiki.category_since("Quests", SINCE) + season.get("quests", [])))
    return season, wiki.raw_pages(titles)


def _field(text: str, name: str) -> str:
    m = re.search(rf"^\|\s*{name}\s*=(.*?)(?=^\||^\}}\}})", text, re.S | re.M)
    return m[1].strip() if m else ""


def _part(text: str, name: str) -> str:
    m = re.search(rf"^==\s*{name}\s*==\s*$(.*?)(?=^==[^=]|\Z)", text, re.S | re.M)
    return m[1] if m else ""


def _modes(title: str, text: str, season: dict) -> list[str]:
    """Quests der laufenden Season gelten nur für den Season-Charakter, alle anderen überall."""
    m = re.search(r"\[\[Season (\d+):", _part(text, "Requirements"))
    if m:
        return list(LIVE) if int(m[1]) < season.get("n", 0) else ["season"]
    own = {key(q) for q in season.get("quests", [])}
    name = key(season.get("name", ""))
    return ["season"] if key(title) in own or name and key(title).startswith(name) else list(LIVE)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _spots(label: str, maps: list[str], by_id: dict) -> dict[str, list]:
    """Orte, die sich sicher aus dem Text ergeben: genannte Extracts und Übergänge zu anderen Karten."""
    out, text = {}, f" {_norm(label)} "
    for mid in maps:
        m = by_id.get(mid)
        if not m:
            continue
        hit = []
        if "extract" in text:
            hit = [e["pos"] for e in m["extracts"] if len(_norm(e["name"]["en"])) > 5 and f" {_norm(e['name']['en'])} " in text]
        if not hit and re.search(r"transit", text):
            others = [_norm(o["name"]) for i, o in by_id.items() if i != mid and f" {_norm(o['name'])} " in text]
            hit = [t["pos"] for t in m["transits"] if any(o in _norm(t["name"]["en"]) for o in others)]
        if hit:
            out[mid] = hit[:3]
    return out


def build(pages: dict[str, str], season: dict, known: list[dict], maps: list[dict], en: dict, de: dict) -> list[dict]:
    have: dict[str, str] = {key(t["name"]["en"]): t["id"] for t in known}
    covered: dict[str, set] = {}
    for t in known:
        covered.setdefault(key(t["name"]["en"]), set()).update(t["modes"])
    names: dict[str, str] = {}
    for k, v in en.items():
        if k.endswith(" Name"):
            names.setdefault(_norm(v), k[:-5])
    by_id = {m["id"]: m for m in maps}
    titles = {t.strip('" '): text for t, text in pages.items() if "{{Event content" not in text and "Infobox quest" in text}
    # tarkov.dev kennt eine Quest oft erst in einem Modus: für die übrigen bleibt so lange die Wiki-Fassung
    open_ = {t: [m for m in _modes(t, x, season) if m not in covered.get(key(t), ())] for t, x in titles.items() if key(t)}
    fresh = {t: titles[t] for t, modes in open_.items() if modes}
    ids = {key(t): stand_in(t) for t in fresh} | have
    out = []
    for title, text in fresh.items():
        place = story._maps_in(_field(text, "location"))
        objectives, needed = [], {}
        for line in _part(text, "Objectives").splitlines():
            m = re.match(r"\*+\s*(.*)", line.strip())
            label = wiki.clean(m[1]) if m else ""
            optional = bool(re.match(r"\(\s*optional\s*\)", label, re.I))
            label = re.sub(r"^\(\s*optional\s*\)\s*", "", label, flags=re.I)
            if not label or re.match(r"do not ", label, re.I):
                continue
            give = bool(re.match(r"hand over", label, re.I))
            found = [] if give else story._maps_in(m[1])
            # „am Customs-Übergang auf Interchange", „Exit to Woods": die genannte Karte ist nur die Wegmarke
            marks = story._maps_in(" ".join(re.findall(r"\[\[[^\]]+\]\](?= transit)", m[1]) + re.findall(r"(?<=[Ee]xit to )\[\[[^\]]+\]\]", m[1])))
            found = [x for x in found if x not in marks] or found
            if not found and not give and not re.match(r"complete all", label, re.I):
                found = place if len(place) == 1 or len(place) > 4 else []
            n = re.match(r"(?:eliminate|hand over|stash|find|locate and obtain)(?: any)? (\d[\d,]*)", label, re.I)
            count = int(n[1].replace(",", "")) if n else 1
            hours = re.search(r"\b(\d\d):00 to (\d\d):00", label)
            objectives.append({"id": hashlib.sha1(f"{stand_in(title)}:{len(objectives)}".encode()).hexdigest()[:24], "type": "giveItem" if give else "shoot" if re.match(r"eliminate", label, re.I) else "visit",
                               "text": {"en": label, "de": label}, "optional": optional, "maps": found, "spots": _spots(label, found, by_id), "count": count,
                               "time": [int(hours[1]), int(hours[2])] if hours else [], "exit": ""})
            if give or re.match(r"stash", label, re.I):
                items = [i for l in wiki.links(m[1]) if (i := names.get(_norm(l)))]
                if items:
                    label2 = {"en": " / ".join(en[f"{i} Name"] for i in items), "de": " / ".join(de.get(f"{i} Name") or en[f"{i} Name"] for i in items)}
                    needed.setdefault(label2["en"], {"name": label2, "count": 0, "fir": "in raid" in label.lower(), "bring": not give, "id": items[0]})["count"] += count
        if not objectives:
            continue
        xp = re.search(r"\+\s*([\d,]+)\s*\[\[EXP", _part(text, "Rewards"))
        tl = re.search(r"\d", _field(text, "LL requirement"))
        who = wiki.links(_field(text, "given by"))
        out.append({"id": ids[key(title)], "name": {"en": title, "de": title}, "trader": who[0] if who else "?", "wiki": wiki.page_url(title if title in pages else next(p for p in pages if p.strip('" ') == title)),
                    "level": 0, "xp": int(xp[1].replace(",", "")) if xp else 0, "gate": False, "tl": int(tl[0]) if tl else 0, "kappa": False, "lightkeeper": False, "faction": "",
                    "requires": [ids[key(p)] for p in wiki.links(_field(text, "previous")) if key(p) in ids and key(p) != key(title)],
                    "maps": list(dict.fromkeys(x for o in objectives for x in o["maps"])) or place, "objectives": objectives, "items": list(needed.values()), "keys": [],
                    "modes": open_[title], "fromWiki": True})
    return out
