"""Zustand und Logik der Oberfläche. QML liest Properties/Modelle und ruft die Slots auf."""
from __future__ import annotations

import json
import math
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import (Property, QStandardPaths, QAbstractListModel, QByteArray, QModelIndex, QObject, Qt, QTimer, QUrl,
                            Signal, Slot)
from PySide6.QtGui import QDesktopServices, QGuiApplication

import data_fetch
import extract_scan
import gamewatch
import endpoints
import i18n
import mapimage
import newquests
import route_planner
import squad
from story import ENDINGS

DEFAULTS = {
    "lang": "de", "theme": "auto", "faction": "BEAR", "side": "pmc", "quests": [], "done": [], "storyDone": [],
    "storyRoute": [], "pins": {}, "hiddenTraders": [], "kappaOnly": False, "showDone": False, "ending": "Savior",
    "hotkey": True, "layers": {"quests": True, "extracts": True, "transits": True, "bosses": False, "locks": False, "labels": True},
    "lastMap": "", "level": 1, "active": [], "have": {}, "hideout": {}, "availableOnly": False,
    "mode": "pvp", "stash": {}, "autoMap": True, "autoQuest": True, "logDir": "", "logOff": [], "liveMode": "pvp", "autoMode": True, "lastSession": "", "newQuests": [],
    "memberId": "", "squadName": "", "squadCode": "", "squadUrl": "", "squadRoute": True, "squadPos": True,
    "voice": True, "voiceVol": 75, "phone": False, "phoneToken": "", "packed": [], "goal": "kappa", "updateCheck": True,
    "gunOpt": {}, "builds": [], "motion": "full", "sounds": True, "accent": "blue", "mapStyle": "auto", "splash": True,
    "notes": [], "ownKeys": [], "alerts": [], "hours": 2.0, "traderLv": 4, "discordId": "", "discord": False, "unlocked": [],
    "sptLink": True, "sptAuto": True, "priceKey": "", "timers": [], "restock": [], "exp": 0, "levelGoal": 0,
    "deathLayer": True, "shot": {}, "outfit": {"budget": 250000, "style": "balanced"}, "seenChanges": 0.0, "mini": False,
    "season": 0, "seasonFix": False, "clockShift": 0, "gameStats": {},
}
# Je Spielmodus (PvP/PvE) getrennt geführter Fortschritt
PER_MODE = ("quests", "done", "active", "storyDone", "storyRoute", "level", "have", "hideout", "exp", "levelGoal", "gameStats")
NOT_IN_SPT = {"end-of-the-line"}   # erst nach dem Spielstand von SPT dazugekommen
MODE_NAMES = {"pvp": "PvP", "pve": "PvE", "season": "PvP Season", "spt": "SPT"}
SQUAD_COLORS = ["#ff9f0a", "#64d2ff", "#ff375f", "#30d158"]
TRADER_COLORS = {"Prapor": "#c0564b", "Therapist": "#3f9a86", "Fence": "#7d7f86", "Skier": "#4a7fc1",
                 "Peacekeeper": "#4c8f57", "Mechanic": "#8a6bc4", "Ragman": "#c28a3a", "Jaeger": "#6f8a3c",
                 "Lightkeeper": "#3aa0b8", "Ref": "#c25a8a", "BTR Driver": "#9a7350"}


class DictModel(QAbstractListModel):
    """Listenmodell über dicts. Bleiben die IDs gleich, werden nur geänderte Zeilen gemeldet
    (Scrollposition und Animationen bleiben erhalten)."""
    ROLE = Qt.ItemDataRole.UserRole + 1
    countChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows: list[dict] = []

    def rowCount(self, parent=QModelIndex()):  # noqa: B008
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if index.isValid() and role == self.ROLE and index.row() < len(self.rows):
            return self.rows[index.row()]
        return None

    def roleNames(self):
        return {self.ROLE: QByteArray(b"row")}

    @Property(int, notify=countChanged)
    def count(self):
        return len(self.rows)

    def set_rows(self, rows: list[dict]):
        if [r["id"] for r in rows] == [r["id"] for r in self.rows]:
            old, self.rows = self.rows, rows
            for i, (a, b) in enumerate(zip(old, rows)):
                if a != b:
                    self.dataChanged.emit(self.index(i), self.index(i), [self.ROLE])
            return
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()
        self.countChanged.emit()


class Backend(QObject):
    dataChanged = Signal()
    langChanged = Signal()
    themeChanged = Signal()
    settingsChanged = Signal()
    mapChanged = Signal()
    imageChanged = Signal()
    markersChanged = Signal()
    spawnChanged = Signal()
    extractChanged = Signal()
    questsChanged = Signal()
    storyChanged = Signal()
    routeChanged = Signal()
    detailChanged = Signal()
    modeChanged = Signal()
    scanChanged = Signal()
    raidChanged = Signal()
    clockChanged = Signal()
    liveChanged = Signal()
    itemsChanged = Signal()
    squadChanged = Signal()
    toast = Signal(str)
    focusOn = Signal(float, float)
    _call = Signal(object)

    def __init__(self, parent=None, autoload=True):
        super().__init__(parent)
        # Getrennte Pools: hängende Downloads dürfen Route und Karte nicht aufhalten.
        self._pools = {"cpu": ThreadPoolExecutor(2), "map": ThreadPoolExecutor(3), "net": ThreadPoolExecutor(3),
                       "icon": ThreadPoolExecutor(4)}
        self._icons: dict[str, str] = {}
        self._icon_jobs: set[str] = set()
        self._call.connect(lambda f: f(), Qt.ConnectionType.QueuedConnection)
        self._settings_file = data_fetch.cache_dir().parent / "settings.json" \
            if data_fetch.cache_dir().name == "v2" else data_fetch.cache_dir() / "settings.json"
        self.s = json.loads(json.dumps(DEFAULTS))
        try:
            saved = json.loads(self._settings_file.read_text(encoding="utf-8"))
            for k, v in saved.items():
                if k in DEFAULTS and type(v) is type(DEFAULTS[k]):
                    self.s[k] = {**DEFAULTS[k], **v} if k == "layers" else v
        except (OSError, ValueError, AttributeError):
            pass
        squad.use(self.s["squadUrl"])
        self._load_progress()
        self._save_timer = QTimer(self, singleShot=True, interval=400)
        self._save_timer.timeout.connect(self._save)

        self.d: dict = {"maps": [], "tasks": [], "story": [], "time": 0}
        self._maps, self._tasks, self._objs = {}, {}, {}
        self._all_tasks: list[dict] = []
        self._loading, self._progress, self._error = False, 0.0, ""
        self._map: dict | None = None
        self._geo: dict = {}
        self._floor, self._image, self._image_state = 0, "", ""
        self._spawn = -1
        self._extract = "auto"           # "auto", "" (keiner) oder Name
        self._visible_extracts: set[str] | None = None
        self._scan_text = ""
        self._query, self._chapter, self._story_map_only, self._selected_only = "", "", False, False
        self._route: dict = {}
        self._detail: dict = {}
        self._detail_ref: tuple = ()
        self._mode, self._pin_target = "", ""
        self._raid_index, self._raid_end = -1, 0.0
        self._clock_timer = QTimer(self, interval=1000)
        self._clock_timer.timeout.connect(self.clockChanged)
        self._clock_timer.start()
        self._quest_model, self._story_model, self._item_model = DictModel(self), DictModel(self), DictModel(self)
        self._custom_start: dict | None = None   # eigene Position als Startpunkt
        self._live: dict | None = None
        self._panic: dict | None = None         # Notausgang: direkter Weg zum nächsten Extract
        self._skip: set[str] = set()            # aus Zeitgründen weggelassene Stopps
        self._passed: set[str] = set()           # im laufenden Raid erledigte Stopps
        self._sources: list[dict] = []
        self._log_mode = ""                      # Modus des laufenden Spiels laut Log
        self._known = self.s["lastSession"] if self._settings_file.exists() else "-"
        self._source, self._session_new = "", False
        self._item_query, self._items_all, self._items_fir = "", False, False
        self._mates: list[dict] = []
        self._squad_error, self._squad_busy = "", False
        self._watch: gamewatch.GameWatch | None = None
        self._squad_timer = QTimer(self, interval=5000)
        self._squad_timer.timeout.connect(self._squad_sync)
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._theme_changed)

        self._hotkey = extract_scan.DoubleTapListener("o", lambda: self._call.emit(self._hotkey_scan))
        self._hotkey_ok = False
        if autoload:
            if self.s["hotkey"]:
                self._hotkey_ok = self._hotkey.start()
            self._start_watch()
            if self.s["squadCode"]:
                self._squad_timer.start()
            cached = data_fetch.load_cached()
            if cached:
                self._apply(cached)
            if not cached or time.time() - cached["time"] > 24 * 3600:
                self.refresh()

    # ---------- Hilfen ----------
    def _run(self, work, done, fail=None, pool="net"):
        def job():
            try:
                r = work()
            except Exception as e:  # noqa: BLE001 - Fehler landen sichtbar in der Oberfläche
                msg = str(e) or type(e).__name__
                if fail:
                    self._call.emit(lambda: fail(msg))
            else:
                self._call.emit(lambda: done(r))
        self._pools[pool].submit(job)

    def shutdown(self):
        self._hotkey.stop()
        if self._watch:
            self._watch.stop()
        self._save()
        for p in self._pools.values():
            p.shutdown(wait=False, cancel_futures=True)

    def _load_progress(self):
        self._sel, self._done, self._active = (set(self.s[k]) for k in ("quests", "done", "active"))
        self._sdone, self._sroute = set(self.s["storyDone"]), set(self.s["storyRoute"])

    def _touch(self):
        self.s.update(quests=sorted(self._sel), done=sorted(self._done), active=sorted(self._active),
                      storyDone=sorted(self._sdone), storyRoute=sorted(self._sroute))
        self._save_timer.start()

    def _save(self):
        try:
            data_fetch.write_atomic(self._settings_file, json.dumps(self.s, ensure_ascii=False, indent=1).encode("utf-8"))
        except OSError:
            pass

    def _t(self, key: str) -> str:
        return i18n.table(self.s["lang"])[key]

    def _n(self, pair) -> str:
        return pair.get(self.s["lang"]) or pair.get("en", "") if isinstance(pair, dict) else pair

    def _theme(self) -> str:
        if self.s["theme"] != "auto":
            return self.s["theme"]
        return "light" if QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Light else "dark"

    def _map_theme(self) -> str:
        """Farbschema des Kartenbilds: hell/dunkel oder ein eigener Stil; Luftbilder gibt es nicht für jede Karte."""
        style = self.s["mapStyle"]
        cfg = self._map["cfg"] if self._map else {}
        if style == "auto" or not cfg.get("svgPath") or (style == "satellite" and not cfg.get("tilePath")):
            return self._theme()
        return style

    def _px(self, pos) -> tuple[float, float]:
        return mapimage.to_px(self._map["cfg"], self._geo, pos["x"], pos["z"])

    def _mapname(self, mid: str) -> str:
        return next((m["name"] for m in self.d["maps"] if m["id"] == mid), mid)

    # ---------- Daten ----------
    def _apply(self, d: dict):
        old = {t["id"] for t in self._all_tasks}
        self._all_tasks, self.d = d["tasks"], d
        self._maps = {m["id"]: m for m in d["maps"]}
        for t in d["tasks"]:  # Questnamen immer im englischen Original; der deutsche bleibt nur für die Suche
            en = t["name"]["en"]
            t["name"] = {"en": en, "de": en, "alt": t["name"].get("alt") or t["name"]["de"]}
        fresh = list(dict.fromkeys(t["id"] for t in self._all_tasks if t["id"] not in old)) if old else []
        self._adopt_ids()
        self._check_season(d.get("season") or {})
        self._pick_tasks()
        self._objs = {o["id"]: (c, o) for c in d["story"] for o in c["objectives"]}
        if fresh:
            self.s["newQuests"] = fresh
            self._save_timer.start()
        self._error = ""
        self.dataChanged.emit()
        if self._map:
            self._map = self._maps.get(self._map["id"])
            self._geo = mapimage.geometry(self._map["cfg"]) if self._map else {}
            self._route = {}
            self._map_updated()
        self._lists()
        self._sort_modes()

    def _pick_tasks(self):
        """Nur Karten und Quests des gewählten Spielmodus. SPT entspricht dem PvP-Stand vor den neuesten Updates."""
        mode = self.s["mode"]
        want = "pvp" if mode == "spt" else mode
        self.d["tasks"] = [t for t in self._all_tasks if want in t.get("modes", (want,)) and not (mode == "spt" and t.get("fromWiki"))]
        self._tasks = {t["id"]: t for t in self.d["tasks"]}
        self._sel &= set(self._tasks)
        self._maps = {m["id"]: m for m in self.d["maps"] if mode != "spt" or m["id"] not in NOT_IN_SPT}

    def _adopt_ids(self):
        """tarkov.dev kennt eine Quest jetzt selbst: Fortschritt von der Wiki-Kennung auf die echte umschreiben."""
        real = {newquests.stand_in(t["name"]["en"]): t["id"] for t in self._all_tasks if not t.get("fromWiki")}
        if not real.keys() & {i for box in (self._sel, self._done, self._active, *(b.get(k, ()) for b in self.s["stash"].values() for k in ("quests", "done", "active"))) for i in box}:
            return
        self._sel, self._done, self._active = ({real.get(i, i) for i in box} for box in (self._sel, self._done, self._active))
        for b in self.s["stash"].values():
            for k in ("quests", "done", "active"):
                b[k] = sorted({real.get(i, i) for i in b.get(k, ())})
        self._touch()

    def _check_season(self, season: dict):
        """Neue Season: Der Season-Charakter fängt im Spiel bei null an, also auch hier."""
        n, before = season.get("n", 0), self.s["season"]
        if not n or n == before:
            return
        self.s["season"] = n
        if before and n > before:
            self.s["stash"].pop("season", None)
            if self.s["mode"] == "season":
                for k in PER_MODE:
                    self.s[k] = json.loads(json.dumps(DEFAULTS[k]))
                self._load_progress()
            self.toast.emit(f"Season {n}: {season.get('name', '')}")
        self._save_timer.start()

    def _sort_modes(self):
        """Einmalig: Bis 4.0 kannte die App PvP Season nicht und schrieb deren Quests dem falschen Modus zu."""
        dirs = list(self._watch.dirs) if self._watch else []
        if self.s["seasonFix"] or not dirs or not self._all_tasks:
            return
        self.s["seasonFix"], start = True, (self.d.get("season") or {}).get("start", 0)

        def ok(both):
            now, ever = both
            for mode in ("pve", "pvp"):
                wrong = set(ever["season"]) - set(ever[mode])
                if mode == self.s["mode"]:
                    self._active -= wrong
                elif mode in self.s["stash"]:
                    self.s["stash"][mode]["active"] = sorted(set(self.s["stash"][mode].get("active", ())) - wrong)
            self._take_history({"season": now["season"]})
            self._progress_changed()
        self._run(lambda: (gamewatch.history(dirs, season_start=start), gamewatch.history(dirs)), ok, pool="cpu")

    @Slot()
    def refresh(self):
        if self._loading:
            return
        self._loading, self._progress, self._error = True, 0.0, ""
        self.dataChanged.emit()
        had, before = bool(self._maps), set(self._tasks)

        def prog(f):
            self._call.emit(lambda: self._set_progress(f))

        def ok(d):
            self._loading = False
            self._apply(d)
            if had:
                n = len(set(self.s["newQuests"]) & set(self._tasks) - before)
                self.toast.emit(f"{n} {self._t('newQuests')}" if n else self._t("storyStale" if d["wikiError"] else "refreshed"))

        def bad(msg):
            self._loading = False
            self._error = "" if had else msg
            self.dataChanged.emit()
            if had:
                self.toast.emit(self._t("refreshFail"))
        self._run(lambda: data_fetch.refresh(prog), ok, bad)

    def _set_progress(self, f):
        self._progress = f
        self.dataChanged.emit()

    loading = Property(bool, lambda s: s._loading, notify=dataChanged)
    progress = Property(float, lambda s: s._progress, notify=dataChanged)
    error = Property(str, lambda s: s._error, notify=dataChanged)
    ready = Property(bool, lambda s: bool(s._maps), notify=dataChanged)

    @Property(str, notify=dataChanged)
    def updated(self):
        return time.strftime("%d.%m.%Y, %H:%M", time.localtime(self.d["time"])) if self.d["time"] else "–"

    # ---------- Einstellungen ----------
    @Property("QVariantMap", notify=langChanged)
    def t(self):
        return i18n.table(self.s["lang"])

    lang = Property(str, lambda s: s.s["lang"], notify=langChanged)
    themeMode = Property(str, lambda s: s.s["theme"], notify=themeChanged)
    dark = Property(bool, lambda s: s._theme() == "dark", notify=themeChanged)
    faction = Property(str, lambda s: s.s["faction"], notify=settingsChanged)
    side = Property(str, lambda s: s.s["side"], notify=settingsChanged)
    hotkey = Property(bool, lambda s: s.s["hotkey"], notify=settingsChanged)
    layers = Property("QVariantMap", lambda s: s.s["layers"], notify=settingsChanged)
    availableOnly = Property(bool, lambda s: s.s["availableOnly"], notify=settingsChanged)
    level = Property(int, lambda s: s.s["level"], notify=settingsChanged)
    gameMode = Property(str, lambda s: s.s["mode"], notify=settingsChanged)
    autoMode = Property(bool, lambda s: s.s["autoMode"], notify=settingsChanged)
    autoMap = Property(bool, lambda s: s.s["autoMap"], notify=settingsChanged)
    autoQuest = Property(bool, lambda s: s.s["autoQuest"], notify=settingsChanged)
    kappaOnly = Property(bool, lambda s: s.s["kappaOnly"], notify=settingsChanged)
    showDone = Property(bool, lambda s: s.s["showDone"], notify=settingsChanged)
    selectedOnly = Property(bool, lambda s: s._selected_only, notify=settingsChanged)
    ending = Property(str, lambda s: s.s["ending"], notify=settingsChanged)

    @Slot(str)
    def setLang(self, v):
        self.s["lang"] = v
        self._touch()
        self.langChanged.emit()
        self.dataChanged.emit()
        self.mapChanged.emit()
        self._visuals()
        self._lists()
        self._redetail()
        if self._route:
            self.planRoute()

    @Slot(str)
    def setTheme(self, v):
        self.s["theme"] = v
        self._touch()
        self._theme_changed()

    def _theme_changed(self, *_):
        self.themeChanged.emit()
        self._load_image()

    @Slot(str)
    def setFaction(self, v):
        self.s["faction"] = v
        self._setting()
        self._lists()

    @Slot(str)
    def setSide(self, v):
        if v != self.s["side"]:
            self._end_raid()
            self.s["side"] = v
            self._spawn, self._extract, self._visible_extracts, self._scan_text = -1, "auto", None, ""
            self._custom_start = None
            self._route = {}
            self._setting()
            self._map_updated()

    @Slot(bool)
    def setHotkey(self, v):
        self.s["hotkey"] = v
        self._hotkey.stop()
        self._hotkey_ok = self._hotkey.start() if v else False
        self._setting()

    @Slot(str)
    def toggleLayer(self, k):
        self.s["layers"] = {**self.s["layers"], k: not self.s["layers"][k]}
        self._setting()
        self.markersChanged.emit()

    @Slot(str)
    def toggleFilter(self, k):
        if k == "selectedOnly":
            self._selected_only = not self._selected_only
        else:
            self.s[k] = not self.s[k]
        self._setting()
        self._quests()

    @Slot(int)
    def setLevel(self, v):
        self.s["level"] = max(1, min(79, v))
        self._setting()
        self._lists()
        self.dataChanged.emit()

    @Slot(str)
    def toggleOption(self, k):
        if k in ("autoMap", "autoQuest", "autoMode", "squadRoute", "squadPos"):
            self.s[k] = not self.s[k]
            self._setting()
            self.squadChanged.emit()
            if k == "squadRoute":
                self._stale_route()

    @Slot(str)
    def setGameMode(self, mode):
        """PvP und PvE sind im Spiel getrennte Profile, daher auch hier."""
        if mode == self.s["mode"]:
            return
        self._touch()
        stash = dict(self.s["stash"])
        stash[self.s["mode"]] = {k: self.s[k] for k in PER_MODE}
        new = stash.pop(mode, {})
        for k in PER_MODE:
            self.s[k] = new.get(k, json.loads(json.dumps(DEFAULTS[k])))
        self.s["mode"], self.s["stash"] = mode, stash
        if mode != "spt":
            self.s["liveMode"] = mode
        self._load_progress()
        self._pick_tasks()
        if self._map and self._map["id"] not in self._maps:
            self.selectMap("")
        self._setting()
        self._lists()
        self.dataChanged.emit()
        self._stale_route()
        self._redetail()

    clockShift = Property(int, lambda s: s.s["clockShift"], notify=settingsChanged)

    @Slot(int)
    def setClockShift(self, h):
        self.s["clockShift"] = max(-11, min(12, h))
        self._setting()
        self.clockChanged.emit()

    @Slot(str)
    def setEnding(self, v):
        self.s["ending"] = v
        self._setting()
        self._story()

    def _setting(self):
        self._touch()
        self.settingsChanged.emit()

    @Property("QVariantList", constant=True)
    def endings(self):
        return list(ENDINGS)

    # ---------- Karte ----------
    @Property("QVariantList", notify=dataChanged)
    def mapList(self):
        out, wins = [], {}
        for m in self._maps.values():
            wins[m["id"]] = sum(m["id"] in q["maps"] for i in self._sel if (q := self._tasks.get(i))) + sum(
                m["id"] in {*self._objs[i][1]["maps"], *self.s["pins"].get(i, {})} for i in self._sroute if i in self._objs)
        top = max(wins, key=wins.get, default="")
        for m in self._maps.values():
            n = sum(1 for q in self.d["tasks"] if m["id"] in q["maps"] and q["id"] not in self._done and self._faction_ok(q))
            st = sum(1 for _, o in self._objs.values() if m["id"] in o["maps"] and o["id"] not in self._sdone)
            out.append({"id": m["id"], "name": m["name"], "quests": n, "story": st, "players": m["players"],
                        "duration": m["duration"] or 0, "last": m["id"] == self.s["lastMap"],
                        "chosen": wins[m["id"]], "best": m["id"] == top and wins[top] > 0})
        return out

    @Slot(str)
    def selectMap(self, mid):
        if not mid:
            self.dataChanged.emit()  # Empfehlung auf der Kartenauswahl auffrischen
        self._end_raid()
        m = self._maps.get(mid)
        self._map = m
        self._geo = mapimage.geometry(m["cfg"]) if m else {}
        self._floor, self._spawn, self._extract, self._visible_extracts, self._scan_text = 0, -1, "auto", None, ""
        self._route, self._custom_start, self._live, self._passed = {}, None, None, set()
        self.liveChanged.emit()
        self._want_plan = False
        self._set_mode("")
        if m:
            self.s["lastMap"] = mid
            self._touch()
        self._image = ""
        self._map_updated()
        self._lists()

    def _map_updated(self):
        self.mapChanged.emit()
        self._visuals()
        self._load_image()

    def _visuals(self):
        for sig in (self.markersChanged, self.spawnChanged, self.extractChanged, self.scanChanged, self.routeChanged):
            sig.emit()

    def _load_image(self):
        if not self._map:
            self._image, self._image_state = "", ""
            self.imageChanged.emit()
            return
        m, floor, theme = self._map, self._floor, self._map_theme()
        self._image_state = "loading"
        self.imageChanged.emit()

        def current():
            return self._map is m and self._floor == floor and self._map_theme() == theme

        def ok(p: Path):
            if current():
                self._image, self._image_state = QUrl.fromLocalFile(str(p)).toString(), "ready"
                self.imageChanged.emit()

        def bad(_msg):
            if current():
                self._image_state = "error"
                self.imageChanged.emit()
        self._run(lambda: data_fetch.map_image(m, floor, theme, current) if current() else None, lambda p: p and ok(p), bad, "map")

    retryImage = Slot()(lambda self: self._load_image())
    mapId = Property(str, lambda s: s._map["id"] if s._map else "", notify=mapChanged)
    mapName = Property(str, lambda s: s._map["name"] if s._map else "", notify=mapChanged)
    mapW = Property(int, lambda s: s._geo.get("w", 0), notify=mapChanged)
    mapH = Property(int, lambda s: s._geo.get("h", 0), notify=mapChanged)
    ppm = Property(float, lambda s: s._geo.get("ppm", 1.0), notify=mapChanged)
    image = Property(str, lambda s: s._image, notify=imageChanged)
    imageState = Property(str, lambda s: s._image_state, notify=imageChanged)
    sketch = Property(bool, lambda s: "-skizze-" in s._image, notify=imageChanged)   # nur geschätzter Grundriss zu sehen
    floor = Property(int, lambda s: s._floor, notify=imageChanged)

    @Property("QVariantList", notify=mapChanged)
    def floors(self):
        """Stockwerke von oben nach unten."""
        if not self._map:
            return []
        cfg = self._map["cfg"]
        rows = [(0, cfg.get("layerLabel") or self._t("ground"), (cfg.get("heightRange") or [0, 0])[0] if cfg.get("layerLabel") else 0)]
        for i, l in enumerate(cfg.get("layers") or []):
            if cfg.get("svgPath") and not l.get("svgLayer"):
                continue
            h = l["extents"][0]["height"][0] if l.get("extents") else i
            under = any(w in l["name"].lower() for w in ("under", "tunnel", "bunker", "garage", "technical"))
            rows.append((i + 1, l["name"], h if cfg.get("layerLabel") else (-1000 if under else i + 1)))
        if len(rows) == 1:
            return []
        rows.sort(key=lambda r: -r[2])
        return [{"index": i, "name": i18n.floor_name(n, self.s["lang"])} for i, n, _ in rows]

    @Slot(int)
    def setFloor(self, i):
        if i != self._floor:
            self._floor = i
            self._load_image()
            self.markersChanged.emit()

    def _extract_rows(self) -> list[dict]:
        if not self._map:
            return []
        seen, rows = set(), []
        for e in self._map["extracts"]:
            key = e["name"]["en"]
            if e["faction"] in (self.s["side"], "all") and key not in seen \
                    and (self._visible_extracts is None or key in self._visible_extracts):
                seen.add(key)
                rows.append(e)
        return sorted(rows, key=lambda e: self._n(e["name"]))

    @Property("QVariantList", notify=markersChanged)
    def markers(self):
        if not self._map:
            return []
        m, on, out = self._map, self.s["layers"], []

        def add(kind, pos, title, sub="", key=""):
            x, y = self._px(pos)
            out.append({"kind": kind, "x": x, "y": y, "title": title, "sub": sub, "key": key,
                        "dim": mapimage.floor_of(m["cfg"], pos) != self._floor and kind == "lock"})
        if on["labels"]:
            for l in m["labels"]:
                add("label", l["pos"], l["text"])
        if on["locks"]:
            for l in m["locks"]:
                add("lock", l["pos"], self._n(l["name"]))
        if on["bosses"]:
            for b in m["bosses"]:
                for p in b["spots"]:
                    add("boss", p, self._n(b["name"]), f"{round(b['chance'] * 100)} %")
        if on["transits"]:
            for tr in m["transits"]:
                add("transit", tr["pos"], self._n(tr["name"]), tr["note"])
        if on["extracts"]:
            for e in self._extract_rows():
                add("extract", e["pos"], self._n(e["name"]), e["note"], e["name"]["en"])
        return out

    @Property("QVariantMap", notify=mapChanged)
    def mapInfo(self):
        m = self._map
        if not m:
            return {}
        return {"duration": m["duration"] or 0, "players": m["players"], "description": self._n(m["description"]).strip(),
                "access": [self._n(a) for a in m["access"]], "notes": m["notes"], "wiki": m["wiki"],
                "bosses": [{"name": self._n(b["name"]), "chance": round(b["chance"] * 100)} for b in m["bosses"]],
                "unplaced": m["unplaced"], "credit": (m["cfg"].get("author") or "") if m["cfg"].get("sketch") else ""}

    # ---------- Spawn und Extract ----------
    def _spawn_rows(self) -> list[dict]:
        return [s for s in self._map["spawns"] if s["side"] == self.s["side"]] if self._map else []

    @Property("QVariantList", notify=spawnChanged)
    def spawns(self):
        return [dict(zip("xy", self._px(s["pos"]))) for s in self._spawn_rows()]

    def _start(self) -> dict | None:
        if self._custom_start:
            return self._custom_start
        rows = self._spawn_rows()
        return rows[self._spawn]["pos"] if 0 <= self._spawn < len(rows) else None

    @Property("QVariantMap", notify=spawnChanged)
    def spawn(self):
        pos = self._start()
        if not pos:
            return {}
        x, y = self._px(pos)
        marks = [(route_planner.dist((l["pos"]["x"], l["pos"]["z"]), (pos["x"], pos["z"])), l["text"]) for l in self._map["labels"]]
        marks += [(route_planner.dist((e["pos"]["x"], e["pos"]["z"]), (pos["x"], pos["z"])), self._n(e["name"])) for e in self._map["extracts"]]
        return {"x": x, "y": y, "name": f"{self._t('near')} {min(marks)[1]}" if marks else "Spawn"}

    @Slot(int)
    def pickSpawn(self, i):
        self._spawn, self._custom_start = i, None
        self._set_mode("")
        self.spawnChanged.emit()
        if getattr(self, "_want_plan", False):   # die Route war schon gewünscht, nur der Start fehlte
            self._want_plan = False
            self.planRoute()
        else:
            self._stale_route()

    @Slot(str)
    def setMode(self, m):
        if m == "spawn" and self._map:
            self._end_raid()
            self._spawn, self._custom_start, self._route = -1, None, {}
            self.spawnChanged.emit()
            self.routeChanged.emit()
        self._set_mode(m)

    def _set_mode(self, m, target=""):
        self._mode, self._pin_target = m, target
        self.modeChanged.emit()

    mode = Property(str, lambda s: s._mode, notify=modeChanged)

    @Property("QVariantList", notify=extractChanged)
    def extracts(self):
        return [{"key": e["name"]["en"], "name": self._n(e["name"]), "note": e["note"]} for e in self._extract_rows()]

    @Property(str, notify=extractChanged)
    def extractKey(self):
        return self._extract

    @Property(str, notify=extractChanged)
    def extractName(self):
        if self._extract in ("", "auto"):
            return self._t("autoExtract" if self._extract else "noExtract")
        return next((self._n(e["name"]) for e in self._extract_rows() if e["name"]["en"] == self._extract), self._extract)

    @Slot(str)
    def setExtract(self, k):
        self._extract = k
        self.extractChanged.emit()
        self._stale_route()

    # ---------- Extract-Erkennung (OCR) ----------
    scanText = Property(str, lambda s: s._scan_text, notify=scanChanged)
    scanActive = Property(bool, lambda s: s._visible_extracts is not None, notify=scanChanged)

    def _hotkey_scan(self):
        if self._map:
            self.scanExtracts()

    @Slot()
    def scanExtracts(self):
        if not self._map or self._scan_text == self._t("detecting"):
            return
        self._scan_text = self._t("detecting")
        self.scanChanged.emit()
        m = self._map
        keep, self._visible_extracts = self._visible_extracts, None
        names = {n: e["name"]["en"] for e in self._extract_rows() for n in (e["name"]["en"], e["name"]["de"])}
        self._visible_extracts = keep

        def ok(text):
            if self._map is not m:
                return
            hits = {names[n] for n in extract_scan.match_extract_names(text, list(names))}
            if hits:
                self._visible_extracts = hits
                self._scan_text = f"{len(hits)} {self._t('detected')}"
                if self._extract not in ("", "auto") and self._extract not in hits:
                    self._extract = "auto"
            else:
                self._scan_text = self._t("detectNone")
            self._scan_done()

        def bad(_msg):
            self._scan_text = self._t("detectFail")
            self.scanChanged.emit()
        self._run(lambda: extract_scan.ocr_extract_panel(), ok, bad, "cpu")

    def _scan_done(self):
        self.scanChanged.emit()
        self.extractChanged.emit()
        self.markersChanged.emit()
        if self._route:
            self.planRoute()

    @Slot()
    def resetScan(self):
        self._visible_extracts, self._scan_text = None, ""
        self._scan_done()

    # ---------- Quests ----------
    questModel = Property(QObject, lambda s: s._quest_model, constant=True)
    storyModel = Property(QObject, lambda s: s._story_model, constant=True)
    selectedCount = Property(int, lambda s: len(s._sel), notify=questsChanged)
    canPlan = Property(bool, lambda s: bool(s._sel or s._sroute - s._sdone or (s.s["squadRoute"] and any(m["quests"] or m["story"] for m in s._mates))),
                       notify=routeChanged)

    def _faction_ok(self, q):
        return not q["faction"] or q["faction"] == self.s["faction"]

    def _lists(self):
        self._quests()
        self._story()
        self._items()

    def _is_available(self, q):
        return q["id"] not in self._done and self._faction_ok(q) and (
            q["id"] in self._active or (q["level"] <= self.s["level"] and all(r in self._done for r in q["requires"] if r in self._tasks)))

    def _quests(self):
        mid = self._map["id"] if self._map else ""
        new, mates = set(self.s["newQuests"]), self._mate_names("quests")
        hidden, words, rows = set(self.s["hiddenTraders"]), self._query.lower().split(), []
        for q in self.d["tasks"]:
            chosen = q["id"] in self._sel
            if self._selected_only and not chosen:
                continue
            if mid and mid not in q["maps"] and not (self._selected_only and chosen):
                continue
            if not self._faction_ok(q) or q["trader"] in hidden or (self.s["kappaOnly"] and not q["kappa"]):
                continue
            if q["id"] in self._done and not self.s["showDone"]:
                continue
            if self.s["availableOnly"] and not chosen and not self._is_available(q):
                continue
            hay = f"{q['name']['en']} {q['name']['alt']} {q['trader']}".lower()
            if not all(w in hay for w in words):
                continue
            here = [o for o in q["objectives"] if mid in o["maps"]]
            rows.append({"id": q["id"], "name": self._n(q["name"]), "trader": q["trader"],
                         "color": TRADER_COLORS.get(q["trader"], "#7d7f86"), "level": q["level"], "kappa": q["kappa"],
                         "selected": chosen, "done": q["id"] in self._done, "active": q["id"] in self._active,
                         "isNew": q["id"] in new, "doneBy": ", ".join(self._done_by(q["id"])), "mates": ", ".join(mates.get(q["id"], [])), "faction": q["faction"],
                         "placed": any(self._spots(o, mid) for o in here) if mid else False})
        rows.sort(key=lambda r: (not r["active"], r["name"].lower()))
        self._quest_model.set_rows(rows)
        self.questsChanged.emit()

    @Property("QVariantList", notify=questsChanged)
    def traders(self):
        hidden = set(self.s["hiddenTraders"])
        return [{"name": n, "on": n not in hidden, "color": TRADER_COLORS.get(n, "#7d7f86")}
                for n in sorted({q["trader"] for q in self.d["tasks"]})]

    @Slot(str)
    def toggleTrader(self, n):
        h = set(self.s["hiddenTraders"])
        self.s["hiddenTraders"] = sorted(h ^ {n})
        self._touch()
        self._quests()

    @Slot(bool)
    def allTraders(self, on):
        self.s["hiddenTraders"] = [] if on else sorted({q["trader"] for q in self.d["tasks"]})
        self._touch()
        self._quests()

    @Slot(str)
    def setQuery(self, q):
        self._query = q
        self._quests()

    @Slot(str)
    def toggleQuest(self, i):
        self._sel ^= {i}
        self._touch()
        self._quests()
        self._stale_route()
        self._redetail()

    @Slot(str)
    def toggleQuestDone(self, i):
        self._done ^= {i}
        if i in self._done:
            self._sel.discard(i)
            self._active.discard(i)
        self._touch()
        self._lists()
        self.dataChanged.emit()
        self._stale_route()
        self._redetail()

    @Slot()
    def clearQuests(self):
        self._sel.clear()
        self._touch()
        self._quests()
        self._stale_route()
        self._redetail()

    # ---------- Story ----------
    def _ending_ok(self, o):
        return not o["endings"] or self.s["ending"] in o["endings"]

    def _chapter_objs(self, c):
        return [o for o in c["objectives"] if self._ending_ok(o)]

    @Property("QVariantList", notify=storyChanged)
    def chapters(self):
        mid, out = self._map["id"] if self._map else "", []
        for c in self.d["story"]:
            objs = [o for o in self._chapter_objs(c) if not o["optional"]]
            out.append({"id": c["id"], "title": c["title"], "main": c["main"], "total": len(objs),
                        "done": sum(o["id"] in self._sdone for o in objs),
                        "here": sum(mid in o["maps"] and o["id"] not in self._sdone for o in self._chapter_objs(c)) if mid else 0})
        return out

    @Property("QVariantMap", notify=storyChanged)
    def chapter(self):
        c = next((c for c in self.d["story"] if c["id"] == self._chapter), None)
        if not c:
            return {}
        return {"id": c["id"], "title": c["title"], "start": c["start"], "wiki": c["wiki"],
                "startImages": bool(c["startImages"]), "hasEndings": any(o["endings"] for o in c["objectives"])}

    storyMapOnly = Property(bool, lambda s: s._story_map_only, notify=storyChanged)
    storyRouteCount = Property(int, lambda s: len([1 for i in s._sroute if i in s._objs and i not in s._sdone]), notify=storyChanged)

    @Slot(str)
    def openChapter(self, i):
        self._chapter = i
        self._story()

    @Slot()
    def toggleStoryMapOnly(self):
        self._story_map_only = not self._story_map_only
        self._story()

    def _story(self):
        c = next((c for c in self.d["story"] if c["id"] == self._chapter), None)
        mid, rows, last = self._map["id"] if self._map else "", [], None
        for o in self._chapter_objs(c) if c else []:
            if self._story_map_only and mid and mid not in o["maps"]:
                continue
            head = " · ".join(x for x in (self._n(o["branch"]), self._n(o["group"])) if x)
            rows.append({"id": o["id"], "text": self._n(o["text"]), "depth": o["depth"], "optional": o["optional"],
                         "head": head if head != last else "", "done": o["id"] in self._sdone,
                         "inRoute": o["id"] in self._sroute, "maps": [self._mapname(m) for m in o["maps"]],
                         "here": mid in o["maps"], "placed": bool(mid and self._spots(o, mid))})
            last = head
        self._story_model.set_rows(rows)
        self.storyChanged.emit()

    @Slot(str)
    def toggleStoryDone(self, i):
        self._sdone ^= {i}
        if i in self._sdone:
            self._sroute.discard(i)
        self._touch()
        self._story()
        self._stale_route()
        self._redetail()

    @Slot(str)
    def toggleStoryRoute(self, i):
        self._sroute ^= {i}
        self._touch()
        self._story()
        self._stale_route()
        self._redetail()

    # ---------- Orte ----------
    def _spots(self, o: dict, mid: str) -> list[dict]:
        pin = self.s["pins"].get(o["id"], {}).get(mid)
        if pin:
            return [pin]
        if o.get("exit") and mid in self._maps:
            e = next((e for e in self._maps[mid]["extracts"] if o["exit"] in (e["name"]["en"], e["key"])), None)
            if e:
                return [e["pos"]]
        return o["spots"].get(mid, [])

    @Slot(str)
    def startPin(self, oid):
        if self._map:
            self._set_mode("pin", oid)

    @Slot(str)
    def removePin(self, oid):
        pins = {k: dict(v) for k, v in self.s["pins"].items()}
        if self._map and oid in pins:
            pins[oid].pop(self._map["id"], None)
            self.s["pins"] = {k: v for k, v in pins.items() if v}
            self._pins_changed()

    @Slot(float, float)
    def mapClicked(self, x, y):
        if self._mode != "pin" or not self._map:
            return
        wx, wz = mapimage.from_px(self._map["cfg"], self._geo, x, y)
        pins = {k: dict(v) for k, v in self.s["pins"].items()}
        pins.setdefault(self._pin_target, {})[self._map["id"]] = {"x": wx, "y": None, "z": wz, "floor": self._floor}
        self.s["pins"] = pins
        if self._pin_target in self._objs:
            self._sroute.add(self._pin_target)
        self._set_mode("")
        self._pins_changed()

    def _pins_changed(self):
        self._touch()
        self._lists()
        self._stale_route()
        self._redetail()

    # ---------- Route ----------
    def _stale_route(self):
        """Auswahl geändert: eine sichtbare Route sofort anpassen."""
        if self._route:
            self.planRoute()
        else:
            self.routeChanged.emit()
        self._squad_timer.isActive() and QTimer.singleShot(200, self._squad_sync)

    def _targets(self):
        """(Punkte, Ziele ohne Ort) für die aktuelle Karte."""
        mid, points, missing = self._map["id"], [], []
        chosen = [self._tasks[i] for i in sorted(self._sel) if i in self._tasks]
        by_quest: dict[str, set[str]] = {}
        added: dict[str, list[str]] = {}

        def add(o, title, kind, ref, after=(), who=""):
            if o["id"] in self._passed or o["id"] in self._skip:
                return
            if o["id"] in added:
                if who and who not in (w := added[o["id"]]):
                    w.append(who)
                return
            added[o["id"]] = names = [who] if who else ([self._t("here")] if self._mates else [])
            spots = self._spots(o, mid)
            text = self._n(o["text"])
            if not spots:
                missing.append({"id": o["id"], "text": text, "title": title, "kind": kind, "ref": ref, "who": names, "time": o.get("time", [])})
                return
            points.append(route_planner.Point(o["id"], [(p["x"], p["z"]) for p in spots], set(after),
                                              {"text": text, "title": title, "kind": kind, "ref": ref, "raw": spots,
                                               "optional": o["optional"], "who": names, "time": o.get("time", [])}))
            by_quest.setdefault(ref, set()).add(o["id"])

        mates = [m for m in self._mates if self.s["squadRoute"] and m["map"] in ("", mid)]
        for q, who in [(q, "") for q in chosen] + [(self._tasks[i], m["name"]) for m in mates for i in m["quests"] if i in self._tasks]:
            found: set[str] = set()
            for o in q["objectives"]:
                if mid not in o["maps"]:
                    continue
                last = o["type"] == "extract" and o["exit"]
                if o["type"] == "extract" and not o["exit"]:
                    continue  # „Überlebe und entkomme" ist kein eigener Wegpunkt
                after = set(by_quest.get(q["id"], ())) if last else set(found) if o["type"] == "plantQuestItem" else set()
                add(o, self._n(q["name"]), "quest", q["id"], after, who)
                if o["type"] == "findQuestItem":
                    found.add(o["id"])
        for c in self.d["story"]:
            prev: set[str] = set()
            for o in self._story_order(c["objectives"]):
                if o["id"] in self._sroute and o["id"] not in self._sdone and mid in {*o["maps"], *self.s["pins"].get(o["id"], {})}:
                    add(o, c["title"], "story", c["id"], prev)
                    prev = {o["id"]} if self._spots(o, mid) else prev  # Story-Schritte bauen aufeinander auf
            for m in mates:
                for o in c["objectives"]:
                    if o["id"] in m["story"] and mid in o["maps"]:
                        add(o, c["title"], "story", c["id"], (), m["name"])
        for p in points:  # Folgequest erst nach der Voraussetzung
            for r in (self._tasks[p.data["ref"]]["requires"] if p.data["kind"] == "quest" else []):
                p.after |= by_quest.get(r, set())
        return points, missing

    @staticmethod
    def _story_order(objs):
        """Unterziele (z. B. „Schlüsselkarte besorgen") vor ihr Hauptziel ziehen."""
        out, i = [], 0
        while i < len(objs):
            j = i + 1
            while j < len(objs) and objs[j]["depth"] > objs[i]["depth"]:
                j += 1
            out += Backend._story_order(objs[i + 1:j]) + [objs[i]]
            i = j
        return out

    @Slot()
    def planRoute(self):
        if not self._map:
            return
        start = self._start()
        if not start:
            self._route = {}
            self.routeChanged.emit()
            self._want_plan = True
            self._set_mode("spawn")
            self.toast.emit(self._t("needSpawn"))
            return
        done = self._route.get("steps", [])[:self._raid_index] if self._raid_index > 0 else []
        if done and not self._live:  # mitten im Raid: ab dem zuletzt erledigten Stopp weiterplanen
            start = {"x": done[-1]["wx"], "z": done[-1]["wz"]}
        elif self._raid_index >= 0 and self._live:
            start = self._live
        points, missing = self._targets()
        if not points and not missing:
            had, self._route = bool(self._route), {}
            self.routeChanged.emit()
            if not had:
                self.toast.emit(self._t("needTargets"))
            return
        ex = self._extract_rows()
        ends = [] if not self._extract else ex if self._extract == "auto" else [e for e in ex if e["name"]["en"] == self._extract]
        m = self._map
        self._plan_no = no = getattr(self, "_plan_no", 0) + 1

        def ok(r: route_planner.Route):
            if no != self._plan_no or self._map is not m:
                return
            self._show_route(r, start, ends, missing)
        self._run(lambda: route_planner.plan((start["x"], start["z"]), points, [(e["pos"]["x"], e["pos"]["z"]) for e in ends]),
                  ok, self.toast.emit, "cpu")

    def _show_route(self, r, start, ends, missing):
        cfg, floors = self._map["cfg"], {f["index"]: f["name"] for f in self.floors}
        steps, line = [], [self._px(start)]
        for i, s in enumerate(r.steps, 1):
            raw = s.point.data["raw"][s.spot]
            x, y = self._px(raw)
            fl = raw.get("floor", mapimage.floor_of(cfg, raw))
            line.append((x, y))
            steps.append({"id": s.point.id, "nr": i, "x": x, "y": y, "text": s.point.data["text"], "title": s.point.data["title"],
                          "who": ", ".join(s.point.data["who"]), "wx": raw["x"], "wy": raw.get("y"), "wz": raw["z"],
                          "doneBy": ", ".join(self._done_by(s.point.data["ref"])) if s.point.data["kind"] == "quest" else "",
                          "kind": s.point.data["kind"], "ref": s.point.data["ref"], "dist": round(s.distance),
                          "floor": fl, "floorName": floors.get(fl, "") if fl else "", "time": s.point.data["time"], "optional": s.point.data["optional"]})
        end = {}
        if r.end >= 0 and steps:
            e = ends[r.end]
            x, y = self._px(e["pos"])
            line.append((x, y))
            end = {"x": x, "y": y, "name": self._n(e["name"]), "note": e["note"], "dist": round(r.end_distance),
                   "wx": e["pos"]["x"], "wy": e["pos"].get("y"), "wz": e["pos"]["z"]}
        self._route = {"steps": steps, "end": end, "total": round(r.total), "missing": missing,
                       "line": [{"x": x, "y": y} for x, y in line] if steps else [],
                       "unreachable": [{"id": p.id, "text": p.data["text"], "title": p.data["title"]} for p in r.unreachable]}
        self.routeChanged.emit()
        if self._raid_index >= 0:
            if steps:
                self._raid_index = 0  # erledigte Stopps sind in der neuen Route nicht mehr enthalten
                self.raidChanged.emit()
            else:
                self._end_raid()
        if not steps:
            self.toast.emit(self._t("nothingPlaced"))

    route = Property("QVariantMap", lambda s: s._route, notify=routeChanged)

    @Slot()
    def endRoute(self):
        self._end_raid()
        self._route = {}
        self.routeChanged.emit()

    @Property("QVariantMap", notify=routeChanged)
    def loadout(self):
        """Schlüssel und Gegenstände für die ausgewählten Quests (Schlüssel nur für die aktuelle Karte)."""
        mid = self._map["id"] if self._map else ""
        keys, bring, hand = {}, {}, {}
        for i in sorted(self._sel):
            q = self._tasks.get(i)
            if not q or (mid and mid not in q["maps"]):
                continue
            for k in q["keys"]:
                if k["map"] == mid:
                    keys.setdefault(self._n(k["name"]), set()).add(self._n(q["name"]))
            for it in q["items"]:
                e = (bring if it["bring"] else hand).setdefault(self._n(it["name"]), {"count": 0, "fir": False, "for": set()})
                e["count"] += it["count"]
                e["fir"] |= it["fir"]
                e["for"].add(self._n(q["name"]))

        packed = set(self.s["packed"])

        def rows(d):
            return [{"name": n, "packed": n in packed, "count": e["count"], "fir": e["fir"], "for": ", ".join(sorted(e["for"]))} for n, e in sorted(d.items())]
        return {"keys": [{"name": n, "packed": n in packed, "count": 1, "fir": False, "for": ", ".join(sorted(v))} for n, v in sorted(keys.items())],
                "bring": rows(bring), "hand": rows(hand)}

    # ---------- Verbindung zum Spiel ----------
    def _start_watch(self):
        docs = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation) or Path.home())

        def emit(kind, *a):
            self._call.emit(lambda: self._on_game(kind, *a))
        self._watch = gamewatch.GameWatch(docs, self.s["logDir"], emit, self.s["logOff"], self._known)
        self._watch.start()

    def _on_game(self, kind, value):
        if kind == "found":
            self._sources = value
            self.liveChanged.emit()
            self._sort_modes()
        elif kind == "source":
            self._source = value
            if self._session_new and self.s["autoMode"] and self.s["mode"] == "spt" and not next((d["spt"] for d in self._sources if d["path"] == value), True):
                self.setGameMode(self.s["liveMode"])  # zurück zum Live-Spiel; PvP/PvE folgt aus dem Log
            self.liveChanged.emit()
        elif kind == "session":
            self._session_new = value != self._known and self._known != ""
            self._known = self.s["lastSession"] = value
            self._save_timer.start()
        elif kind == "logmode":
            self._log_mode = value
        elif kind == "mode":
            self._log_mode = value
            if self.s["autoMode"]:
                self.setGameMode(value)
        elif kind == "map":
            mid = self.d.get("presets", {}).get(value)
            if self.s["autoMap"] and mid in self._maps and (not self._map or self._map["id"] != mid):
                self.selectMap(mid)
                self.toast.emit(f"{self._maps[mid]['name']} · {self._t('raidOn')}")
        elif kind == "raid":
            self._game_raid(value)
        elif kind == "quest":
            self._game_quest(*value)
        elif kind == "shot":
            self._game_shot(value)

    def _game_raid(self, on):
        if on and self._map:
            self._raid_end = time.monotonic() + (self._map["duration"] or 0) * 60
            if self._route.get("steps") and self._raid_index < 0:
                self.startRaid()
        elif not on:
            self._end_raid()
            self._raid_end, self._live = 0.0, None
            self.liveChanged.emit()

    def _game_quest(self, qid, state):
        q = self._tasks.get(qid)
        if not q or not self.s["autoQuest"]:
            return
        if self._log_mode and self._log_mode != self.s["mode"]:
            self._note_quest(self._log_mode, qid, state)  # gehört zum gespielten, nicht zum angezeigten Modus
            return
        if state == "started" and qid not in self._active and qid not in self._done:
            self._active.add(qid)
            self.toast.emit(f"{self._t('questNew')}: {self._n(q['name'])}")
        elif state == "done" and qid not in self._done:
            self._mark_done(qid)
            self.toast.emit(f"{self._t('questDone')}: {self._n(q['name'])}")
        elif state == "failed":
            self._active.discard(qid)
        else:
            return
        self._progress_changed()

    def _note_quest(self, mode, qid, state):
        """Quest-Meldung in den Fortschritt eines gerade nicht angezeigten Modus eintragen."""
        box = self.s["stash"].setdefault(mode, {k: json.loads(json.dumps(DEFAULTS[k])) for k in PER_MODE})
        done, active = set(box["done"]), set(box["active"])
        if state == "done":
            done.add(qid)
        if state == "started" and qid not in done:
            active.add(qid)
        elif state in ("done", "failed"):
            active.discard(qid)
        box["done"], box["active"] = sorted(done), sorted(active)
        self._save_timer.start()

    def _mark_done(self, qid):
        """Erledigt: alle Vorgänger müssen es im Spiel ebenfalls sein."""
        todo = [qid]
        while todo:
            i = todo.pop()
            if i in self._tasks and i not in self._done:
                self._done.add(i)
                self._sel.discard(i)
                self._active.discard(i)
                todo += self._tasks[i]["requires"]

    def _progress_changed(self):
        self._touch()
        self._lists()
        self.dataChanged.emit()
        self._stale_route()
        self._redetail()

    def _game_shot(self, shot):
        if not self._map:
            return
        x, y = self._px(shot)
        if not (-200 <= x <= self._geo["w"] + 200 and -200 <= y <= self._geo["h"] + 200):
            return  # passt nicht zur geöffneten Karte
        self._live = {**shot, "at": time.monotonic()}
        fl = mapimage.floor_of(self._map["cfg"], shot)
        if fl != self._floor and any(f["index"] == fl for f in self.floors):
            self.setFloor(fl)
        if not self._start():
            self._custom_start = {k: shot[k] for k in "xyz"}
            self._set_mode("")
            self.spawnChanged.emit()
        self.liveChanged.emit()
        self.raidChanged.emit()
        self.focusOn.emit(x, y)
        self._squad_sync()

    def _heading(self, pos) -> float:
        """Blickrichtung als Drehung auf dem Bildschirm (0 = oben, im Uhrzeigersinn)."""
        a = math.radians(pos["yaw"])
        (x0, y0), (x1, y1) = self._px(pos), self._px({"x": pos["x"] + math.sin(a) * 10, "z": pos["z"] + math.cos(a) * 10})
        return math.degrees(math.atan2(x1 - x0, y0 - y1)) % 360

    def _bearing(self, x, z) -> tuple[int, float]:
        dx, dz = x - self._live["x"], z - self._live["z"]
        turn = (math.degrees(math.atan2(dx, dz)) - self._live["yaw"] + 180) % 360 - 180
        return round(math.hypot(dx, dz)), turn

    @Property("QVariantMap", notify=liveChanged)
    def live(self):
        if not self._live or not self._map:
            return {}
        x, y = self._px(self._live)
        return {"x": x, "y": y, "angle": self._heading(self._live)}

    logsFound = Property(int, lambda s: sum(d["on"] for d in s._sources), notify=liveChanged)

    @Property("QVariantList", notify=liveChanged)
    def gameSources(self):
        """Gefundene Installationen; „now" ist die zuletzt gespielte und damit ausgewertete."""
        return [{**d, "now": d["on"] and d["path"] == self._source} for d in self._sources]

    def _restart_watch(self):
        if self._watch:
            self._watch.stop()
        self._source, self._known = "", "-"  # Auswahl geändert: neu erkennen
        self._setting()
        self._start_watch()

    @Slot(str)
    def toggleSource(self, path):
        self.s["logOff"] = sorted(set(self.s["logOff"]) ^ {path})
        self._restart_watch()

    @Slot()
    def pickSource(self):
        import sys
        owner = 0
        if sys.platform == "win32":
            import ctypes
            owner = ctypes.windll.user32.GetForegroundWindow()

        def ok(path):
            if not path:
                return
            if not gamewatch.find_log_dirs(path, []) or Path(path) not in {p for d in gamewatch.find_log_dirs(path, []) for p in (d, *d.parents)}:
                self.toast.emit(self._t("sourceNone"))
                return
            self.s["logDir"] = path
            self._restart_watch()
        self._run(lambda: gamewatch.pick_folder(self._t("sourcePick"), owner), ok, lambda _m: self.toast.emit(self._t("sourceNone")), "net")

    def _market(self) -> str:
        return self.s["mode"] if self.s["mode"] in ("pve", "season") else "pvp"

    @Property(str, notify=settingsChanged)
    def modeName(self):
        return MODE_NAMES[self.s["mode"]]

    @Slot()
    def replanFromHere(self):
        if self._live:
            self._custom_start = {k: self._live[k] for k in "xyz"}
            if self._raid_index >= 0:
                self._raid_index = 0
            self.spawnChanged.emit()
            self.planRoute()

    @Slot(bool)
    def importLogs(self, before_wipe=False):
        dirs = list(self._watch.dirs) if self._watch else []

        def ok(hist):
            n = self._take_history(hist)
            self._progress_changed()
            self.toast.emit(f"{n} {self._t('imported')}" if n else self._t("importNone"))
        self._run(lambda: gamewatch.history(dirs, (0, 0) if before_wipe else (1, 0), (self.d.get("season") or {}).get("start", 0)), ok, lambda m: self.toast.emit(m))

    def _take_history(self, hist: dict) -> int:
        """Quest-Stände aus den Logs je Modus eintragen; liefert die Zahl der neuen Einträge."""
        n, known = 0, {t["id"] for t in self._all_tasks}
        for mode, states in hist.items():
            for qid, state in states.items():
                if qid not in known:
                    continue
                if mode != self.s["mode"]:
                    box = self.s["stash"].setdefault(mode, {k: json.loads(json.dumps(DEFAULTS[k])) for k in PER_MODE})
                    key = {"done": "done", "started": "active"}.get(state)
                    if key and qid not in box[key] and qid not in box["done"]:
                        box[key] = [*box[key], qid]
                        n += 1
                elif state == "done" and qid not in self._done:
                    before = len(self._done)
                    self._mark_done(qid)
                    n += len(self._done) - before
                elif state == "started" and qid not in self._done | self._active:
                    self._active.add(qid)
                    n += 1
        return n

    # ---------- Fortschritt und Raid-Plan ----------
    @Property("QVariantMap", notify=dataChanged)
    def progressInfo(self):
        qs = [q for q in self.d["tasks"] if self._faction_ok(q)]
        story = [o for _, o in self._objs.values() if self._ending_ok(o) and not o["optional"]]

        def part(rows, done):
            return {"done": sum(r["id"] in done for r in rows), "total": len(rows)}
        return {"kappa": part([q for q in qs if q["kappa"]], self._done), "quests": part(qs, self._done),
                "story": part(story, self._sdone), "available": sum(self._is_available(q) for q in qs), "active": len(self._active)}

    def _plan_source(self):
        qs = [self._tasks[i] for i in sorted(self._sel) if i in self._tasks]
        story = [(c, o) for i in sorted(self._sroute) if i in self._objs and i not in self._sdone for c, o in [self._objs[i]]]
        if qs or story:
            return "planFrom", qs, story
        qs = [self._tasks[i] for i in sorted(self._active) if i in self._tasks]
        return ("planActive", qs, []) if qs else ("planOpen", [q for q in self.d["tasks"] if self._is_available(q)], [])

    @Property("QVariantMap", notify=dataChanged)
    def raidPlan(self):
        """Mehrere Raids: jeweils die Karte mit den meisten noch offenen Zielen."""
        source, qs, story = self._plan_source()
        todo = {}
        for q in qs:
            for o in q["objectives"]:
                maps = [m for m in o["maps"] if m in self._maps]
                if 0 < len(maps) <= 4 and not (o["type"] == "extract" and not o["exit"]):
                    todo[o["id"]] = (maps, self._n(q["name"]), q["id"])
        for c, o in story:
            if 0 < len(o["maps"]) <= 4:
                todo[o["id"]] = (o["maps"], c["title"], "")
        raids, total = [], len(todo)
        while todo and len(raids) < 5:
            count = {}
            for maps, *_ in todo.values():
                for m in maps:
                    count[m] = count.get(m, 0) + 1
            best = max(sorted(count), key=count.get)
            hit = {k: v for k, v in todo.items() if best in v[0]}
            raids.append({"map": best, "name": self._mapname(best), "count": len(hit), "titles": ", ".join(sorted({v[1] for v in hit.values()})),
                          "quests": sorted({v[2] for v in hit.values() if v[2]})})
            for k in hit:
                del todo[k]
        return {"source": self._t(source), "raids": raids, "covered": total - len(todo), "total": total}

    @Slot(str, "QVariantList")
    def openRaid(self, mid, quests):
        if not self._sel and not self._sroute:
            self._sel |= {q for q in quests if q in self._tasks}
            self._touch()
        self.selectMap(mid)

    # ---------- Items und Versteck ----------
    itemModel = Property(QObject, lambda s: s._item_model, constant=True)

    def _needs(self, everything: bool) -> dict[str, dict]:
        """Offener Bedarf je Item: für jetzt machbare oder für alle restlichen Quests und Ausbaustufen."""
        items, lvl = self.d.get("items", {}), self.s["hideout"]
        need: dict[str, dict] = {}

        def add(i, count, fir, why):
            if i in items:
                e = need.setdefault(i, {"need": 0, "fir": 0, "for": []})
                e["need"] += count
                e["fir"] += count if fir else 0
                e["for"].append(why)
        for q in self.d["tasks"]:
            if q["id"] not in self._done and self._faction_ok(q) and (everything or self._is_available(q)):
                for it in q["items"]:
                    add(it["id"], it["count"], it["fir"], self._n(q["name"]))
        for st in self.d.get("hideout", []):
            cur = lvl.get(st["id"], 0)
            for n, reqs in enumerate(st["levels"][cur:None if everything else cur + 1], cur + 1):
                for r in reqs:
                    add(r["id"], r["count"], r["fir"], f"{self._n(st['name'])} {n}")
        return need

    def _items(self):
        items = self.d.get("items", {})
        words, rows, value = self._item_query.lower().split(), [], 0
        for i, e in self._needs(self._items_all).items():
            it, have = items[i], self.s["have"].get(i, 0)
            missing, price = max(0, e["need"] - have), it[self._market()]
            value += missing * price
            name = self._n(it["name"])
            if (self._items_fir and not e["fir"]) or not all(w in f"{it['name']['en']} {it['name']['de']}".lower() for w in words):
                continue
            rows.append({"id": i, "name": name, "icon": self._icon_url(i), "need": e["need"], "fir": e["fir"], "have": have,
                         "price": self._money(price), "slot": self._money(price // max(1, it["slots"])), "for": ", ".join(dict.fromkeys(e["for"])),
                         "ok": missing == 0})
        rows.sort(key=lambda r: (r["ok"], r["name"].lower()))
        self._item_model.set_rows(rows)
        self._item_value = self._money(value)
        self.itemsChanged.emit()

    @staticmethod
    def _money(n) -> str:
        return f"{n / 1e6:.1f} Mio ₽".replace(".", ",") if n >= 1e6 else f"{n:,} ₽".replace(",", ".") if n else "–"

    def _icon_url(self, i) -> str:
        if i not in self._icons and (p := data_fetch.item_icon_path(i)).exists():
            self._icons[i] = QUrl.fromLocalFile(str(p)).toString()
        return self._icons.get(i, "")

    @Slot()
    def loadIcons(self):
        """Fehlende Item-Bilder im Hintergrund holen und die Zeilen nachtragen."""
        self._load_icons(self._item_model)

    def _load_icons(self, model):
        for r in model.rows:
            i = r["id"]
            if r["icon"] or i in self._icon_jobs:
                continue
            self._icon_jobs.add(i)

            def ok(_p, i=i):
                self._icon_jobs.discard(i)
                model.set_rows([{**x, "icon": self._icon_url(i)} if x["id"] == i else x for x in model.rows])
            self._run(lambda i=i: data_fetch.item_icon(i), ok, lambda _m, i=i: self._icon_jobs.discard(i), "icon")

    itemValue = Property(str, lambda s: getattr(s, "_item_value", "–"), notify=itemsChanged)
    itemsAll = Property(bool, lambda s: s._items_all, notify=itemsChanged)
    itemsFir = Property(bool, lambda s: s._items_fir, notify=itemsChanged)

    @Slot(str)
    def setItemQuery(self, q):
        self._item_query = q
        self._items()

    @Slot(bool)
    def setItemsAll(self, v):
        self._items_all = v
        self._items()

    @Slot()
    def toggleItemsFir(self):
        self._items_fir = not self._items_fir
        self._items()

    @Slot(str, int)
    def addItem(self, i, d):
        have = dict(self.s["have"])
        have[i] = max(0, have.get(i, 0) + d)
        if not have[i]:
            del have[i]
        self.s["have"] = have
        self._touch()
        self._items()

    @Property("QVariantList", notify=itemsChanged)
    def stations(self):
        return [{"id": s["id"], "name": self._n(s["name"]), "level": self.s["hideout"].get(s["id"], 0), "max": len(s["levels"])}
                for s in sorted(self.d.get("hideout", []), key=lambda s: self._n(s["name"]))]

    @Slot(str, int)
    def setStation(self, i, lv):
        st = next((s for s in self.d["hideout"] if s["id"] == i), None)
        if st:
            self.s["hideout"] = {**self.s["hideout"], i: max(0, min(len(st["levels"]), lv))}
            self._touch()
            self._items()

    # ---------- Squad ----------
    def _done_by(self, qid) -> list[str]:
        """Freunde im Squad, die diese Quest schon erledigt haben."""
        return [m["name"] for m in self._mates if qid[-10:] in m.get("done", ())]

    def _mate_names(self, field) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for m in self._mates:
            for i in m[field]:
                out.setdefault(i, []).append(m["name"])
        return out

    @Property("QVariantMap", notify=squadChanged)
    def squadInfo(self):
        rows = []
        for k, m in enumerate(self._mates):
            r = {"id": m["id"], "name": m["name"], "map": self._mapname(m["map"]) if m["map"] in self._maps else "", "online": m["online"],
                 "count": len(m["quests"]) + len(m["story"]), "color": SQUAD_COLORS[k % 4], "x": None}
            if m["pos"] and self._map and m["map"] == self._map["id"] and m["online"] and m["pos"]["age"] < 900:
                x, y = self._px(m["pos"])
                r.update(x=x, y=y, angle=self._heading(m["pos"]))
            rows.append(r)
        return {"custom": not endpoints.SQUAD, "url": self.s["squadUrl"], "code": self.s["squadCode"], "name": self.s["squadName"], "members": rows, "error": self._t(self._squad_error) if self._squad_error else "",
                "route": self.s["squadRoute"], "pos": self.s["squadPos"]}

    @Slot(str)
    def setSquadName(self, n):
        self.s["squadName"] = n.strip()[:24]
        self._touch()
        self.squadChanged.emit()

    @Slot(str)
    def setSquadUrl(self, url):
        if not squad.use(url):
            return   # noch nicht fertig getippt
        self.s["squadUrl"] = url.strip().rstrip("/")
        self._touch()
        self.squadChanged.emit()

    @Slot(str)
    def joinSquad(self, code):
        code = squad.tidy_code(code) if code else squad.new_code()
        if not code:
            self.toast.emit(self._t("squadBad"))
            return
        self.leaveSquad()
        self.s["squadCode"], self.s["memberId"] = code, secrets.token_hex(16)
        self._touch()
        self._squad_timer.start()
        self._squad_sync()
        self.squadChanged.emit()

    @Slot()
    def leaveSquad(self):
        code, me = self.s["squadCode"], self.s["memberId"]
        self._squad_timer.stop()
        self.s["squadCode"], self._squad_error = "", ""
        if code:
            self._run(lambda: squad.leave(code, me), lambda _r: None)
            self._touch()
        self._set_mates([])

    @Slot()
    def copySquadCode(self):
        QGuiApplication.clipboard().setText(self.s["squadCode"])
        self.toast.emit(self._t("squadCopy"))

    def _squad_sync(self):
        code, me = self.s["squadCode"], self.s["memberId"]
        if not code or self._squad_busy:
            return
        self._squad_busy = True
        pos = None
        if self._live and self.s["squadPos"]:
            pos = {**{k: self._live[k] for k in ("x", "y", "z", "yaw")}, "age": round(time.monotonic() - self._live["at"])}
        state = {"name": self.s["squadName"] or "PMC", "map": self._map["id"] if self._map else "", "pos": pos,
                 "quests": sorted(self._sel)[:200], "story": sorted(i for i in self._sroute if i not in self._sdone)[:200],
                 "ping": self._own_ping(), **self._squad_state()}

        def ok(members):
            self._squad_busy = False
            if code == self.s["squadCode"]:
                self._squad_error = ""
                self._set_mates(members)

        def bad(key):
            self._squad_busy = False
            if code == self.s["squadCode"] and key != self._squad_error:
                self._squad_error = key if key.startswith("squad") else "squadOffline"
                self.squadChanged.emit()
        self._run(lambda: squad.sync(code, me, state), ok, bad)

    def _own_ping(self):
        return None

    def _squad_state(self) -> dict:
        return {}

    def _set_mates(self, members):
        def key(ms):
            return [(m["name"], m["map"], m["quests"], m["story"]) for m in ms]
        changed, self._mates = key(members) != key(self._mates), members
        self.squadChanged.emit()
        if changed:
            self._quests()
            if self.s["squadRoute"]:
                self._stale_route()

    # ---------- Raid-Modus ----------
    @Slot()
    def startRaid(self):
        if self._route.get("steps"):
            self._raid_index = 0
            if self._raid_end < time.monotonic():
                self._raid_end = time.monotonic() + (self._map["duration"] or 0) * 60
            self.closeDetail()
            self._raid_focus()

    def _raid_focus(self):
        self.raidChanged.emit()
        t = self.raid
        if t.get("x") is not None:
            if t["floor"] != self._floor and any(f["index"] == t["floor"] for f in self.floors):
                self.setFloor(t["floor"])
            self.focusOn.emit(t["x"], t["y"])

    @Slot(int)
    def raidStep(self, d):
        steps = self._route.get("steps", [])
        n = len(steps) + (1 if self._route.get("end") else 0)
        if self._raid_index >= 0:
            self._raid_index = max(0, min(n, self._raid_index + d))
            self._passed = self._passed - {s["id"] for s in steps} | {s["id"] for s in steps[:self._raid_index]}
            self._raid_focus()

    @Slot()
    def endRaid(self):
        self._end_raid()

    def _end_raid(self):
        self._passed, self._skip = set(), set()
        if self._panic:
            self._panic = None
            self.raidChanged.emit()
        if self._raid_index >= 0:
            self._raid_index, self._raid_end = -1, 0.0
            self.raidChanged.emit()

    @Property("QVariantMap", notify=raidChanged)
    def raid(self):
        """Aktuelles Navigationsziel; leer, wenn kein Raid läuft."""
        steps, end, i = self._route.get("steps", []), self._route.get("end"), self._raid_index
        if self._panic:
            g, live = self._panic, ""
            turn = 0
            if self._live:
                d, turn = self._bearing(g["wx"], g["wz"])
                live = f"{d} m"
            return {**g, "index": max(0, i), "count": len(steps), "live": live, "turn": turn, "kind": "extract", "panic": True, "nr": 0, "floor": 0}
        if i < 0 or not steps:
            return {}
        n = len(steps)
        base = {"index": i, "count": n, "live": ""}
        target = steps[i] if i < n else end if i == n and end else None
        if target and self._live:
            d, turn = self._bearing(target["wx"], target["wz"])
            base.update(live=f"{d} m", turn=turn)
        if i < n:
            s = steps[i]
            return {**base, "kind": s["kind"], "text": s["text"], "sub": " · ".join(x for x in (s["title"], s["floorName"]) if x),
                    "dist": s["dist"], "x": s["x"], "y": s["y"], "floor": s["floor"], "nr": s["nr"], "time": s["time"]}
        if i == n and end:
            return {**base, "kind": "extract", "text": end["name"], "sub": end["note"], "dist": end["dist"],
                    "x": end["x"], "y": end["y"], "floor": 0, "nr": 0}
        return {**base, "kind": "done", "text": self._t("raidDone"), "sub": "", "dist": 0, "nr": 0}

    def _ingame(self) -> list[int]:
        """Beide Ingame-Zeiten in Sekunden. Tarkov läuft siebenmal so schnell wie die echte Uhr. Der SPT-Server rechnet ab
        Moskauer Zeit (WeatherHelper.GetInRaidTime), das Live-Spiel tut das nicht mehr."""
        ahead = 3 if self.s["mode"] == "spt" else 0
        a = int(time.time() * 7 + (ahead + self.s["clockShift"]) * 3600) % 86400
        return [a, (a + 43200) % 86400]

    @Property("QVariantMap", notify=clockChanged)
    def clock(self):
        """Ingame-Uhren, passend zu Live-Spiel oder SPT."""
        day = 24 * 3600
        a = self._ingame()[0]
        fmt = [f"{t // 3600:02d}:{t % 3600 // 60:02d}" for t in (a, (a + day // 2) % day)]
        left = max(0, round(self._raid_end - time.monotonic())) if self._raid_index >= 0 else 0
        return {"a": fmt[0], "b": fmt[1], "aNight": not 6 <= a // 3600 < 21, "bNight": not 6 <= (a // 3600 + 12) % 24 < 21,
                "raid": f"{left // 60:02d}:{left % 60:02d}", "low": left < 300}

    @Slot()
    def copyRoute(self):
        r = self._route
        if not r.get("steps"):
            return
        lines = [f"**{self._map['name']}** · {r['total']} m · {len(r['steps'])} {self._t('stops')}",
                 f"{self._t('start')}: {self.spawn.get('name', '')}"]
        for s in r["steps"]:
            floor = f", {s['floorName']}" if s["floorName"] else ""
            lines.append(f"{s['nr']}. {s['text']} ({s['title']}{floor}) – {s['dist']} m")
        if r["end"]:
            lines.append(f"{self._t('extract')}: {r['end']['name']} – {r['end']['dist']} m")
        if keys := self.loadout["keys"]:
            lines.append(f"{self._t('keys')}: " + ", ".join(k["name"] for k in keys))
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.toast.emit(self._t("copied"))

    # ---------- Detailansicht ----------
    detail = Property("QVariantMap", lambda s: s._detail, notify=detailChanged)

    @Slot(str, str)
    def open(self, kind, i):
        self._detail_ref = (kind, i)
        self._redetail(fresh=True)

    @Slot()
    def closeDetail(self):
        self._detail_ref, self._detail = (), {}
        self.detailChanged.emit()

    @Slot(str)
    def openStep(self, oid):
        step = next((s for s in self._route.get("steps", []) if s["id"] == oid), None)
        if step:
            if step["floor"] != self._floor and any(f["index"] == step["floor"] for f in self.floors):
                self.setFloor(step["floor"])
            self.focusOn.emit(step["x"], step["y"])
            self.open(*(("story", oid) if step["kind"] == "story" else ("quest", step["ref"])))

    def _objective(self, o):
        mid = self._map["id"] if self._map else ""
        spots = self._spots(o, mid) if mid else []
        x, y = self._px(spots[0]) if spots else (0, 0)
        return {"id": o["id"], "text": self._n(o["text"]), "optional": o["optional"], "maps": [self._mapname(m) for m in o["maps"]],
                "time": o.get("time", []), "placed": bool(spots), "here": mid in o["maps"], "x": x, "y": y, "pinned": bool(self.s["pins"].get(o["id"], {}).get(mid))}

    def _redetail(self, fresh=False):
        if not self._detail_ref:
            return
        kind, i = self._detail_ref
        images = [] if fresh else self._detail.get("images", [])
        state = "" if fresh else self._detail.get("imageState", "")
        if kind == "quest" and i in self._tasks:
            q = self._tasks[i]
            sub = [q["trader"]] + ([f"{self._t('level')} {q['level']}"] if q["level"] else []) + (["Kappa"] if q["kappa"] else []) \
                + ([q["faction"]] if q["faction"] else []) + ([f"{', '.join(n)} {self._t('hasDone')}"] if (n := self._done_by(i)) else [])
            self._detail = {"kind": kind, "id": i, "title": self._n(q["name"]), "sub": " · ".join(sub), "wiki": q["wiki"],
                            "selected": i in self._sel, "done": i in self._done, "text": "",
                            "objectives": [self._objective(o) for o in q["objectives"]],
                            "keys": [{"name": self._n(k["name"]), "map": self._mapname(k["map"])} for k in q["keys"]],
                            "items": [{"name": self._n(it["name"]), "count": it["count"], "fir": it["fir"]} for it in q["items"]],
                            "requires": [self._n(self._tasks[r]["name"]) for r in q["requires"] if r in self._tasks]}
            if fresh and q["wiki"]:
                state = "loading"
                self._gallery(lambda: data_fetch.quest_images(q["wiki"]))
        elif kind == "story" and i in self._objs:
            c, o = self._objs[i]
            parts = []
            if o["guide"] >= 0:
                g = c["guide"][o["guide"]]
                parts = [g] + [c["guide"][k] for k in g.get("children", [])]
            text = "\n\n".join((f"{g['title']}\n" if n else "") + g["text"] for n, g in enumerate(parts) if g["text"])
            self._detail = {"kind": kind, "id": i, "title": self._n(o["text"]), "wiki": c["wiki"], "done": i in self._sdone,
                            "sub": " · ".join([c["title"]] + ([self._t("optional")] if o["optional"] else [])),
                            "selected": i in self._sroute, "text": "\n\n".join(x for x in (self._n(o["note"]), text) if x),
                            "objectives": [self._objective(o)], "keys": [], "items": [], "requires": []}
            if fresh:
                pics = [im for g in parts for im in g["images"]]
                state = "loading" if pics or self._picture_spots() else ""
                self._gallery(lambda: pics)
        elif kind == "start":
            c = next((c for c in self.d["story"] if c["id"] == i), None)
            if not c:
                return
            self._detail = {"kind": kind, "id": i, "title": self._t("howToStart"), "sub": c["title"], "wiki": c["wiki"], "done": False,
                            "selected": False, "text": c["start"], "objectives": [], "keys": [], "items": [], "requires": []}
            if fresh:
                state = "loading" if c["startImages"] else ""
                self._gallery(lambda: c["startImages"])
        else:
            return
        self._detail["images"], self._detail["imageState"] = images, state
        self.detailChanged.emit()

    def _picture_spots(self) -> list[tuple]:
        """Bis zu sechs Orte der geöffneten Quest bzw. des Story-Ziels: (Karte, Position, Etage, Text)."""
        kind, i = self._detail_ref
        objs = self._tasks[i]["objectives"] if kind == "quest" and i in self._tasks else [self._objs[i][1]] if kind == "story" and i in self._objs else []
        here, out = self._map["id"] if self._map else "", []
        for o in sorted(objs, key=lambda o: here not in o["maps"]):
            for mid in sorted({*o["maps"], *self.s["pins"].get(o["id"], {})}, key=lambda m: m != here):
                m, ps = self._maps.get(mid), self._spots(o, mid) if mid in self._maps else []
                for p in ps[:2] if len(ps) <= 4 else []:
                    layer = p.get("floor") if p.get("floor") is not None else mapimage.floor_of(m["cfg"], p)
                    floor = i18n.floor_name(m["cfg"]["layers"][layer - 1]["name"], self.s["lang"]) if layer else ""
                    if not any(q[0] is m and abs(q[1]["x"] - p["x"]) + abs(q[1]["z"] - p["z"]) < 12 for q in out):
                        out.append((m, p, layer, f"{self._n(o['text'])} ({m['name']}{', ' + floor if floor else ''})"))
        return out[:6]

    def _gallery(self, source):
        """Bilder nacheinander laden; liefert das Wiki sie nicht aus, zeigt die Ansicht den Link."""
        ref = self._detail_ref

        def show(rows, state):
            if self._detail_ref == ref:
                self._detail = {**self._detail, "images": rows, "imageState": state}
                self.detailChanged.emit()

        spots = self._picture_spots()

        def work():
            rows = []
            for m, p, layer, text in spots:   # Luftbilder der Ziele: immer verfügbar, auch ohne Wiki
                if self._detail_ref != ref:
                    return rows, "", 0
                try:
                    rows.append({"url": QUrl.fromLocalFile(str(data_fetch.place_picture(m, p, layer))).toString(), "caption": text})
                    self._call.emit(lambda r=list(rows): show(r, "loading"))
                except Exception:  # noqa: BLE001 - Kacheln gerade nicht erreichbar
                    break
            try:
                pics = source()
            except Exception:  # noqa: BLE001
                return rows, "wiki" if rows else "blocked", 1
            for k, im in enumerate(pics[:24]):
                if self._detail_ref != ref:
                    return rows, "", 0
                try:
                    p = data_fetch.picture(im["file"])
                    rows.append({"url": QUrl.fromLocalFile(str(p)).toString(), "caption": im["caption"]})
                    self._call.emit(lambda r=list(rows): show(r, "loading"))
                except Exception:  # noqa: BLE001
                    if k == 0:   # das Wiki lässt seine Bilder nur in echten Browsern laden
                        return rows, "wiki" if rows else "blocked", len(pics)
            return rows, "ready" if rows else "", len(pics)
        self._run(work, lambda r: show(r[0], r[1] or ("none" if not r[2] else "")), lambda _m: show([], "blocked"))

    @Slot(str)
    def openUrl(self, u):
        if u.startswith("https://"):
            QDesktopServices.openUrl(QUrl(u))
