"""SPT-Mods: installierte finden, Updates abfragen, laden, einspielen und zurücknehmen.

Updates nennt die offene Schnittstelle von sp-mod.com. Vor jeder Änderung wandern die bisherigen Dateien in einen Sicherungsordner im SPT-Verzeichnis.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

import dllinfo

UA = "TarkovNavi/4"
MAX_DOWNLOAD, MAX_UNPACKED, MAX_FILES = 600_000_000, 2_000_000_000, 20_000
CORE = re.compile(r"^(com\.(sptushonka|spt|sp-tarkov)\.|com\.bepis\.|de\.deadcliff\.tarkovnavi)", re.I)
CONFIG = re.compile(r"(^|/)(config[^/]*\.(jsonc?|json5|ini|cfg|ya?ml|toml)|configs?/.+\.(jsonc?|json5|ini|cfg|ya?ml|toml))$", re.I)
BACKUPS = "TarkovNavi_Backup"
BUSY = ("escapefromtarkov.exe", "spt.server.exe")


class ModError(RuntimeError):
    """Meldung ist ein Schlüssel aus i18n."""


def game_root(logs: str) -> Path | None:
    p = Path(logs)
    root = p.parent.parent if p.parent.name.lower() == "build" else p.parent
    return root if (root / "BepInEx").is_dir() else None


def server_dir(root: Path) -> Path | None:
    return next((root / n for n in ("SPT_Runtime", "SPT", ".") if (root / n / "user" / "mods").is_dir()), None)


def scan(root: Path) -> tuple[list[dict], str]:
    """(Mods, SPT-Version). Client- und Serverteil derselben Mod werden zusammengefasst."""
    found: dict[str, dict] = {}
    spt = ""
    srv = server_dir(root)
    for base in [root / "BepInEx" / "plugins"] + ([srv / "user" / "mods"] if srv else []):
        for f in sorted(base.rglob("*.dll")) if base.is_dir() else []:
            try:
                d = dllinfo.read(f)
            except OSError:
                continue
            if not d:
                continue
            if re.fullmatch(r"com\.(sptushonka|spt)\.core", d["guid"], re.I):
                spt = d["version"]
            if CORE.match(d["guid"]):
                continue
            e = found.setdefault(d["guid"].lower(), {"guid": d["guid"], "name": d["name"], "version": d["version"], "kinds": [], "files": []})
            e["files"].append(f.relative_to(root).as_posix())
            if d["kind"] not in e["kinds"]:
                e["kinds"].append(d["kind"])
    return sorted(found.values(), key=lambda m: m["name"].lower()), spt


# ---------- Mod-Dienst ----------
API = "https://sp-mod.com/api/v0"   # offen und nur lesend, ohne Anmeldung (laut Doku 40 Anfragen je 10 Sekunden)


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise ModError("modInsecure")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_open = urllib.request.build_opener(_HttpsOnly).open


def _get(path: str, **q) -> dict:
    req = urllib.request.Request(f"{API}/{path}?{urllib.parse.urlencode(q)}", headers={"Accept": "application/json", "User-Agent": UA})
    try:
        with _open(req, timeout=25) as r:
            d = json.loads(r.read(8_000_000))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            wait = e.headers.get("Retry-After") or ""
            raise ModError(f"modBusy:{min(86400, int(wait)) if wait.isdigit() else 300}") from e
        raise ModError({400: "modVersion", 401: "modApi", 403: "modApi", 404: "modApi"}.get(e.code, "modOffline")) from e
    except json.JSONDecodeError as e:
        raise ModError("modApi") from e
    except OSError as e:
        raise ModError("modOffline") from e
    if not isinstance(d, dict) or not d.get("success", True):
        raise ModError("modApi")
    return d.get("data") or {}


def semver(v: str) -> str:
    m = re.match(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(-[0-9A-Za-z.-]+)?", v or "")
    return ".".join(x or "0" for x in m.groups()[:3]) + (m[4] or "") if m else ""


def check(mods: list[dict], spt: str) -> dict[str, dict]:
    """Je GUID: {state: update|blocked|current|old|unknown, version, link, id, why}."""
    ask = [(m["guid"], semver(m["version"])) for m in mods if semver(m["version"]) and re.fullmatch(r"[\w.\- ]+", m["guid"])]
    out: dict[str, dict] = {}
    for k in range(0, len(ask), 25):
        d = _get("mods/updates", mods=",".join(f"{g}:{v}" for g, v in ask[k:k + 25]), spt_version=semver(spt))
        for u in d.get("updates") or []:
            c, r = u.get("current_version") or {}, u.get("recommended_version") or {}
            out[str(c.get("guid", "")).lower()] = {"state": "update", "version": str(r.get("version", "")), "link": str(r.get("link") or ""), "size": int(r.get("content_length") or 0), "id": c.get("mod_id"), "name": str(c.get("name") or ""), "why": ""}
        for u in d.get("blocked_updates") or []:
            c, r = u.get("current_version") or {}, u.get("latest_version") or {}
            who = ", ".join(str(b.get("mod_name", "")) for b in u.get("blocking_mods") or [])
            out[str(c.get("guid", "")).lower()] = {"state": "blocked", "version": str(r.get("version", "")), "link": "", "size": 0, "id": c.get("mod_id"), "name": str(c.get("name") or ""), "why": who or str(u.get("block_reason", ""))}
        for u in d.get("up_to_date") or []:
            out[str(u.get("guid", "")).lower()] = {"state": "current", "version": "", "link": "", "size": 0, "id": u.get("mod_id"), "name": str(u.get("name") or ""), "why": ""}
        for u in d.get("incompatible_with_spt") or []:
            v = u.get("latest_compatible_version")
            out[str(u.get("guid", "")).lower()] = {"state": "old", "version": str((v or {}).get("version", "") if isinstance(v, dict) else v or ""), "link": "", "size": 0, "id": u.get("mod_id"), "name": str(u.get("name") or ""), "why": str(u.get("reason", ""))}
    return out


def download(link: str, to: Path, progress=lambda f: None) -> None:
    if not link.lower().startswith("https://"):
        raise ModError("modInsecure")
    try:
        with _open(urllib.request.Request(link, headers={"User-Agent": UA}), timeout=60) as r, open(to, "wb") as f:
            if "text/html" in (r.headers.get("Content-Type") or ""):
                raise ModError("modManual")
            total, n = int(r.headers.get("Content-Length") or 0), 0
            while part := r.read(262_144):
                n += len(part)
                if n > MAX_DOWNLOAD:
                    raise ModError("modTooBig")
                f.write(part)
                progress(n / total if total else 0)
    except OSError as e:
        raise ModError("modDownload") from e


# ---------- Einspielen ----------
def busy() -> bool:
    """Läuft das Spiel oder der SPT-Server? Dann sind die Dateien gesperrt."""
    if sys.platform != "win32":
        return False
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace", creationflags=0x08000000, timeout=15).stdout.lower()
    return any(f'"{n}"' in out for n in BUSY)


def _bad(name: str) -> bool:
    p = PurePosixPath(name.replace("\\", "/"))
    return p.is_absolute() or ".." in p.parts or ":" in name or name.startswith("~")


def unpack(archive: Path, to: Path) -> None:
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as z:
            infos = z.infolist()
            if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_UNPACKED:
                raise ModError("modTooBig")
            if any(_bad(i.filename) or (i.external_attr >> 16) & 0o170000 == 0o120000 for i in infos):
                raise ModError("modUnsafe")
            z.extractall(to)
        return
    tar = Path(r"C:\Windows\System32\tar.exe") if sys.platform == "win32" else Path(shutil.which("bsdtar") or "")
    if not tar.is_file():
        raise ModError("modArchive")
    flags = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
    ls = subprocess.run([str(tar), "-tf", str(archive)], capture_output=True, text=True, errors="replace", timeout=120, **flags)
    names = ls.stdout.splitlines()
    if ls.returncode or not names:
        raise ModError("modArchive")
    if len(names) > MAX_FILES or any(map(_bad, names)):
        raise ModError("modUnsafe")
    if subprocess.run([str(tar), "-xf", str(archive), "-C", str(to)], capture_output=True, timeout=600, **flags).returncode:
        raise ModError("modArchive")


def layout(folder: Path, root: Path) -> list[tuple[Path, str]]:
    """Dateien des Archivs auf ihre Plätze im SPT-Ordner verteilen; Unbekanntes ist ein Abbruchgrund."""
    top = folder
    known = {"bepinex", "spt", "spt_runtime", "user"}
    for _ in range(2):   # manche Archive stecken in einem Extraordner
        kids = list(top.iterdir())
        if any(k.name.lower() in known for k in kids) or len(kids) != 1 or not kids[0].is_dir():
            break
        top = kids[0]
    srv = server_dir(root)
    home = srv.relative_to(root).as_posix() if srv else "SPT"
    out = []
    for f in top.rglob("*"):
        if f.is_symlink():
            raise ModError("modUnsafe")
        if not f.is_file():
            continue
        parts = f.relative_to(top).parts
        first = parts[0].lower()
        if first == "bepinex" and len(parts) > 2 and parts[1].lower() in ("plugins", "patchers", "config"):
            rel = "/".join(("BepInEx", parts[1].lower(), *parts[2:]))
        elif first in ("spt", "spt_runtime") and len(parts) > 3 and [p.lower() for p in parts[1:3]] == ["user", "mods"]:
            rel = "/".join(((home,) if home != "." else ()) + ("user", "mods", *parts[3:]))
        elif first == "user" and len(parts) > 2 and parts[1].lower() == "mods":
            rel = "/".join(((home,) if home != "." else ()) + ("user", "mods", *parts[2:]))
        elif len(parts) == 1 and f.suffix.lower() in (".txt", ".md", ".pdf", ".url", ".png", ""):
            continue   # Beipackzettel
        else:
            raise ModError("modLayout")
        if _bad(rel):
            raise ModError("modUnsafe")
        out.append((f, rel))
    if not out:
        raise ModError("modLayout")
    return out


def install(root: Path, mod: dict, archive: Path) -> dict:
    """Neue Version einspielen. Alles Ersetzte liegt danach im Sicherungsordner; bei Fehlern wird zurückgerollt."""
    if busy():
        raise ModError("modRunning")
    with tempfile.TemporaryDirectory(prefix="tarkovnavi_") as tmp:
        t = Path(tmp)
        unpack(archive, t)
        files = layout(t, root)
        ids = {d["guid"].lower() for f, _ in files if f.suffix.lower() == ".dll" and (d := dllinfo.read(f))}
        if mod["guid"].lower() not in ids:
            raise ModError("modOther")
        name = re.sub(r"[^\w.-]+", "_", f"{mod['name']}_{mod['version']}")[:60]
        back = root / BACKUPS / f"{time.strftime('%Y%m%d-%H%M%S')}_{name}"
        note = {"guid": mod["guid"], "name": mod["name"], "version": mod["version"], "saved": [], "added": [], "kept": []}
        back.mkdir(parents=True)
        new = {rel.lower() for _, rel in files}
        try:
            for rel in mod["files"]:   # umbenannte DLLs der alten Version würden sonst doppelt laden
                if rel.lower() not in new and (root / rel).is_file():
                    _save(root, back, rel, note)
                    (root / rel).unlink()
            for src, rel in files:
                dst = root / rel
                if dst.is_file():
                    if CONFIG.search(rel) and dst.read_bytes() != src.read_bytes():   # eigene Einstellungen behalten
                        dst, rel = dst.with_name(dst.name + ".neu"), rel + ".neu"
                        note["kept"].append(rel)
                    if dst.is_file():
                        _save(root, back, rel, note)
                if rel not in note["saved"]:
                    note["added"].append(rel)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        except OSError as e:
            (back / "info.json").write_text(json.dumps(note), encoding="utf-8")
            restore(root, back)
            raise ModError("modLocked") from e
        (back / "info.json").write_text(json.dumps(note, ensure_ascii=False, indent=1), encoding="utf-8")
        return {**note, "backup": str(back)}


def _save(root: Path, back: Path, rel: str, note: dict) -> None:
    dst = back / "files" / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(root / rel, dst)
    note["saved"].append(rel)


def backups(root: Path) -> list[dict]:
    out = []
    for f in sorted((root / BACKUPS).glob("*/info.json"), reverse=True)[:20]:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if not d.get("undone"):
                out.append({"path": str(f.parent), "name": d["name"], "version": d["version"], "guid": d["guid"], "when": f"{f.parent.name[6:8]}.{f.parent.name[4:6]}. {f.parent.name[9:11]}:{f.parent.name[11:13]}"})
        except (OSError, ValueError, KeyError):
            continue
    return out


def restore(root: Path, back: Path) -> str:
    """Eine Sicherung zurückspielen."""
    if busy():
        raise ModError("modRunning")
    d = json.loads((back / "info.json").read_text(encoding="utf-8"))
    if any(_bad(r) for r in d["added"] + d["saved"]):
        raise ModError("modUnsafe")
    try:
        for rel in d["added"]:
            (root / rel).unlink(missing_ok=True)
        for rel in d["saved"]:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(back / "files" / rel, root / rel)
    except OSError as e:
        raise ModError("modLocked") from e
    (back / "info.json").write_text(json.dumps({**d, "undone": True}), encoding="utf-8")
    return d["name"]


# ---------- Eigenes Plugin ----------
def plugin_state(root: Path, bundled: Path) -> str:
    """"" = fehlt, "old" = andere Version, "ok" = aktuell."""
    f = root / "BepInEx" / "plugins" / "TarkovNavi" / "TarkovNavi.dll"
    if not f.is_file():
        return ""
    return "ok" if bundled.is_file() and f.read_bytes() == bundled.read_bytes() else "old"


def install_plugin(root: Path, bundled: Path) -> None:
    f = root / "BepInEx" / "plugins" / "TarkovNavi" / "TarkovNavi.dll"
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bundled, f)
    except OSError as e:
        raise ModError("modLocked") from e
