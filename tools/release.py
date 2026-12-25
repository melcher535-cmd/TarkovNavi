"""Collects the release files in ./release: exe, latest.json for the in-app update, plugin zip."""
import re
import subprocess
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent.parent
version = re.search(r'"([\d.]+)"', (root / "src" / "version.py").read_text(encoding="utf-8"))[1]
plugin = re.search(r'Version = "([\d.]+)"', (root / "spt" / "Plugin.cs").read_text(encoding="utf-8"))[1]
out = root / "release"
subprocess.run([sys.executable, str(root / "server" / "veroeffentlichen.py"), version, str(root / "dist" / "TarkovNav.exe"), str(out)], check=True)
with zipfile.ZipFile(out / f"TarkovNavi-SPT-{plugin}.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for name in ("assets/spt/TarkovNavi.dll", "LICENSE", "THIRD_PARTY.md"):
        z.write(root / name, f"BepInEx/plugins/TarkovNavi/{Path(name).name}")
print(*sorted(p.name for p in out.iterdir()), sep="\n")
