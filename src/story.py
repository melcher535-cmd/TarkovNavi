"""Parser für die Story-Kapitel (Wiki-Kategorie "Story chapters").

Liefert je Kapitel die Startbedingung, alle Ziele in Originalreihenfolge (mit Verzweigung,
Verschachtelung und Karten) sowie die Guide-Abschnitte mit Text und Bildern.
"""
from __future__ import annotations

import difflib
import re

import wiki

CHAPTER_ORDER = ["Tour", "Falling Skies", "The Ticket", "Batya", "Accidental Witness", "Blue Fire",
                 "Boreas", "The Labyrinth (story chapter)", "The Unheard", "They Are Already Here"]
MAIN_CHAPTERS = {"Tour", "Falling Skies", "The Ticket"}
ENDINGS = ("Savior", "Debtor", "Survivor", "Fallen")

# Abgeschlossene Karten: dort beziehen sich Folgeziele ohne eigene Kartenangabe weiter auf sie.
_STICKY_MAPS = {"icebreaker", "terminal", "the-labyrinth", "end-of-the-line"}
_MAP_LINKS = {"customs": "customs", "factory": "factory", "ground zero": "ground-zero",
              "icebreaker": "icebreaker", "interchange": "interchange", "lighthouse": "lighthouse",
              "reserve": "reserve", "shoreline": "shoreline", "streets of tarkov": "streets-of-tarkov",
              "terminal": "terminal", "the lab": "the-lab", "the labyrinth": "the-labyrinth", "woods": "woods", "end of the line": "end-of-the-line"}
_PEOPLE = {"mechanic", "prapor", "therapist", "skier", "ragman", "jaeger", "fence", "peacekeeper", "ref",
           "btr driver", "hideout", "lightkeeper"}
_PEOPLE_RE = re.compile(r"\b(mr\. kerman|mechanic|prapor|therapist|skier|ragman|jaeger|fence|btr driver|the traders)\b(?!'s)", re.I)
# Rein organisatorische Ziele ohne Ort im Raid
_NO_PLACE_RE = re.compile(r"(ensure access|gain access to (the lab|streets|lightkeeper|mechanic)|bring |collect the required|"
                          r"obtain (solar|intelligence|bitcoin)|reach (the .*skill|loyalty|[\d.]+ (rep|stand)))", re.I)
# Der Zugang zum Terminal (Gegensprechanlage am Hafentor) liegt auf Shoreline.
_PORT_GATE_RE = re.compile(r"entrance (pathway )?to the port|intercom|contact the soldiers at the terminal", re.I)
# Handgriffe vor Ort: ohne eigene Angabe gilt die Karte des vorherigen Ziels.
_ON_SITE_RE = re.compile(r"(search|investigate|inspect|restore (?!.*keycard)|turn on|install|repair|plant|burn|unlock|access)\b", re.I)
_HEAD_RE = re.compile(r"^(=+)\s*(.*?)\s*\1\s*$", re.M)


def _sections(text: str) -> list[tuple[int, str, str]]:
    ms = list(_HEAD_RE.finditer(text))
    return [(len(m[1]), m[2], text[m.end():ms[i + 1].start() if i + 1 < len(ms) else len(text)])
            for i, m in enumerate(ms)]


def _maps_in(text: str) -> list[str]:
    out = []
    for l in wiki.links(text):
        mid = _MAP_LINKS.get(re.sub(r"\s+", " ", l.replace("_", " ")).lower())
        if mid and mid not in out:
            out.append(mid)
    return out


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", wiki.clean(s).lower()).strip()


def _guide_for(text: str, guide: list[dict]) -> int:
    """Index des passenden Guide-Abschnitts (Überschriften fassen oft Ziele mit '/' zusammen)."""
    k, best, score = _key(text), -1, 0.72
    for i, g in enumerate(guide):
        for part in g["keys"]:
            r = 1.0 if part == k else difflib.SequenceMatcher(None, k, part).ratio()
            if r > score:
                best, score = i, r
    return best


def parse_chapter(title: str, text: str) -> dict:
    top = re.split(r"^==\s*([^=].*?)\s*==\s*$", text, flags=re.M)
    parts = {top[i].strip().lower(): top[i + 1] for i in range(1, len(top) - 1, 2)}
    req = parts.get("requirements", "")
    if not req and title == "The Ticket":
        req = "Complete the story chapter [[Falling Skies]]."
    guide_text = "\n".join(parts[k] for k in ("guide", "chapter guide", "terminal guide") if k in parts)

    guide: list[dict] = []
    parent = ""
    for level, head, body in _sections(guide_text):
        name = wiki.clean(head)
        if level == 3:
            parent = name
        images, body_text = wiki.gallery_images(body), wiki.prose(body)
        # Das Ticket-Kapitel enthält je Ende einen eigenen Guide mit vielen gleichen Abschnitten.
        if _key(name) in ("rewards", "notes") or any(
                g["title"] == name and g["text"] == body_text for g in guide):
            continue
        guide.append({"title": name, "parent": parent if level > 3 else "", "text": body_text,
                      "images": images, "maps": _maps_in(head) or _maps_in(body),
                      "keys": [k for k in (_key(p) for p in re.split(r"(?<!\d)/(?!\d)", head)) if k]})
    # Unterabschnitte (z. B. je Karte) an den Hauptabschnitt anhängen
    for i, g in enumerate(guide):
        if not g["parent"]:
            g["children"] = [j for j in range(i + 1, len(guide)) if guide[j]["parent"] == g["title"]
                             and all(guide[x]["parent"] for x in range(i + 1, j + 1))]

    objectives: list[dict] = []
    branch, group, endings, sticky, last_map = "", "", [], None, None
    seen: dict[str, int] = {}
    slug = _slug(title.replace(" (story chapter)", ""))
    for line in parts.get("objectives", "").splitlines():
        line = line.strip()
        h = _HEAD_RE.match(line)
        if h:
            endings = [e for e in ENDINGS if f"{e} ending" in h[2]]
            branch, group, sticky, last_map = wiki.clean(h[2]), "", None, None
            continue
        if line.startswith("<hr"):
            group = ""
            continue
        if line.startswith("'''"):
            group = wiki.clean(line)
            continue
        if line.startswith(":") and objectives:
            objectives[-1]["note"] = wiki.clean(line.lstrip(": ")).removeprefix("Note:").strip()
            continue
        m = re.match(r"(\*+)\s*(.*)", line)
        if not m:
            continue
        raw = m[2]
        label = wiki.clean(raw)
        optional = bool(re.match(r"\(\s*optional\s*\)", label, re.I))
        label = re.sub(r"^\(\s*optional\s*\)\s*", "", label, flags=re.I)
        if not label:
            continue
        gi = _guide_for(label, guide)
        maps = _maps_in(raw)
        talks = bool(_PEOPLE_RE.search(label))
        if re.search(r"\(icebreaker\)", raw, re.I) and not maps:
            maps = ["icebreaker"]
        # Aussagen wie "Ask Mechanic for help decoding the drives from the icebreaker" sind Händlergespräche.
        if re.match(r"(ask|inform|report|tell|talk|return to the hideout|hand over|wait|contact|analyse|arrange|find an alternative)\b",
                    label, re.I) and not re.search(r"scientist", label, re.I):
            maps, talks = [], True
        elif not maps and not talks:
            if gi >= 0:
                maps = list(guide[gi]["maps"])
                for c in guide[gi].get("children", []):
                    maps += [x for x in guide[c]["maps"] if x not in maps]
            if not maps and sticky:
                maps = [sticky]
        if len(maps) > 1:  # "… am Woods-Transit auf Reserve": gemeint ist die Karte nach "on"
            on = [_MAP_LINKS.get(x.strip().lower()) for x in re.findall(r"\bon (?:the )?\[\[([^\]|]+)", raw)]
            maps = [m_ for m_ in maps if m_ in on] or maps
        if _PORT_GATE_RE.search(label):
            maps, talks = ["shoreline"], False
        elif _NO_PLACE_RE.match(label):
            maps, talks = [], talks or not optional
        elif not maps and not talks and last_map and _ON_SITE_RE.match(label):
            maps = [last_map]
        if talks:
            last_map = None
        elif len(maps) == 1:
            last_map = maps[0]
        if maps and len(maps) == 1 and maps[0] in _STICKY_MAPS:
            sticky = maps[0]
        elif talks or maps:
            sticky = None
        base = f"story:{slug}:{_slug(branch)[:24]}:{_slug(group)[:24]}:{_slug(label)[:70]}"
        seen[base] = seen.get(base, 0) + 1
        objectives.append({
            "id": base if seen[base] == 1 else f"{base}:{seen[base]}",
            "text": label, "depth": len(m[1]) - 1, "optional": optional, "branch": branch,
            "group": group, "endings": endings, "maps": maps,
            "links": [l for l in dict.fromkeys(wiki.links(raw)) if l.lower() not in _MAP_LINKS and l.lower() not in _PEOPLE],
            "guide": gi, "note": "",
        })
    icon = re.search(r"\|\s*icon\s*=\s*(.+)", text)
    return {"id": slug, "title": title.replace(" (story chapter)", ""), "page": title,
            "main": title in MAIN_CHAPTERS, "wiki": wiki.page_url(title),
            "start": wiki.prose(req), "startImages": wiki.gallery_images(req), "startMaps": _maps_in(req),
            "objectives": objectives,
            "guide": [{k: v for k, v in g.items() if k != "keys"} for g in guide],
            "icon": icon[1].strip() if icon else ""}


_TEMPLATE_RE = re.compile(r"\{\{\s*([^{}|]*\bSection\b[^{}|]*?)\s*\}\}")


def _expand_sections(raw: dict[str, str]) -> None:
    """Ausgelagerte Guide-Abschnitte ({{The Ticket Section … Guide}}) einsetzen, auch verschachtelt."""
    cache: dict[str, str] = {}
    for _ in range(3):
        names = {n for t in raw.values() for n in _TEMPLATE_RE.findall(t)}
        missing = [f"Template:{n}" for n in names if n not in cache]
        if missing:
            got = wiki.raw_pages(missing)
            cache.update({m.removeprefix("Template:"): got.get(m, "") for m in missing})
        if not names:
            return
        for k in raw:
            raw[k] = _TEMPLATE_RE.sub(lambda m: cache.get(m[1], ""), raw[k])


def fetch_chapters() -> list[dict]:
    titles = [t for t in wiki.category_members("Story chapters") if t.lower() != "story chapters" and ":" not in t]
    raw = wiki.raw_pages(titles)
    _expand_sections(raw)
    chapters = [parse_chapter(t, raw[t]) for t in titles if t in raw]
    order = {t: i for i, t in enumerate(CHAPTER_ORDER)}
    chapters = [c for c in chapters if c["objectives"]]
    chapters.sort(key=lambda c: (order.get(c["page"], 99), c["title"]))
    return chapters
