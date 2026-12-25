"""Neue Version für die Selbstaktualisierung freigeben (auf dem VPS ausführen):

    python3 veroeffentlichen.py 3.1.0 /pfad/zu/TarkovNav.exe [Zielordner]
"""
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

version, exe = sys.argv[1], Path(sys.argv[2])
target = Path(sys.argv[3] if len(sys.argv) > 3 else "/opt/tarkov-navi")
if not re.fullmatch(r"\d+\.\d+\.\d+", version) or exe.read_bytes()[:2] != b"MZ":
    sys.exit("Version (z. B. 3.1.0) oder .exe ungültig")
target.mkdir(parents=True, exist_ok=True)
out = target / f"TarkovNav-{version}.exe"
shutil.copyfile(exe, out)
out.chmod(0o644)
info = {"version": version, "file": out.name, "size": out.stat().st_size, "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}
tmp = target / "latest.tmp"
tmp.write_text(json.dumps(info))
tmp.chmod(0o644)
os.replace(tmp, target / "latest.json")  # erst jetzt sehen die Apps die neue Version
for old in sorted(target.glob("TarkovNav-*.exe"), key=lambda p: p.stat().st_mtime)[:-3]:
    old.unlink()
print(info)
