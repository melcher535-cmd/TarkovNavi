"""Waffen: Teile, Werte, Bestenliste für Munition und die Suche nach dem besten Setup.

Werte wie im Spiel ohne Fähigkeiten: Ergonomie = Summe, Rückstoß = Grundwert * (1 + Summe der Teile).
Ein Setup ist {Pfad: Item}; ein Pfad ist die Kette der Slot-IDs ab der Waffe ("slot/slot").
"""
from __future__ import annotations

import base64
import heapq
import json
import re
import zlib
from itertools import count

SILENCER = "550aa4cd4bdc2dd8348b456c"
IRON = "55818ac54bdc2d5b648b456e"
SIGHT, QUIET = 1, 2
GOALS = {"recoil": (1.0, 0.04), "ergo": (0.04, 1.0), "balanced": (1.0, 1.0), "value": (1.0, 1.0), "cheap": (0.02, 0.02)}
CODE = "NAVI1-"
EMPTY = {0: (0.0, ())}


# ---------- Daten ----------
def build_data(src: dict) -> dict:
    """Kompakter Auszug aller Waffen, Teile, Munition und Gunsmith-Aufgaben."""
    pvp, pve, season = (src.get(f"{m}/items", {}).get("items", {}) for m in ("regular", "pve", "pvp-season"))
    en, de = src["items_en"], src["items_de"]
    traders = {i: src["traders_en"].get(f"{i} Nickname", "?") for i in src["traders"]["traders"]} if "traders" in src["traders"] \
        else {i: src["traders_en"].get(f"{i} Nickname", "?") for i in src["traders"]}
    kinds = {"ItemPropertiesWeapon": "gun", "ItemPropertiesWeaponMod": "mod", "ItemPropertiesBarrel": "mod", "ItemPropertiesMagazine": "mag",
             "ItemPropertiesScope": "scope", "ItemPropertiesAmmo": "ammo", "ItemPropertiesPreset": "preset"}
    cats = {c for d in pvp.values() for c in d.get("conflictingCategories") or []}
    out: dict = {}

    def flea(d):
        return 0 if not d or "noFlea" in d.get("types", []) else d.get("avg24hPrice") or d.get("lastLowPrice") or 0
    for i, d in pvp.items():
        p = d.get("properties") or {}
        kind = kinds.get(p.get("propertiesType"))
        if not kind or (kind != "preset" and f"{i} Name" not in en):
            continue
        r = {"k": kind, "n": [en.get(f"{i} Name", ""), de.get(f"{i} Name") or en.get(f"{i} Name", "")], "s": en.get(f"{i} ShortName", ""),
             "w": d.get("weight") or 0, "f": [flea(d), flea(pve.get(i)), flea(season.get(i))], "fl": d.get("minLevelForFlea") or 0,
             "b": [[traders.get(b["trader"], "?"), b.get("minTraderLevel") or 1, b.get("priceRUB") or 0, b.get("taskUnlock") or ""] for b in d.get("buyFromTrader") or []]}
        if kind == "ammo":
            r.update({k: p.get(v) or 0 for k, v in {"dmg": "damage", "pen": "penetrationPower", "ad": "armorDamage", "frag": "fragmentationChance",
                                                    "rec": "recoilModifier", "acc": "accuracyModifier", "v": "initialSpeed", "num": "projectileCount"}.items()},
                     cal=p.get("caliber") or "", tr=bool(p.get("tracer")), type=p.get("ammoType") or "")
        elif kind == "preset":
            if p.get("baseItem") not in pvp:
                continue
            r.update(base=p["baseItem"], parts=[c["item"] for c in d.get("containsItems") or []], default=bool(p.get("default")))
        else:
            r.update(e=p.get("ergonomics") or 0, slots=[[s["id"], s["nameId"], bool(s.get("required")), s["filters"]["allowedItems"]] for s in p.get("slots") or []])
            if kind == "gun":
                r.update(rv=p.get("recoilVertical") or 0, rh=p.get("recoilHorizontal") or 0, rpm=p.get("fireRate") or 0, cal=p.get("caliber") or "",
                         ammo=p.get("allowedAmmo") or [], cat=(d.get("handbookCategories") or [""])[0], range=p.get("effectiveDistance") or 0)
            else:
                r["r"] = p.get("recoilModifier") or 0
            if kind == "mag":
                r["cap"] = p.get("capacity") or 0
            if kind == "scope":
                r["zoom"] = max((z for m in p.get("zoomLevels") or [] for z in (m if isinstance(m, list) else [m])), default=1)
            c = d.get("categories") or []
            r["tag"] = (SIGHT if kind == "scope" else 0) | (QUIET if SILENCER in c else 0)
            r["x"], r["xs"], r["xc"] = d.get("conflictingItems") or [], d.get("conflictingSlotIds") or [], d.get("conflictingCategories") or []
            r["c"] = [k for k in c if k in cats]
        out[i] = r
    for r in out.values():  # Patronenkammern und unbekannte Teile sind keine Anbauteile
        if "slots" in r:
            r["slots"] = [s for s in ([a, b, c, [j for j in al if "slots" in out.get(j, {})]] for a, b, c, al in r["slots"]) if s[3]]
    tasks = src["tasks"]["tasks"]
    smith = []
    for q in tasks.values() if isinstance(tasks, dict) else tasks:
        for o in q["objectives"]:
            if o.get("type") == "buildWeapon":
                smith.append({"quest": q["id"], "gun": o["item"], "all": [a if isinstance(a, str) else a["id"] for a in o.get("containsAll") or []],
                              "cats": len(o.get("containsCategory") or []),
                              "attr": {k: [v["value"], v["compareMethod"]] for k, v in (o.get("buildAttributes") or {}).items()
                                       if not (v["value"] == 0 and v["compareMethod"] == ">=")}})
    groups = src["regular/items"].get("handbookCategories") or {}
    return {"items": out, "smith": smith, "groups": {i: groups.get(i, {}).get("normalizedName", "") for i in {r["cat"] for r in out.values() if r["k"] == "gun"}}}


# ---------- Setup ----------
class Armory:
    def __init__(self, data: dict):
        self.items: dict[str, dict] = data["items"]
        self.smith = data["smith"]
        self.groups = data.get("groups", {})
        self.presets: dict[str, list[str]] = {}
        for i, d in self.items.items():
            if d["k"] == "preset":
                self.presets.setdefault(d["base"], []).append(i)
        self.default = {}
        for g, ps in self.presets.items():
            self.default[g] = next((p for p in ps if self.items[p]["default"]), ps[0])
        self._clash: dict[str, frozenset] | None = None
        self._reach: dict[str, frozenset] = {}

    def _relations(self):
        """Gegenseitige Konflikte und von jedem Teil aus erreichbare Teile, einmal vorberechnet."""
        if self._clash is None:
            by_cat, clash = {}, {}
            for i, d in self.items.items():
                for c in d.get("c", ()):
                    by_cat.setdefault(c, []).append(i)
            for i, d in self.items.items():
                for j in [*d.get("x", ()), *(k for c in d.get("xc", ()) for k in by_cat.get(c, ()))]:
                    if j != i:
                        clash.setdefault(i, set()).add(j)
                        clash.setdefault(j, set()).add(i)
            self._clash = {i: frozenset(v) for i, v in clash.items()}
        return self._clash

    def reach(self, i: str) -> frozenset:
        """Alle Teile und Slots, die unterhalb von i vorkommen können."""
        if i not in self._reach:
            seen, todo = set(), [i]
            while todo:
                for sid, _, _, allowed in self.items[todo.pop()]["slots"]:
                    seen.add(sid)
                    for j in allowed:
                        if j in self.items and j not in seen:
                            seen.add(j)
                            todo.append(j)
            self._reach[i] = frozenset(seen)
        return self._reach[i]

    # Bezugsquellen
    def price(self, i: str, m: "Market") -> tuple[int, str]:
        """Günstigster Preis und Quelle; (0, "") wenn unter diesen Bedingungen nicht zu kaufen."""
        d = self.items[i]
        offers = [(rub, f"{t} {lv}") for t, lv, rub, quest in d["b"] if lv <= m.trader and (not quest or m.quests is None or quest in m.quests) and rub]
        if m.flea and d["f"][m.mode] and d["fl"] <= m.level:
            offers.append((d["f"][m.mode], ""))
        return min(offers, default=(0, "-"))

    def slots(self, gun: str, build: dict[str, str]):
        """Alle sichtbaren Slots in Baumreihenfolge: (Pfad, Tiefe, Slot)."""
        def walk(item, base, depth):
            for s in self.items[item]["slots"]:
                path = f"{base}{s[0]}"
                yield path, depth, s
                if path in build and build[path] in self.items:
                    yield from walk(build[path], path + "/", depth + 1)
        yield from walk(gun, "", 0)

    def tidy(self, gun: str, build: dict[str, str]) -> dict[str, str]:
        """Nur Teile behalten, die an ihrem Platz sitzen dürfen."""
        out: dict[str, str] = {}

        def walk(item, base):
            for s in self.items[item]["slots"]:
                path = f"{base}{s[0]}"
                i = build.get(path)
                if i in self.items and i in s[3]:
                    out[path] = i
                    walk(i, path + "/")
        walk(gun, "")
        return out

    def from_parts(self, gun: str, parts: list[str]) -> dict[str, str]:
        """Fertiges Setup (Teileliste) in Slots einsortieren."""
        left, out = [p for p in parts if p != gun and p in self.items], {}

        def walk(item, base):
            for s in self.items[item]["slots"]:
                hit = next((p for p in left if p in s[3]), None)
                if hit:
                    left.remove(hit)
                    out[f"{base}{s[0]}"] = hit
                    walk(hit, f"{base}{s[0]}/")
        walk(gun, "")
        return out

    def stats(self, gun: str, build: dict[str, str]) -> dict:
        g, parts = self.items[gun], [self.items[i] for i in build.values()]
        r = 1 + sum(p["r"] for p in parts)
        cap = max((p["cap"] for p in parts if p["k"] == "mag"), default=0)
        return {"ergo": round(max(0, min(100, g["e"] + sum(p["e"] for p in parts))), 1), "rv": round(g["rv"] * r), "rh": round(g["rh"] * r),
                "mod": r - 1, "weight": round(g["w"] + sum(p["w"] for p in parts), 2), "cap": cap}

    def conflicts(self, gun: str, build: dict[str, str]) -> list[tuple[str, str]]:
        """Paare (Pfad, Pfad), die sich ausschließen."""
        rows, out = list(build.items()), []
        for a, i in rows:
            x = self.items[i]
            if not (x["x"] or x["xs"] or x["xc"]):
                continue
            for b, j in rows:
                if a != b and (j in x["x"] or b.rsplit("/", 1)[-1] in x["xs"] or any(c in x["xc"] for c in self.items[j]["c"])) and (b, a) not in out:
                    out.append((a, b))
        return out

    def missing(self, gun: str, build: dict[str, str]) -> list[str]:
        return [p for p, d, s in self.slots(gun, build) if (s[2] or (d == 0 and s[1] == "mod_magazine")) and p not in build]

    def cost(self, gun: str, build: dict[str, str], m: "Market") -> dict:
        """Einkauf: günstigste Kombination aus Waffe (blank oder als Setup) und fehlenden Teilen."""
        best = None
        for src in [gun, *self.presets.get(gun, [])]:
            p, where = self.price(src, m)
            if not p:
                continue
            have = list(self.items[src].get("parts", []))
            rows, total, gaps = [], p, 0
            for i in build.values():
                if i in have:
                    have.remove(i)
                    continue
                q, w = self.price(i, m)
                rows.append((i, q, w))
                total += q
                gaps += not q
            if best is None or (gaps, total) < (best["gaps"], best["total"]):
                best = {"source": src, "price": p, "where": where, "rows": rows, "total": total, "gaps": gaps}
        if best:
            return best
        rows = [(i, *self.price(i, m)) for i in build.values()]
        return {"source": gun, "price": 0, "where": "-", "rows": rows, "total": sum(r[1] for r in rows), "gaps": 1 + sum(not r[1] for r in rows)}

    # ---------- Bestes Setup ----------
    def optimize(self, gun: str, m: "Market", goal="balanced", budget=0, min_ergo=0, max_recoil=0, sight="", quiet=False, cap=0,
                 keep: dict[str, str] | None = None, extra=(), max_weight=0) -> list[dict]:
        """Bis zu drei Setups: das beste unter den Vorgaben und spürbar günstigere Alternativen.

        Der Slotbaum wird exakt über dynamische Programmierung gelöst; Konflikte zwischen Ästen löst eine Verzweigung
        (mal das eine, mal das andere Teil verbieten). Preis- und Mindestwerte steuern Gewichte, die nachgeregelt werden.
        """
        wr, we = GOALS[goal]
        need = (SIGHT if sight else 0) | (QUIET if quiet else 0)
        keep = set((keep or {}).values())
        price = {}

        clash, items = self._relations(), self.items
        std = self.default.get(gun)  # Teile, die beim Kauf der Standardwaffe schon dabei sind
        included = set(items[std]["parts"]) if std and self.price(std, m)[0] else set()

        def usable(i):
            d = items[i]
            if d["k"] == "scope" and sight and ((sight == "red" and d["zoom"] > 2) or (sight == "zoom" and d["zoom"] < 3)):
                return False
            if d["k"] == "mag" and cap and d["cap"] < cap:
                return False
            if i not in price:
                price[i] = self.price(i, m)[0]
            return price[i] > 0 or i in extra or i in keep or i in included

        allowed_of: dict[str, list] = {}

        def options(i):
            """Slots eines Teils mit den unter diesen Vorgaben nutzbaren Teilen; ein Magazin gehört an jede Waffe."""
            if i not in allowed_of:
                allowed_of[i] = [(sid, req or (i == gun and name == "mod_magazine"), [j for j in al if j in items and usable(j)])
                                 for sid, name, req, al in items[i]["slots"]]
            return allowed_of[i]

        def search(lam, mu, nu=0.0):
            """Bestes konfliktfreies Setup für diese Gewichte (Verzweigen und Begrenzen)."""
            memo: dict[tuple, dict] = {}
            worth = {}

            def value(i):
                if i not in worth:
                    d = items[i]
                    worth[i] = -100 * d["r"] * (wr + nu) + d["e"] * (we + mu) - price.get(i, 0) * lam - d["w"] * heavy + (1e5 if i in extra else 0)
                return worth[i]

            def subtree(i, out, open_):
                """Beste Wertung je erreichter Eigenschaftsmaske: {Maske: (Wert, ((Slot, Item, Teilbaum), …))}."""
                if not items[i]["slots"]:
                    return EMPTY
                key = (i, out & self.reach(i))
                if key in memo:
                    return memo[key]
                state, open_ = {0: (0.0, ())}, open_ | {i}
                for sid, req, allowed in options(i):
                    opts = {} if req else {0: (0.0, None)}
                    if sid not in out:
                        for j in allowed:
                            if j in out or j in open_:
                                continue
                            v, tag = value(j), items[j]["tag"] & need
                            for mask, (sv, sub) in subtree(j, out, open_).items():
                                k = mask | tag
                                if k not in opts or v + sv > opts[k][0]:
                                    opts[k] = (v + sv, (sid, j, sub))
                    if not opts:  # Pflichtteil unter diesen Bedingungen nicht zu bekommen
                        opts = {0: (-400.0, None)}
                    new = {}
                    for ma, (va, pa) in state.items():
                        for mb, (vb, pb) in opts.items():
                            k = ma | mb
                            if k not in new or va + vb > new[k][0]:
                                new[k] = (va + vb, pa + (pb,) if pb else pa)
                    state = new
                memo[key] = state
                return state

            def unpack(tree, base=""):
                build = {}
                for sid, i, sub in tree:
                    build[f"{base}{sid}"] = i
                    build.update(unpack(sub, f"{base}{sid}/"))
                return build

            n, heap, seen, last = count(), [], set(), {}

            def push(out):
                if out not in seen:
                    seen.add(out)
                    res = subtree(gun, out, frozenset())
                    v, tree = res.get(need) or max(res.values(), key=lambda s: s[0])
                    heapq.heappush(heap, (-v, next(n), unpack(tree), out))
            push(frozenset())
            for _ in range(300):
                if not heap:
                    break
                _, _, build, out = heapq.heappop(heap)
                last = build
                bad = self.conflicts(gun, build)
                if not bad:
                    return build
                # Entweder fehlt a, oder a ist dabei und dann fehlt alles, was sich mit a beißt.
                a = max((build[p] for pair in bad for p in pair), key=lambda i: (sum(i in (build[x], build[y]) for x, y in bad), i))
                push(out | {a})
                push(out | clash.get(a, frozenset()) | frozenset(items[a]["xs"]))
            while bad := self.conflicts(gun, last):  # Notlösung: ein Konfliktteil weglassen
                last = {p: i for p, i in last.items() if not (p + "/").startswith(bad[0][1] + "/")}
            return last

        found: dict[tuple, dict] = {}

        def rate(build):
            key = tuple(sorted(build.items()))
            if key not in found:
                st, c = self.stats(gun, build), self.cost(gun, build, m)
                found[key] = {"build": build, "stats": st, "cost": c, "score": -100 * st["mod"] * wr + st["ergo"] * we, "quiet": any(self.items[i]["tag"] & QUIET for i in build.values()),
                              "sight": any(self.items[i]["tag"] & SIGHT for i in build.values())}
            return found[key]

        def fits(r):
            st = r["stats"]
            return (not budget or r["cost"]["total"] <= budget) and st["ergo"] >= min_ergo and (not max_recoil or st["rv"] + st["rh"] <= max_recoil) \
                and (not max_weight or st["weight"] <= max_weight) and (not sight or r["sight"]) and (not quiet or r["quiet"]) and not self.missing(gun, r["build"]) and set(extra) <= set(r["build"].values())

        base = {"value": 1 / 4000, "cheap": 1 / 1000}.get(goal, 1e-7)
        lams = [base] + [x for x in (1 / 20000, 1 / 10000, 1 / 5000, 1 / 2500, 1 / 1200, 1 / 600, 1 / 200) if x > base]
        mus = [0.0] + ([0.15, 0.4, 0.9, 2.0, 5.0, 20.0] if min_ergo else [])
        heavy = 0.05
        nus = [0.0] + ([0.3, 1.0, 3.0, 10.0, 100.0] if max_recoil else [])
        for lam in lams:
            for nu in nus:
                for mu in mus:
                    if rate(search(lam, mu, nu))["stats"]["ergo"] >= min_ergo:
                        break
        if max_weight:
            for heavy in (3.0, 15.0, 60.0, 250.0, 1000.0):
                for lam in lams[:4]:
                    for nu in nus:
                        for mu in mus:
                            rate(search(lam, mu, nu))
            heavy = 0.05
        if budget:  # Preisgewicht einkreisen, bis das Budget gerade passt
            lo, hi = 0.0, 1 / 200
            for _ in range(8):
                mid = (lo + hi) / 2
                if any(rate(search(mid, mu, nu))["cost"]["total"] <= budget for mu in mus for nu in nus[:3]):
                    hi = mid
                else:
                    lo = mid
        pool = [r for r in found.values() if fits(r)]
        ok = bool(pool)
        pool = pool or list(found.values())
        per_rub = {"value": 1 / 4000, "cheap": 1.0}.get(goal, 1e-7)

        def rank(r):
            return r["score"] - (r["cost"]["total"] + r["cost"]["gaps"] * 1e6) * per_rub
        if not ok:  # nichts erfüllt alles: das, was am nächsten kommt
            def gap(r):
                st = r["stats"]
                return (len(self.missing(gun, r["build"])) + r["cost"]["gaps"]) * 100 + max(0, min_ergo - st["ergo"]) + (max(0, st["rv"] + st["rh"] - max_recoil) / 5 if max_recoil else 0) \
                    + (max(0, r["cost"]["total"] - budget) / 5000 if budget else 0) + 50 * (bool(sight) and not r["sight"]) + 50 * (quiet and not r["quiet"]) \
                    + 200 * len(set(extra) - set(r["build"].values())) + (max(0, st["weight"] - max_weight) * 20 if max_weight else 0)
            return [{**min(pool, key=gap), "ok": False}]
        best = max(pool, key=rank)
        out = [{**best, "ok": True}]
        for share in (0.8, 0.5):
            c = [r for r in pool if r["cost"]["total"] <= out[-1]["cost"]["total"] * share + 1 and r["score"] < out[-1]["score"]]
            if c:
                out.append({**max(c, key=lambda r: r["score"]), "ok": True})
        return out

    def solve_smith(self, job: dict, m: "Market") -> dict:
        """Möglichst billiges Setup für eine Gunsmith-Aufgabe; `open` nennt Vorgaben, die von Hand zu prüfen sind."""
        at = {k: v[0] for k, v in job["attr"].items()}
        res = self.optimize(job["gun"], m, "cheap", min_ergo=at.get("ergonomics", 0), max_recoil=at.get("recoil", 0), cap=at.get("magazineCapacity", 0),
                            max_weight=at.get("weight", 0), extra=tuple(job["all"]))[0]
        have = set(res["build"].values())
        return {**res, "ok": res["ok"] and all(i in have for i in job["all"]),
                "open": [k for k in ("width", "height", "effectiveDistance", "accuracy") if k in at] + (["category"] if job["cats"] else [])}

    # ---------- Teilen ----------
    def encode(self, gun: str, build: dict[str, str]) -> str:
        rows = [gun] + [f"{n}{build[p]}" for n, (p, _, _) in enumerate(self.slots(gun, build)) if p in build]
        return CODE + base64.urlsafe_b64encode(zlib.compress("|".join(rows).encode(), 9)).decode().rstrip("=")

    def decode(self, code: str) -> tuple[str, dict[str, str]] | None:
        code = code.strip()
        if not code.startswith(CODE) or len(code) > 4000:
            return None
        try:
            raw = code[len(CODE):]
            unpack = zlib.decompressobj()
            text = unpack.decompress(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)), 20_000).decode("ascii")
            if not unpack.eof:  # abgeschnittener Code
                return None
        except (ValueError, zlib.error):
            return None
        gun, *rows = text.split("|")
        if self.items.get(gun, {}).get("k") != "gun" or not all(re.fullmatch(r"\d{1,3}[0-9a-f]{24}", r) for r in rows):
            return None
        want, build = {int(r[:-24]): r[-24:] for r in rows}, {}
        n = 0

        def walk(item, base):
            nonlocal n
            for s in self.items[item]["slots"]:
                i, path = want.get(n), f"{base}{s[0]}"
                n += 1
                if i in self.items and i in s[3]:
                    build[path] = i
                    walk(i, path + "/")
        walk(gun, "")
        return gun, build


class Market:
    """Einkaufsbedingungen: Spielmodus, Händlerlevel, Flohmarkt, erledigte Quests (None = egal)."""

    def __init__(self, mode="pvp", trader=4, flea=True, level=79, quests=None):
        self.mode, self.trader, self.flea, self.level, self.quests = {"pve": 1, "season": 2}.get(mode, 0), trader, flea and level >= 15, level, quests


# ---------- Munition ----------
def pen_chance(pen: float, armor: int) -> int:
    """Durchschlagschance (%) beim ersten Treffer auf volle Panzerung der Klasse `armor` (bekannte Community-Formel)."""
    a = (121 - 5000 / (45 + 200)) * armor * 10 * 0.01
    if a >= pen + 15:
        return 0
    return round(max(0, min(100, 100 + pen / (0.9 * a - pen) if a <= pen else 0.4 * (a - pen - 15) ** 2)))


def load(path) -> Armory:
    return Armory(json.loads(path.read_text(encoding="utf-8")))
