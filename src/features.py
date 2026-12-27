"""Begleitfunktionen ab Version 3: Ansagen, Handy und Stream Deck, Pings, Packliste, Fahrplan, Tagebuch, Item-Prüfer, Update."""
from __future__ import annotations

import json
import re
import secrets
import shutil
import time

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication, QImage

import data_fetch
import gamestats
import gamewatch
import localapi
import mapimage
import roadmap
import updater
from backend import TRADER_COLORS, Backend, DictModel
from version import VERSION
from voice import Voice

PING_TTL = 90
PINGS = {"meet": ("#0a84ff", "flag", "!"), "enemy": ("#ff453a", "skull", "✕"), "loot": ("#ffb000", "package", "$"), "help": ("#30d158", "users", "+")}
NODE_W, NODE_H, GAP_X, GAP_Y = 212, 62, 60, 14
MAX_DIARY = 3000
GONE = "weg"   # Modus ausgeblendeter Tagebuch-Einträge


class Features(Backend):
    goalChanged = Signal()
    diaryChanged = Signal()
    checkChanged = Signal()
    phoneChanged = Signal()
    updateChanged = Signal()
    pingsChanged = Signal()
    showRoadmap = Signal()
    # Eigene Signale: Properties einer Unterklasse dürfen in PySide keine geerbten Signale als notify nutzen (Absturz).
    prefsChanged = Signal()
    packChanged = Signal()
    nextChanged = Signal()
    statsRead = Signal("QVariantMap")

    def __init__(self, parent=None, autoload=True):
        self._voice = Voice()
        self._warned: set[int] = set()
        self._ping: dict | None = None
        self._seen_pings: set[str] = set()
        self._ping_state: list = []
        self._packed_dirty = False
        self._log: dict | None = None       # laufender Raid im Tagebuch
        self._diary: list[dict] = []
        self._diary_synced = False
        self._dropped = ""
        self._up: dict = {"state": "", "version": "", "progress": 0.0}
        self._manifest: dict | None = None
        self._local = self._lan = None
        self._shared = localapi.Shared(lambda name: self._call.emit(lambda: self._remote(name)))
        super().__init__(parent, autoload)
        self.settingsChanged.connect(self.prefsChanged)
        self.routeChanged.connect(self.packChanged)
        self.storyChanged.connect(self.nextChanged)
        self._check_model, self._check_query = DictModel(self), ""
        self._diary_file = self._settings_file.with_name("diary.json")
        try:
            rows = json.loads(self._diary_file.read_text(encoding="utf-8"))
            self._diary = [r for r in rows if isinstance(r, dict) and {"id", "start", "minutes", "map", "mode"} <= r.keys()]
        except (OSError, ValueError, TypeError):
            pass
        self._autoload = autoload
        self._ticks = 0
        self._clock_timer.timeout.connect(self._tick)
        if autoload:
            self._serve()
            if self.s["phone"]:
                self._phone_on()

    def shutdown(self):
        self._log_end()
        self._voice.close()
        super().shutdown()

    def _tick(self):
        self._ticks += 1
        if self._autoload:
            if self._ticks % 10 == 0 and not self._local:
                self._serve()  # nach einem Update gibt die alte Version den Port erst beim Beenden frei
            if self._ticks == 20:
                updater.cleanup()
            if self.s["updateCheck"] and self._ticks % (6 * 3600) == 4:
                self.checkUpdate(False)
        left = self._left()
        for m in (10, 5):
            if m * 60 - 20 < left <= m * 60 and m not in self._warned:
                self._warned.add(m)
                self._say(self._t("sayMinutes").format(m))
        if left > 620:
            self._warned.clear()
        self._sync_pings()
        self._publish()

    # ---------- Sprachansagen ----------
    voice = Property(bool, lambda s: s.s["voice"], notify=prefsChanged)
    voiceVol = Property(int, lambda s: s.s["voiceVol"], notify=prefsChanged)

    @Slot()
    def toggleVoice(self):
        self.s["voice"] = not self.s["voice"]
        if not self.s["voice"]:
            self._voice.silence()
        self._setting()

    @Slot(int)
    def setVoiceVol(self, v):
        self.s["voiceVol"] = max(10, min(100, v))
        self._setting()
        self._say(self._t("sayTest"))

    def _say(self, text: str):
        if self.s["voice"] and text:
            self._voice.say(text, self.s["lang"], self.s["voiceVol"])

    def _where(self, x, z) -> str:
        if not self._live:
            return ""
        d, turn = self._bearing(x, z)
        a = abs(turn)
        key = "dirAhead" if a < 20 else "dirBehind" if a > 150 else ("dirHalf" if a < 60 else "dir") + ("Right" if turn > 0 else "Left")
        return f"{round(d, -1) if d > 30 else d} {self._t('metres')}, {self._t(key)}"

    def _say_target(self, short=False):
        r = self.raid
        if r.get("index") is None:
            return
        if r["kind"] == "done":
            self._say(self._t("raidDone"))
            return
        end = r["kind"] == "extract"
        t = self._route["end"] if end else self._route["steps"][r["index"]]
        where = self._where(t["wx"], t["wz"]) or f"{r['dist']} {self._t('metres')}"
        if short:
            self._say(where)
            return
        text = r["text"] if len(r["text"]) <= 130 else r["text"][:130].rsplit(" ", 1)[0]
        self._say(f"{self._t('toExtract' if end else 'nextStop')}: {text}. {where}.")

    def _raid_focus(self):
        super()._raid_focus()
        self._say_target()

    def _show_route(self, *a):
        before = self.raid.get("text")
        super()._show_route(*a)
        if self._raid_index >= 0 and self.raid.get("text") != before:  # nur ansagen, wenn sich das Ziel ändert
            self._say_target()

    def _game_shot(self, shot):
        before = self._live
        super()._game_shot(shot)
        if self._live is not before:
            self._say_target(short=True)

    def _game_quest(self, qid, state):
        fresh = qid not in self._done
        super()._game_quest(qid, state)
        if state == "done" and fresh and qid in self._done:
            self._say(f"{self._t('questDone')}: {self._n(self._tasks[qid]['name'])}")
            last = self._log or (self._diary[-1] if self._diary else None)
            if last and (last is self._log or time.time() - last["start"] - last["minutes"] * 60 < 1800):
                last["quests"] = [*last.get("quests", []), qid]
                self._save_diary()

    # ---------- Raid-Zeit und Tagebuch ----------
    def _left(self) -> int:
        return max(0, round(self._raid_end - time.monotonic())) if self._raid_end else 0

    def _game_raid(self, on):
        if on and self._map:
            self._log_start(True)
        elif not on:
            self._log_end()
            self._unpack()
        super()._game_raid(on)

    @Slot()
    def startRaid(self):
        super().startRaid()
        if self._raid_index >= 0:
            self._log_start(False)
            if self._squad_timer.isActive():
                self._squad_timer.setInterval(3000)

    @Slot()
    def endRaid(self):
        if self._log and not self._log["game"]:
            self._log_end()
            self._unpack()
        super().endRaid()

    def _end_raid(self):
        self._squad_timer.setInterval(5000)
        super()._end_raid()

    @Slot(int)
    def raidStep(self, d):
        super().raidStep(d)
        if self._log:
            self._log["stops"] = max(self._log["stops"], len(self._passed))

    def _log_start(self, game: bool):
        if self._log:
            self._log["game"] |= game
            return
        now = time.time()
        self._log = {"id": secrets.token_hex(6), "start": round(now), "minutes": 0, "map": self._map["id"], "mode": self._log_mode if game and self._log_mode else self.s["mode"],
                     "stops": 0, "quests": [], "result": "", "game": game}

    def _log_end(self):
        r, self._log = self._log, None
        if r:
            r["minutes"] = round((time.time() - r["start"]) / 60)
            if r["minutes"] >= 1:
                self._diary.append(r)
                self._save_diary()

    def _save_diary(self):
        self._diary = sorted(self._diary, key=lambda r: r["start"])[-MAX_DIARY:]
        try:
            data_fetch.write_atomic(self._diary_file, json.dumps(self._diary, ensure_ascii=False).encode("utf-8"))
        except OSError:
            pass
        self.diaryChanged.emit()

    @Slot()
    def syncDiary(self):
        """Frühere Raids einmal je Programmstart aus den Logs nachtragen."""
        dirs = list(self._watch.dirs) if self._watch else []
        if self._diary_synced or not dirs or not self._maps:
            return
        self._diary_synced = True

        def ok(found):
            n, starts = 0, [r["start"] for r in self._diary] + ([self._log["start"]] if self._log else [])
            for r in found:
                for old in self._diary:  # Das Log weiß es genau; ältere Fassungen kannten SPT und PvP Season nicht
                    if old["mode"] not in (r["mode"], GONE) and abs(r["start"] - old["start"]) < 240:
                        old["mode"], n = r["mode"], n + 1
                mid = self.d.get("presets", {}).get(r["preset"])
                if mid and not any(abs(r["start"] - s) < 240 for s in starts):
                    self._diary.append({"id": f"log{r['start']}", "start": r["start"], "minutes": r["minutes"], "map": mid, "mode": r["mode"],
                                        "stops": 0, "quests": [], "result": "", "game": True})
                    n += 1
            if n:
                self._save_diary()
        self._run(lambda: gamewatch.raids(dirs), ok, pool="cpu")

    @Property("QVariantMap", notify=diaryChanged)
    def diary(self):
        mode = [r for r in self._diary if r["mode"] == self.s["mode"]]
        stats = self._game_stats(mode)
        rows = [{"id": r["id"], "map": self._mapname(r["map"]), "minutes": r["minutes"], "stops": r.get("stops", 0), "result": r.get("result", ""), "trail": len(r.get("trail", [])) > 1,
                 "when": time.strftime("%d.%m. %H:%M", time.localtime(r["start"])),
                 "quests": ", ".join(self._n(self._tasks[q]["name"]) for q in r.get("quests", []) if q in self._tasks)} for r in reversed(mode[-150:])]
        per: dict[str, list] = {}
        for r in mode:
            e = per.setdefault(r["map"], [0, 0])
            e[0] += 1
            e[1] += r["minutes"]
        top = max((e[0] for e in per.values()), default=1)
        marked = [r["result"] for r in mode if r.get("result")]
        week = time.time() - 7 * 86400
        return {"rows": rows, "stats": stats, "count": len(mode), "minutes": sum(r["minutes"] for r in mode), "average": round(sum(r["minutes"] for r in mode) / len(mode)) if mode else 0,
                "week": sum(r["start"] > week for r in mode), "marked": len(marked),
                "rate": round(100 * sum(m in ("ok", "run") for m in marked) / len(marked)) if marked else -1,
                "maps": [{"name": self._mapname(m), "count": n, "average": round(t / n), "f": n / top} for m, (n, t) in sorted(per.items(), key=lambda x: -x[1][0])]}

    def _game_stats(self, mode: list[dict]) -> dict:
        """Statistik des Spiels, fortgeschrieben mit den Raids seit dem Ablesen."""
        g = self.s["gameStats"]
        if not g.get("raids"):
            return {}
        later = [r for r in mode if r["start"] > g["at"]]
        n = {k: g.get(k, 0) + sum(r.get("result") == k for r in later) for k in ("ok", "dead", "run")}
        known = sum(bool(r.get("result")) for r in later)
        return {"raids": g["raids"] + len(later), **n, "rate": 100 * n["ok"] // max(1, g["raids"] + known), "logged": len(mode), "later": len(later),
                "when": time.strftime("%d.%m.%Y %H:%M", time.localtime(g["at"]))}

    @Property("QVariantMap", notify=diaryChanged)
    def gameStats(self):
        return {k: self.s["gameStats"].get(k, 0) for k in gamestats.FIELDS}

    @Slot("QVariantMap")
    def setGameStats(self, v):
        v = {k: max(0, min(99999, int(v.get(k) or 0))) for k in gamestats.FIELDS}
        if v["raids"] and not gamestats.fits(v):
            self.toast.emit(self._t("statSum"))
            return
        self.s["gameStats"] = v | {"at": round(time.time())} if v["raids"] else {}
        self._touch()
        self.diaryChanged.emit()

    @Slot()
    def readGameStats(self):
        """Statistikseite aus dem Bild in der Zwischenablage lesen."""
        img = QGuiApplication.clipboard().image()
        if img.isNull():
            self.toast.emit(self._t("statNoPic"))
            return
        from PIL import Image
        img = img.convertToFormat(QImage.Format.Format_RGB888)
        pic = Image.frombytes("RGB", (img.width(), img.height()), bytes(img.constBits()), "raw", "RGB", img.bytesPerLine())

        def ok(v):
            if not v:
                self.toast.emit(self._t("statUnread"))
            elif not v["sure"]:
                self.statsRead.emit(v)
                self.toast.emit(self._t("statCheck"))
            else:
                self.setGameStats(v)
                self.statsRead.emit(v)
                self.toast.emit(self._t("statDone"))
        self._run(lambda: gamestats.read(pic), ok, lambda _m: self.toast.emit(self._t("statUnread")), "cpu")

    @Slot(str)
    def dropRaid(self, i):
        """Eintrag ausblenden. Er bleibt gemerkt, damit ihn das Log nicht wieder nachträgt."""
        for r in self._diary:
            if r["id"] == i:
                r["was"], r["mode"] = r["mode"], GONE
                self._dropped = i
        self._save_diary()

    @Slot()
    def undropRaid(self):
        for r in self._diary:
            if r["id"] == self._dropped and r["mode"] == GONE:
                r["mode"] = r.pop("was", self.s["mode"])
        self._dropped = ""
        self._save_diary()

    dropped = Property(bool, lambda s: bool(s._dropped), notify=diaryChanged)

    @Slot(str, str)
    def markRaid(self, i, result):
        for r in self._diary:
            if r["id"] == i and result in ("ok", "run", "dead"):
                r["result"] = "" if r.get("result") == result else result
                self._save_diary()

    # ---------- Packliste ----------
    @Slot(str)
    def togglePacked(self, name):
        self.s["packed"] = sorted(set(self.s["packed"]) ^ {name})
        self._touch()
        self.routeChanged.emit()

    def _unpack(self):
        if self.s["packed"]:
            self.s["packed"] = []
            self._touch()
            self.routeChanged.emit()

    @Property("QVariantMap", notify=packChanged)
    def pack(self):
        load = self.loadout
        rows = load["keys"] + load["bring"]
        return {"total": len(rows), "done": sum(r["packed"] for r in rows)}

    # ---------- Squad-Pings ----------
    @Slot(str, float, float)
    def sendPing(self, kind, x, y):
        if not self._map or kind not in PINGS:
            return
        if not self.s["squadCode"]:
            self.toast.emit(self._t("pingNoSquad"))
            return
        wx, wz = mapimage.from_px(self._map["cfg"], self._geo, x, y)
        self._ping = {"x": wx, "z": wz, "kind": kind, "id": secrets.token_hex(4), "at": time.monotonic(), "map": self._map["id"]}
        self._sync_pings()
        self._squad_busy = False  # sofort senden, nicht auf den nächsten Takt warten
        self._squad_sync()

    def _own_ping(self):
        g = self._ping
        if not g or time.monotonic() - g["at"] > PING_TTL or not self._map or g["map"] != self._map["id"]:
            return None
        return {"x": g["x"], "z": g["z"], "kind": g["kind"], "id": g["id"], "age": round(time.monotonic() - g["at"])}

    def _set_mates(self, members):
        super()._set_mates(members)
        for m in members:
            g = m["ping"]
            if g and g["id"] not in self._seen_pings:
                self._seen_pings.add(g["id"])
                if g["age"] < PING_TTL and self._map and m["map"] == self._map["id"]:
                    text = f"{m['name']}: {self._t('ping_' + g['kind'])}"
                    self.toast.emit(text)
                    self._say(f"{text}. {self._where(g['x'], g['z'])}")
        self._sync_pings()

    def _sync_pings(self):
        out = []
        if self._map:
            own = self._own_ping()
            for name, g in [(self._t("here"), own)] + [(m["name"], m["ping"]) for m in self._mates if m["map"] == self._map["id"]]:
                if g and g["age"] < PING_TTL:
                    x, y = self._px(g)
                    c, icon, sign = PINGS[g["kind"]]
                    out.append({"id": g["id"], "x": x, "y": y, "color": c, "icon": icon, "sign": sign, "label": f"{name}: {self._t('ping_' + g['kind'])}"})
        if out != self._ping_state:
            self._ping_state = out
            self.pingsChanged.emit()

    pings = Property("QVariantList", lambda s: s._ping_state, notify=pingsChanged)

    # ---------- Fahrplan ----------
    @Slot(str)
    def setGoal(self, i):
        if i == "kappa" or i in self._tasks:
            self.s["goal"] = i
            self._touch()
            self.goalChanged.emit()
            self.showRoadmap.emit()

    @Slot(str, result="QVariantList")
    def findQuests(self, query):
        words = query.lower().split()
        hits = [q for q in self.d["tasks"] if self._faction_ok(q) and all(w in f"{q['name']['en']} {q['name']['alt']} {q['trader']}".lower() for w in words)]
        return [{"id": q["id"], "name": self._n(q["name"]), "trader": q["trader"], "done": q["id"] in self._done}
                for q in sorted(hits, key=lambda q: self._n(q["name"]))[:8]] if words else []

    def _roadmap(self):
        goal = self.s["goal"] if self.s["goal"] in self._tasks else "kappa"
        goals = [goal] if goal != "kappa" else [q["id"] for q in self.d["tasks"] if self._faction_ok(q) and (q["kappa"] or q["name"]["en"] == "Collector")]
        cols, edges, after = roadmap.build(self._tasks, goals, self._done)
        pos, nodes = {}, []
        tall = max(map(len, cols), default=0)
        for c, col in enumerate(cols):
            top = (tall - len(col)) * (NODE_H + GAP_Y) / 2
            for k, i in enumerate(col):
                q = self._tasks[i]
                pos[i] = (c * (NODE_W + GAP_X), top + k * (NODE_H + GAP_Y))
                state = "active" if i in self._active else "open" if self._is_available(q) else "level" if all(
                    r in self._done for r in q["requires"] if r in self._tasks) else "locked"
                nodes.append({"id": i, "x": pos[i][0], "y": pos[i][1], "name": self._n(q["name"]), "trader": q["trader"], "level": q["level"],
                              "color": TRADER_COLORS.get(q["trader"], "#7d7f86"), "state": state, "after": after[i], "goal": i in goals,
                              "selected": i in self._sel, "maps": ", ".join(self._mapname(m) for m in q["maps"]) if 0 < len(q["maps"]) < 4 else ""})
        lines = [{"x1": pos[a][0] + NODE_W, "y1": pos[a][1] + NODE_H / 2, "x2": pos[b][0], "y2": pos[b][1] + NODE_H / 2} for a, b in edges]
        ready = sorted((n for n in nodes if n["state"] in ("open", "active")), key=lambda n: (-n["after"], n["state"] != "active", n["name"]))
        return {"goal": goal, "title": "Kappa" if goal == "kappa" else self._n(self._tasks[goal]["name"]), "nodes": nodes, "lines": lines,
                "next": ready[:6], "left": len(nodes), "width": len(cols) * (NODE_W + GAP_X) - GAP_X if cols else 0,
                "height": max(0, tall * (NODE_H + GAP_Y) - GAP_Y), "level": max((n["level"] for n in nodes), default=0)}

    roadmapData = Property("QVariantMap", _roadmap, notify=goalChanged)

    @Property("QVariantList", notify=nextChanged)
    def storyNext(self):
        """Je begonnenem oder startbarem Kapitel der nächste offene Pflichtschritt."""
        out = []
        for c in self.d["story"]:
            objs = [o for o in self._chapter_objs(c) if not o["optional"]]
            o = next((o for o in objs if o["id"] not in self._sdone), None)
            if o:
                done = sum(x["id"] in self._sdone for x in objs)
                out.append({"id": o["id"], "chapter": c["title"], "main": c["main"], "text": self._n(o["text"]), "done": done, "total": len(objs),
                            "maps": ", ".join(self._mapname(m) for m in o["maps"][:3])})
        return sorted(out, key=lambda r: (r["done"] == 0, not r["main"]))

    def _lists(self):
        super()._lists()
        if hasattr(self, "_check_model"):
            self.goalChanged.emit()
            self.diaryChanged.emit()
            self._check()

    # ---------- Uhrzeit ----------
    @Slot("QVariantList", str, result=str)
    def windowText(self, hours, _tick=""):
        """Hinweis für Ziele mit Uhrzeit; _tick sorgt nur für die laufende Neuberechnung."""
        if len(hours) != 2:
            return ""
        a, b = int(hours[0]), int(hours[1])
        clocks = self._ingame()
        on, minutes, n = roadmap.window(a, b, clocks)
        if on:
            return self._t("windowOpen").format(a, b, f"{clocks[n] // 3600:02d}:{clocks[n] % 3600 // 60:02d}", minutes)
        return self._t("windowShut").format(a, b, minutes)

    # ---------- Item-Prüfer ----------
    checkModel = Property(QObject, lambda s: s._check_model, constant=True)

    @Slot(str)
    def setCheckQuery(self, q):
        self._check_query = q
        self._check()

    def _check(self):
        words, items = self._check_query.lower().split(), self.d.get("check", {})
        if not words or len("".join(words)) < 2:
            self._check_model.set_rows([])
            self.checkChanged.emit()
            return
        hits = []
        for i, it in items.items():
            hay = f"{it['name']['en']} {it['name'].get('de', '')} {it['short']}".lower()
            if all(w in hay for w in words):
                n = self._n(it["name"])
                hits.append((it["short"].lower() != self._check_query.lower().strip(), not n.lower().startswith(words[0]), len(n), n, i))
        need, rows = self._needs(True), []
        for *_, n, i in sorted(hits)[:60]:
            it, e, have = items[i], need.get(i), self.s["have"].get(i, 0)
            missing = max(0, e["need"] - have) if e else 0
            flea = it[self._market()] if self.s["level"] >= 15 else 0
            best, where = max((it["tp"], it["trader"]), (flea, self._t("flea")))
            other, there = (it["tp"], it["trader"]) if where != it["trader"] else (flea, self._t("flea"))
            rows.append({"id": i, "name": n, "icon": self._icon_url(i), "keep": missing > 0, "missing": missing, "fir": bool(e and e["fir"]),
                         "for": ", ".join(dict.fromkeys(e["for"])) if missing else "", "price": self._money(best), "where": where if best else "",
                         "slot": self._money(best // max(1, it["slots"])) if it["slots"] > 1 and best else "",
                         "other": f"{there} {self._money(other)}" if other else ""})
        self._check_model.set_rows(rows)
        self.checkChanged.emit()

    @Slot()
    def loadCheckIcons(self):
        self._load_icons(self._check_model)

    # ---------- Stream Deck und Handy ----------
    def _serve(self):
        self._local = localapi.serve("local", self._shared)

    def _remote(self, name):
        """Befehle von Stream Deck oder Handy; dieselben Aktionen wie die Knöpfe der App."""
        if name == "next":
            self.raidStep(1)
        elif name == "back":
            self.raidStep(-1)
        elif name == "replan":
            self.replanFromHere()
        elif name == "voice":
            self.toggleVoice()
        elif name == "raid":
            if self._route.get("steps") and self._raid_index < 0:
                self.startRaid()
            elif self._map and not self._left():
                self._raid_end = time.monotonic() + (self._map["duration"] or 0) * 60
        elif name in ("floorUp", "floorDown"):
            rows = [f["index"] for f in self.floors]
            k = rows.index(self._floor) + (-1 if name == "floorUp" else 1) if self._floor in rows else -1
            if 0 <= k < len(rows):
                self.setFloor(rows[k])
        self._publish()

    def _publish(self):
        left, day = self._left(), self._ingame()
        r = self.raid
        st = {"app": "Tarkov Navi", "version": VERSION, "lang": self.s["lang"], "dark": self._theme() == "dark", "voice": self.s["voice"],
              "map": None, "raid": r, "clock": f"{left // 60:02d}:{left % 60:02d}" if left else "", "low": 0 < left < 300,
              "times": [f"{t // 3600:02d}:{t % 3600 // 60:02d}" for t in day], "floor": self._floor, "floors": [], "live": self.live or None, "spawn": None,
              "route": {"steps": [], "line": [], "end": None, "total": 0}, "mates": [], "pings": self._ping_state}
        if self._map:
            if self._image_state == "ready":
                self._shared.image = (f"{self._map['id']}/{self._floor}/{self._theme()}", QUrl(self._image).toLocalFile())
            ver = self._shared.image[0]
            if ver.startswith(self._map["id"] + "/"):
                st["map"] = {"name": self._map["name"], "w": self._geo["w"], "h": self._geo["h"], "ver": ver}
            st["floors"], st["spawn"] = self.floors, self.spawn or None
            if self._route:
                st["route"] = {"steps": [{k: s[k] for k in ("x", "y", "nr", "text", "title", "kind")} for s in self._route["steps"]],
                               "line": self._route["line"], "end": self._route["end"] or None, "total": self._route["total"]}
            st["mates"] = [{k: m[k] for k in ("x", "y", "angle", "color", "name")} for m in self.squadInfo["members"] if m["x"] is not None]
        self._shared.state = st

    def _phone_on(self):
        if not self.s["phoneToken"]:
            self.s["phoneToken"] = secrets.token_urlsafe(18)
            self._touch()
        self._shared.token = self.s["phoneToken"]
        self._shared.page = (data_fetch.resource_dir() / "assets" / "mobile.html").read_bytes()
        if not self._lan:
            self._lan = localapi.serve("lan", self._shared)
        self.phoneChanged.emit()

    @Slot()
    def togglePhone(self):
        self.s["phone"] = not self.s["phone"]
        self._touch()
        if self.s["phone"]:
            self._phone_on()
        else:
            self._shared.token = ""
            if self._lan:
                srv, self._lan = self._lan, None
                self._run(lambda: (srv.shutdown(), srv.server_close()), lambda _r: None)
            self.phoneChanged.emit()

    @Slot()
    def newPhoneLink(self):
        self.s["phoneToken"] = ""
        self._phone_on()

    @Property("QVariantMap", notify=phoneChanged)
    def phone(self):
        if not self.s["phone"]:
            return {"on": False, "url": "", "qr": "", "error": ""}
        ip = localapi.lan_ip()
        if not self._lan or not ip:
            return {"on": True, "url": "", "qr": "", "error": self._t("phoneFail")}
        url = f"http://{ip}:{localapi.LAN_PORT}/{self.s['phoneToken']}/"
        import segno
        f = data_fetch.cache_dir() / f"qr_{secrets.token_hex(4)}.png"
        for old in f.parent.glob("qr_*.png"):
            old.unlink(missing_ok=True)
        segno.make(url, error="m").save(str(f), scale=8, border=2)
        return {"on": True, "url": url, "qr": QUrl.fromLocalFile(str(f)).toString(), "error": ""}

    @Slot()
    def copyPhoneLink(self):
        QGuiApplication.clipboard().setText(self.phone["url"])
        self.toast.emit(self._t("linkCopied"))

    @Slot()
    def installDeckPlugin(self):
        """Öffnet die mitgelieferte Plugin-Datei; Stream Deck fragt selbst nach der Installation."""
        name = "de.deadcliff.tarkovnavi.streamDeckPlugin"
        src = data_fetch.resource_dir() / "streamdeck" / name
        try:
            dst = data_fetch.cache_dir() / name
            shutil.copyfile(src, dst)
            ok = QDesktopServices.openUrl(QUrl.fromLocalFile(str(dst)))
        except OSError:
            ok = False
        self.toast.emit(self._t("deckOpened" if ok else "deckMissing"))

    # ---------- Aktualisierung ----------
    update = Property("QVariantMap", lambda s: s._up, notify=updateChanged)
    version = Property(str, lambda s: re.sub(r"\.0$", "", VERSION), constant=True)
    updateCheck = Property(bool, lambda s: s.s["updateCheck"], notify=prefsChanged)

    def _set_up(self, **kw):
        self._up = {**self._up, **kw}
        self.updateChanged.emit()

    @Slot()
    def toggleUpdateCheck(self):
        self.s["updateCheck"] = not self.s["updateCheck"]
        self._setting()

    @Slot(bool)
    def checkUpdate(self, loud=True):
        if self._up["state"] in ("loading", "ready"):
            return

        def ok(m):
            self._manifest = m
            self._set_up(state="available" if m else "", version=m["version"] if m else "")
            if loud and not m:
                self.toast.emit(self._t("updateNone"))
        self._run(updater.check, ok, lambda _m: loud and self.toast.emit(self._t("updateFail")))

    @Slot()
    def installUpdate(self):
        m = self._manifest
        if not m or self._up["state"] != "available":
            return
        if not updater.can_install():
            self.toast.emit(self._t("updateDev"))
            return
        self._set_up(state="loading", progress=0.0)
        last = [0.0]

        def prog(f):
            if f - last[0] >= 0.01 or f >= 1:
                last[0] = f
                self._call.emit(lambda: self._set_up(progress=f))

        def bad(msg):
            self._set_up(state="available")
            self.toast.emit(f"{self._t('updateBroken')}: {msg}")
        self._run(lambda: updater.install(m, prog), lambda _r: self._set_up(state="ready"), bad)

    @Slot()
    def restartApp(self):
        if self._up["state"] == "ready":
            self._save()
            updater.restart()
            QGuiApplication.quit()
