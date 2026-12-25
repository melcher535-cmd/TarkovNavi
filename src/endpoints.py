"""Adressen für Aktualisierung und Squad-Dienst: Umgebungsvariable, sonst assets/endpoints.json, sonst aus."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def _file() -> dict:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    try:
        d = json.loads((root / "assets" / "endpoints.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


_d = _file()
UPDATE = os.getenv("TARKOVNAV_UPDATE", str(_d.get("update", ""))).rstrip("/")
SQUAD = os.getenv("TARKOVNAV_SQUAD", str(_d.get("squad", ""))).rstrip("/")
