"""Zwei kleine HTTP-Server:

- 127.0.0.1:47811 für das Stream-Deck-Plugin (nur dieser PC, Anfragen aus Browsern werden abgelehnt)
- 0.0.0.0:47812 für die Handy-Karte im WLAN, nur wenn eingeschaltet und nur mit geheimem Link
"""
from __future__ import annotations

import io
import json
import re
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LOCAL_PORT, LAN_PORT = 47811, 47812
COMMANDS = {"next", "back", "replan", "floorUp", "floorDown", "raid", "voice", "exit"}
MOBILE_SIDE = 3000
MAX_GAME = 1_500_000


def lan_ip() -> str:
    """Adresse der Netzwerkkarte mit der Standardroute (es wird nichts gesendet)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return ""


class Shared:
    """Brücke zwischen Oberfläche und Server-Threads."""

    def __init__(self, command):
        self.command = command
        self.game = None          # Empfänger für das SPT-Plugin
        self.reply: dict = {"goals": [], "names": {}}
        self.state: dict = {"app": "Tarkov Navi"}
        self.image: tuple[str, str] = ("", "")  # (Version, Dateipfad)
        self.token = ""
        self.page = b""
        self.last_seen = 0.0
        self._jpg: tuple[str, bytes] = ("", b"")
        self._lock = threading.Lock()

    def map_jpg(self) -> bytes:
        ver, path = self.image
        with self._lock:
            if self._jpg[0] != ver:
                if not path or not Path(path).is_file():
                    return b""
                from PIL import Image
                Image.MAX_IMAGE_PIXELS = None
                im = Image.open(path).convert("RGBA")
                im.thumbnail((MOBILE_SIDE, MOBILE_SIDE))
                bg = Image.new("RGB", im.size, "#1c1c1e" if self.state.get("dark", True) else "#f2f2f7")
                bg.paste(im, mask=im)
                buf = io.BytesIO()
                bg.save(buf, "JPEG", quality=84)
                self._jpg = (ver, buf.getvalue())
            return self._jpg[1]


class _Base(BaseHTTPRequestHandler):
    server_version, sys_version = "TarkovNavi", ""
    timeout = 15
    shared: Shared

    def _send(self, status, body: bytes, kind="application/json; charset=utf-8", cache="no-store"):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, d):
        self._send(status, json.dumps(d, ensure_ascii=False).encode())

    def _state(self):
        self.shared.last_seen = time.monotonic()
        self._json(200, self.shared.state)

    def _command(self, name):
        if name not in COMMANDS:
            return self._json(404, {"error": "command"})
        self.shared.last_seen = time.monotonic()
        self.shared.command(name)
        return self._json(200, {"ok": True})

    def log_message(self, *_):
        pass


class _Local(_Base):
    def _ok(self):
        # Webseiten senden Origin bzw. einen fremden Host (DNS-Rebinding); beides wird abgewiesen.
        port = self.server.server_port
        if self.headers.get("Origin") or self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            self._json(403, {"error": "origin"})
            return False
        return True

    def do_GET(self):
        if self._ok():
            self._state() if self.path == "/state" else self._json(404, {"error": "path"})

    def do_POST(self):
        if not self._ok():
            return None
        if self.path == "/game":
            return self._game()
        return self._command(self.path.removeprefix("/cmd/"))

    def _game(self):
        """Stand aus dem SPT-Plugin; Antwort sind Ziele für den Kompass."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n <= MAX_GAME or "json" not in (self.headers.get("Content-Type") or ""):
                return self._json(413, {"error": "size"})
            d = json.loads(self.rfile.read(n))
        except ValueError:
            return self._json(400, {"error": "json"})
        if not isinstance(d, dict) or not self.shared.game:
            return self._json(400, {"error": "data"})
        self.shared.game(d)
        return self._json(200, self.shared.reply)


class _Lan(_Base):
    def _path(self):
        m = re.fullmatch(r"/([\w-]{20,40})/([\w.]*)(?:/(\w+))?(?:\?.*)?", self.path)
        if not m or not self.shared.token or not secrets.compare_digest(m[1], self.shared.token):
            self._json(404, {"error": "path"})
            return None
        return m

    def do_GET(self):
        if not (m := self._path()):
            return
        if m[2] == "":
            self._send(200, self.shared.page, "text/html; charset=utf-8")
        elif m[2] == "state":
            self._state()
        elif m[2] == "map.jpg":
            jpg = self.shared.map_jpg()
            self._send(200, jpg, "image/jpeg", "private, max-age=86400") if jpg else self._json(404, {"error": "map"})
        else:
            self._json(404, {"error": "path"})

    def do_POST(self):
        if (m := self._path()) and m[2] == "cmd":
            if self.headers.get("X-Navi") != "1":
                return self._json(403, {"error": "origin"})
            self._command(m[3] or "")


def serve(kind: str, shared: Shared, port: int | None = None) -> ThreadingHTTPServer | None:
    cls, host, std = (_Local, "127.0.0.1", LOCAL_PORT) if kind == "local" else (_Lan, "0.0.0.0", LAN_PORT)
    handler = type("H", (cls,), {"shared": shared})
    try:
        s = ThreadingHTTPServer((host, std if port is None else port), handler)
    except OSError:
        return None  # Port belegt, z. B. zweite Instanz
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True, name=f"http-{kind}").start()
    return s
