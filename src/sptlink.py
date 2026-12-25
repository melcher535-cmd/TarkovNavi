"""Verbindung zum SPT-Plugin: übernimmt den Stand aus dem laufenden Spiel und liefert die Ziele für den Kompass.

Nur für SPT. Beim Live-Spiel gibt es kein Plugin; dort bleibt es bei Logs und Screenshot-Namen.
"""
from __future__ import annotations

import json
import math
import re
import time
from pathlib import Path

from PySide6.QtCore import Property, Signal, Slot

import data_fetch
import mapimage
import spt_mods
from raidkit import RaidKit

# Kartenkennung im Spiel -> Karte der App
MAPS = {"factory4_day": "factory", "factory4_night": "factory", "bigmap": "customs", "woods": "woods", "lighthouse": "lighthouse", "shoreline": "shoreline", "rezervbase": "reserve",
        "interchange": "interchange", "tarkovstreets": "streets-of-tarkov", "laboratory": "the-lab", "laboratory_dark": "the-lab", "sandbox": "ground-zero", "sandbox_high": "ground-zero",
        "sandbox_start": "ground-zero", "terminal": "terminal", "labyrinth": "the-labyrinth", "icebreaker": "icebreaker"}
AREAS = {0: "Vents", 1: "Security", 2: "Lavatory", 4: "Generator", 5: "Heating", 6: "Water Collector", 7: "Medstation", 8: "Nutrition Unit", 9: "Rest Space", 10: "Workbench", 11: "Intelligence Center",
         12: "Shooting Range", 13: "Library", 14: "Scav Case", 15: "Illumination", 16: "Hall of Fame", 17: "Air Filtering Unit", 18: "Solar Power", 19: "Booze Generator", 20: "Bitcoin Farm",
         22: "Defective Wall", 23: "Gym", 24: "Weapon Rack", 26: "Gear Rack", 27: "Cultist Circle"}
DONE, RUNNING, FAILED = 4, (2, 3), (5, 7, 8)
GONE = 6          # Sekunden ohne Meldung: Verbindung gilt als getrennt
MAX_LEARNED = 4


def _pos(p) -> dict | None:
    """Prüft eine Position [x, y, z, …] aus dem Netz."""
    if isinstance(p, (list, tuple)) and len(p) >= 3 and all(isinstance(v, (int, float)) and math.isfinite(v) and abs(v) < 20000 for v in p):
        return {"x": float(p[0]), "y": float(p[1]), "z": float(p[2])}
    return None


class SptLink(RaidKit):
    sptChanged = Signal()

    def __init__(self, parent=None, autoload=True):
        self._spt_at, self._spt_raid, self._spt_mid = 0.0, False, ""
        self._spt_on, self._spt_version = False, ""
        self._spt_spots: dict[str, list[dict]] = {}    # genaue Orte des laufenden Raids je Quest-Ziel
        self._spt_done: set[str] = set()
        self._spt_open: set[str] = set()               # gerade offene Extracts
        self._spt_names: dict[str, str] = {}
        self._spt_quests: dict[str, int] = {}
        self._spt_alive, self._spt_start, self._auto_go = True, False, False
        self._look = ""
        self._shown_at = 0.0
        self._learned: dict[str, dict[str, list[dict]]] = {}
        self._learned_new = False
        super().__init__(parent, autoload)
        self._learned_file = self._settings_file.with_name("orte.json")
        try:
            d = json.loads(self._learned_file.read_text(encoding="utf-8"))
            self._learned = {m: {c: [q for p in ps if (q := _pos([p["x"], p["y"], p["z"]]))] for c, ps in v.items()} for m, v in d.items()}
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            pass
        self._shared.game = lambda d: self._call.emit(lambda: self._game_state(d))

    def _tick(self):
        super()._tick()
        on = time.monotonic() - self._spt_at < GONE if self._spt_at else False
        if on != self._spt_on:
            self._spt_on = on
            self.sptChanged.emit()

    # ---------- Eingang ----------
    def _game_state(self, d: dict):
        if not self.s["sptLink"]:
            self._shared.reply = {"goals": [], "names": {}}
            return
        fresh = time.monotonic() - self._spt_at > GONE
        self._spt_at = time.monotonic()
        self._spt_version = str(d.get("v", ""))[:12]
        if fresh:
            self._spt_on = True
            self.sptChanged.emit()
            if self.s["autoMode"] and self.s["mode"] != "spt":
                self.setGameMode("spt")
        if self.s["mode"] == "spt":
            self._log_mode = "spt"
            try:
                if d.get("ended"):
                    self._spt_end(d["ended"])
                if d.get("raid"):
                    self._spt_in_raid(d)
                self._spt_profile(d)
            except (KeyError, TypeError, ValueError, AttributeError):
                pass   # unvollständige Meldung: die nächste kommt gleich
        self._look = str(d.get("look") or "")
        self._shared.reply = self._compass()

    def _spt_in_raid(self, d):
        mid = MAPS.get(str(d.get("map", "")).lower(), "")
        if mid not in self._maps:
            return
        if not self._spt_raid or mid != self._spt_mid:
            self._spt_raid, self._spt_mid, self._spt_alive, self._spt_start = True, mid, True, True
            self._spt_spots, self._spt_done, self._spt_open, self._auto_go = {}, set(), set(), False
            side = "scav" if d.get("side") == "scav" else "pmc"
            if self.s["side"] != side:
                self.setSide(side)
            if self.s["autoMap"] and (not self._map or self._map["id"] != mid):
                self.selectMap(mid)
                self.toast.emit(f"{self._maps[mid]['name']} · {self._t('raidOn')}")
            if self._map and self._map["id"] == mid:
                self._custom_start = None
                self._spawn = -1
                self._game_raid(True)
            self.sptChanged.emit()
        if not self._map or self._map["id"] != mid:
            return
        left = d.get("left")
        if isinstance(left, int) and 0 < left < 36000:
            self._raid_end = time.monotonic() + left
        p = d.get("pos")
        if (q := _pos(p)) and len(p) > 3 and isinstance(p[3], (int, float)):
            self._spt_move({**q, "yaw": float(p[3]) % 360})
        if d.get("alive") is False and self._spt_alive:
            self._spt_alive = False
            self._spt_died()
        if isinstance(d.get("gear"), dict):
            self._spt_gear({str(k): int(v) for k, v in list(d["gear"].items())[:600]})
        if isinstance(d.get("extracts"), list):
            self._spt_extracts(d["extracts"])
        if isinstance(d.get("spots"), dict):
            self._spt_places(d["spots"])
        if isinstance(d.get("quests"), dict):
            self._spt_sync({str(k): int(v) for k, v in d["quests"].items()})
        if isinstance(d.get("done"), list):
            self._spt_progress({str(i) for i in d["done"]})
        if isinstance(d.get("quests"), dict) and self._spt_start and self._live:
            self._spt_start = False
            self._spt_route()

    def _spt_move(self, pos):
        first = self._live is None
        self._live = {**pos, "at": time.monotonic()}
        last = self._trail[-1] if self._trail else None
        if self._log and (not last or math.dist((last["x"], last["z"]), (pos["x"], pos["z"])) > 12):
            self._trail.append({"t": round(time.time()), "x": round(pos["x"], 1), "z": round(pos["z"], 1), "yaw": round(pos["yaw"])})
            if len(self._trail) > 600:
                del self._trail[1:300:2]
        if not self._start():
            self._custom_start = {k: pos[k] for k in "xyz"}
            self._set_mode("")
            self.spawnChanged.emit()
        if time.monotonic() - self._shown_at < 0.45:
            return
        self._shown_at = time.monotonic()
        fl = mapimage.floor_of(self._map["cfg"], pos)
        if fl != self._floor and any(f["index"] == fl for f in self.floors):
            self.setFloor(fl)
        self.liveChanged.emit()
        self.raidChanged.emit()
        if first:
            self.focusOn.emit(*self._px(pos))

    def _spt_extracts(self, rows):
        """Offene Extracts erkennen: gleicher interner Name oder höchstens 30 Meter daneben."""
        known, open_, seen, names = self._map["extracts"], set(), set(), {}
        for r in rows[:80]:
            p, key = _pos([r.get("x"), r.get("y"), r.get("z")]), str(r.get("name", ""))
            if not p:
                continue
            e = next((e for e in known if e["key"] == key), None) or min((e for e in known if math.dist((e["pos"]["x"], e["pos"]["z"]), (p["x"], p["z"])) < 30),
                                                                        key=lambda e: math.dist((e["pos"]["x"], e["pos"]["z"]), (p["x"], p["z"])), default=None)
            if e:
                names[key] = self._n(e["name"])
                seen.add(e["name"]["en"])
                if r.get("open"):
                    open_.add(e["name"]["en"])
        self._spt_names = names
        now = open_ or seen
        if now and now != self._visible_extracts:
            self._visible_extracts, self._spt_open = now, open_
            if self._extract not in ("", "auto") and self._extract not in now:
                self._extract = "auto"
            self.scanChanged.emit()
            self.extractChanged.emit()
            self.markersChanged.emit()
            self._stale_route()

    def _spt_places(self, spots):
        """Genaue Orte aus dem Spiel; sie bleiben gespeichert und helfen später auch ohne Plugin."""
        mid, added = self._spt_mid, False
        for cid, ps in list(spots.items())[:400]:
            rows = [q for p in ps[:12] if (q := _pos(p))]
            if not rows or not re.fullmatch(r"[0-9a-f]{24}", str(cid)):
                continue
            added |= cid not in self._spt_spots
            self._spt_spots[cid] = rows
            known = self._learned.setdefault(mid, {}).setdefault(cid, [])
            for q in rows:
                if len(known) < MAX_LEARNED and not any(math.dist((k["x"], k["z"]), (q["x"], q["z"])) < 5 for k in known):
                    known.append(q)
                    self._learned_new = True
        if added and self._route and any(m["id"] in self._spt_spots for m in self._route.get("missing", [])):
            self.planRoute()

    def _spots(self, o, mid):
        if self.s["mode"] == "spt" and self._spt_raid and mid == self._spt_mid and o["id"] in self._spt_spots and mid not in self.s["pins"].get(o["id"], {}):
            return self._spt_spots[o["id"]]
        return super()._spots(o, mid) or self._learned.get(mid, {}).get(o["id"], [])

    def _spt_sync(self, quests: dict[str, int]):
        """Der Queststand im Spiel gilt; Quests, die es dort nicht nennt, bleiben wie eingetragen."""
        if not self.s["autoQuest"] or quests == self._spt_quests:
            return
        before, self._spt_quests = self._spt_quests, quests
        changed = False
        for i, st in quests.items():
            if i not in self._tasks:
                continue
            was = i in self._done, i in self._active
            if st == DONE:
                if i not in self._done and before.get(i) in RUNNING:   # gerade eben abgeschlossen: mit Ansage und Feier
                    self._game_quest(i, "done")
                self._done.add(i)
                self._active.discard(i)
                self._sel.discard(i)
            elif st in RUNNING:
                self._done.discard(i)
                self._active.add(i)
            else:
                self._done.discard(i)
                self._active.discard(i)
                if st in FAILED:
                    self._sel.discard(i)
            changed |= was != (i in self._done, i in self._active)
        if changed:
            self._progress_changed()

    def _spt_progress(self, done: set[str]):
        new, self._spt_done = done - self._spt_done, done
        self._passed |= done
        steps = self._route.get("steps", [])
        hit = [k for k, s in enumerate(steps) if s["id"] in new and k >= max(0, self._raid_index)]
        if not hit:
            return
        if self._raid_index >= 0 and hit == [self._raid_index]:
            self.raidStep(1)
        else:
            self.planRoute()

    def _targets(self):
        if self._spt_raid:
            self._passed |= self._spt_done
        return super()._targets()

    def _spt_route(self):
        """Beim Spawn ohne Handgriff losfahren: eigene Auswahl, sonst alle aktiven Quests der Karte."""
        if not self.s["sptAuto"] or self._raid_index >= 0:
            return
        if not any(self._map["id"] in self._tasks[i]["maps"] for i in self._sel if i in self._tasks) and not self._sroute:
            self._sel |= {i for i in self._active if i in self._tasks and self._map["id"] in self._tasks[i]["maps"]}
            self._touch()
            self._lists()
        points, missing = self._targets()
        if points or missing:
            self._auto_go = True
            self.planRoute()

    def _show_route(self, *a):
        super()._show_route(*a)
        if self._auto_go and self._route.get("steps"):
            self._auto_go = False
            if self._raid_index < 0:
                self.startRaid()

    def _spt_gear(self, items: dict[str, int]):
        pass

    def _spt_died(self):
        self.sptChanged.emit()

    def _spt_end(self, e):
        if not self._spt_raid:
            return
        alive, p = bool(e.get("alive")), _pos([e.get("x"), e.get("y"), e.get("z")])
        if self._log:
            minutes = (time.time() - self._log["start"]) / 60
            self._log["result"] = "dead" if not alive else "run" if minutes < 7 else "ok"
            if not alive and p:
                self._log["death"] = {"x": round(p["x"], 1), "z": round(p["z"], 1)}
        self._spt_raid = False
        self._game_raid(False)
        self._visible_extracts, self._spt_open = None, set()
        self._spt_spots, self._spt_done = {}, set()
        self.scanChanged.emit()
        self.extractChanged.emit()
        self.markersChanged.emit()
        self.sptChanged.emit()
        if self._learned_new:
            self._learned_new = False
            try:
                data_fetch.write_atomic(self._learned_file, json.dumps(self._learned).encode())
            except OSError:
                pass

    def _spt_profile(self, d):
        """Angaben aus dem Hauptmenü: Level, Versteck, Bestand, Händler."""
        dirty = False
        if isinstance(d.get("quests"), dict) and not d.get("raid"):
            self._spt_sync({str(k): int(v) for k, v in d["quests"].items()})
        for k, top in (("level", 100), ("exp", 10 ** 9)):
            if isinstance(d.get(k), int) and 0 <= d[k] <= top and self.s[k] != d[k]:
                self.s[k], dirty = d[k], True
        if d.get("faction") in ("BEAR", "USEC") and d["faction"] != self.s["faction"]:
            self.setFaction(d["faction"])
        if isinstance(d.get("hideout"), dict):
            ids = {s["name"]["en"]: s["id"] for s in self.d.get("hideout", [])}
            now = {ids[AREAS[int(k)]]: int(v) for k, v in d["hideout"].items() if k.isdigit() and AREAS.get(int(k)) in ids and int(v) > 0}
            if now != {k: v for k, v in self.s["hideout"].items() if v}:
                self.s["hideout"], dirty = now, True
        if isinstance(d.get("items"), dict):
            need, check = self.d.get("items", {}), self.d.get("check", {})
            have = {k: int(v) for k, v in d["items"].items() if k in need and int(v) > 0}
            keys = sorted(k for k in d["items"] if "key" in check.get(k, {}))
            if have != self.s["have"]:
                self.s["have"], dirty = have, True
            if keys and not set(keys) <= set(self.s["ownKeys"]):
                self.s["ownKeys"], dirty = sorted(set(self.s["ownKeys"]) | set(keys)), True
        if dirty:
            self._touch()
            self._lists()
            self.settingsChanged.emit()
            self.dataChanged.emit()

    # ---------- Ausgang ----------
    def _verdict(self, _i) -> tuple[str, bool]:
        return "", False

    def _compass(self) -> dict:
        out = {"goals": [], "names": self._spt_names, "panic": self._panic is not None, "look": "", "keep": False, "lookId": self._look}
        if self._look:
            out["look"], out["keep"] = self._verdict(self._look)
        if self.s["mode"] != "spt" or not self._map or not self._spt_raid or self._map["id"] != self._spt_mid:
            return out

        def add(kind, text, t, main=False, nr="", color=""):
            if t.get("wx") is not None:
                out["goals"].append({"kind": kind, "text": text, "nr": str(nr), "main": main, "x": round(t["wx"], 1), "y": None if t.get("wy") is None else round(t["wy"], 1), "z": round(t["wz"], 1), "color": color})
        if self._panic:
            y = next((e["pos"].get("y") for e in self._map["extracts"] if e["pos"]["x"] == self._panic["wx"] and e["pos"]["z"] == self._panic["wz"]), None)
            add("extract", self._panic["text"], {**self._panic, "wy": y}, True)
        else:
            steps, end = self._route.get("steps", []), self._route.get("end") or {}
            k = max(0, self._raid_index)
            for n, s in enumerate(steps[k:k + 6]):
                add("story" if s["kind"] == "story" else "loot" if s["kind"] == "loot" else "quest", f"{s['title']}: {s['text']}" if s["kind"] != "loot" else s["text"], s, n == 0, s["nr"])
            if end:
                add("extract", end["name"], end, k >= len(steps) and bool(steps))
        for m in self._mates:
            g = m.get("ping")
            if g and g["age"] < 90 and m["map"] == self._map["id"]:
                add("ping", f"{m['name']}: {self._t('ping_' + g['kind'])}", {"wx": g["x"], "wy": None, "wz": g["z"]}, color={"meet": "#0a84ff", "enemy": "#ff453a", "loot": "#ffb000", "help": "#30d158"}[g["kind"]])
        return out

    # ---------- Einstellungen ----------
    def _spt_root(self) -> Path | None:
        rows = sorted((d for d in self._sources if d["spt"]), key=lambda d: (d["path"] != self._source, not d["on"]))
        return next((r for d in rows if (r := spt_mods.game_root(d["path"]))), None)

    @staticmethod
    def _plugin() -> Path:
        return data_fetch.resource_dir() / "assets" / "spt" / "TarkovNavi.dll"

    @Property("QVariantMap", notify=sptChanged)
    def spt(self):
        root = self._spt_root()
        try:
            state = spt_mods.plugin_state(root, self._plugin()) if root else ""
        except OSError:
            state = "old"
        return {"found": root is not None, "root": str(root or ""), "plugin": state, "on": self._spt_on, "raid": self._spt_raid, "link": self.s["sptLink"], "auto": self.s["sptAuto"], "learned": sum(len(v) for v in self._learned.values())}

    @Slot(str)
    def toggleSpt(self, k):
        if k in ("sptLink", "sptAuto"):
            self.s[k] = not self.s[k]
            self._touch()
            self.sptChanged.emit()

    @Slot()
    def installSpt(self):
        root = self._spt_root()
        if not root:
            self.toast.emit(self._t("sptNone"))
            return
        try:
            spt_mods.install_plugin(root, self._plugin())
            self.toast.emit(self._t("sptInstalled"))
        except spt_mods.ModError as e:
            self.toast.emit(self._t(str(e)))
        self.sptChanged.emit()

    def _on_game(self, kind, value):
        if self._spt_raid and self._spt_on and kind in ("raid", "shot"):
            return   # das Plugin weiß es genauer als Log und Screenshot
        super()._on_game(kind, value)
        if kind in ("found", "source"):
            self.sptChanged.emit()

    @Slot()
    def togglePanic(self):
        """Mit Plugin zählt der nächste wirklich offene Extract."""
        if self._panic or not self._spt_open or not self._live or not self._map:
            super().togglePanic()
            return
        keep, self._visible_extracts = self._visible_extracts, set(self._spt_open)
        super().togglePanic()
        self._visible_extracts = keep


