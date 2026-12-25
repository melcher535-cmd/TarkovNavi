"""Discord-Status über die lokale Verbindung der Discord-App. Braucht die Application-ID einer eigenen Discord-App."""
from __future__ import annotations

import json
import os
import struct
import sys
import uuid


class Discord:
    def __init__(self):
        self.pipe = None
        self.app = ""
        self.sent = None

    def _write(self, op: int, d: dict) -> None:
        raw = json.dumps(d).encode()
        self.pipe.write(struct.pack("<II", op, len(raw)) + raw)
        self.pipe.flush()

    def _read(self) -> dict:
        head = self.pipe.read(8)
        if len(head) < 8:
            raise OSError("Discord getrennt")
        op, n = struct.unpack("<II", head)
        if n > 1 << 20:
            raise OSError("unerwartete Antwort")
        d = json.loads(self.pipe.read(n) or b"{}")
        if op == 2 or d.get("evt") == "ERROR":
            raise OSError((d.get("data") or d).get("message", "Discord lehnt ab"))
        return d

    def connect(self, app: str) -> None:
        self.close()
        if sys.platform != "win32":
            raise OSError("nur unter Windows")
        for i in range(10):
            try:
                self.pipe = open(rf"\\.\pipe\discord-ipc-{i}", "r+b", buffering=0)  # noqa: SIM115
                break
            except OSError:
                continue
        if not self.pipe:
            raise OSError("Discord läuft nicht")
        self._write(0, {"v": 1, "client_id": app})
        self._read()
        self.app = app

    def update(self, app: str, activity: dict | None) -> None:
        if activity == self.sent and self.app == app and self.pipe:
            return
        if not self.pipe or self.app != app:
            self.connect(app)
        try:
            self._write(1, {"cmd": "SET_ACTIVITY", "nonce": str(uuid.uuid4()), "args": {"pid": os.getpid(), "activity": activity}})
            self._read()
            self.sent = activity
        except OSError:
            self.close()
            raise

    def close(self) -> None:
        if self.pipe:
            try:
                self.pipe.close()
            except OSError:
                pass
        self.pipe, self.sent, self.app = None, None, ""
