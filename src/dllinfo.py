"""Liest Kennung und Version einer Mod direkt aus ihrer DLL, ohne sie auszuführen.

Client-Mods tragen das Attribut [BepInPlugin(guid, name, version)], Server-Mods eine Klasse mit ModGuid/Name/Version,
deren Konstruktor feste Zeichenketten in diese Felder legt.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

WANTED = {"<ModGuid>": "guid", "<Name>": "name", "<Version>": "version", "<SptVersion>": "spt"}
MAX_SIZE = 40_000_000


def _strings(blob: bytes, n: int) -> list[str]:
    """Die ersten n Zeichenketten eines Attribut-Blobs."""
    out, i = [], 2
    for _ in range(n):
        b = blob[i]
        if b == 0xFF:
            out.append("")
            i += 1
            continue
        if b < 0x80:
            size, i = b, i + 1
        elif b < 0xC0:
            size, i = (b & 0x3F) << 8 | blob[i + 1], i + 2
        else:
            size, i = struct.unpack(">I", blob[i:i + 4])[0] & 0x1FFFFFFF, i + 4
        out.append(blob[i:i + size].decode("utf-8", "replace"))
        i += size
    return out


def _body(pe, rva: int) -> bytes:
    head = pe.get_data(rva, 12)
    if head[0] & 3 == 2:
        return pe.get_data(rva + 1, head[0] >> 2)
    return pe.get_data(rva + 12, struct.unpack("<I", head[4:8])[0])


def _constructor(pe, method, fields, strings) -> dict:
    """ldstr … stfld <Feld>: die zuletzt geladene Zeichenkette gehört zum Feld."""
    code, out, last = _body(pe, method.Rva), {}, ""
    for m in re.finditer(rb"\x72(...)\x70|\x7d(...)\x04", code, re.S):
        if m[1] is not None:
            s = strings.get(int.from_bytes(m[1], "little"))
            last = getattr(s, "value", None) or (str(s) if s else "")
        else:
            row = int.from_bytes(m[2], "little")
            name = str(fields[row - 1].Name) if 0 < row <= len(fields) else ""
            key = next((v for k, v in WANTED.items() if name.startswith(k)), "")
            if key and last:
                out[key] = last
            last = ""
    return out


def read(path: Path) -> dict | None:
    """{guid, name, version, kind} oder None, wenn die DLL keine Mod ist."""
    import dnfile
    if path.stat().st_size > MAX_SIZE:
        return None
    try:
        pe = dnfile.dnPE(str(path), fast_load=False)
    except Exception:  # noqa: BLE001 - beschädigte oder native DLL
        return None
    try:
        t = pe.net.mdtables if pe.net else None
        if not t or not t.TypeDef:
            return None
        for a in (t.CustomAttribute.rows if t.CustomAttribute else []):
            ctor = a.Type.row
            owner = getattr(getattr(ctor, "Class", None), "row", None)
            if owner is not None and str(getattr(owner, "TypeName", "")) == "BepInPlugin":
                raw = a.Value.value if hasattr(a.Value, "value") else a.Value
                guid, name, version = _strings(bytes(raw), 3)
                if guid:
                    return {"guid": guid, "name": name, "version": version, "kind": "client"}
        for d in t.TypeDef.rows:
            if not any(str(m.row.Name) == "set_ModGuid" for m in d.MethodList):
                continue
            for m in d.MethodList:
                if str(m.row.Name) == ".ctor" and m.row.Rva:
                    got = _constructor(pe, m.row, t.Field.rows if t.Field else [], pe.net.user_strings)
                    if got.get("guid"):
                        return {"name": path.stem, "version": "", **got, "kind": "server"}
        return None
    except (AttributeError, IndexError, struct.error, ValueError, TypeError):
        return None
    finally:
        pe.close()
