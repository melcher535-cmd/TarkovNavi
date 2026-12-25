"""Ab Version 3.1: Effekte und Stile, Raid-Werkzeuge, Planung, Erfolge, Rangliste, Rückblick, Backup, Discord."""
from __future__ import annotations

import json
import math
import re
import secrets
import sys
import time
from pathlib import Path

from PySide6.QtCore import Property, QStandardPaths, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication, QImage

import data_fetch
import discord
import mapimage
import planner
import roadmap
import sounds
from arsenal import Arsenal
from backend import DEFAULTS
from features import Features

NOTE_KINDS = {"stash": ("package", "#ff9f0a"), "loot": ("sparkles", "#ffd60a"), "danger": ("skull", "#ff453a"), "info": ("info", "#64d2ff")}
SECRET = ("phoneToken", "memberId", "squadCode", "discordId")   # bleiben beim Backup draußen
BACKUP_MAX = 20_000_000


class RaidKit(Features):
    lookChanged = Signal()
    toolsChanged = Signal()
    notesChanged = Signal()
    planChanged = Signal()
    socialChanged = Signal()
    moment = Signal(str, "QVariantMap")   # Anlässe für Animationen: stop, quest, raidEnd, achievement, raidStart
    fly = Signal("QVariantList")
    replay = Signal("QVariantList")
    iconReady = Signal(str, str)

    def __init__(self, parent=None, autoload=True):
        self._trail: list[dict] = []
        self._discord, self._discord_err, self._discord_busy = discord.Discord(), "", False
        self._price_at = 0.0
        self._price_cache: tuple | None = None
        self.guns: Arsenal | None = None
        super().__init__(parent, autoload)
        self.guns = Arsenal(self)
        for sig in (self.raidChanged, self.routeChanged, self.liveChanged, self.markersChanged, self.diaryChanged):
            sig.connect(self.toolsChanged)
        self.markersChanged.connect(self.notesChanged)
        for sig in (self.dataChanged, self.itemsChanged, self.settingsChanged, self.diaryChanged):
            sig.connect(self._plan_dirty)
        self._price_at = time.time()
        if self.d["maps"]:
            self._check_unlocked(quiet=not self.s["unlocked"])

    def shutdown(self):
        self._discord.close()
        super().shutdown()

    def _plan_dirty(self, *_):
        self._price_cache = None
        self.planChanged.emit()
        self.socialChanged.emit()

    def _tick(self):
        super()._tick()
        if self._ticks % 15 == 3:
            self._discord_sync()
        if self._autoload and self.s["alerts"] and time.time() - self._price_at > 3600:
            self._fetch_prices()
        left = self._left()
        if self._raid_index >= 0 and self._ticks % 5 == 0:
            self.toolsChanged.emit()
        if 299 <= left <= 300:
            self._sound("warn")

    # ---------- Aussehen ----------
    motion = Property(str, lambda s: s.s["motion"], notify=lookChanged)
    accent = Property(str, lambda s: s.s["accent"], notify=lookChanged)
    mapStyle = Property(str, lambda s: s.s["mapStyle"], notify=lookChanged)
    sounds = Property(bool, lambda s: s.s["sounds"], notify=lookChanged)
    splash = Property(bool, lambda s: s.s["splash"], notify=lookChanged)

    @Slot(str, str)
    def setLook(self, k, v):
        allowed = {"motion": ("full", "reduced", "off"), "accent": ("blue", "orange", "green", "purple", "red", "teal", "pink"), "mapStyle": mapimage.STYLES}
        if v in allowed.get(k, ()):
            self.s[k] = v
            self._touch()
            self.lookChanged.emit()
            if k == "mapStyle" and self._map:
                self._load_image()

    @Slot(str)
    def toggleLook(self, k):
        if k in ("sounds", "splash"):
            self.s[k] = not self.s[k]
            self._touch()
            self.lookChanged.emit()
            self._sound("tick")

    def _sound(self, name):
        if self.s["sounds"]:
            self._run(lambda: sounds.play(name, data_fetch.cache_dir() / "sounds"), lambda _r: None, None, "cpu")

    # ---------- Anlässe ----------
    @Slot()
    def startRaid(self):
        was = self._raid_index
        super().startRaid()
        if was < 0 <= self._raid_index:
            self._sound("start")
            self.fly.emit(self._route.get("line", []))
            self.moment.emit("raidStart", {})

    @Slot(int)
    def raidStep(self, d):
        if self._panic:
            self.togglePanic()
            return
        before = self._raid_index
        super().raidStep(d)
        if d > 0 and self._raid_index > before:
            steps = self._route.get("steps", [])
            s = steps[before] if before < len(steps) else self._route.get("end") or {}
            self._sound("win" if self._raid_index >= len(steps) else "done")
            self.moment.emit("stop", {"x": s.get("x", 0), "y": s.get("y", 0), "last": self._raid_index >= len(steps)})

    def _game_quest(self, qid, state):
        fresh, before = qid not in self._done, {q["id"] for q in self.d["tasks"] if self._is_available(q)}
        super()._game_quest(qid, state)
        if state == "done" and fresh and qid in self._done:
            self._celebrate(qid, before)

    @Slot(str)
    def toggleQuestDone(self, i):
        before = {q["id"] for q in self.d["tasks"] if self._is_available(q)}
        fresh = i not in self._done
        super().toggleQuestDone(i)
        if fresh and i in self._tasks:
            self._celebrate(i, before)

    def _celebrate(self, qid, before):
        q = self._tasks[qid]
        new = [self._n(t["name"]) for t in self.d["tasks"] if t["id"] not in before and qid in t["requires"] and self._is_available(t)]
        self._sound("quest")
        self.moment.emit("quest", {"name": self._n(q["name"]), "trader": q["trader"], "new": new[:4], "more": max(0, len(new) - 4), "big": q["kappa"]})
        self._check_unlocked()

    @Slot(str)
    def toggleStoryDone(self, i):
        c = self._objs[i][0] if i in self._objs else None
        fresh = i not in self._sdone
        super().toggleStoryDone(i)
        if c and fresh and self._chapter_done(c):
            self._sound("win")
            self.moment.emit("quest", {"name": c["title"], "trader": self._t("story"), "new": [], "more": 0, "big": True})
        self._check_unlocked()

    def _chapter_done(self, c) -> bool:
        objs = [o for o in self._chapter_objs(c) if not o["optional"]]
        return bool(objs) and all(o["id"] in self._sdone for o in objs)

    def _log_start(self, game):
        if not self._log:
            self._trail = []
        super()._log_start(game)

    def _log_end(self):
        r = self._log
        if r and len(self._trail) > 1:
            r["trail"] = self._trail[-300:]
        super()._log_end()
        if r and r["minutes"] >= 1:
            self.moment.emit("raidEnd", {"id": r["id"], "map": self._mapname(r["map"]), "minutes": r["minutes"], "stops": r["stops"], "quests": len(r["quests"]),
                                         "metres": round(sum(math.dist((a["x"], a["z"]), (b["x"], b["z"])) for a, b in zip(self._trail, self._trail[1:])))})
            self._check_unlocked()
        self._trail = []

    def _game_shot(self, shot):
        before = self._live
        super()._game_shot(shot)
        if self._live is not before and self._map:
            self._trail.append({"t": round(time.time()), "x": round(shot["x"], 1), "z": round(shot["z"], 1), "yaw": round(shot["yaw"])})
            self.toolsChanged.emit()

    # ---------- Laufspur ----------
    @Property("QVariantList", notify=toolsChanged)
    def trail(self):
        return [dict(zip("xy", self._px(p))) for p in self._trail] if self._map else []

    @Slot(str)
    def replayRaid(self, i):
        r = next((r for r in self._diary if r["id"] == i), None)
        if r and len(r.get("trail", [])) > 1 and r["map"] in self._maps:
            self.selectMap(r["map"])
            self._set_mode("")
            pts = [{**dict(zip("xy", self._px(p))), "angle": self._heading(p), "t": p["t"] - r["trail"][0]["t"]} for p in r["trail"]]
            self.replay.emit(pts)

    # ---------- Zeitcheck und Raid-Vorschau ----------
    def _here(self):
        steps = self._route.get("steps", [])
        if self._live:
            return self._live["x"], self._live["z"]
        if self._raid_index > 0 and steps:
            s = steps[min(self._raid_index, len(steps)) - 1]
            return s["wx"], s["wz"]
        s = self._start()
        return (s["x"], s["z"]) if s else None

    def _rest(self):
        steps = self._route.get("steps", [])
        return steps[max(0, self._raid_index):], self._route.get("end") or None

    @Property("QVariantMap", notify=toolsChanged)
    def timeCheck(self):
        """Geschätzte Dauer der restlichen Route gegen die Restzeit."""
        if not self._map or not self._route.get("steps") or not (here := self._here()):
            return {"need": 0, "left": 0, "tight": False, "drop": 0}
        rest, end = self._rest()
        left = self._left() / 60 if self._raid_end else (self._map["duration"] or 0)
        need = planner.trim(here, rest, end, 1e9)[1] if rest or end else 0
        tight = bool(left) and need > left - 1
        drop = len(planner.trim(here, rest, end, max(1, left - 2))[0]) if tight else 0
        return {"need": need, "left": int(left), "tight": tight, "drop": drop}

    @Slot()
    def shorten(self):
        """Stopps weglassen, bis die Route in die Restzeit passt."""
        here = self._here()
        if here and self._route.get("steps"):
            rest, end = self._rest()
            left = self._left() / 60 if self._raid_end else (self._map["duration"] or 0)
            ids, _ = planner.trim(here, rest, end, max(1, left - 2))
            if len(ids) == len(rest) and self._raid_index >= 0:  # für keinen Stopp mehr Zeit: raus hier
                if not self._panic:
                    self.togglePanic()
                return
            if ids:
                self._skip |= set(ids)
                self.planRoute()
                self.toast.emit(f"{len(ids)} {self._t('dropped')}")

    @Slot()
    def unskip(self):
        self._skip.clear()
        self.planRoute()

    skipped = Property(int, lambda s: len(s._skip), notify=toolsChanged)

    @Property("QVariantMap", notify=toolsChanged)
    def preview(self):
        if not self._map:
            return {}
        m, steps = self._map, self._route.get("steps", [])
        windows = [o for i in self._sel if (q := self._tasks.get(i)) for o in q["objectives"] if o.get("time") and m["id"] in o["maps"]]
        clocks = self._ingame()
        when = ""
        if windows:
            on, _, n = roadmap.window(*windows[0]["time"], clocks)
            when = f"{clocks[n] // 3600:02d}:{clocks[n] % 3600 // 60:02d}" if on else ""
        return {"map": m["name"], "duration": m["duration"] or 0, "players": m["players"] or "–", "stops": len(steps), "metres": self._route.get("total", 0), "need": self.timeCheck["need"],
                "extract": (self._route.get("end") or {}).get("name", ""), "bosses": sorted(({"name": self._n(b["name"]), "chance": round(b["chance"] * 100)} for b in m["bosses"]), key=lambda b: -b["chance"])[:5],
                "clock": when, "window": self.windowText(windows[0]["time"]) if windows else "", "access": [self._n(a) for a in m["access"]], "best": self._map_average(m["id"])}

    def _map_average(self, mid) -> int:
        rows = [r["minutes"] for r in self._diary if r["map"] == mid and r["minutes"] > 4]
        return round(sum(rows) / len(rows)) if rows else 0

    # ---------- Notausgang ----------
    panic = Property(bool, lambda s: s._panic is not None, notify=toolsChanged)

    @Property("QVariantList", notify=toolsChanged)
    def panicLine(self):
        here = self._here() if self._panic and self._map else None
        return [dict(zip("xy", self._px({"x": here[0], "z": here[1]}))), {"x": self._panic["x"], "y": self._panic["y"]}] if here else []

    @Slot()
    def togglePanic(self):
        if self._panic:
            self._panic = None
        elif self._map:
            here, ex = self._here(), self._extract_rows()
            if not here or not ex:
                self.toast.emit(self._t("needSpawn"))
                return
            # Extracts mit Bedingung (Gegenstand, Scav, Zug …) nur nehmen, wenn sie deutlich näher sind
            e = min(ex, key=lambda e: math.dist(here, (e["pos"]["x"], e["pos"]["z"])) + (400 if re.search(r"requir|co-?op|need|only", e["note"], re.I) else 0))
            x, y = self._px(e["pos"])
            self._panic = {"text": self._n(e["name"]), "sub": e["note"], "dist": round(math.dist(here, (e["pos"]["x"], e["pos"]["z"]))), "x": x, "y": y, "wx": e["pos"]["x"], "wz": e["pos"]["z"]}
            self._say(f"{self._t('toExtract')}: {self._panic['text']}. {self._where(self._panic['wx'], self._panic['wz']) or str(self._panic['dist']) + ' ' + self._t('metres')}.")
            self._sound("warn")
            self.focusOn.emit(x, y)
        self.raidChanged.emit()
        self.toolsChanged.emit()

    def _say_target(self, short=False):
        if self._panic:
            self._say(self._where(self._panic["wx"], self._panic["wz"]))
        else:
            super()._say_target(short)

    def _remote(self, name):
        if name == "exit":
            self.togglePanic()
            self._publish()
        else:
            super()._remote(name)

    def _publish(self):
        super()._publish()
        self._shared.state["panic"] = self._panic is not None
        self._shared.state["notes"] = [{k: n[k] for k in ("x", "y", "color", "text")} for n in self.notes] if self._map else []

    # ---------- Notizen ----------
    @Property("QVariantList", notify=notesChanged)
    def notes(self):
        if not self._map:
            return []
        out = []
        for owner, rows in [("", self.s["notes"])] + [(m["name"], m.get("notes", [])) for m in self._mates]:
            for n in rows:
                if n["map"] == self._map["id"]:
                    x, y = self._px(n)
                    icon, color = NOTE_KINDS.get(n["kind"], NOTE_KINDS["info"])
                    out.append({"id": n["id"], "x": x, "y": y, "text": n["text"], "icon": icon, "color": color, "owner": owner, "share": bool(n.get("share")), "mine": not owner})
        return out

    @Slot(str, str, float, float, bool)
    def addNote(self, kind, text, x, y, share):
        if self._map and kind in NOTE_KINDS and len(self.s["notes"]) < 500:
            wx, wz = mapimage.from_px(self._map["cfg"], self._geo, x, y)
            self.s["notes"] = [*self.s["notes"], {"id": secrets.token_hex(4), "map": self._map["id"], "x": round(wx, 1), "z": round(wz, 1), "kind": kind, "text": text.strip()[:60], "share": share}]
            self._notes_changed()

    @Slot(str)
    def removeNote(self, i):
        self.s["notes"] = [n for n in self.s["notes"] if n["id"] != i]
        self._notes_changed()

    @Slot(str)
    def shareNote(self, i):
        self.s["notes"] = [{**n, "share": not n.get("share")} if n["id"] == i else n for n in self.s["notes"]]
        self._notes_changed()

    def _notes_changed(self):
        self._touch()
        self.notesChanged.emit()
        self._squad_sync()

    # ---------- Squad: Notizen und Rangliste ----------
    def _squad_state(self) -> dict:
        w = planner.week([r for r in self._diary if r["mode"] == self.s["mode"]])
        mid = self._map["id"] if self._map else ""
        return {"notes": [{k: n[k] for k in ("id", "map", "x", "z", "kind", "text")} for n in self.s["notes"] if n.get("share") and n["map"] == mid][:20],
                "week": {k: w[k] for k in ("raids", "minutes", "stops", "quests")}}

    def _set_mates(self, members):
        before = [m.get("notes") for m in self._mates]
        super()._set_mates(members)
        if before != [m.get("notes") for m in self._mates]:
            self.notesChanged.emit()
        self.socialChanged.emit()

    @Property("QVariantList", notify=socialChanged)
    def board(self):
        if not self.s["squadCode"]:
            return []
        rows = [{"name": self.s["squadName"] or self._t("here"), "me": True, **self._squad_state()["week"]}] + [{"name": m["name"], "me": False, **m["week"]} for m in self._mates if m.get("week")]
        for r in rows:
            r["points"] = r["raids"] * 10 + r["stops"] * 5 + r["quests"] * 25
        return sorted(rows, key=lambda r: -r["points"])

    # ---------- Preise ----------
    def _prices(self) -> planner.Prices:
        if not self._price_cache:
            self._price_cache = (planner.Prices(self.d.get("check", {}), self._market(), self.s["level"] if self.s["level"] > 1 else 79, self.s["traderLv"]),)
        return self._price_cache[0]

    traderLv = Property(int, lambda s: s.s["traderLv"], notify=planChanged)

    @Slot(int)
    def setTraderLv(self, v):
        self.s["traderLv"] = max(1, min(4, v))
        self._touch()
        self._plan_dirty()

    def _item(self, i, n=1) -> dict:
        it = self.d.get("check", {}).get(i)
        return {"id": i, "name": self._n(it["name"]) if it else "?", "short": it["short"] if it else "?", "count": n, "icon": self._icon_url(i)}

    @Slot(str, str, result="QVariantList")
    def trades(self, kind, query):
        """Lohnende Tauschgeschäfte ("barters") oder Herstellungen ("crafts")."""
        words = query.lower().split()
        level = {s["id"]: self.s["hideout"].get(s["id"], 0) for s in self.d.get("hideout", [])}
        rows, seen = planner.trades(self.d.get("trades", {}).get(kind, []), self._prices(), kind == "crafts", self.s["traderLv"], level if any(level.values()) else None), set()
        out = []
        for r in rows:
            t, i = r["t"], r["t"]["out"][0]
            key = json.dumps([t["in"], t["out"]])
            it = self.d["check"][i]
            if key in seen or not all(w in f"{it['name']['en']} {it['name'].get('de', '')} {it['short']}".lower() for w in words):
                continue
            seen.add(key)
            out.append({**self._item(*t["out"]), "craft": t["id"], "from": [self._item(j, n) for j, n in t["in"]], "who": self._n(t["name"]) if kind == "crafts" else t["who"], "lv": t["lv"], "time": t.get("time", 0) // 60,
                        "cost": self._money(r["cost"]), "value": self._money(r["value"]), "profit": self._signed(r["profit"]), "good": r["profit"] > 0, "hour": self._signed(r["hour"]), "save": self._money(r["save"]) if r["save"] > 0 else ""})
            if len(out) >= 60:
                break
        return out

    @classmethod
    def _signed(cls, n) -> str:
        return ("+" if n > 0 else "−" if n < 0 else "") + cls._money(abs(n)) if n else "0 ₽"

    @Slot(str)
    def needIcon(self, i):
        """Einzelnes Item-Bild nachladen; danach zeichnen sich die Listen neu."""
        if i and i not in self._icon_jobs and not self._icon_url(i) and re.fullmatch(r"[0-9a-f]{24}", i):
            self._icon_jobs.add(i)

            def ok(_p):
                self._icon_jobs.discard(i)
                self.iconReady.emit(i, self._icon_url(i))
            self._run(lambda: data_fetch.item_icon(i), ok, lambda _m: None, "icon")

    # ---------- Versteck-Planer ----------
    @Property("QVariantList", notify=planChanged)
    def hideoutPlan(self):
        names = {s["id"]: self._n(s["name"]) for s in self.d.get("hideout", [])}
        return [{"id": r["id"], "name": names[r["id"]], "level": r["level"], "cost": self._money(r["cost"]) if r["cost"] else self._t("allThere"), "time": self._hours(r["time"]),
                 "missing": [{**self._item(i, n), "fir": fir} for i, n, fir in r["missing"]], "blocked": ", ".join(f"{names.get(i, '?')} {lv}" for i, lv in r["blocked"]),
                 "traders": ", ".join(f"{t} {lv}" for t, lv in r["traders"])} for r in planner.hideout(self.d.get("hideout", []), self.s["hideout"], self.s["have"], self._prices())]

    @staticmethod
    def _hours(sec) -> str:
        return "" if not sec else f"{sec // 3600} h" if sec >= 3600 else f"{sec // 60} min"

    # ---------- Schlüsselbund ----------
    @Slot(str, str, result="QVariantList")
    def keyring(self, view, query):
        """view: own | need | all"""
        use: dict[str, dict] = {}
        for q in self.d["tasks"]:
            if q["id"] not in self._done and self._faction_ok(q):
                for k in q["keys"]:
                    for i in k.get("ids", []):
                        e = use.setdefault(i, {"quests": [], "maps": set(), "now": False})
                        e["quests"].append(self._n(q["name"]))
                        e["maps"].add(self._mapname(k["map"]))
                        e["now"] |= self._is_available(q)
        own, words, rows, p = set(self.s["ownKeys"]), query.lower().split(), [], self._prices()
        for i, it in self.d.get("check", {}).items():
            if "key" not in it or (view == "own" and i not in own) or (view == "need" and (i not in use or i in own)):
                continue
            if not all(w in f"{it['name']['en']} {it['name'].get('de', '')} {it['short']}".lower() for w in words):
                continue
            e = use.get(i, {"quests": [], "maps": set(), "now": False})
            rows.append({**self._item(i), "own": i in own, "quests": ", ".join(dict.fromkeys(e["quests"])), "maps": ", ".join(sorted(e["maps"])), "now": e["now"], "uses": it["key"],
                         "price": self._money(p.sell(i) if i in own else p.buy(i)), "sell": i in own and not e["quests"]})
        rows.sort(key=lambda r: (not r["now"], not r["quests"], r["name"]))
        return rows[:120]

    @Slot(str)
    def toggleKey(self, i):
        self.s["ownKeys"] = sorted(set(self.s["ownKeys"]) ^ {i})
        self._touch()
        self.planChanged.emit()

    # ---------- Preisalarm ----------
    @Property("QVariantList", notify=planChanged)
    def alerts(self):
        out = []
        for a in self.s["alerts"]:
            it = self.d.get("check", {}).get(a["id"])
            if it:
                now = it[self._market()]
                out.append({**self._item(a["id"]), "target": self._money(a["price"]), "above": a["above"], "now": self._money(now), "hit": bool(now) and (now >= a["price"] if a["above"] else now <= a["price"])})
        return out

    @Slot(str, int, bool)
    def setAlert(self, i, price, above):
        rest = [a for a in self.s["alerts"] if a["id"] != i]
        if i in self.d.get("check", {}) and price > 0:
            rest.append({"id": i, "price": price, "above": above, "told": False})
        self.s["alerts"] = rest[-50:]
        self._touch()
        self.planChanged.emit()

    @Slot(str, result=int)
    def fleaPrice(self, i):
        return self.d.get("check", {}).get(i, {}).get(self._market(), 0)

    def _fetch_prices(self):
        self._price_at = time.time()
        market = "pve" if self._market() == "pve" else "regular"

        def ok(src):
            for i, it in self.d.get("check", {}).items():
                d = src.get(i)
                if d and "noFlea" not in d.get("types", []):
                    it["pve" if market == "pve" else "pvp"] = d.get("avg24hPrice") or d.get("lastLowPrice") or 0
            self._plan_dirty()
            self._tell_alerts()
        self._run(lambda: data_fetch._json(f"{market}/items")["items"], ok)

    def _tell_alerts(self):
        hits = {a["id"]: a for a in self.alerts if a["hit"]}
        for a in self.s["alerts"]:
            if a["id"] in hits and not a["told"]:
                text = f"{hits[a['id']]['name']}: {hits[a['id']]['now']}"
                self.toast.emit(f"{self._t('alertHit')} · {text}")
                self._sound("ping")
                self._say(f"{self._t('alertHit')}: {hits[a['id']]['name']}")
            a["told"] = a["id"] in hits
        self._touch()

    # ---------- Heute-Plan ----------
    hours = Property(float, lambda s: s.s["hours"], notify=planChanged)

    @Slot(float)
    def setHours(self, v):
        self.s["hours"] = max(0.5, min(8.0, round(v * 2) / 2))
        self._touch()
        self.planChanged.emit()

    @Property("QVariantMap", notify=planChanged)
    def today(self):
        if not self._maps:
            return {"raids": [], "minutes": 0, "targets": 0}
        rows = [{**r, "duration": self._maps[r["map"]]["duration"]} for r in self.raidPlan["raids"]]
        out = planner.day_plan(rows, self.s["hours"], {r["map"]: self._map_average(r["map"]) for r in rows})
        return {"raids": out, "minutes": sum(r["minutes"] for r in out), "targets": sum(r["count"] for r in out)}

    # ---------- Erfolge ----------
    def _facts(self) -> dict:
        kappa = [q["id"] for q in self.d["tasks"] if q["name"]["en"] == "Collector"]
        full = any(self.s["hideout"].get(s["id"], 0) >= len(s["levels"]) for s in self.d.get("hideout", []))
        return {"raids": self._diary, "quests": len(self._done), "kappa": any(i in self._done for i in kappa), "chapters": sum(self._chapter_done(c) for c in self.d["story"]),
                "hideout": full, "builds": len(self.s["builds"]), "squad": bool(self.s["squadCode"]) or "squad" in self.s["unlocked"]}

    @Property("QVariantList", notify=socialChanged)
    def achievements(self):
        rows = planner.achievements(self._facts())
        return [{**r, "on": r["on"] or r["key"] in self.s["unlocked"], "title": self._t("ach_" + r["key"]), "sub": self._t("achs_" + r["key"])} for r in rows]

    def _check_unlocked(self, quiet=False):
        known = set(self.s["unlocked"])
        new = [r for r in planner.achievements(self._facts()) if r["on"] and r["key"] not in known]
        if new:
            self.s["unlocked"] = sorted(known | {r["key"] for r in new})
            self._touch()
            if not quiet:
                for r in new[:3]:
                    self.moment.emit("achievement", {"title": self._t("ach_" + r["key"]), "sub": self._t("achs_" + r["key"]), "icon": r["icon"]})
                self._sound("win")
            self.socialChanged.emit()

    # ---------- Wochenrückblick ----------
    @Property("QVariantMap", notify=socialChanged)
    def recap(self):
        w = planner.week([r for r in self._diary if r["mode"] == self.s["mode"]])
        return {**w, "map": self._mapname(w["map"]) if w["map"] else "–", "from": time.strftime("%d.%m.", time.localtime(time.time() - 6 * 86400)), "to": time.strftime("%d.%m.%Y"),
                "mode": {"pve": "PvE", "pvp": "PvP", "spt": "SPT"}[self.s["mode"]]}

    def _pictures(self, kind, fallback) -> Path:
        p = QStandardPaths.writableLocation(kind)
        d = Path(p) if p else Path.home() / fallback
        d.mkdir(parents=True, exist_ok=True)
        return d

    @Slot("QVariant")
    def saveRecap(self, grab):
        """Bild aus der Oberfläche speichern und in die Zwischenablage legen."""
        img = grab.image() if hasattr(grab, "image") else grab.property("image")
        if isinstance(img, QImage) and not img.isNull():
            f = self._pictures(QStandardPaths.StandardLocation.PicturesLocation, "Pictures") / time.strftime("TarkovNavi-Woche-%Y-%m-%d.png")
            ok = img.save(str(f))
            QGuiApplication.clipboard().setImage(img)
            self.toast.emit(self._t("recapSaved") if ok else self._t("recapCopied"))

    # ---------- Backup ----------
    @Slot()
    def exportBackup(self):
        self._touch()
        self._save()
        d = {"app": "Tarkov Navi", "backup": 1, "time": time.time(), "settings": {k: v for k, v in self.s.items() if k not in SECRET}, "diary": self._diary}
        folder = self._pictures(QStandardPaths.StandardLocation.DocumentsLocation, "Documents") / "Tarkov Navi"
        try:
            folder.mkdir(exist_ok=True)
            data_fetch.write_atomic(folder / time.strftime("TarkovNavi-Backup-%Y-%m-%d.json"), json.dumps(d, ensure_ascii=False).encode("utf-8"))
        except OSError as e:
            self.toast.emit(str(e))
            return
        self.toast.emit(self._t("backupDone"))
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    @Slot()
    def importBackup(self):
        owner = 0
        if sys.platform == "win32":
            import ctypes
            owner = ctypes.windll.user32.GetForegroundWindow()
        self._run(lambda: _pick_file(owner), lambda p: p and self.restoreBackup(p), lambda m: self.toast.emit(m))

    def restoreBackup(self, path) -> bool:
        f = Path(path)
        try:
            if f.stat().st_size > BACKUP_MAX:
                raise ValueError
            d = json.loads(f.read_text(encoding="utf-8"))
            if d.get("app") != "Tarkov Navi" or not isinstance(d["settings"], dict):
                raise ValueError
            diary = [r for r in d.get("diary", []) if isinstance(r, dict) and {"id", "start", "minutes", "map", "mode"} <= r.keys()]
        except (OSError, ValueError, KeyError, AttributeError):
            self.toast.emit(self._t("backupBad"))
            return False
        keep = self._settings_file.with_name("settings.vor-backup.json")
        self._save()
        data_fetch.write_atomic(keep, json.dumps(self.s, ensure_ascii=False).encode("utf-8"))   # bisheriger Stand bleibt erhalten
        for k, v in d["settings"].items():
            if k in DEFAULTS and k not in SECRET and type(v) is type(DEFAULTS[k]):
                self.s[k] = {**DEFAULTS[k], **v} if k == "layers" else v
        known = {r["id"] for r in self._diary}
        self._diary += [r for r in diary if r["id"] not in known]
        self._load_progress()
        self._save_diary()
        self._setting()
        for sig in (self.langChanged, self.themeChanged, self.lookChanged, self.dataChanged, self.toolsChanged, self.notesChanged):
            sig.emit()
        self._lists()
        self.toast.emit(self._t("backupBack"))
        return True

    # ---------- Discord ----------
    @Property("QVariantMap", notify=socialChanged)
    def discordInfo(self):
        return {"on": self.s["discord"], "id": self.s["discordId"], "error": self._discord_err}

    @Slot(str)
    def setDiscordId(self, v):
        self.s["discordId"] = v if re.fullmatch(r"\d{15,22}", v) else ""
        self._touch()
        self.socialChanged.emit()

    @Slot()
    def toggleDiscord(self):
        self.s["discord"] = not self.s["discord"]
        self._touch()
        self.socialChanged.emit()
        if not self.s["discord"]:
            self._discord.close()
            self._discord_err = ""
        else:
            self._discord_sync()

    def activity(self) -> dict:
        mode = {"pve": "PvE", "pvp": "PvP", "spt": "SPT"}[self.s["mode"]]
        if not self._map:
            return {"details": self._t("dcMenu"), "state": mode}
        if self._raid_index < 0 and not self._left():
            return {"details": f"{self._t('dcPlan')} {self._map['name']}", "state": mode}
        n = len(self._route.get("steps", []))
        a = {"details": f"Raid: {self._map['name']}", "state": f"{min(max(0, self._raid_index), n)}/{n} {self._t('stops')} · {mode}" if n else mode}
        return a | {"timestamps": {"end": round(time.time() + self._left())}} if self._left() else a

    def _discord_sync(self):
        if not self.s["discord"] or not self.s["discordId"] or self._discord_busy:
            return
        self._discord_busy, app, act = True, self.s["discordId"], self.activity()
        if (t := act.get("timestamps")) and (old := (self._discord.sent or {}).get("timestamps")) and abs(t["end"] - old["end"]) < 5:
            act["timestamps"] = old  # Sekundenschwankungen nicht jedes Mal neu senden

        def end(err=""):
            self._discord_busy = False
            if err != self._discord_err:
                self._discord_err = err
                self.socialChanged.emit()
        self._run(lambda: self._discord.update(app, act), lambda _r: end(), end)


def _pick_file(owner: int = 0) -> str:
    """Dateiauswahl von Windows für ein Backup; leer bei Abbruch."""
    if sys.platform != "win32":
        return ""
    import ctypes
    from ctypes import wintypes as w

    class Info(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("owner", w.HWND), ("inst", w.HINSTANCE), ("filter", w.LPCWSTR), ("custom", w.LPWSTR), ("maxCustom", w.DWORD), ("index", w.DWORD),
                    ("file", w.LPWSTR), ("maxFile", w.DWORD), ("fileTitle", w.LPWSTR), ("maxTitle", w.DWORD), ("dir", w.LPCWSTR), ("title", w.LPCWSTR), ("flags", w.DWORD),
                    ("off", w.WORD), ("ext", w.WORD), ("defExt", w.LPCWSTR), ("data", w.LPARAM), ("hook", ctypes.c_void_p), ("tmpl", w.LPCWSTR),
                    ("res1", ctypes.c_void_p), ("res2", w.DWORD), ("flagsEx", w.DWORD)]
    buf = ctypes.create_unicode_buffer(2048)
    o = Info(owner=owner, filter="Tarkov Navi Backup (*.json)\0*.json\0\0", index=1, file=ctypes.cast(buf, w.LPWSTR), maxFile=2048, flags=0x00081808)
    o.size = ctypes.sizeof(Info)
    return buf.value if ctypes.WinDLL("comdlg32").GetOpenFileNameW(ctypes.byref(o)) else ""
