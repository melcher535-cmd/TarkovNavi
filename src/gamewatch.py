"""Liest mit, was Tarkov selbst auf die Festplatte schreibt: Logdateien und Screenshot-Namen.

Kein Zugriff auf Spielspeicher oder Netzwerk. Aus den Logs kommen Spielmodus, Karte, Raidstart
und -ende sowie Quest-Meldungen; der Dateiname eines Ingame-Screenshots enthält Position und
Blickrichtung (die Bilder werden nicht geöffnet).
"""
from __future__ import annotations

import math
import os
import re
import string
import sys
import threading
import time
from pathlib import Path

_N = r"(-?\d+(?:\.\d+)?)"
SHOT_RE = re.compile(rf"^\d{{4}}-\d\d-\d\d\[\d\d-\d\d\]_{_N}, *{_N}, *{_N}_{_N}, *{_N}, *{_N}, *{_N}_.*\.png$", re.I)
QUEST_RE = re.compile(r'"templateId": ?"([0-9a-f]{24}) (description|successMessageText|failMessageText)"')
APP_RE = re.compile(r"\|application\|(?:Session mode: (\w+)|scene preset path:maps/(\w+)\.bundle|(GameStarted):|(SelectProfile|PrepareSelectedProfileLocally) )")
STAMP_RE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3})")
FOLDER_RE = re.compile(r"^log_[\d.]+_[\d-]+_(\d+)\.(\d+)")
STATE = {"description": "started", "successMessageText": "done", "failMessageText": "failed"}
MODES = {"pve": "pve", "regular": "pvp", "pvpseason": "season"}


def parse_shot(name: str) -> dict | None:
    m = SHOT_RE.match(name)
    if not m:
        return None
    x, y, z, qx, qy, qz, qw = map(float, m.groups())
    yaw = math.degrees(math.atan2(2 * (qw * qy + qx * qz), 1 - 2 * (qx * qx + qy * qy))) % 360
    return {"x": x, "y": y, "z": z, "yaw": yaw}


# ---------- Ordner finden ----------
def _registry_paths() -> list[Path]:
    if sys.platform != "win32":
        return []
    import winreg
    out = []
    for key in (r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\EscapeFromTarkov",
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\EscapeFromTarkov"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                out.append(Path(winreg.QueryValueEx(k, "InstallLocation")[0]))
        except OSError:
            pass
    return out


def find_log_dirs(extra: str = "", drives: list[Path] | None = None) -> list[Path]:
    """Logs-Ordner aller gefundenen Installationen (Launcher, Steam, SPT)."""
    roots = ([Path(extra)] if extra else []) + _registry_paths()
    if drives is None:
        drives = [Path(f"{c}:\\") for c in string.ascii_uppercase[2:] if os.path.exists(f"{c}:\\")] if sys.platform == "win32" else []
    for d in drives:
        roots += [d / "Battlestate Games" / n for n in ("Escape from Tarkov", "EFT", "EFT (live)")]
        roots += [d / s / "steamapps" / "common" / "Escape from Tarkov" for s in
                  ("SteamLibrary", "Steam", "Program Files (x86)/Steam")]
        try:
            roots += [p for p in d.iterdir() if p.name.lower().startswith("spt") and p.is_dir()]
        except OSError:
            pass
    out: list[Path] = []
    for r in roots:
        for c in ((r,) if r.name.lower() == "logs" else ()) + (r / "Logs", r / "build" / "Logs"):
            if c.is_dir() and c not in out:
                out.append(c)
    return out


SPT_MARKS = ("SPT", "SPT_Data", "SPT.Server.exe", "SPT.Launcher.exe", "BepInEx", "Aki_Data")


def is_spt(logs: Path) -> bool:
    """SPT erkennt man am Ordnernamen oder an seinen eigenen Dateien neben dem Spiel."""
    root = logs.parent.parent if logs.parent.name.lower() == "build" else logs.parent
    return root.name.lower().startswith("spt") or any((p / n).exists() for p in {root, logs.parent} for n in SPT_MARKS)


def describe(logs: Path) -> dict:
    """Angaben für die Einstellungen: Pfad, Art und letzte Sitzung."""
    stamps = sorted(m[1] for p in _sessions([logs]) if (m := re.match(r"log_(\d{4}\.\d\d?\.\d\d?)_", p.name)))
    root = logs.parent.parent if logs.parent.name.lower() == "build" else logs.parent
    return {"path": str(logs), "root": str(root), "spt": is_spt(logs), "last": ".".join(reversed(stamps[-1].split("."))) if stamps else "", "count": len(stamps)}


def pick_folder(title: str, owner: int = 0) -> str:
    """Ordnerauswahl von Windows; leer bei Abbruch. Läuft in einem Arbeits-Thread."""
    if sys.platform != "win32":
        return ""
    import ctypes
    from ctypes import wintypes as w

    class Info(ctypes.Structure):
        _fields_ = [("owner", w.HWND), ("root", ctypes.c_void_p), ("name", w.LPWSTR), ("title", w.LPCWSTR), ("flags", w.UINT),
                    ("callback", ctypes.c_void_p), ("param", w.LPARAM), ("image", ctypes.c_int)]
    shell, ole = ctypes.WinDLL("shell32"), ctypes.WinDLL("ole32")
    shell.SHBrowseForFolderW.restype, shell.SHBrowseForFolderW.argtypes = ctypes.c_void_p, [ctypes.POINTER(Info)]
    shell.SHGetPathFromIDListW.argtypes = [ctypes.c_void_p, w.LPWSTR]
    ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole.CoInitializeEx(None, 2)
    try:
        name, path = ctypes.create_unicode_buffer(260), ctypes.create_unicode_buffer(260)
        item = shell.SHBrowseForFolderW(ctypes.byref(Info(owner=owner, name=ctypes.cast(name, w.LPWSTR), title=title, flags=0x41)))
        if not item:
            return ""
        shell.SHGetPathFromIDListW(item, path)
        ole.CoTaskMemFree(item)
        return path.value
    finally:
        ole.CoUninitialize()


def _sessions(dirs: list[Path]) -> list[Path]:
    out = []
    for d in dirs:
        try:
            out += [p for p in d.iterdir() if FOLDER_RE.match(p.name)]
        except OSError:
            pass
    return out


def _is_app(name: str) -> bool:
    return bool(re.search(r"\bapplication(_\d+)?\.log$", name))


def _is_push(name: str) -> bool:
    return bool(re.search(r"notifications(_\d+)?\.log$", name))


# ---------- Auswertung ----------
def app_events(text: str):
    for m in APP_RE.finditer(text):
        if m[1]:
            if m[1].lower() in MODES:
                yield "mode", MODES[m[1].lower()]
        elif m[2]:
            yield "map", m[2]
        elif m[3]:
            yield "raid", True
        else:
            yield "raid", False


def quest_events(text: str):
    for m in QUEST_RE.finditer(text):
        yield "quest", (m[1], STATE[m[2]])


def mode_line(text: str) -> list[tuple[str, str]]:
    """Zeitpunkte, zu denen der Spielmodus gewechselt hat."""
    out = []
    for line in text.splitlines():
        if "Session mode" in line and (m := STAMP_RE.match(line)):
            out += [(m[1], v) for k, v in app_events(line) if k == "mode"]
    return out


def history(dirs: list[Path], since=(1, 0), season_start: float = 0) -> dict[str, dict[str, str]]:
    """Letzter bekannter Status je Quest und Spielmodus aus allen Logs ab Version `since` (Wipe mit 1.0).
    Season-Quests zählen erst ab Beginn der laufenden Season."""
    begin = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(season_start))
    events, kind = [], {d: is_spt(d) for d in dirs}
    for s in _sessions(dirs):
        v = FOLDER_RE.match(s.name)
        if (int(v[1]), int(v[2])) < since and not kind[s.parent]:
            continue
        timeline, found = [], []
        for f in s.iterdir():
            if not (_is_app(f.name) or _is_push(f.name)):
                continue
            stamp = ""
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                if m := STAMP_RE.match(line):
                    stamp = m[1]
                if _is_app(f.name):
                    timeline += [(stamp, v_) for k, v_ in app_events(line) if k == "mode"]
                else:
                    found += [(stamp, *v_) for _, v_ in quest_events(line)]
        timeline.sort()
        for stamp, qid, state in found:
            mode = "spt" if kind[s.parent] else next((m for t, m in reversed(timeline) if t <= stamp), None)
            if mode and not (mode == "season" and stamp < begin):
                events.append((stamp, mode, qid, state))
    out: dict[str, dict[str, str]] = {"pve": {}, "pvp": {}, "season": {}, "spt": {}}
    for _, mode, qid, state in sorted(events, key=lambda e: e[0]):
        out[mode][qid] = state
    return out


def raids(dirs: list[Path], since=(1, 0)) -> list[dict]:
    """Vergangene Raids: Beginn, Dauer in Minuten, Kartendatei, Spielmodus."""
    out, spt = [], {d: is_spt(d) for d in dirs}
    for s in _sessions(dirs):
        v = FOLDER_RE.match(s.name)
        if (int(v[1]), int(v[2])) < since and not spt[s.parent]:
            continue
        mode = preset = begin = None
        for f in sorted(s.iterdir()):   # eine lange Sitzung verteilt sich auf mehrere Dateien
            if not _is_app(f.name):
                continue
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                m = STAMP_RE.match(line)
                if not m:
                    continue
                for kind, value in app_events(line):
                    t = time.mktime(time.strptime(m[1][:19], "%Y-%m-%d %H:%M:%S"))
                    if kind == "mode":
                        mode = value
                    elif kind == "map":
                        preset = value
                    elif value:
                        begin = t
                    elif begin:
                        if preset and 0 < t - begin < 4 * 3600:
                            out.append({"start": round(begin), "minutes": max(1, round((t - begin) / 60)), "preset": preset, "mode": "spt" if spt[s.parent] else mode or "pvp"})
                        begin = None
    return sorted(out, key=lambda r: r["start"])


class LogTail:
    """Folgt der neuesten Spielsitzung und liefert nur neu hinzugekommene Ereignisse."""

    def __init__(self, dirs: list[Path], fresh_hours: float = 12, known: str = "-"):
        """known: zuletzt gesehene Sitzung ("" = keine Angabe, "-" = alles neu erkennen). Ist sie es immer noch,
        wird ihr Modus nur mitgeteilt ("logmode") und überschreibt nicht die Auswahl des Nutzers."""
        self.known = known
        self.dirs, self.fresh = dirs, fresh_hours * 3600
        self.session: Path | None = None
        self.offsets: dict[Path, int] = {}
        self.modes: list[tuple[str, str]] = []   # Moduswechsel der Sitzung
        self.spt = {d: is_spt(d) for d in dirs}

    def poll(self) -> list[tuple]:
        sessions = _sessions(self.dirs)
        if not sessions:
            return []
        newest = max(sessions, key=lambda p: (p.stat().st_mtime, p.name))
        first = newest != self.session
        if first:
            quiet = self.session is None and self.known in ("", newest.name)
            self.session, self.offsets, self.modes = newest, {}, []
        files = [f for f in newest.iterdir() if _is_app(f.name) or _is_push(f.name)]
        spt = self.spt[newest.parent]
        out: list[tuple] = [("session", newest.name), ("source", str(newest.parent))] + ([("mode", "spt")] if spt else []) if first else []
        for f in sorted(files, key=lambda f: (not _is_app(f.name), f.name)):
            st = f.stat()
            if first and time.time() - st.st_mtime > self.fresh:
                self.offsets[f] = st.st_size  # alte Sitzung: nur Neues zählt
                if _is_app(f.name):
                    self.modes += mode_line(f.read_text(encoding="utf-8", errors="replace"))
                    out += [("mode", m) for _, m in self.modes[-1:]]
                continue
            pos = self.offsets.get(f, 0)
            if st.st_size < pos:
                pos = 0
            if st.st_size == pos:
                continue
            with f.open("rb") as h:
                h.seek(pos)
                raw = h.read(st.st_size - pos)
            cut = raw.rfind(b"\n") + 1  # angefangene Zeile beim nächsten Mal lesen
            self.offsets[f] = pos + cut
            text = raw[:cut].decode("utf-8", errors="replace")
            if _is_app(f.name):
                self.modes += mode_line(text)
            ev = list(app_events(text)) if _is_app(f.name) else self._quests(text)
            if first and _is_app(f.name):  # beim Einstieg zählt nur der aktuelle Zustand
                last = {k: v for k, v in ev}
                ev = [("mode", last["mode"])] if "mode" in last else []
                if last.get("raid") and "map" in last:
                    ev.append(("map", last["map"]))
            out += ev
        if spt:
            out = [e for e in out if e[0] not in ("mode", "logmode") or e[1] == "spt"]
        return [("logmode", e[1]) if e[0] == "mode" else e for e in out] if first and quiet else out


    def _quests(self, text: str) -> list[tuple]:
        """Quest-Meldungen dem Modus zuordnen, der zu ihrer Zeit lief (nicht dem, der jetzt läuft)."""
        out, stamp, now = [], "", self.modes[-1][1] if self.modes else ""
        last = now
        for line in text.splitlines():
            if m := STAMP_RE.match(line):
                stamp = m[1]
            for e in quest_events(line):
                mode = next((m for t, m in reversed(self.modes) if t <= stamp), now)
                if mode != last:
                    out.append(("logmode", mode))
                    last = mode
                out.append(e)
        return out + ([("logmode", now)] if last != now else [])


class ShotWatcher:
    def __init__(self, folder: Path):
        self.folder, self.seen = folder, None

    def poll(self) -> dict | None:
        try:
            names = {e.name for e in os.scandir(self.folder) if e.name.lower().endswith(".png")}
        except OSError:
            names = set()
        if self.seen is None:
            self.seen = names
            return None
        new, self.seen = names - self.seen, names
        shots = [s for n in sorted(new) if (s := parse_shot(n))]
        return shots[-1] if shots else None


class GameWatch(threading.Thread):
    def __init__(self, documents: Path, extra: str, emit, off=(), known="-"):
        super().__init__(daemon=True, name="gamewatch")
        self.documents, self.extra, self.emit = documents, extra, emit
        self.stop_event = threading.Event()
        self.off, self.known = set(off), known
        self.dirs: list[Path] = []    # ausgewertete Ordner

    def run(self):
        shots = ShotWatcher(self.documents / "Escape from Tarkov" / "Screenshots")
        found = find_log_dirs(self.extra)
        self.dirs = [d for d in found if str(d) not in self.off]
        self.emit("found", [{**describe(d), "on": str(d) not in self.off} for d in found])
        tail, n = LogTail(self.dirs, known=self.known), 0
        while not self.stop_event.is_set():
            try:
                if shot := shots.poll():
                    self.emit("shot", shot)
                if n % 3 == 0:
                    for e in tail.poll():
                        self.emit(*e)
            except OSError:
                pass  # Datei gerade gesperrt oder Laufwerk weg: nächster Versuch
            n += 1
            self.stop_event.wait(0.5)

    def stop(self):
        self.stop_event.set()
