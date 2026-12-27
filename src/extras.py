"""Ab Version 4: Loot-Runde, Timer, Trefferrechner, Ausrüstung, Bosse, Level, Squad-Abgleich, Neuigkeiten, Todeskarte, Kassenbuch, Preis per Taste, SPT-Mods."""
from __future__ import annotations

import math
import re
import secrets
import tempfile
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Property, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

import data_fetch
import intel
import mapimage
import planner
import price_scan
import route_planner
import spt_mods
import weapons
from features import GONE
from sptlink import SptLink

LOOT_KINDS = ("all", "money", "tech", "gear", "med", "keys")
MOD_PAUSE = 300       # Sekunden zwischen zwei Abfragen beim Mod-Dienst


class Extras(SptLink):
    lootChanged = Signal()
    timersChanged = Signal()
    armsChanged = Signal()
    levelChanged = Signal()
    matchChanged = Signal()
    newsChanged = Signal()
    deathsChanged = Signal()
    cashChanged = Signal()
    toolChanged = Signal()
    modsChanged = Signal()
    tileReady = Signal(str, str)
    dotsChanged = Signal()

    def __init__(self, parent=None, autoload=True):
        self._loot: list[dict] = []
        self._loot_info: dict = {}
        self._loot_busy = False
        self._resets: dict[str, float] = {}
        self._resets_at = 0.0
        self._told: set[str] = set()
        self._news: list[dict] = []
        self._names: price_scan.Names | None = None
        self._price_busy, self._price_key = False, None
        self._notice: dict = {}
        self._tiles: dict[str, str] = {}      # Kacheladresse -> Datei, "" = gibt es nicht
        self._tile_jobs: set[str] = set()
        self._tile_want: set[str] = set()
        self._mods: list[dict] = []
        self._mod_state: dict = {"busy": "", "error": "", "at": 0.0, "wait": 0.0, "spt": "", "progress": 0.0, "scanned": False}
        self._stock: int | None = None        # Wert der Ausrüstung beim Raidstart laut Plugin
        self._stock_now = 0
        super().__init__(parent, autoload)
        self._news = data_fetch.load_changes()
        for sig in (self.dataChanged, self.settingsChanged):
            sig.connect(self._refresh_pages)
        self.squadChanged.connect(self.matchChanged)
        for sig in (self.questsChanged, self.markersChanged, self.routeChanged):
            sig.connect(self.dotsChanged)
        self.dataChanged.connect(self.matchChanged)
        self.diaryChanged.connect(self.deathsChanged)
        self.diaryChanged.connect(self.cashChanged)
        self.markersChanged.connect(self.deathsChanged)
        self.modeChanged.connect(self.lootChanged)
        self.settingsChanged.connect(self.modsChanged)
        self.settingsChanged.connect(self.cashChanged)
        self.guns.changed.connect(self.armsChanged)
        if autoload and self.s["priceKey"]:
            self._bind_price()

    def shutdown(self):
        self._unbind_price()
        super().shutdown()

    def _refresh_pages(self):
        self.armsChanged.emit()
        self.levelChanged.emit()
        self.timersChanged.emit()

    def _apply(self, d):
        super()._apply(d)
        self._names = None
        self._news = data_fetch.load_changes()
        self.newsChanged.emit()

    def _tick(self):
        super()._tick()
        self._timer_tick()

    @property
    def _intel(self) -> dict:
        return self.d.get("intel") or {}

    # ---------- Quest-Ziele auf der Karte ----------
    @Property("QVariantList", notify=dotsChanged)
    def questDots(self):
        """Ziele aller machbaren, aktiven und gewählten Quests der Liste; ein Klick öffnet die Quest."""
        if not self._map or not self.s["layers"].get("quests", True):
            return []
        mid, out, at = self._map["id"], [], {}
        shown = {s["id"] for s in self._route.get("steps", [])}
        for r in self._quest_model.rows:
            q = self._tasks.get(r["id"])
            if not q or r["done"] or not (r["selected"] or r["active"] or self._is_available(q)):
                continue
            for o in q["objectives"]:
                if mid not in o["maps"] or o["id"] in shown:
                    continue
                for p in self._spots(o, mid)[:6]:
                    x, y = self._px(p)
                    key = (q["id"], round(x / 12), round(y / 12))
                    if key not in at:
                        at[key] = True
                        out.append({"id": q["id"], "x": x, "y": y, "title": r["name"], "sub": self._n(o["text"]), "on": r["selected"], "active": r["active"]})
        return out

    # ---------- Scharfe Luftbilder ----------
    @Slot(float, float, float, float, float, result="QVariantList")
    def tiles(self, x0, y0, x1, y1, scale):
        """Kacheln für den sichtbaren Ausschnitt; fehlende werden geladen und per tileReady nachgereicht."""
        if not self._map or self._image_state != "ready" or (self._map["cfg"].get("svgPath") and self._map_theme() != "satellite"):
            self._tile_want = set()
            return []
        rows = mapimage.detail(self._map["cfg"], self._geo, self._floor, self._map.get("maxZoom", 0), (x0, y0, x1, y1), scale)
        self._tile_want = {r["url"] for r in rows}
        for r in rows:
            u = r["url"]
            r["src"] = self._tiles.get(u, "")
            if u not in self._tiles and u not in self._tile_jobs:
                self._tile_jobs.add(u)
                self._run(lambda u=u: data_fetch.tile(u) if u in self._tile_want else None, lambda f, u=u: self._tile_done(u, f), lambda m, u=u: self._tile_done(u, "" if "404" in m or "403" in m else None), "icon")
        return rows

    def _tile_done(self, u, f):
        self._tile_jobs.discard(u)
        if f is not None:
            self._tiles[u] = QUrl.fromLocalFile(str(f)).toString() if f else ""
            if f:
                self.tileReady.emit(u, self._tiles[u])

    # ---------- Loot-Runde ----------
    @Slot(str, int)
    def startLoot(self, kind, minutes):
        """Lohnende Stopps in der Zeit; ohne gewählten Spawn wird der beste vorgeschlagen."""
        if not self._map or self._loot_busy or kind not in LOOT_KINDS:
            return
        m, mid, info = self._map, self._map["id"], self._intel
        rows = intel.spots(info, mid, kind)
        if not rows:
            self.toast.emit(self._t("lootNone"))
            return
        start, starts = self._live or self._start(), self._spawn_rows()
        ends = [(e["pos"]["x"], e["pos"]["z"]) for e in self._extract_rows()]
        self._loot_busy = True
        self.lootChanged.emit()

        def work():
            best = -1 if start or not starts else intel.best_start([(s["pos"]["x"], s["pos"]["z"]) for s in starts], rows, ends, minutes, planner.WALK)
            p = start or (starts[best]["pos"] if best >= 0 else None)
            return best, intel.tour((p["x"], p["z"]), rows, ends, minutes, planner.WALK)[0] if p else []

        def ok(r):
            self._loot_busy = False
            best, path = r
            if self._map is not m or not path:
                self.toast.emit(self._t("lootNone"))
                self.lootChanged.emit()
                return
            if best >= 0:
                self._spawn, self._custom_start = best, None
                self._set_mode("")
                self.spawnChanged.emit()
            self._loot = path
            self._loot_info = {"kind": kind, "minutes": minutes, "value": self._money(int(round(sum(s["value"] for s in path), -4))), "stops": len(path), "suggested": best >= 0}
            self.planRoute()
            self.lootChanged.emit()
        self._run(work, ok, lambda e: (setattr(self, "_loot_busy", False), self.lootChanged.emit(), self.toast.emit(e)), "cpu")

    @Slot()
    def clearLoot(self):
        self._loot, self._loot_info = [], {}
        self.lootChanged.emit()
        if self._route:
            self.planRoute()

    def selectMap(self, mid):
        self._loot, self._loot_info = [], {}
        super().selectMap(mid)
        self.lootChanged.emit()

    @Property("QVariantMap", notify=lootChanged)
    def loot(self):
        return {"on": bool(self._loot), "busy": self._loot_busy, **self._loot_info}

    def _loot_text(self, s) -> str:
        kinds, items, check = {}, [], self.d.get("check", {})
        for what, k in s["what"]:
            if what == "box":
                n = self._n(self._intel["kinds"][k]["name"])
                kinds[n] = kinds.get(n, 0) + 1
            elif k in check:
                items.append(check[k]["short"])
        parts = [f"{c}× {n}" if c > 1 else n for n, c in sorted(kinds.items(), key=lambda x: -x[1])[:4]]
        return ", ".join(parts + [f"{self._t('lootSpot')} ({', '.join(dict.fromkeys(items[:3]))})"] if items else parts)

    def _targets(self):
        points, missing = super()._targets()
        for s in self._loot:
            if s["id"] not in self._passed and s["id"] not in self._skip:
                raw = {k: s[k] for k in "xyz"}
                points.append(route_planner.Point(s["id"], [(s["x"], s["z"])], set(), {"text": self._loot_text(s), "title": f"~{self._money(int(round(s['value'], -3)))}", "kind": "loot", "ref": s["id"], "raw": [raw],
                                                                                          "optional": True, "who": [], "time": []}))
        return points, missing

    # ---------- Timer ----------
    def _fetch_resets(self):
        self._resets_at, self._resets_for = time.time(), self._market()
        market = data_fetch.MARKETS[self._market()]

        def ok(src):
            rows = src.get("traders", src)
            names = {}
            for t in rows.values() if isinstance(rows, dict) else rows:
                try:
                    at = datetime.fromisoformat(str(t["resetTime"]).replace("Z", "+00:00")).timestamp()
                except (KeyError, ValueError, TypeError):
                    continue
                names[str(t.get("normalizedName", "")).replace("-", " ").title()] = at
            self._resets = {n: at for n, at in names.items() if at > time.time() - 60}
            self.timersChanged.emit()
        self._run(lambda: data_fetch._json(f"{market}/traders"), ok, lambda _m: None)

    @Slot()
    def openTimers(self):
        if time.time() - self._resets_at > 300 or self._resets_for != self._market():
            self._fetch_resets()

    @staticmethod
    def _span(sec) -> str:
        sec = max(0, int(sec))
        return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"

    @Property("QVariantList", notify=timersChanged)
    def restocks(self):
        if self.s["mode"] == "spt":
            return []   # auf dem eigenen Server gelten andere Zeiten
        now = time.time()
        return [{"trader": n, "left": self._span(at - now), "on": n in self.s["restock"], "soon": at - now < 300} for n, at in sorted(self._resets.items(), key=lambda x: x[1]) if at > now]

    @Slot(str)
    def toggleRestock(self, n):
        self.s["restock"] = sorted(set(self.s["restock"]) ^ {n[:30]})
        self._touch()
        self.timersChanged.emit()

    @Property("QVariantList", notify=timersChanged)
    def timers(self):
        now = time.time()
        return [{"id": t["id"], "name": t["name"], "left": self._span(t["end"] - now), "done": t["end"] <= now, "auto": t.get("auto", False),
                 "f": min(1.0, max(0.0, 1 - (t["end"] - now) / max(1, t["total"])))} for t in sorted(self.s["timers"], key=lambda t: t["end"])]

    @Slot(str, int)
    def addTimer(self, name, minutes):
        if minutes > 0:
            self.s["timers"] = [*self.s["timers"], {"id": secrets.token_hex(4), "name": name.strip()[:60] or self._t("timer"), "end": time.time() + minutes * 60, "total": minutes * 60, "told": False}][-40:]
            self._touch()
            self.timersChanged.emit()

    @Slot(str)
    def startCraft(self, craft):
        c = next((c for c in self.d.get("trades", {}).get("crafts", []) if c["id"] == craft), None)
        if c:
            self.addTimer(self._item(*c["out"])["name"], max(1, c["time"] // 60))
            self.toast.emit(self._t("timerOn"))

    @Slot(str)
    def removeTimer(self, i):
        self.s["timers"] = [t for t in self.s["timers"] if t["id"] != i]
        self._touch()
        self.timersChanged.emit()

    def _timer_tick(self):
        now, fire = time.time(), []
        for t in self.s["timers"]:
            if t["end"] <= now and not t["told"]:
                t["told"] = True
                fire.append(f"{t['name']} {self._t('timerDone')}")
                self._touch()
        if self.s["restock"] and self.s["mode"] != "spt":
            soonest = min((at for n, at in self._resets.items() if n in self.s["restock"]), default=0)
            if self._autoload and now - self._resets_at > (900 if soonest > now else 120):
                self._fetch_resets()
            for n in self.s["restock"]:
                at = self._resets.get(n, 0)
                key = f"{n}{round(at / 60)}"
                if 0 < at - now <= 60 and key not in self._told:
                    self._told.add(key)
                    fire.append(self._t("restockSoon").format(n))
        for text in fire:
            self._announce(text)
        if self.s["timers"] or self._resets:
            self.timersChanged.emit()

    def _announce(self, text, sound="ping"):
        """Toast, Ton, Ansage und Hinweis auf der offenen Handy-Karte."""
        self.toast.emit(text)
        self._sound(sound)
        self._say(text)
        self._notice = {"id": secrets.token_hex(4), "text": text, "at": time.time()}

    def _publish(self):
        super()._publish()
        self._shared.state["notice"] = {k: self._notice[k] for k in ("id", "text")} if self._notice and time.time() - self._notice["at"] < 20 else None

    def _spt_profile(self, d):
        super()._spt_profile(d)
        if isinstance(d.get("crafts"), list):
            names = {c["id"]: c for c in self.d.get("trades", {}).get("crafts", [])}
            keep, rows = {t["id"]: t for t in self.s["timers"]}, []
            for c in d["crafts"][:40]:
                i, total = str(c.get("id")), int(c.get("time") or 0)
                left = total - float(c.get("progress") or 0)
                if i not in names or total <= 0:
                    continue
                end = time.time() + left
                old = keep.get("spt" + i)
                rows.append({"id": "spt" + i, "name": self._item(*names[i]["out"])["name"], "end": old["end"] if old and abs(old["end"] - end) < 90 else end, "total": total, "told": bool(old and old["told"]) or left <= 0, "auto": True})
            new = [t for t in self.s["timers"] if not t.get("auto") or (t["end"] <= time.time() and t["id"] not in {r["id"] for r in rows})] + rows
            if new != self.s["timers"]:
                self.s["timers"] = new
                self._touch()
                self.timersChanged.emit()

    # ---------- Trefferrechner ----------
    @Slot(str, result="QVariantList")
    def ammoSearch(self, query):
        if not self.guns.a:
            return []
        words = query.lower().split()
        rows = [(d["pen"], i, d) for i, d in self.guns.a.items.items() if d["k"] == "ammo" and d["type"] in ("bullet", "buckshot") and d["dmg"] and all(w in f"{d['n'][0]} {d['n'][1]} {d['s']} {self.guns._cal_name(d['cal'])}".lower() for w in words)]
        return [{"id": i, "name": f"{self.guns._cal_name(d['cal'])} {d['s']}", "dmg": d["dmg"] * max(1, d["num"]), "pen": d["pen"]} for _p, i, d in sorted(rows, key=lambda r: (-r[0], r[1]))[:60]]

    @Property("QVariantList", notify=armsChanged)
    def shotTargets(self):
        return [{"key": "pmc", "name": "PMC"}, {"key": "scav", "name": "Scav"}] + [{"key": n, "name": n} for n in sorted(self._intel.get("mobs", {})) if "Guard" not in n]

    @Slot(str, int, str, int, result="QVariantMap")
    def shots(self, ammo, cls, target, state):
        """Treffer auf Brust und Kopf; Klasse -1 nimmt die übliche Rüstung des Gegners."""
        d = self.guns.a.items.get(ammo) if self.guns.a else None
        if not d or d["k"] != "ammo":
            return {}
        mob = self._intel.get("mobs", {}).get(target)
        chest, head = (mob["chest"], mob["head"]) if mob else (85, 35)
        body, helm = (cls, min(cls, 5)) if cls >= 0 else ((mob["armor"], mob["helmet"]) if mob else (4, 3) if target == "pmc" else (0, 0))
        a = (d["dmg"], d["pen"], d["ad"], max(1, d["num"]))
        c, h = intel.shots(*a, body, chest, state / 100), intel.shots(*a, helm, head, state / 100)
        return {"name": f"{self.guns._cal_name(d['cal'])} {d['s']}", "chest": c, "head": h, "cls": body, "helm": helm, "hpChest": chest, "hpHead": head,
                "rows": [{"cls": k, "n": intel.shots(*a, k, chest, state / 100, 120)["typical"]} for k in range(7)]}

    # ---------- Bosse ----------
    @Property("QVariantList", notify=armsChanged)
    def bosses(self):
        mobs, where = self._intel.get("mobs", {}), {}
        for m in self._maps.values():
            for b in m["bosses"]:
                spots = []
                for p in b["spots"]:
                    near = min(m["labels"], key=lambda l: math.dist((l["pos"]["x"], l["pos"]["z"]), (p["x"], p["z"])), default=None)
                    if near and near["text"] not in spots:
                        spots.append(near["text"])
                where.setdefault(b["name"]["en"], []).append({"map": m["name"], "id": m["id"], "chance": round(b["chance"] * 100), "spots": ", ".join(spots[:4])})
        out, ammo = [], self._ammo_for() if self.guns.a else {}
        for n, rows in where.items():
            b = mobs.get(n)
            if not b:
                continue
            out.append({"name": n, "pic": self._portrait(n, b["pic"]), "hp": b["hp"], "chest": b["chest"], "head": b["head"], "armor": b["armor"], "helmet": b["helmet"],
                        "maps": sorted(rows, key=lambda r: -r["chance"])[:6], "ammo": ammo.get(max(b["armor"], b["helmet"]), []), "loot": [self._item(i) for i, _ in b["loot"]]})
        return sorted(out, key=lambda b: (-max(r["chance"] for r in b["maps"]), b["name"]))

    def _ammo_for(self) -> dict[int, list[str]]:
        """Je Rüstungsklasse: kaufbare Munition, die beim ersten Treffer meist durchgeht (günstigste je Kaliber)."""
        m, out = self.guns.market(), {}
        rows = [(d, self.guns.a.price(i, m)[0]) for i, d in self.guns.a.items.items() if d["k"] == "ammo" and d["type"] == "bullet"]
        for cls in range(7):
            best: dict[str, tuple] = {}
            for need in (75, 55, 35):   # erst sicher, dann das Beste, was es sonst zu kaufen gibt
                for d, price in rows:
                    if price and (weapons.pen_chance(d["pen"], cls) >= need if cls else d["dmg"] >= 60) and (d["cal"] not in best or (best[d["cal"]][0] == -need and price < best[d["cal"]][1])):
                        best[d["cal"]] = (-need, price, f"{self.guns._cal_name(d['cal'])} {d['s']}")
                if len(best) >= 4:
                    break
            out[cls] = [r[2] for r in sorted(best.values())[:4]]
        return out

    def _portrait(self, name, url) -> str:
        if not url.startswith("https://assets.tarkov.dev/"):
            return ""
        f = data_fetch.cache_dir() / "icons" / f"boss_{re.sub(r'[^a-z0-9]+', '-', name.lower())}{Path(url).suffix[:5]}"
        if f.exists():
            return QUrl.fromLocalFile(str(f)).toString()
        if name not in self._icon_jobs and self._autoload:
            self._icon_jobs.add(name)
            self._run(lambda: data_fetch.write_atomic(f, data_fetch.wiki.http_get(url, attempts=1, timeout=20)), lambda _r: self.armsChanged.emit(), lambda _m: None, "icon")
        return ""

    # ---------- Ausrüstungs-Planer ----------
    outfitOpt = Property("QVariantMap", lambda s: s.s["outfit"], notify=armsChanged)

    @Slot(int, str)
    def setOutfit(self, budget, style):
        self.s["outfit"] = {"budget": max(20000, min(3_000_000, budget)), "style": style if style in intel.STYLES else "balanced"}
        self._touch()
        self.armsChanged.emit()

    def _gear_price(self, g, m) -> tuple[int, str]:
        offers = [(rub, f"{t} {lv}") for t, lv, rub in g["b"] if lv <= m.trader]
        if m.flea and g["f"][m.mode]:
            offers.append((g["f"][m.mode], self._t("flea")))
        return min(offers, default=(0, ""))

    @Property("QVariantMap", notify=armsChanged)
    def outfit(self):
        a = self.guns.a
        if not a:
            return {}
        o, m = {"budget": 250000, "style": "balanced", **self.s["outfit"]}, self.guns.market()
        ammo: dict[str, list] = {}
        for i, d in a.items.items():
            if d["k"] == "ammo" and d["type"] == "bullet" and (p := a.price(i, m)[0]):
                power = sum(weapons.pen_chance(d["pen"], c) for c in (3, 4, 5)) / 300 * 0.75 + min(1, d["dmg"] / 120) * 0.25
                ammo.setdefault(d["cal"], []).append((power, p, i))
        guns = []
        for g, d in a.items.items():
            if d["k"] != "gun" or d["cal"] not in ammo or a.groups.get(d["cat"]) in ("pistols", "revolvers", "special-weapons", "grenade-launchers"):
                continue
            build = a.from_parts(g, a.items[a.default[g]]["parts"]) if g in a.default else {}
            build = build[1] if isinstance(build, tuple) else build
            c = a.cost(g, build, m)
            if c["gaps"] or not c["total"]:
                continue
            st = a.stats(g, build)
            hand = 1 / (1 + st["rv"] / 110) * 0.6 + st["ergo"] / 100 * 0.4
            auto = min(1, d["rpm"] / 800)
            for power, p, i in ammo[d["cal"]]:
                if i in d["ammo"]:
                    guns.append({"id": g, "ammo": i, "price": c["total"] + p * 150, "score": max(0.01, power * (0.45 + 0.3 * auto + 0.5 * hand)), "p": p, "gun": c["total"]})
        gear: dict[str, list] = {"armor": [], "helmet": []}
        for g in self._intel.get("gear", []):
            p, where = self._gear_price(g, m)
            if p:
                full = 6 if g["kind"] == "armor" else 5
                gear[g["kind"]].append({"id": g["id"], "price": p, "where": where, "g": g, "score": max(0.01, (g["cls"] / full) ** 1.4 * 0.85 + min(1, g["dur"] / (400 if full == 6 else 90)) * 0.1 + (0.05 if g["speed"] > -5 else 0))})
        best = intel.outfit(o["budget"], guns, gear["armor"], gear["helmet"], o["style"])
        if not best:
            return {"none": True}
        g, b = a.items[best["gun"]["id"]], a.items[best["gun"]["ammo"]]
        rows = [{"kind": "gun", **self._item(best["gun"]["id"]), "sub": self.guns._cal_name(g["cal"]), "price": self._money(best["gun"]["gun"]), "pic": self.guns._pic(best["gun"]["id"])},
                {"kind": "ammo", **self._item(best["gun"]["ammo"]), "sub": f"150 × {self._money(best['gun']['p'])} · {self._t('aPen')} {b['pen']}", "price": self._money(best["gun"]["p"] * 150), "pic": ""}]
        for k in ("armor", "helmet"):
            x = best[k]
            if x["id"]:
                rows.append({"kind": k, **self._item(x["id"]), "name": self._n(x["g"]["n"]), "sub": f"{self._t('aClassS')} {x['g']['cls']} · {x['where']}" + (f" · {self._t('withRig')}" if x["g"]["rig"] else ""), "price": self._money(x["price"]), "pic": ""})
        return {"rows": rows, "total": self._money(best["total"]), "rest": self._money(o["budget"] - best["total"]) if o["budget"] > best["total"] else "0 ₽", "gun": best["gun"]["id"]}

    # ---------- Level-Planer ----------
    @Slot(int)
    def setLevelGoal(self, v):
        self.s["levelGoal"] = max(0, min(79, v))
        self._touch()
        self.levelChanged.emit()

    @Property("QVariantMap", notify=levelChanged)
    def levels(self):
        lv = self._intel.get("levels") or []
        if not lv:
            return {"rows": [], "goal": 0}
        level = max(1, self.s["level"])
        exp = max(self.s["exp"], intel.total_exp(lv, level)) if intel.level_of(lv, self.s["exp"]) == level else intel.total_exp(lv, level)
        goal = self.s["levelGoal"] if self.s["levelGoal"] > level else 15 if level < 15 else min(79, level + 1)
        rows, end = intel.climb(self.d["tasks"], self._done, lv, exp, goal, lambda t: self._faction_ok(t) and t["tl"] <= self.s["traderLv"] and (t["id"] in self._active or not t["gate"]))
        need, out = intel.total_exp(lv, goal), []
        for r in rows:
            q = self._tasks[r["id"]]
            out.append({"id": r["id"], "name": self._n(q["name"]), "trader": q["trader"], "xp": f"{r['xp']:,}".replace(",", "."), "level": r["level"], "active": r["id"] in self._active,
                        "maps": ", ".join(self._mapname(m) for m in q["maps"][:3]) + (" …" if len(q["maps"]) > 3 else "") or self._t("everyMap"), "easy": r["effort"] < 1.3})
        have = exp - intel.total_exp(lv, level)
        step = max(1, intel.total_exp(lv, level + 1) - intel.total_exp(lv, level)) if level < len(lv) else 1
        return {"rows": out, "goal": goal, "level": level, "need": f"{max(0, need - exp):,}".replace(",", "."), "f": min(1, have / step), "reached": end >= need, "flea": goal == 15}

    # ---------- Squad-Abgleich ----------
    def _open_quests(self) -> list[str]:
        rows = self._active or {q["id"] for q in self.d["tasks"] if self._is_available(q)}
        return sorted(rows)[:300]

    def _squad_state(self):
        return {**super()._squad_state(), "open": self._open_quests(), "done": sorted(i[-10:] for i in self._done)[:700]}

    def _set_mates(self, members):
        before = [m.get("done") for m in self._mates]
        super()._set_mates(members)
        if before != [m.get("done") for m in members]:
            self._quests()
            self._redetail()

    @Slot(str)
    def toggleQuest(self, i):
        super().toggleQuest(i)
        if i in self._sel and (names := self._done_by(i)):
            self.toast.emit(f"{', '.join(names)} {self._t('hasDone')}")

    @Property("QVariantMap", notify=matchChanged)
    def match(self):
        """Gemeinsame offene Quests und die Karte, auf der alle zusammen am meisten schaffen."""
        mates = [m for m in self._mates if m.get("open")]
        if not mates:
            return {"maps": [], "quests": []}
        who: dict[str, list[str]] = {}
        for name, ids in [(self._t("here"), self._open_quests())] + [(m["name"], m["open"]) for m in mates]:
            for i in ids:
                if i in self._tasks:
                    who.setdefault(i, []).append(name)
        total, maps = len(mates) + 1, {}
        for i, names in who.items():
            for m in {m for o in self._tasks[i]["objectives"] if 0 < len(o["maps"]) <= 4 for m in o["maps"]}:
                e = maps.setdefault(m, {"n": 0, "shared": 0, "who": set()})
                e["n"] += len(names)
                e["shared"] += len(names) > 1
                e["who"] |= set(names)
        top = max((e["n"] for e in maps.values()), default=1)
        return {"count": total, "maps": [{"id": m, "name": self._mapname(m), "n": e["n"], "shared": e["shared"], "all": len(e["who"]) == total, "f": e["n"] / top}
                                         for m, e in sorted(maps.items(), key=lambda x: (-len(x[1]["who"]), -x[1]["n"]))[:5] if m in self._maps],
                "quests": [{"id": i, "name": self._n(self._tasks[i]["name"]), "who": ", ".join(n), "all": len(n) == total, "maps": ", ".join(self._mapname(m) for m in self._tasks[i]["maps"][:3])}
                           for i, n in sorted(who.items(), key=lambda x: (-len(x[1]), self._tasks[x[0]]["name"]["en"])) if len(n) > 1][:40]}

    # ---------- Neuigkeiten ----------
    @Property("QVariantList", notify=newsChanged)
    def news(self):
        out, market = [], self._market()
        for r in self._news:
            q = [{"id": i, "name": self._n(self._tasks[i]["name"]), "what": self._t("isNew"), "fresh": True} for i in r["new"] if i in self._tasks]
            q += [{"id": i, "name": self._n(self._tasks[i]["name"]), "what": ", ".join(self._t("chg_" + w) for w in what), "fresh": False} for i, what in r["changed"] if i in self._tasks]
            q += [{"id": "", "name": n, "what": self._t("chg_gone"), "fresh": False} for n in r["gone"]]
            p = [{**self._item(i), "was": self._money(a), "now": self._money(b), "up": b > a, "pct": f"{'+' if b > a else '−'}{abs(round((b - a) / a * 100))} %"} for i, m, a, b in r["prices"] if m == market and i in self.d.get("check", {})]
            if q or p:
                out.append({"when": time.strftime("%d.%m.%Y %H:%M", time.localtime(r["time"])), "quests": q[:60], "prices": p[:12]})
        return out

    @Property(int, notify=newsChanged)
    def newsCount(self):
        return sum(len(r["new"]) + len(r["changed"]) + len(r["gone"]) for r in self._news if r["time"] > self.s["seenChanges"])

    @Slot()
    def seenNews(self):
        if self._news and self.s["seenChanges"] < self._news[0]["time"]:
            self.s["seenChanges"] = self._news[0]["time"]
            self._touch()
            self.newsChanged.emit()

    # ---------- Todeskarte ----------
    @Property("QVariantList", notify=deathsChanged)
    def deaths(self):
        if not self._map or not self.s["deathLayer"]:
            return []
        rows = [r for r in self._diary if r["map"] == self._map["id"] and r.get("death") and r["mode"] != GONE]
        out = []
        for r in rows[-120:]:
            p = r["death"]
            x, y = self._px(p)
            near = sum(math.dist((p["x"], p["z"]), (o["death"]["x"], o["death"]["z"])) < 40 for o in rows)
            out.append({"id": r["id"], "x": x, "y": y, "n": near, "when": time.strftime("%d.%m.%Y", time.localtime(r["start"])), "mode": r["mode"].upper()})
        return out

    deathLayer = Property(bool, lambda s: s.s["deathLayer"], notify=deathsChanged)

    @Slot()
    def toggleDeaths(self):
        self.s["deathLayer"] = not self.s["deathLayer"]
        self._touch()
        self.deathsChanged.emit()

    @Slot(float, float)
    def markDeath(self, x, y):
        """Todesort von Hand setzen: gehört zum laufenden oder letzten Raid auf dieser Karte."""
        if not self._map:
            return
        wx, wz = mapimage.from_px(self._map["cfg"], self._geo, x, y)
        now = time.time()
        r = self._log if self._log and self._log["map"] == self._map["id"] else next((r for r in reversed(self._diary) if r["map"] == self._map["id"] and now - r["start"] - r["minutes"] * 60 < 3 * 3600 and not r.get("death")), None)
        if not r:
            r = {"id": secrets.token_hex(6), "start": round(now), "minutes": 1, "map": self._map["id"], "mode": self.s["mode"], "stops": 0, "quests": [], "result": "", "game": False}
            self._diary.append(r)
        r["death"], r["result"] = {"x": round(wx, 1), "z": round(wz, 1)}, "dead"
        self._save_diary()
        self.toast.emit(self._t("deathSet"))

    @Slot(str)
    def removeDeath(self, i):
        for r in self._diary:
            if r["id"] == i:
                r.pop("death", None)
        self._save_diary()

    @Slot(str, str)
    def markRaid(self, i, result):
        super().markRaid(i, result)
        r = next((r for r in self._diary if r["id"] == i), None)
        if r and r.get("result") == "dead" and not r.get("death") and (t := r.get("trail")) and r["start"] + r["minutes"] * 60 - t[-1]["t"] < 240:
            r["death"] = {"x": t[-1]["x"], "z": t[-1]["z"]}   # letzter bekannter Standort kurz vor dem Ende
            self._save_diary()

    # ---------- Kassenbuch ----------
    def _worth(self, items: dict[str, int]) -> int:
        p, check = self._prices(), self.d.get("check", {})
        money = {"5449016a4bdc2d6f028b456f": 1, "5696686a4bdc2da3298b456a": 140, "569668774bdc2da2298b4568": 155}
        return round(sum((money[i] if i in money else p.sell(i) if i in check else 0) * n for i, n in items.items()))

    def _spt_gear(self, items):
        self._stock_now = self._worth(items)
        if self._stock is None:
            self._stock = self._stock_now

    def _log_end(self):
        r = self._log
        if r and self._stock is not None:
            r["stake"], r["gain"] = self._stock, 0 if r["result"] == "dead" else self._stock_now
        self._stock = None
        super()._log_end()

    @Slot(str, int, int)
    def setCash(self, i, stake, gain):
        for r in self._diary:
            if r["id"] == i:
                r["stake"], r["gain"] = max(0, min(10 ** 8, stake)), max(0, min(10 ** 8, gain))
                self._save_diary()

    @Slot(str)
    def clearCash(self, i):
        for r in self._diary:
            if r["id"] == i:
                r.pop("stake", None)
                r.pop("gain", None)
        self._save_diary()

    @Property("QVariantMap", notify=cashChanged)
    def cash(self):
        mode = [r for r in self._diary if r["mode"] == self.s["mode"]]
        per: dict[str, list] = {}
        for r in mode:
            if "gain" in r:
                e = per.setdefault(r["map"], [0, 0, 0])
                e[0] += 1
                e[1] += r["gain"] - r["stake"]
                e[2] += r["minutes"]
        top = max((abs(e[1] / e[0]) for e in per.values()), default=1) or 1
        done = [r for r in mode if "gain" in r]
        total = sum(r["gain"] - r["stake"] for r in done)
        run, line = 0, []
        for r in done[-40:]:
            run += r["gain"] - r["stake"]
            line.append(run)
        return {"count": len(done), "total": self._signed(total), "good": total >= 0, "average": self._signed(round(total / len(done))) if done else "–", "line": line,
                "hour": self._signed(round(total / max(1, sum(r["minutes"] for r in done)) * 60)) if done else "–",
                "maps": [{"name": self._mapname(m), "n": n, "avg": self._signed(round(v / n)), "good": v >= 0, "f": abs(v / n) / top} for m, (n, v, _t) in sorted(per.items(), key=lambda x: -x[1][1] / x[1][0])],
                "rows": [{"id": r["id"], "map": self._mapname(r["map"]), "when": time.strftime("%d.%m. %H:%M", time.localtime(r["start"])), "result": r.get("result", ""), "has": "gain" in r, "stake": r.get("stake", 0), "gain": r.get("gain", 0),
                          "sum": self._signed(r["gain"] - r["stake"]) if "gain" in r else "", "good": r.get("gain", 0) >= r.get("stake", 0)} for r in reversed(mode[-60:])]}

    # ---------- Preis per Taste ----------
    priceKey = Property(str, lambda s: s.s["priceKey"], notify=toolChanged)

    @Slot(str)
    def setPriceKey(self, k):
        self.s["priceKey"] = k if k in price_scan.KEYS else ""
        self._touch()
        self._unbind_price()
        if self.s["priceKey"] and not self._bind_price():
            self.toast.emit(self._t("detectFail"))
        self.toolChanged.emit()

    def _bind_price(self) -> bool:
        kb = price_scan.extract_scan.keyboard
        try:
            self._price_key = kb.on_press_key(self.s["priceKey"], lambda _e: self._call.emit(self.scanPrice)) if kb else None
        except Exception:  # noqa: BLE001 - Tastatur-Hook nicht erlaubt
            self._price_key = None
        return self._price_key is not None

    def _unbind_price(self):
        if self._price_key is not None:
            try:
                price_scan.extract_scan.keyboard.unhook(self._price_key)
            except Exception:  # noqa: BLE001
                pass
            self._price_key = None

    @Slot()
    def scanPrice(self):
        check = self.d.get("check")
        if self._price_busy or not check:
            return
        self._price_busy = True

        def work():
            img = price_scan.grab()   # sofort, bevor sich die Maus bewegt
            if not self._names:
                self._names = price_scan.Names(check)
            return self._names.find(price_scan.read(img))

        def ok(i):
            self._price_busy = False
            if i:
                text, _keep = self._verdict(i)
                self._announce(f"{self._n(check[i]['name'])}: {text}", "tick")
            else:
                self._say(self._t("priceNone"))
                self.toast.emit(self._t("priceNone"))
        self._run(work, ok, lambda _m: (setattr(self, "_price_busy", False), self.toast.emit(self._t("detectFail"))), "cpu")

    def _verdict(self, i):
        """(Kurzurteil, behalten?) zu einem Item, auch für das SPT-Plugin."""
        it = self.d.get("check", {}).get(i)
        if not it:
            return "", False
        e = self._needs(True).get(i)
        if e and (n := e["need"] - self.s["have"].get(i, 0)) > 0:
            names = list(dict.fromkeys(e["for"]))
            more = f" +{len(names) - 2}" if len(names) > 2 else ""
            return f"{self._t('keep')} ({n}×), {self._t('forWhat')} {', '.join(names[:2])}{more}", True
        flea = it[self._market()] if self.s["level"] >= 15 else 0
        price, where = max((it["tp"], it["trader"]), (flea, self._t("flea")))
        return (f"{self._t('sell')}, {self._money(price)} · {where}" if price else self._t("worthless")), False

    # ---------- Mini-Fenster ----------
    mini = Property(bool, lambda s: s.s["mini"], notify=toolChanged)

    @Slot()
    def toggleMini(self):
        self.s["mini"] = not self.s["mini"]
        self._touch()
        self.toolChanged.emit()

    # ---------- SPT-Mods ----------
    @Property("QVariantMap", notify=modsChanged)
    def modInfo(self):
        root, st = self._spt_root(), self._mod_state
        wait = max(0, round((max(st["wait"], st["at"] + MOD_PAUSE if st["at"] else 0) - time.time()) / 60))
        err = st["error"]
        return {"found": root is not None, "busy": st["busy"], "progress": st["progress"], "error": self._t(err) if err else "", "wait": wait,
                "checked": time.strftime("%H:%M", time.localtime(st["at"])) if st["at"] else "", "spt": st["spt"], "scanned": st["scanned"], "updates": sum(m.get("state") == "update" for m in self._mods),
                "backups": spt_mods.backups(root)[:6] if root and st["scanned"] else []}

    @Property("QVariantList", notify=modsChanged)
    def mods(self):
        return [{"guid": m["guid"], "name": m.get("title") or m["name"], "version": m["version"], "client": "client" in m["kinds"], "server": "server" in m["kinds"], "state": m.get("state", ""), "new": m.get("new", ""), "why": m.get("why", ""),
                 "size": f"{m['size'] / 1e6:.1f} MB".replace(".", ",") if m.get("size") else ""} for m in sorted(self._mods, key=lambda m: (m.get("state") != "update", m["name"].lower()))]

    def _mod_work(self, kind, work, ok):
        st = self._mod_state
        if st["busy"]:
            return
        st.update(busy=kind, error="", progress=0.0)
        self.modsChanged.emit()

        def good(r):
            st["busy"] = ""
            ok(r)
            self.modsChanged.emit()

        def bad(msg):
            key, _, wait = msg.partition(":")
            if wait:
                st["wait"] = time.time() + int(wait)
            st.update(busy="", error=key if re.fullmatch(r"mod[A-Z]\w+", key) else "modLocked")
            self.modsChanged.emit()
        self._run(work, good, bad)

    @Slot()
    def scanMods(self):
        root = self._spt_root()
        if not root:
            self.modsChanged.emit()
            return

        def ok(r):
            old = {m["guid"].lower(): m for m in self._mods}
            self._mods, self._mod_state["spt"] = r
            self._mod_state["scanned"] = True
            for m in self._mods:
                if (o := old.get(m["guid"].lower())) and o["version"] == m["version"]:
                    m.update({k: o[k] for k in ("state", "new", "link", "size", "why", "title") if k in o})
            if time.time() - self._mod_state["at"] > MOD_PAUSE:
                self._call.emit(self.checkMods)
        self._mod_work("scan", lambda: spt_mods.scan(root), ok)

    @Slot()
    def checkMods(self):
        """Eine Sammelabfrage für alle Mods, höchstens alle fünf Minuten."""
        st = self._mod_state
        if not self._mods or time.time() < max(st["wait"], st["at"] + MOD_PAUSE if st["at"] else 0):
            self.modsChanged.emit()
            return
        ask = [dict(m) for m in self._mods]

        def ok(r):
            st["at"] = time.time()
            for m in self._mods:
                x = r.get(m["guid"].lower(), {"state": "unknown", "version": "", "link": "", "size": 0, "why": ""})
                m.update(state=x["state"], new=x["version"], link=x["link"], size=x["size"], why=x["why"], title=x.get("name", ""))
        self._mod_work("check", lambda: spt_mods.check(ask, st["spt"]), ok)

    @Slot(str)
    def updateMod(self, guid):
        self._update_mods([m for m in self._mods if m["guid"] == guid and m.get("state") == "update"])

    @Slot()
    def updateAllMods(self):
        self._update_mods([m for m in self._mods if m.get("state") == "update"])

    def _update_mods(self, rows):
        root, st = self._spt_root(), self._mod_state
        if not rows or not root:
            return
        rows = [dict(m) for m in rows]

        def work():
            if spt_mods.busy():
                raise spt_mods.ModError("modRunning")
            done, bad = [], ""
            for k, m in enumerate(rows):
                try:
                    with tempfile.TemporaryDirectory(prefix="tarkovnavi_dl_") as tmp:
                        f = Path(tmp) / "mod.bin"

                        def prog(p, k=k):
                            self._call.emit(lambda: (st.update(progress=(k + p) / len(rows)), self.modsChanged.emit()))
                        spt_mods.download(m["link"], f, prog)
                        done.append((m, spt_mods.install(root, m, f)))
                except spt_mods.ModError as e:
                    bad = str(e)
                    self._call.emit(lambda m=m, e=str(e): self._mod_failed(m, e))
            return done, bad, spt_mods.scan(root)

        def ok(r):
            done, bad, (mods, spt) = r
            old = {m["guid"].lower(): m for m in self._mods}
            fresh = {m["guid"].lower() for m, _ in done}
            for m in mods:
                o = old.get(m["guid"].lower(), {})
                m.update({k: o[k] for k in ("state", "new", "link", "size", "why", "title") if k in o})
                if m["guid"].lower() in fresh:
                    m.update(state="current", new="", why=self._t("modKept") if next(n for x, n in done if x["guid"].lower() == m["guid"].lower())["kept"] else "")
            self._mods, st["spt"], st["error"] = mods, spt, bad
            if done:
                self._announce(self._t("modDone").format(", ".join(m.get("title") or m["name"] for m, _ in done)), "win")
        self._mod_work("install", work, ok)

    def _mod_failed(self, m, key):
        self.toast.emit(f"{m['name']}: {self._t(key.partition(':')[0])}")
        if key == "modManual":
            QDesktopServices.openUrl(QUrl(m["link"]))

    @Slot(str)
    def undoMod(self, path):
        root = self._spt_root()
        if root and any(b["path"] == path for b in spt_mods.backups(root)):
            self._mod_work("install", lambda: (spt_mods.restore(root, Path(path)), spt_mods.scan(root)), lambda r: (setattr(self, "_mods", r[1][0]), self.toast.emit(f"{r[0]}: {self._t('modUndone')}")))
