"""Weapon Builder und Munitionstabelle für die Oberfläche (QML-Kontext „Guns“)."""
from __future__ import annotations

import secrets

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication

import data_fetch
import weapons
from backend import DictModel

GROUPS = {"assault-rifles": ("Sturmgewehre", "Assault rifles"), "assault-carbines": ("Karabiner", "Carbines"), "submachine-guns": ("MPs", "SMGs"),
          "marksman-rifles": ("DMRs", "DMRs"), "bolt-action-rifles": ("Repetierer", "Bolt actions"), "machine-guns": ("MGs", "LMGs"), "shotguns": ("Flinten", "Shotguns"),
          "pistols": ("Pistolen", "Pistols"), "special-weapons": ("Spezial", "Special"), "grenade-launchers": ("Granatwerfer", "Launchers")}
SLOTS = {"scope": ("Visier", "Sight"), "muzzle": ("Mündung", "Muzzle"), "mount": ("Schiene", "Mount"), "foregrip": ("Vordergriff", "Foregrip"),
         "tactical": ("Licht/Laser", "Tactical"), "stock": ("Schaft", "Stock"), "sight_front": ("Korn", "Front sight"), "magazine": ("Magazin", "Magazine"),
         "sight_rear": ("Kimme", "Rear sight"), "pistol_grip": ("Griff", "Pistol grip"), "pistolgrip": ("Griff", "Pistol grip"), "reciever": ("Gehäuse", "Receiver"),
         "barrel": ("Lauf", "Barrel"), "handguard": ("Handschutz", "Handguard"), "charge": ("Ladehebel", "Charging handle"), "gas_block": ("Gasblock", "Gas block"),
         "bipod": ("Zweibein", "Bipod"), "launcher": ("Granatwerfer", "Launcher"), "equipment": ("Zubehör", "Equipment"), "trigger": ("Abzug", "Trigger"),
         "hammer": ("Hammer", "Hammer"), "flashlight": ("Lampe", "Flashlight"), "catch": ("Fanghebel", "Catch"), "nvg": ("Nachtsicht", "NVG")}
ATTR = {"ergonomics": ("Ergonomie ab", "Ergonomics from"), "recoil": ("Rückstoß bis", "Recoil up to"), "magazineCapacity": ("Magazin ab", "Magazine from"), "weight": ("Gewicht bis", "Weight up to"),
        "width": ("Breite", "Width"), "height": ("Höhe", "Height"), "effectiveDistance": ("Reichweite ab", "Range from"), "accuracy": ("Genauigkeit", "Accuracy"),
        "category": ("bestimmtes Bauteil", "specific part type")}
OPTIONS = {"goal": "balanced", "sight": "", "quiet": False, "cap": 30, "budget": 0, "ergo": 0, "trader": 4, "flea": True}


class Arsenal(QObject):
    changed = Signal()
    listChanged = Signal()
    ammoChanged = Signal()
    partsChanged = Signal()

    def __init__(self, app):
        super().__init__(app)
        self.app, self.a, self._stamp = app, None, 0
        self._loading, self._busy = False, False
        self._gun, self._build, self._slot = "", {}, ""
        self._results: list[dict] = []
        self._compare: dict = {}
        self._group, self._query, self._cal, self._part_query = "assault-rifles", "", "Caliber556x45NATO", ""
        self._note = ""
        self._pics: dict[str, str] = {}
        self._pic_jobs: set[str] = set()
        self._parts, self._guns = DictModel(self), DictModel(self)
        app.langChanged.connect(self._all)
        app.dataChanged.connect(self._stale)

    # ---------- Laden ----------
    def _stale(self):
        if self.a and self.app.d["time"] != self._stamp:
            self.a = None
            self.load()

    @Slot()
    def load(self):
        f = data_fetch.cache_dir() / "weapons.json"
        if self.a or self._loading or not f.exists():
            return
        self._loading, stamp = True, self.app.d["time"]

        def ok(a):
            self.a, self._loading, self._stamp = a, False, stamp
            if self._gun and self._gun not in a.items:
                self._gun, self._build = "", {}
            self._all()
        self.app._run(lambda: weapons.load(f), ok, lambda m: (setattr(self, "_loading", False), self.app.toast.emit(m)), "cpu")

    def _all(self):
        self._list()
        self.changed.emit()
        self.ammoChanged.emit()
        self._fill_parts()

    ready = Property(bool, lambda s: s.a is not None, notify=changed)
    busy = Property(bool, lambda s: s._busy, notify=changed)

    def _l(self, pair) -> str:
        return pair[0] if self.app.s["lang"] == "de" else pair[1]

    def _name(self, i) -> str:
        n = self.a.items[i]["n"]
        return n[1] if self.app.s["lang"] == "de" else n[0]

    def opt(self) -> dict:
        return {**OPTIONS, **self.app.s["gunOpt"]}

    def market(self) -> weapons.Market:
        o = self.opt()
        return weapons.Market(self.app._market() == "pve", o["trader"], o["flea"], self.app.s["level"] if self.app.s["level"] > 1 else 79, self.app._done if self.app._done else None)

    # ---------- Waffenliste ----------
    gunModel = Property(QObject, lambda s: s._guns, constant=True)
    group = Property(str, lambda s: s._group, notify=listChanged)

    @Property("QVariantList", notify=listChanged)
    def groups(self):
        used = set(self.a.groups.values()) if self.a else set()
        return [{"key": k, "text": self._l(v)} for k, v in GROUPS.items() if k in used]

    @Slot(str)
    def setGroup(self, g):
        self._group, self._query = g, ""
        self._list()

    @Slot(str)
    def setGunQuery(self, q):
        self._query = q
        self._list()

    def _list(self):
        rows = []
        if self.a:
            words = self._query.lower().split()
            for i, d in self.a.items.items():
                if d["k"] == "gun" and (all(w in f"{d['n'][0]} {d['n'][1]} {d['s']}".lower() for w in words) if words else self.a.groups.get(d["cat"]) == self._group):
                    rows.append({"id": i, "name": d["s"], "full": self._name(i), "icon": self._pic(i), "cal": self._cal_name(d["cal"]), "rpm": d["rpm"]})
        self._guns.set_rows(sorted(rows, key=lambda r: r["name"].lower()))
        self.listChanged.emit()

    def _pic(self, gun) -> str:
        """Freigestelltes Bild der Waffe mit Standardteilen, sofern schon geladen."""
        i = self.a.default.get(gun, gun)
        if i not in self._pics and (f := data_fetch.item_icon_path(i, "base-image")).exists():
            self._pics[i] = QUrl.fromLocalFile(str(f)).toString()
        return self._pics.get(i, "")

    @Slot()
    def loadGunIcons(self):
        if not self.a:
            return
        for gun in [r["id"] for r in self._guns.rows if not r["icon"]] + ([self._gun] if self._gun and not self._pic(self._gun) else []):
            i = self.a.default.get(gun, gun)
            if i in self._pic_jobs:
                continue
            self._pic_jobs.add(i)

            def ok(_p, gun=gun):
                self._guns.set_rows([{**r, "icon": self._pic(gun)} if r["id"] == gun else r for r in self._guns.rows])
                if gun == self._gun:
                    self.changed.emit()
            self.app._run(lambda i=i: data_fetch.item_icon(i, "base-image"), ok, None, "icon")

    @staticmethod
    def _cal_name(c: str) -> str:
        known = {"Caliber12g": "12/70", "Caliber20g": "20/70", "Caliber9x19PARA": "9×19", "Caliber1143x23ACP": ".45 ACP", "Caliber762x35": ".300 Blackout", "Caliber86x70": ".338 LM", "Caliber366TKM": ".366 TKM",
                 "Caliber127x33": ".50 AE", "Caliber9x33R": ".357", "Caliber127x99": ".50 BMG", "Caliber545x39": "5.45×39", "Caliber556x45NATO": "5.56×45", "Caliber762x39": "7.62×39", "Caliber762x51": "7.62×51",
                 "Caliber762x54R": "7.62×54R", "Caliber762x25TT": "7.62×25", "Caliber57x28": "5.7×28", "Caliber46x30": "4.6×30", "Caliber127x55": "12.7×55", "Caliber68x51": "6.8×51", "Caliber93x64": "9.3×64",
                 "Caliber58x42": "5.8×42", "Caliber9x18PM": "9×18", "Caliber23x75": "23×75"}
        return known.get(c) or c.removeprefix("Caliber").replace("x", "×").removesuffix("NATO")

    # ---------- Setup ----------
    @Slot(str)
    def pick(self, gun):
        if self.a and self.a.items.get(gun, {}).get("k") == "gun":
            self._gun, self._results, self._compare, self._slot, self._note = gun, [], {}, "", ""
            self._cal = self.a.items[gun]["cal"] or self._cal
            self.standard()
            self.ammoChanged.emit()

    @Slot()
    def close(self):
        self._gun, self._build, self._results, self._slot = "", {}, [], ""
        self.changed.emit()

    @Slot()
    def standard(self):
        p = self.a.default.get(self._gun)
        self._set(self.a.from_parts(self._gun, self.a.items[p]["parts"]) if p else {})

    @Slot()
    def strip(self):
        self._set({})

    def _set(self, build):
        self._build = self.a.tidy(self._gun, build)
        self.changed.emit()
        self._fill_parts()

    def _slot_name(self, name: str) -> str:
        n = name.removeprefix("mod_")
        base = n.rstrip("0123456789").rstrip("_")
        return self._l(SLOTS[base]) if base in SLOTS else base.replace("_", " ").capitalize()

    def _view(self, build) -> dict:
        """Kennwerte eines Setups für die Anzeige."""
        st, c = self.a.stats(self._gun, build), self.a.cost(self._gun, build, self.market())
        money = self.app._money
        shop = [{"name": self._name(c["source"]) if self.a.items[c["source"]]["k"] == "gun" else self.app._t("gunPreset"), "price": money(c["price"]), "where": c["where"] or self.app._t("flea"), "ok": c["price"] > 0}]
        shop += [{"name": self._name(i), "price": money(p), "where": w or self.app._t("flea"), "ok": p > 0} for i, p, w in c["rows"]]
        return {"ergo": st["ergo"], "rv": st["rv"], "rh": st["rh"], "weight": st["weight"], "cap": st["cap"], "price": money(c["total"]), "total": c["total"], "gaps": c["gaps"], "shop": shop,
                "conflicts": [f"{self.a.items[build[x]]['s']} ✕ {self.a.items[build[y]]['s']}" for x, y in self.a.conflicts(self._gun, build)], "missing": len(self.a.missing(self._gun, build))}

    @Property("QVariantMap", notify=changed)
    def gun(self):
        if not self.a or not self._gun:
            return {}
        d, base = self.a.items[self._gun], self.a.stats(self._gun, {})
        slots, bad = [], {p for pair in self.a.conflicts(self._gun, self._build) for p in pair}
        for path, depth, s in self.a.slots(self._gun, self._build):
            i = self._build.get(path)
            p = self.a.items.get(i, {})
            slots.append({"path": path, "depth": depth, "slot": self._slot_name(s[1]), "need": s[2] and not i, "part": self._name(i) if i else "", "short": p.get("s", ""),
                          "e": p.get("e", 0), "r": round(-100 * p.get("r", 0), 1), "bad": path in bad, "on": path == self._slot, "count": len(s[3])})
        return {"id": self._gun, "name": d["s"], "full": self._name(self._gun), "icon": self._pic(self._gun), "cal": self._cal_name(d["cal"]), "rpm": d["rpm"],
                "baseRecoil": base["rv"], "baseRh": base["rh"], "slots": slots, **self._view(self._build), "note": self._note}

    # ---------- Teile eines Slots ----------
    partModel = Property(QObject, lambda s: s._parts, constant=True)
    slotName = Property(str, lambda s: next((x["slot"] for x in s.gun.get("slots", []) if x["on"]), ""), notify=partsChanged)

    @Slot(str)
    def openSlot(self, path):
        self._slot, self._part_query = ("" if path == self._slot else path), ""
        self.changed.emit()
        self._fill_parts()

    @Slot(str)
    def setPartQuery(self, q):
        self._part_query = q
        self._fill_parts()

    def _fill_parts(self):
        rows = []
        if self.a and self._gun and self._slot:
            s = next((s for p, _, s in self.a.slots(self._gun, self._build) if p == self._slot), None)
            m, words = self.market(), self._part_query.lower().split()
            clash = self.a._relations()
            others = {i for p, i in self._build.items() if not (p + "/").startswith(self._slot + "/")}
            for i in s[3] if s else []:
                d = self.a.items[i]
                if not all(w in f"{d['n'][0]} {d['n'][1]} {d['s']}".lower() for w in words):
                    continue
                price, where = self.a.price(i, m)
                rows.append({"id": i, "name": self._name(i), "icon": self.app._icon_url(i), "e": d["e"], "r": round(-100 * d["r"], 1), "w": d["w"], "price": self.app._money(price), "buy": price > 0,
                             "where": where or self.app._t("flea") if price else self.app._t("gunNoShop"), "clash": bool(clash.get(i, frozenset()) & others), "on": self._build.get(self._slot) == i,
                             "extra": f"{d['cap']}×" if d["k"] == "mag" else f"{d['zoom']:g}×" if d["k"] == "scope" else ""})
            rows.sort(key=lambda r: (not r["on"], r["clash"], not r["buy"], -(r["r"] + r["e"]), r["name"]))
        self._parts.set_rows(rows[:80])
        self.partsChanged.emit()

    @Slot()
    def loadPartIcons(self):
        self.app._load_icons(self._parts)

    @Slot(str)
    def mount(self, i):
        """Teil einsetzen; passende Unterteile bleiben, i == "" entfernt."""
        if not self._slot:
            return
        b = {p: v for p, v in self._build.items() if p != self._slot}
        if i and self._build.get(self._slot) != i:
            b[self._slot] = i
        self._set(b)

    # ---------- Optimierer ----------
    options = Property("QVariantMap", lambda s: s.opt(), notify=changed)

    @Slot(str, "QVariant")
    def setOption(self, k, v):
        if k in OPTIONS:
            self.app.s["gunOpt"] = {**self.app.s["gunOpt"], k: type(OPTIONS[k])(v)}
            self.app._touch()
            self.changed.emit()
            self._fill_parts()

    @Slot()
    def optimize(self):
        if not self.a or not self._gun or self._busy:
            return
        a, gun, o, m = self.a, self._gun, self.opt(), self.market()
        self._busy = True
        self.changed.emit()

        def ok(res):
            self._busy = False
            if gun == self._gun and a is self.a:
                self._results = res
                self._note = "" if res[0]["ok"] else self.app._t("gunBest")
                self._set(res[0]["build"])
            self.changed.emit()
        mags = [a.items[i]["cap"] for s in a.items[gun]["slots"] if s[1] == "mod_magazine" for i in s[3] if a.items[i]["k"] == "mag" and a.price(i, m)[0]]
        cap = min(o["cap"], max(mags, default=0))  # mehr, als das größte käufliche Magazin fasst, geht nicht
        self.app._run(lambda: a.optimize(gun, m, o["goal"], o["budget"], o["ergo"], 0, o["sight"], o["quiet"], cap), ok, self._fail, "cpu")

    def _fail(self, msg):
        self._busy = False
        self.changed.emit()
        self.app.toast.emit(msg)

    @Property("QVariantList", notify=changed)
    def results(self):
        if not self._results:
            return []
        first = self._results[0]
        out = []
        for n, r in enumerate(self._results):
            less = 1 - r["cost"]["total"] / max(1, first["cost"]["total"])
            out.append({"n": n, "ergo": r["stats"]["ergo"], "rv": r["stats"]["rv"], "price": self.app._money(r["cost"]["total"]), "less": round(less * 100), "on": r["build"] == self._build})
        return out

    @Slot(int)
    def useResult(self, n):
        if 0 <= n < len(self._results):
            self._set(self._results[n]["build"])

    # ---------- Vergleich ----------
    @Slot()
    def pin(self):
        self._compare = {} if self._compare else {"build": dict(self._build)}
        self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def compare(self):
        if not self._compare or not self.a or not self._gun:
            return {}
        return self._view(self.a.tidy(self._gun, self._compare["build"]))

    # ---------- Speichern und Teilen ----------
    @Property("QVariantList", notify=changed)
    def saved(self):
        out = []
        for b in self.app.s["builds"] if self.a else []:
            if (dec := self.a.decode(b["code"])) and (not self._gun or dec[0] == self._gun):
                st = self.a.stats(*dec)
                out.append({"id": b["id"], "name": b["name"], "gun": self.a.items[dec[0]]["s"], "ergo": st["ergo"], "rv": st["rv"], "icon": self._pic(dec[0])})
        return out

    @Slot(str)
    def save(self, name):
        if self._gun and self._build:
            name = name.strip()[:40] or self.a.items[self._gun]["s"]
            self.app.s["builds"] = [*self.app.s["builds"][-99:], {"id": secrets.token_hex(4), "name": name, "code": self.a.encode(self._gun, self._build)}]
            self.app._touch()
            self.app.toast.emit(self.app._t("gunSaved"))
            self.changed.emit()

    @Slot(str)
    def openSaved(self, i):
        b = next((b for b in self.app.s["builds"] if b["id"] == i), None)
        if b:
            self._open_code(b["code"])

    @Slot(str)
    def removeSaved(self, i):
        self.app.s["builds"] = [b for b in self.app.s["builds"] if b["id"] != i]
        self.app._touch()
        self.changed.emit()

    def _open_code(self, code):
        dec = self.a.decode(code) if self.a else None
        if dec:
            self._gun, self._results, self._slot, self._note = dec[0], [], "", ""
            self._cal = self.a.items[dec[0]]["cal"] or self._cal
            self._set(dec[1])
            self.ammoChanged.emit()
        return bool(dec)

    @Slot()
    def share(self):
        if self._gun:
            QGuiApplication.clipboard().setText(self.a.encode(self._gun, self._build))
            self.app.toast.emit(self.app._t("gunShared"))

    @Slot()
    def paste(self):
        if not self._open_code(QGuiApplication.clipboard().text()[:5000]):
            self.app.toast.emit(self.app._t("gunBadCode"))

    # ---------- Gunsmith ----------
    @Property("QVariantList", notify=changed)
    def smith(self):
        if not self.a:
            return []
        out = []
        for n, j in enumerate(self.a.smith):
            q = self.app._tasks.get(j["quest"])
            if q and j["gun"] in self.a.items and q["id"] not in self.app._done:
                want = [f"{self._l(ATTR[k])} {v[0]:g}" for k, v in j["attr"].items() if k in ATTR]
                out.append({"n": n, "name": self.app._n(q["name"]), "gun": self.a.items[j["gun"]]["s"], "level": q["level"], "want": ", ".join(want + [self.a.items[i]["s"] for i in j["all"] if i in self.a.items]),
                            "open": self.app._is_available(q)})
        return sorted(out, key=lambda r: (not r["open"], r["level"], r["name"]))

    @Slot(int)
    def solveSmith(self, n):
        if not self.a or self._busy:
            return
        a, j, m = self.a, self.a.smith[n], self.market()
        self._busy = True
        self.changed.emit()

        def ok(r):
            self._busy = False
            if a is self.a:
                self._gun, self._results, self._slot = j["gun"], [], ""
                t = self.app._t("smithOk" if r["ok"] else "smithBad")
                self._note = t + (f" {self.app._t('smithOpen')}: " + ", ".join(self._l(ATTR[k]) for k in r["open"]) if r["open"] else "")
                self._set(r["build"])
            self.changed.emit()
        self.app._run(lambda: a.solve_smith(j, m), ok, self._fail, "cpu")

    # ---------- Munition ----------
    caliber = Property(str, lambda s: s._cal, notify=ammoChanged)

    @Slot(str)
    def setCaliber(self, c):
        self._cal = c
        self.ammoChanged.emit()

    @Property("QVariantList", notify=ammoChanged)
    def calibers(self):
        cals = {d["cal"] for d in self.a.items.values() if d["k"] == "gun"} & {d["cal"] for d in self.a.items.values() if d["k"] == "ammo"} if self.a else set()
        return sorted(({"key": c, "text": self._cal_name(c)} for c in cals), key=lambda r: r["text"])

    @Property("QVariantList", notify=ammoChanged)
    def ammo(self):
        if not self.a:
            return []
        m, rows = self.market(), []
        for i, d in self.a.items.items():
            if d["k"] == "ammo" and d["cal"] == self._cal and d["type"] in ("bullet", "buckshot"):
                price, where = self.a.price(i, m)
                rows.append({"id": i, "name": d["s"], "dmg": d["dmg"], "num": d["num"], "pen": d["pen"], "frag": round(d["frag"] * 100), "rec": round(d["rec"] * 100) if abs(d["rec"]) < 1 else round(d["rec"]),
                             "v": round(d["v"]), "price": self.app._money(price), "where": (where or self.app._t("flea")) if price else self.app._t("gunNoShop"), "chance": [weapons.pen_chance(d["pen"], k) for k in range(1, 7)]})
        return sorted(rows, key=lambda r: -r["pen"])
