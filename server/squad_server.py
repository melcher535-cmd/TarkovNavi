"""Squad-Dienst für Tarkov Navi: tauscht Questauswahl und Position zwischen Freunden mit gleichem Code.

Nur Arbeitsspeicher, keine Logs mit Inhalten, nichts wird dauerhaft gespeichert.
PUT    /room/<CODE>/<GEHEIME-ID>   eigenen Stand senden, Stand der anderen erhalten
DELETE /room/<CODE>/<GEHEIME-ID>   Raum verlassen
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY, MAX_MEMBERS, MAX_ROOMS, IDLE, RATE = 65_536, 5, 500, 12 * 3600, 150
PATH = re.compile(r"^/room/([A-HJ-NP-Z2-9]{8})/([0-9a-f]{32})$")
QUEST = re.compile(r"^[0-9a-f]{24}$")
SHORT = re.compile(r"^[0-9a-f]{10}$")
STORY = re.compile(r"^story:[a-z0-9:-]{1,220}$")
MAP = re.compile(r"^[a-z-]{0,30}$")

NOTES = {"stash", "loot", "danger", "info"}
PINGS = {"meet", "enemy", "loot", "help"}

rooms: dict[str, dict[str, dict]] = {}
hits: dict[str, list] = {}
lock = threading.Lock()


def _num(v, limit):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or abs(v) > limit:
        raise ValueError
    return round(float(v), 2)


def clean(d: dict) -> dict:
    """Nur bekannte Felder in erlaubter Form übernehmen; alles andere verwerfen."""
    name = "".join(c for c in str(d.get("name", ""))[:24] if c.isprintable()).strip() or "?"
    mid = str(d.get("map", ""))
    if not MAP.match(mid):
        raise ValueError
    out = {"name": name, "map": mid,
           "done": [q for q in d.get("done", [])[:700] if isinstance(q, str) and SHORT.match(q)],
           "open": [q for q in d.get("open", [])[:300] if isinstance(q, str) and QUEST.match(q)],
           "quests": [q for q in d.get("quests", [])[:200] if isinstance(q, str) and QUEST.match(q)],
           "story": [q for q in d.get("story", [])[:200] if isinstance(q, str) and STORY.match(q)], "pos": None, "ping": None}
    if isinstance(d.get("pos"), dict):
        p = d["pos"]
        out["pos"] = {"x": _num(p["x"], 5000), "y": _num(p["y"], 5000), "z": _num(p["z"], 5000), "yaw": _num(p["yaw"], 360),
                      "age": max(0, _num(p.get("age", 0), 1e6))}
    if isinstance(d.get("ping"), dict):
        p = d["ping"]
        if p.get("kind") in PINGS and re.fullmatch(r"[0-9a-f]{8}", str(p.get("id"))):
            out["ping"] = {"x": _num(p["x"], 5000), "z": _num(p["z"], 5000), "kind": p["kind"], "id": p["id"], "age": max(0, _num(p.get("age", 0), 1e6))}
    out["notes"] = []
    for n in d.get("notes", [])[:20]:
        if re.fullmatch(r"[0-9a-f]{8}", str(n.get("id"))) and MAP.match(str(n.get("map"))) and n.get("kind") in NOTES:
            text = "".join(c for c in str(n.get("text", ""))[:60] if c.isprintable())
            out["notes"].append({"id": n["id"], "map": n["map"], "x": _num(n["x"], 5000), "z": _num(n["z"], 5000), "kind": n["kind"], "text": text})
    w = d.get("week")
    out["week"] = {k: int(max(0, _num(w.get(k, 0), 100_000))) for k in ("raids", "minutes", "stops", "quests")} if isinstance(w, dict) else None
    return out


def allowed(ip: str) -> bool:
    now = time.monotonic()
    with lock:
        if len(hits) > 5000:
            hits.clear()
        h = hits.setdefault(ip, [now, 0])
        if now - h[0] > 60:
            h[:] = [now, 0]
        h[1] += 1
        return h[1] <= RATE


def sweep(now: float) -> None:
    for code in list(rooms):
        for m in [m for m, v in rooms[code].items() if now - v["seen"] > IDLE]:
            del rooms[code][m]
        if not rooms[code]:
            del rooms[code]


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "TarkovNavi", ""
    timeout = 15

    def _send(self, status: int, body: dict):
        raw = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _route(self):
        # Der Dienst lauscht nur lokal; die echte Adresse setzt Caddy als letzten Eintrag.
        ip = (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[-1].strip()
        if not allowed(ip):
            self._send(429, {"error": "rate"})
            return None
        m = PATH.match(self.path)
        if not m:
            self._send(404, {"error": "path"})
        return m

    def do_GET(self):
        self._send(200, {"ok": True}) if self.path == "/health" else self._send(404, {"error": "path"})

    def do_PUT(self):
        if not (m := self._route()):
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n <= MAX_BODY:
                return self._send(413, {"error": "size"})
            data = clean(json.loads(self.rfile.read(n)))
        except (ValueError, KeyError, TypeError, AttributeError):
            return self._send(400, {"error": "data"})
        code, me, now = m[1], m[2], time.monotonic()
        with lock:
            sweep(now)
            if code not in rooms and len(rooms) >= MAX_ROOMS:
                return self._send(503, {"error": "full"})
            room = rooms.setdefault(code, {})
            if me not in room and len(room) >= MAX_MEMBERS:
                return self._send(409, {"error": "members"})
            room[me] = {**data, "seen": now}
            others = []
            for k, v in room.items():
                if k == me:
                    continue
                idle = now - v["seen"]
                o = {f: v[f] for f in ("name", "map", "quests", "open", "done", "story", "notes", "week")}
                o["id"] = hashlib.sha256(k.encode()).hexdigest()[:12]  # Geheime ID nie weitergeben
                o["online"] = idle < 25
                o["pos"] = {**v["pos"], "age": round(v["pos"]["age"] + idle)} if v["pos"] else None
                o["ping"] = {**v["ping"], "age": round(v["ping"]["age"] + idle)} if v["ping"] else None
                others.append(o)
        self._send(200, {"members": others})

    def do_DELETE(self):
        if not (m := self._route()):
            return
        with lock:
            room = rooms.get(m[1], {})
            room.pop(m[2], None)
            if not room:
                rooms.pop(m[1], None)
        self._send(200, {"ok": True})

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(os.getenv("PORT", "8791"))), Handler).serve_forever()
