"""Verbindung zum Squad-Dienst. Antworten gelten als fremde Daten und werden geprüft."""
from __future__ import annotations

import json
import math
import re
import secrets
import urllib.error
import urllib.request

import endpoints

URL = endpoints.SQUAD   # leer: der Nutzer trägt seinen eigenen Server ein
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # ohne I, O, 0, 1

PINGS = ("meet", "enemy", "loot", "help")


class SquadError(RuntimeError):
    pass


def new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(8))


def tidy_code(text: str) -> str:
    code = "".join(c for c in text.upper() if c.isalnum())
    return code if len(code) == 8 and all(c in ALPHABET for c in code) else ""


def use(url: str) -> bool:
    """Eigenen Squad-Server eintragen; nur https oder dieser PC."""
    global URL
    url = url.strip().rstrip("/")
    if not url:
        URL = endpoints.SQUAD
        return True
    if not re.fullmatch(r"https://[\w.-]+(:\d+)?(/[\w./-]*)?|http://(127\.0\.0\.1|localhost)(:\d+)?(/[\w./-]*)?", url):
        return False
    URL = url
    return True


def _call(method: str, code: str, me: str, body: dict | None = None) -> dict:
    if not URL:
        raise SquadError("squadNoServer")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{URL}/room/{code}/{me}", data=data, method=method,
                                 headers={"Content-Type": "application/json", "User-Agent": "TarkovNav/3"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.loads(r.read(400_000))
    except urllib.error.HTTPError as e:
        raise SquadError({409: "squadFull", 429: "squadBusy"}.get(e.code, "squadOffline")) from e
    except (OSError, ValueError) as e:
        raise SquadError("squadOffline") from e


def _member(m: dict) -> dict:
    p = m.get("pos")
    if p:
        p = {k: float(p[k]) for k in ("x", "y", "z", "yaw", "age")}
        if not all(map(math.isfinite, p.values())):
            p = None
    g = m.get("ping")
    if g and g.get("kind") in PINGS:
        g = {"x": float(g["x"]), "z": float(g["z"]), "age": float(g["age"]), "kind": g["kind"], "id": str(g["id"])[:8]}
        g = g if math.isfinite(g["x"] + g["z"] + g["age"]) else None
    else:
        g = None
    notes = []
    for n in (m.get("notes") or [])[:20]:
        x, z = float(n["x"]), float(n["z"])
        if math.isfinite(x + z):
            notes.append({"id": str(n["id"])[:8], "map": str(n["map"])[:30], "x": x, "z": z, "kind": str(n["kind"])[:10], "text": str(n["text"])[:60]})
    w = m.get("week")
    week = {k: int(w[k]) for k in ("raids", "minutes", "stops", "quests")} if isinstance(w, dict) else None
    return {"notes": notes, "week": week, "ping": g, "id": str(m["id"])[:12], "name": str(m["name"])[:24], "map": str(m["map"])[:30], "online": bool(m["online"]),
            "quests": [str(q)[:24] for q in m["quests"][:200]], "done": {str(q)[:10] for q in (m.get("done") or [])[:700]}, "open": [str(q)[:24] for q in (m.get("open") or [])[:300]], "story": [str(q)[:240] for q in m["story"][:200]], "pos": p or None}


def sync(code: str, me: str, state: dict) -> list[dict]:
    try:
        return [_member(m) for m in _call("PUT", code, me, state)["members"][:8]]
    except (KeyError, TypeError, ValueError) as e:
        raise SquadError("squadOffline") from e


def leave(code: str, me: str) -> None:
    _call("DELETE", code, me)
