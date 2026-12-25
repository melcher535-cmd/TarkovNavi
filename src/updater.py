"""Aktualisierung der .exe: prüfen, auf Klick laden (Prüfsumme!), austauschen, neu starten."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

import endpoints
from version import VERSION

BASE = endpoints.UPDATE   # leer: keine Aktualisierung eingerichtet
MAX_SIZE = 400 * 1024 * 1024


class UpdateError(RuntimeError):
    pass


def _num(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def can_install() -> bool:
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def _open(path: str, timeout=15):
    return urllib.request.urlopen(urllib.request.Request(f"{BASE}/{path}", headers={"User-Agent": f"TarkovNav/{VERSION}"}), timeout=timeout)


def check(current: str = VERSION) -> dict | None:
    if not BASE:
        return None
    with _open("latest.json") as r:
        m = json.loads(r.read(20_000))
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(m.get("version"))) or not re.fullmatch(r"[0-9a-f]{64}", str(m.get("sha256"))) \
            or not re.fullmatch(r"[\w.-]+\.exe", str(m.get("file"))) or not 0 < int(m.get("size", 0)) <= MAX_SIZE:
        raise UpdateError("Ungültige Versionsdatei")
    return m if _num(m["version"]) > _num(current) else None


def download(m: dict, target: Path, progress=lambda f: None) -> Path:
    h, n = hashlib.sha256(), 0
    part = target.with_suffix(".part")
    try:
        with _open(m["file"], 60) as r, part.open("wb") as f:
            while chunk := r.read(1 << 18):
                n += len(chunk)
                if n > m["size"]:
                    raise UpdateError("Datei ist größer als angekündigt")
                h.update(chunk)
                f.write(chunk)
                progress(n / m["size"])
        if n != m["size"] or h.hexdigest() != m["sha256"]:
            raise UpdateError("Prüfsumme stimmt nicht, Update verworfen")
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)
    return target


def swap(exe: Path, new: Path) -> None:
    """Windows erlaubt das Umbenennen der laufenden .exe; bei Fehlern bleibt die alte erhalten."""
    old = exe.with_suffix(".old")
    old.unlink(missing_ok=True)
    os.replace(exe, old)
    try:
        os.replace(new, exe)
    except OSError:
        os.replace(old, exe)
        raise


def install(m: dict, progress) -> None:
    exe = Path(sys.executable)
    swap(exe, download(m, exe.with_suffix(".new"), progress))


def restart() -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("_PYI")}
    subprocess.Popen([sys.executable], env={**env, "PYINSTALLER_RESET_ENVIRONMENT": "1"}, close_fds=True)


def cleanup() -> None:
    if can_install():
        try:
            Path(sys.executable).with_suffix(".old").unlink(missing_ok=True)
        except OSError:
            pass  # alte Version beendet sich noch; nächster Start räumt auf
