"""Zugriff auf die offizielle MediaWiki-API der Escape-from-Tarkov-Fandom-Wiki.

Alle Inhalte (Kartenmarker, Story-Kapitel, Bild-URLs) laufen über api.php. Die HTML-Seiten
(/wiki/...) werden nicht mehr abgerufen: die Karten liegen im Namensraum "Map:" als reines JSON.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

WIKI = "https://escapefromtarkov.fandom.com"
API = f"{WIKI}/api.php"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) TarkovNav/2.1 (privates Fanprojekt, Quest-Routenplaner)"


class FetchError(RuntimeError):
    pass


def http_get(url: str, attempts: int = 3, timeout: float = 45.0) -> bytes:
    last: Exception | None = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    import gzip
                    data = gzip.decompress(data)
                return data
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 403, 404, 410):
                break
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = e
        if i < attempts - 1:
            time.sleep(1.0 * (i + 1))
    raise FetchError(f"{urllib.parse.urlsplit(url).netloc}: {last}")


def api_get(**params) -> dict:
    params["format"] = "json"
    return json.loads(http_get(f"{API}?{urllib.parse.urlencode(params)}"))


def page_url(title: str) -> str:
    return f"{WIKI}/wiki/{urllib.parse.quote(title.replace(' ', '_'), safe=':()/')}"


def raw_pages(titles: list[str]) -> dict[str, str]:
    """Rohinhalt mehrerer Seiten (max. 50 je Anfrage); Schlüssel ist der angefragte Titel."""
    out: dict[str, str] = {}
    for i in range(0, len(titles), 20):
        chunk = titles[i:i + 20]
        q = api_get(action="query", prop="revisions", rvprop="content", rvslots="main",
                    redirects=1, titles="|".join(chunk)).get("query", {})
        alias = {t: t for t in chunk}
        for step in ("normalized", "redirects"):
            for m in q.get(step, []):
                for k, v in alias.items():
                    if v == m["from"]:
                        alias[k] = m["to"]
        by_title = {}
        for p in (q.get("pages") or {}).values():
            if p.get("revisions"):
                by_title[p["title"]] = p["revisions"][0]["slots"]["main"]["*"]
        for asked, real in alias.items():
            if real in by_title:
                out[asked] = by_title[real]
    return out


def image_urls(files: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for i in range(0, len(files), 40):
        chunk = files[i:i + 40]
        q = api_get(action="query", prop="imageinfo", iiprop="url", redirects=1, titles="|".join(chunk))["query"]
        alias = {t: t for t in chunk}
        for step in ("normalized", "redirects"):
            for m in q.get(step, []):
                for k, v in alias.items():
                    if v == m["from"]:
                        alias[k] = m["to"]
        urls = {p["title"]: p["imageinfo"][0]["url"]
                for p in q.get("pages", {}).values() if p.get("imageinfo")}
        out.update({k: urls[v] for k, v in alias.items() if v in urls})
    return out


def category_members(cat: str) -> list[str]:
    q = api_get(action="query", list="categorymembers", cmtitle=f"Category:{cat}", cmlimit=500)
    return [m["title"] for m in q["query"]["categorymembers"]]


def category_since(cat: str, day: str) -> list[str]:
    """Seiten, die seit dem Tag (JJJJ-MM-TT) in die Kategorie kamen, neueste zuerst."""
    q = api_get(action="query", list="categorymembers", cmtitle=f"Category:{cat}", cmlimit=500, cmsort="timestamp", cmdir="desc", cmend=f"{day}T00:00:00Z")
    return [m["title"] for m in q["query"]["categorymembers"]]


# ---------- Wikitext ----------
LINK_RE = re.compile(r"\[\[(?!File:|Image:|Category:)([^\]|#]*)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]", re.I)
_FILE_RE = re.compile(r"\[\[(?:File|Image):[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", re.I)


def links(text: str) -> list[str]:
    return [m.group(1).strip() for m in LINK_RE.finditer(text or "") if m.group(1).strip()]


def clean(text: str) -> str:
    text = _FILE_RE.sub("", text or "")
    text = LINK_RE.sub(lambda m: m.group(2) if m.group(2) else m.group(1), text)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\[https?://\S+ ([^\]]+)\]", r"\1", text)
    text = text.replace("'''", "").replace("''", "").replace("&nbsp;", " ")
    return re.sub(r"[ \t]+", " ", text).strip()


def gallery_images(text: str) -> list[dict]:
    out, seen = [], set()
    for g in re.finditer(r"<gallery[^>]*>(.*?)</gallery>", text or "", re.S | re.I):
        for line in g.group(1).splitlines():
            line = line.strip()
            if not re.match(r"(File|Image):", line, re.I):
                continue
            f, _, cap = line.partition("|")
            f = "File:" + f.split(":", 1)[1].strip().replace("_", " ")
            if f not in seen:
                seen.add(f)
                out.append({"file": f, "caption": clean(cap)})
    return out


def prose(text: str) -> str:
    """Fließtext eines Abschnitts ohne Tabellen, Galerien und Vorlagen."""
    text = re.sub(r"\{\|.*?\n\|\}", "", text or "", flags=re.S)
    text = re.sub(r"<gallery.*?</gallery>", "", text, flags=re.S | re.I)
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    lines = [re.sub(r"^[*:#]+\s*", "• ", clean(l)) if l[:1] in "*#" else clean(l).lstrip(":")
             for l in text.splitlines()]
    return re.sub(r"\n{2,}", "\n", "\n".join(l for l in lines if l.strip())).strip()
