import itertools
import math
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import mapimage  # noqa: E402
import story  # noqa: E402
import wiki  # noqa: E402
from route_planner import Point, dist, plan  # noqa: E402


def length(start, order):
    t, cur = 0.0, start
    for p in order:
        t += dist(cur, p)
        cur = p
    return t


@pytest.mark.parametrize("seed", range(12))
def test_close_to_optimum(seed):
    r = random.Random(seed)
    pts = [(r.uniform(0, 500), r.uniform(0, 500)) for _ in range(7)]
    end = (r.uniform(0, 500), r.uniform(0, 500))
    route = plan((0, 0), [Point(str(i), [p]) for i, p in enumerate(pts)], [end])
    best = min(length((0, 0), [*perm, end]) for perm in itertools.permutations(pts))
    assert route.total <= best + 1e-6


def test_dependencies_and_determinism():
    pts = [Point("b", [(1, 0)], {"a"}), Point("a", [(100, 0)]), Point("c", [(50, 0)])]
    r1, r2 = plan((0, 0), pts), plan((0, 0), list(pts))
    ids = [s.point.id for s in r1.steps]
    assert ids.index("a") < ids.index("b")
    assert ids == [s.point.id for s in r2.steps]


def test_picks_nearest_spot_and_extract():
    r = plan((0, 0), [Point("x", [(500, 0), (10, 0)])], [(900, 0), (20, 0)])
    assert (r.steps[0].spot, r.end) == (1, 1)
    assert math.isclose(r.total, 20)


def test_cycle_empty_and_duplicates():
    r = plan((0, 0), [Point("a", [(1, 1)], {"b"}), Point("b", [(2, 2)], {"a"})])
    assert not r.steps and len(r.unreachable) == 2
    assert plan((0, 0), []).total == 0
    with pytest.raises(ValueError):
        plan((0, 0), [Point("a", [(1, 1)]), Point("a", [(2, 2)])])


def test_big_route_is_fast():
    r = random.Random(1)
    import time
    t = time.monotonic()
    plan((0, 0), [Point(str(i), [(r.random() * 900, r.random() * 900)]) for i in range(80)], [(1, 1)])
    assert time.monotonic() - t < 3


CHAPTER = """{{Infobox quest
|icon            =X Icon.png
}}
==Requirements==
Find the note on [[Customs]].
==Objectives==
* Arrive at the [[Icebreaker]]
* Reach the damaged door
** (''Optional'') Locate and obtain the [[Boreas engine room keycard|keycard]]
* Ask [[Mechanic]] for help
* Launch a flare at the [[Woods]] transit on [[Reserve]]
===If you accept [[File:Savior icon.png|Savior ending|74x74px|link=]]===
'''If you kept the case'''
* Swipe the keycard at the intercom reader
==Guide==
===Reach the damaged door===
Go to the roof.
<gallery>
File:Door.png|The [[Icebreaker|door]]
</gallery>
"""


def test_story_parser():
    c = story.parse_chapter("X", CHAPTER)
    o = c["objectives"]
    assert [x["maps"] for x in o] == [["icebreaker"], ["icebreaker"], ["icebreaker"], [], ["reserve"], ["shoreline"]]
    assert o[2]["optional"] and o[2]["depth"] == 1 and o[2]["text"] == "Locate and obtain the keycard"
    assert o[5]["endings"] == ["Savior"] and o[5]["group"] == "If you kept the case"
    assert c["guide"][o[1]["guide"]]["images"] == [{"file": "File:Door.png", "caption": "The door"}]
    assert len({x["id"] for x in o}) == len(o)
    assert c["startMaps"] == ["customs"]


def test_wikitext():
    assert wiki.clean("[[A|b]] '''c'''<br/>[[File:x.png|link=[[Y]]]]") == "b c"


def test_map_geometry():
    cfg = {"transform": [0.239, 168.6, 0.239, 136.4], "coordinateRotation": 180, "svgPath": "x",
           "bounds": [[700, -300], [-370, 240]],
           "heightRange": [-1000, 1000],
           "layers": [{"extents": [{"height": [3, 6], "bounds": [[[10, 10], [0, 0], "haus"]]}]}]}
    g = mapimage.geometry(cfg)
    xs = [mapimage.to_px(cfg, g, x, z) for x in (700, -370) for z in (-300, 240)]
    assert min(p[0] for p in xs) == pytest.approx(0, abs=1) and max(p[0] for p in xs) == pytest.approx(g["w"], abs=1)
    a, b = mapimage.to_px(cfg, g, 0, 0), mapimage.to_px(cfg, g, 100, 0)
    assert math.hypot(a[0] - b[0], a[1] - b[1]) / g["ppm"] == pytest.approx(100, abs=.1)
    assert mapimage.floor_of(cfg, {"x": 5, "y": 4, "z": 5}) == 1
    assert mapimage.floor_of(cfg, {"x": 50, "y": 4, "z": 5}) == 0


def test_story_order_puts_sub_goals_first():
    from backend import Backend
    objs = [{"n": n, "depth": d} for n, d in (("tür", 0), ("karte", 1), ("fundort", 2), ("weiter", 0))]
    assert [o["n"] for o in Backend._story_order(objs)] == ["fundort", "karte", "tür", "weiter"]


# ---------- Spielerkennung ----------
import gamewatch as gw  # noqa: E402

APP = """2025-11-15 15:45:30.690 +01:00|1.0.0.0.41760|Info|application|Session mode: Pve
2025-11-15 15:47:03.419 +01:00|1.0.0.0.41760|Info|application|scene preset path:maps/woods_preset.bundle rcid:woods.scenespreset.asset
2025-11-15 15:50:59.284 +01:00|1.0.0.0.41760|Info|application|GameStarted:231.96(0) real:237.54(0) diff:5.57
"""
NOTE = '''2025-11-15 16:06:41.597 +01:00|Info|push-notifications|Got notification | ChatMessageReceived
{
    "templateId": "%s",
}
'''
Q1, Q2 = "657315e4a6af4ab4b50f3459", "5d25cf2686f77443e75488d4"


def _session(root, name, app="", push=""):
    d = root / "Logs" / name
    d.mkdir(parents=True)
    (d / f"{name[4:]} application_000.log").write_text(app)
    (d / f"{name[4:]} push-notifications_000.log").write_text(push)
    return d


def test_screenshot_name():
    s = gw.parse_shot("2026-09-04[18-33]_7.86, 38.06, -27.57_-0.03307, -0.13322, 0.00384, -0.99053_21.87 (0).png")
    assert (s["x"], s["y"], s["z"]) == (7.86, 38.06, -27.57)
    assert s["yaw"] == pytest.approx(15.3, abs=.3)
    assert gw.parse_shot("2026-09-04[18-33] (0).png") is None


def test_log_tail(tmp_path):
    d = _session(tmp_path, "log_2026.12.24_10-00-00_1.2.0.0.50000", APP)
    t = gw.LogTail([tmp_path / "Logs"])
    assert t.poll() == [("session", t.session.name), ("source", str(tmp_path / "Logs")), ("mode", "pve"), ("map", "woods_preset")]  # Einstieg mitten im Raid
    assert t.poll() == []
    push = next(f for f in d.iterdir() if "push" in f.name)
    with push.open("a") as f:
        f.write(NOTE % f"{Q1} successMessageText" + NOTE % f"{Q2} successMessageText 54cb57776803fa99248b456e 0" + '    "templateId": "' + Q2)
    assert t.poll() == [("quest", (Q1, "done"))]  # Tagesaufgabe und halbe Zeile nicht
    with push.open("a") as f:
        f.write(' failMessageText",\n')
    assert t.poll() == [("quest", (Q2, "failed"))]
    app = next(f for f in d.iterdir() if "application" in f.name)
    with app.open("a") as f:
        f.write("2025-11-15 16:05:51.470 +01:00|1.0|Info|application|SelectProfile ProfileId:x\n")
    assert t.poll() == [("raid", False)]


def test_raid_end_old_and_new_game_versions():
    for name in ("SelectProfile", "PrepareSelectedProfileLocally"):
        assert list(gw.app_events(f"2026-10-07 16:47:14.014|1.2.0.0.47888|Info|application|{name} ProfileId:x")) == [("raid", False)]


def test_history_respects_wipe_and_mode(tmp_path):
    _session(tmp_path, "log_2025.07.10_10-00-00_0.16.8.0.37972", APP, NOTE % f"{Q2} successMessageText")
    _session(tmp_path, "log_2025.11.15_15-45-23_1.0.0.0.41760", APP, NOTE % f"{Q1} description" + NOTE % f"{Q1} successMessageText")
    assert gw.history([tmp_path / "Logs"]) == {"pve": {Q1: "done"}, "pvp": {}, "season": {}, "spt": {}}


def test_find_dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(gw, "_registry_paths", lambda: [])  # echte Installation des PCs ausblenden
    a = tmp_path / "Battlestate Games" / "Escape from Tarkov" / "Logs"
    b = tmp_path / "SPT 5.0" / "Logs"
    a.mkdir(parents=True), b.mkdir(parents=True)
    assert gw.find_log_dirs(drives=[tmp_path]) == [a, b]


# ---------- Squad ----------
def test_squad_server():
    import threading
    from http.server import ThreadingHTTPServer
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
    import squad
    import squad_server as srv
    s = ThreadingHTTPServer(("127.0.0.1", 0), srv.Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    squad.URL = f"http://127.0.0.1:{s.server_port}"
    code, a, b = squad.new_code(), "a" * 32, "b" * 32
    st = {"name": "Max\n<b>", "map": "woods", "quests": [Q1, "böse"], "story": ["story:tour:x"], "pos": {"x": 1, "y": 2, "z": 3, "yaw": 90, "age": 5}, "extra": 1}
    assert squad.sync(code, a, st) == []
    m = squad.sync(code, b, {**st, "name": "Du", "pos": None})
    assert len(m) == 1 and m[0]["name"] == "Max<b>" and m[0]["quests"] == [Q1] and m[0]["pos"]["yaw"] == 90 and m[0]["online"]
    assert a not in str(m)
    for i in range(3):
        squad.sync(code, f"{i}" * 32, st)
    with pytest.raises(squad.SquadError, match="squadFull"):
        squad.sync(code, "9" * 32, st)
    with pytest.raises(squad.SquadError):
        squad.sync(code, a, {**st, "pos": {"x": float("nan"), "y": 0, "z": 0, "yaw": 0}})
    squad.leave(code, a)
    assert all(x["name"] != "Du" or x for x in squad.sync(code, b, st)) and len(squad.sync(code, b, st)) == 3
    s.shutdown()


def test_squad_code():
    import squad
    assert squad.tidy_code(" abcd-efgh ") == "ABCDEFGH"
    assert squad.tidy_code("ABC") == "" and squad.tidy_code("ABCDEF01") == ""


# ---------- Version 3 ----------
def test_roadmap():
    import roadmap
    t = {k: {"requires": v} for k, v in {"a": [], "b": ["a"], "c": ["a", "x"], "d": ["b", "c"], "e": [], "y": ["z"], "z": ["y"]}.items()}
    cols, edges, after = roadmap.build(t, ["d"], set())
    assert cols == [["a"], ["b", "c"], ["d"]] and ("a", "b") in edges and after["a"] == 3
    assert roadmap.build(t, ["d"], {"a", "b"})[0] == [["c"], ["d"]]
    assert roadmap.build(t, ["d"], {"d"})[0] == []
    assert len(roadmap.build(t, ["y"], set())[0]) >= 1  # Kreis darf nicht hängen


def test_time_window():
    import roadmap
    h = 3600
    assert roadmap.window(21, 6, [22 * h, 10 * h]) == (True, 69, 0)
    assert roadmap.window(21, 6, [7 * h, 19 * h]) == (False, 17, 1)
    assert roadmap.window(8, 10, [9 * h, 21 * h])[0]


def test_raids_from_logs(tmp_path):
    end = "2025-11-15 16:05:59.284 +01:00|1.2|Info|application|PrepareSelectedProfileLocally ProfileId:x\n"
    _session(tmp_path, "log_2025.11.15_15-45-23_1.2.0.0.41760", APP + end)
    r = gw.raids([tmp_path / "Logs"])
    assert len(r) == 1 and r[0]["minutes"] == 15 and r[0]["preset"] == "woods_preset" and r[0]["mode"] == "pve"


def test_local_api_guards(tmp_path):
    import json
    import urllib.error
    import urllib.request

    import localapi
    seen = []
    sh = localapi.Shared(seen.append)
    sh.state, sh.token, sh.page = {"x": 1}, "t" * 24, b"<html>"
    loc, lan = localapi.serve("local", sh, 0), localapi.serve("lan", sh, 0)

    def req(port, path, method="GET", **h):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, headers=h, data=b"" if method == "POST" else None), timeout=5) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, b""
    a, b = loc.server_port, lan.server_port
    assert json.loads(req(a, "/state")[1]) == {"x": 1}
    assert req(a, "/cmd/next", "POST")[0] == 200 and seen == ["next"]
    assert req(a, "/state", Origin="https://evil.example")[0] == 403 and req(a, "/state", Host="evil.example")[0] == 403
    assert req(a, "/cmd/format", "POST")[0] == 404
    assert req(b, "/state")[0] == 404 and req(b, f"/{'x' * 24}/state")[0] == 404 and req(b, f"/{'t' * 24}/state")[0] == 200
    assert req(b, f"/{'t' * 24}/cmd/next", "POST")[0] == 403 and req(b, f"/{'t' * 24}/cmd/next", "POST", **{"X-Navi": "1"})[0] == 200
    assert req(b, f"/{'t' * 24}/../data.json")[0] == 404 and req(b, f"/{'t' * 24}/map.jpg")[0] == 404
    sh.token = ""
    assert req(b, "//state")[0] == 404
    loc.shutdown(), lan.shutdown()


def test_updater(tmp_path, monkeypatch):
    import hashlib
    import http.server
    import json
    import threading

    import updater
    new = b"neu" * 1000
    m = {"version": "9.0.0", "file": "TarkovNav-9.0.0.exe", "size": len(new), "sha256": hashlib.sha256(new).hexdigest()}
    (tmp_path / "srv").mkdir()
    (tmp_path / "srv" / m["file"]).write_bytes(new)
    (tmp_path / "srv" / "latest.json").write_text(json.dumps(m))

    class Q(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a):
            super().__init__(*a, directory=str(tmp_path / "srv"))

        def log_message(self, *_):
            pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(updater, "BASE", f"http://127.0.0.1:{s.server_port}")
    assert updater.check("3.0.0") == m and updater.check("9.0.0") is None and updater.check("10.0.0") is None
    exe = tmp_path / "App.exe"
    exe.write_bytes(b"alt")
    with pytest.raises(updater.UpdateError):
        updater.download({**m, "sha256": "0" * 64}, tmp_path / "x.new")
    assert not (tmp_path / "x.new").exists() and not (tmp_path / "x.part").exists()
    updater.swap(exe, updater.download(m, tmp_path / "App.new"))
    assert exe.read_bytes() == new and (tmp_path / "App.old").read_bytes() == b"alt"
    (tmp_path / "srv" / "latest.json").write_text(json.dumps({**m, "file": "../../x.exe"}))
    with pytest.raises(updater.UpdateError):
        updater.check("3.0.0")
    s.shutdown()


def test_squad_ping():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
    import squad
    import squad_server as srv
    base = {"name": "A", "map": "woods", "quests": [], "story": []}
    ping = {"x": 1, "z": 2, "kind": "enemy", "id": "0a1b2c3d", "age": 1}
    assert srv.clean({**base, "ping": ping})["ping"]["kind"] == "enemy"
    assert srv.clean({**base, "ping": {**ping, "kind": "böse"}})["ping"] is None and srv.clean(base)["ping"] is None
    assert squad._member({**base, "id": "x", "online": True, "ping": ping})["ping"]["x"] == 1.0
    assert squad._member({**base, "id": "x", "online": True})["ping"] is None  # älterer Server


def test_features(tmp_path, monkeypatch):
    """Tagebuch, Packliste, Ansagen-Schalter, Item-Prüfer und Befehle ohne Oberfläche."""
    monkeypatch.setenv("TARKOVNAV_CACHE", str(tmp_path))
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    import features
    b = features.Features(autoload=False)
    said = []
    b._voice.say = lambda *a: said.append(a[0])
    b._say("x")
    b.toggleVoice()
    b._say("y")
    b.toggleVoice()
    b._say("z")
    assert said == ["x", "z"]
    b.togglePacked("Schlüssel")
    assert b.s["packed"] == ["Schlüssel"]
    b._unpack()
    assert b.s["packed"] == []
    b._diary = [{"id": "a", "start": 1000, "minutes": 10, "map": "woods", "mode": "pvp"}, {"id": "b", "start": 9000, "minutes": 20, "map": "woods", "mode": "pvp"}]
    b.markRaid("a", "ok")
    b.markRaid("b", "dead")
    d = b.diary
    assert d["count"] == 2 and d["rate"] == 50 and d["average"] == 15 and [r["id"] for r in d["rows"]] == ["b", "a"]
    items = {"i1": {"name": {"en": "Salewa", "de": "Salewa"}, "short": "Salewa", "slots": 2, "pvp": 30000, "pve": 0, "trader": "Therapist", "tp": 12000}}
    b.d = {**b.d, "check": items, "items": {}}
    b.s["level"] = 20
    b.setCheckQuery("sale")
    assert b._check_model.rows[0]["price"] == "30.000 ₽" and not b._check_model.rows[0]["keep"]
    b.s["level"] = 5  # unter Level 15 gibt es keinen Flohmarkt
    b._check()
    assert b._check_model.rows[0]["where"] == "Therapist"
    b.setGameMode("pve")
    b._on_game("found", [{"path": "L", "spt": False, "on": True}, {"path": "S", "spt": True, "on": True}])
    b._on_game("source", "S"), b._on_game("mode", "spt")
    b._done.add("nur-spt")
    b._on_game("session", "log_neu1")
    b._on_game("session", "log_neu2")
    b._on_game("source", "L")
    assert b.s["mode"] == "pve" and "nur-spt" not in b._done and [d["now"] for d in b.gameSources] == [True, False]
    b._remote("next"), b._remote("floorUp")
    assert b._shared.state["map"] is None and b._shared.state["voice"] is True


def test_spt_is_separate(tmp_path, monkeypatch):
    monkeypatch.setattr(gw, "_registry_paths", lambda: [])
    live, spt = tmp_path / "Tarkov", tmp_path / "SPT 5.0"
    end = "2025-11-15 16:05:59.284 +01:00|1.2|Info|application|PrepareSelectedProfileLocally ProfileId:x\n"
    for r in (live, spt):
        r.mkdir()
        _session(r, "log_2025.11.15_15-45-23_1.2.0.0.41760", APP + end)
    dirs = [live / "Logs", spt / "Logs"]
    assert [gw.is_spt(d) for d in dirs] == [False, True]
    assert sorted(r["mode"] for r in gw.raids(dirs)) == ["pve", "spt"]
    assert gw.describe(dirs[1])["last"] == "15.11.2025" and gw.describe(dirs[1])["root"] == str(spt)
    ev = gw.LogTail([dirs[1]]).poll()
    assert ("source", str(dirs[1])) in ev and {v for k, v in ev if k == "mode"} == {"spt"}
    assert {v for k, v in gw.LogTail([dirs[0]]).poll() if k == "mode"} == {"pve"}
    (live / "BepInEx").mkdir()
    assert gw.is_spt(dirs[0])


# ---------- Version 3.5 ----------
def _guns():
    import weapons as wp

    def part(slots=(), **kw):
        return {"k": "mod", "n": ["", ""], "s": "", "w": 0.1, "f": [1000, 1000], "fl": 0, "b": [], "e": 0, "r": 0, "slots": list(slots), "tag": 0, "x": [], "xs": [], "xc": [], "c": [], **kw}
    gun, a, b, c, d, scope, mag, big = (f"{i:024x}" for i in range(1, 9))
    items = {gun: part([["s1", "mod_stock", True, [a, b]], ["s2", "mod_muzzle", False, [c, d]], ["s3", "mod_scope", False, [scope]], ["s4", "mod_magazine", False, [mag, big]]], k="gun", e=40, rv=100, rh=200, rpm=600, cal="X", ammo=[], cat="", range=0),
             a: part(r=-0.3, f=[90000, 0], x=[c]), b: part(r=-0.2, e=5), c: part(r=-0.25), d: part(r=-0.1, tag=wp.QUIET),
             scope: part(k="scope", tag=wp.SIGHT, zoom=1, e=-3), mag: part(k="mag", cap=10), big: part(k="mag", cap=60, e=-10)}
    return wp, wp.Armory({"items": items, "smith": []}), (gun, a, b, c, d, scope, mag, big)


def test_weapon_optimizer():
    import itertools
    wp, ar, (gun, a, b, c, d, scope, mag, big) = _guns()
    m = wp.Market()
    best = ar.optimize(gun, m, "recoil")[0]
    # a und c schließen sich aus: b + c (-0.45) schlägt a + d (-0.40)
    assert best["ok"] and {best["build"]["s1"], best["build"]["s2"]} == {b, c} and best["build"]["s4"] == mag
    brute = max((-100 * ar.stats(gun, x)["mod"] + 0.04 * ar.stats(gun, x)["ergo"] for s1, s2, s3, s4 in itertools.product([a, b], [None, c, d], [None, scope], [mag, big])
                 if not ar.conflicts(gun, x := {k: v for k, v in zip(("s1", "s2", "s3", "s4"), (s1, s2, s3, s4)) if v})))
    assert abs(best["score"] - brute) < 0.01
    r = ar.optimize(gun, m, "recoil", quiet=True, sight="any", cap=30)[0]
    assert r["ok"] and r["build"] == {"s1": a, "s2": d, "s3": scope, "s4": big}
    assert ar.optimize(gun, m, "recoil", quiet=True, budget=20000)[0]["build"]["s1"] == b  # a ist zu teuer
    assert not ar.optimize(gun, m, "recoil", min_ergo=90)[0]["ok"]
    assert ar.stats(gun, r["build"])["rv"] == 60
    assert ar.missing(gun, {}) == ["s1", "s4"]


def test_weapon_code_roundtrip():
    wp, ar, (gun, a, *_rest) = _guns()
    build = {"s1": a}
    assert ar.decode(ar.encode(gun, build)) == (gun, build)
    for bad in ("", "NAVI1-", "NAVI1-%%%", "NAVI1-" + "A" * 50, "x" * 9000, ar.encode(gun, build)[:-3]):
        assert ar.decode(bad) is None


def test_penetration():
    import weapons as wp
    assert wp.pen_chance(31, 3) > 85 and wp.pen_chance(31, 4) < 25 and wp.pen_chance(31, 6) == 0 and wp.pen_chance(70, 6) > 90


def test_planner():
    import planner as pl
    steps = [{"id": "nah", "wx": 100, "wz": 0}, {"id": "weit", "wx": 100, "wz": 3000}, {"id": "mitte", "wx": 200, "wz": 0}]
    out, need = pl.trim((0, 0), steps, {"wx": 300, "wz": 0}, 8)
    assert out == ["weit"] and need <= 8
    assert pl.trim((0, 0), steps, None, 1e9)[0] == []
    raids = [{"map": "a", "duration": 40}, {"map": "b", "duration": 20}, {"map": "c", "duration": 40}]
    assert [r["map"] for r in pl.day_plan(raids, 1, {"a": 30})] == ["a", "b"]
    c = {"x": {"pvp": 100, "pve": 0, "tp": 50, "trader": "T"}, "y": {"pvp": 500, "pve": 0, "tp": 80, "trader": "T", "buy": [300, "T", 2]}}
    p = pl.Prices(c, "pvp", 20, 1)
    assert p.buy("y") == 500 and pl.Prices(c, "pvp", 20, 2).buy("y") == 300 and pl.Prices(c, "pvp", 5, 1).sell("y") == 80
    t = pl.trades([{"in": [["x", 2]], "out": ["y", 1], "lv": 1, "quest": "", "time": 0}, {"in": [["x", 1]], "out": ["y", 1], "lv": 4, "quest": "", "time": 0}], p, level=1)
    assert len(t) == 1 and t[0]["profit"] == 300
    h = pl.hideout([{"id": "s", "levels": [[{"id": "x", "count": 3, "fir": False}]], "info": [{"stations": [["z", 1]], "traders": [], "money": 10, "time": 60}]}], {}, {"x": 1}, p)
    assert h[0]["cost"] == 210 and h[0]["blocked"] == [("z", 1)]
    a = {x["key"]: x for x in pl.achievements({"raids": [{"map": "customs", "minutes": 60, "stops": 7, "start": 0, "result": "ok"}] * 5, "quests": 30, "kappa": False, "chapters": 0, "hideout": False, "builds": 0, "squad": False})}
    assert a["first"]["on"] and a["streak5"]["on"] and a["quests25"]["on"] and not a["raids50"]["on"] and not a["kappa"]["on"]


def test_backup_and_notes(tmp_path, monkeypatch):
    import json
    monkeypatch.setenv("TARKOVNAV_CACHE", str(tmp_path))
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    import raidkit
    b = raidkit.RaidKit(autoload=False)
    b.s["phoneToken"] = "geheim"
    good = {"app": "Tarkov Navi", "settings": {"level": 33, "phoneToken": "fremd", "lang": 5, "quatsch": 1, "done": ["a"]}, "diary": [{"id": "a", "start": 1, "minutes": 2, "map": "woods", "mode": "pvp"}, "kaputt"]}
    f = tmp_path / "b.json"
    f.write_text(json.dumps(good))
    assert b.restoreBackup(str(f)) and b.s["level"] == 33 and b.s["phoneToken"] == "geheim" and b.s["lang"] == "de" and "quatsch" not in b.s and "a" in b._done and len(b._diary) == 1
    f.write_text("[]")
    assert not b.restoreBackup(str(f)) and b.s["level"] == 33
    assert b.activity()["details"]
    b.setDiscordId("abc")
    assert b.s["discordId"] == ""


def test_squad_notes_and_week():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
    import squad
    import squad_server as srv
    base = {"name": "A", "map": "woods", "quests": [], "story": []}
    note = {"id": "0a1b2c3d", "map": "woods", "x": 1, "z": 2, "kind": "stash", "text": "Kiste\n<b>" + "x" * 99}
    c = srv.clean({**base, "notes": [note, {**note, "kind": "böse"}], "week": {"raids": 3, "stops": "5" and 5, "x": 1}})
    assert len(c["notes"]) == 1 and len(c["notes"][0]["text"]) <= 60 and "\n" not in c["notes"][0]["text"] and c["week"] == {"raids": 3, "minutes": 0, "stops": 5, "quests": 0}
    m = squad._member({**c, "id": "x", "online": True})
    assert m["notes"][0]["kind"] == "stash" and m["week"]["raids"] == 3
    old = squad._member({**base, "id": "x", "online": True, "pos": None})
    assert old["notes"] == [] and old["week"] is None


def test_sounds(tmp_path):
    import wave

    import sounds
    for n in sounds.NOTES:
        sounds.render(n, tmp_path / n)
        assert wave.open(str(tmp_path / n)).getnframes() > 1000


def test_quest_names_stay_english(tmp_path, monkeypatch):
    monkeypatch.setenv("TARKOVNAV_CACHE", str(tmp_path))
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    import raidkit
    b = raidkit.RaidKit(autoload=False)
    q = {"id": "a" * 24, "name": {"en": "The Punisher - Part 5", "de": "Der Peiniger – Teil 5"}, "trader": "Prapor", "level": 1, "kappa": False, "faction": "", "requires": [], "maps": [],
         "objectives": [{"id": "o", "text": {"en": "Kill", "de": "Töte"}, "maps": [], "spots": {}, "optional": False, "type": "shoot", "exit": ""}], "items": [], "keys": [], "wiki": ""}
    data = {"maps": [], "tasks": [q], "story": [], "time": 1, "hideout": [], "items": {}, "check": {}, "presets": {}}
    b._apply(data)
    b._apply(data)  # auch nach erneutem Laden
    b.setQuery("peiniger")
    assert b.lang == "de" and [r["name"] for r in b._quest_model.rows] == ["The Punisher - Part 5"]
    assert b.findQuests("teil 5")[0]["name"] == "The Punisher - Part 5"
    b.open("quest", q["id"])
    assert b.detail["title"] == "The Punisher - Part 5" and b.detail["objectives"][0]["text"] == "Töte"


def test_chosen_mode_survives_restart(tmp_path, monkeypatch):
    """Die letzte Sitzung (SPT) darf die Auswahl beim Neustart nicht überschreiben, eine neue Sitzung schon."""
    monkeypatch.setenv("TARKOVNAV_CACHE", str(tmp_path / "c"))
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    import raidkit
    spt, live = tmp_path / "SPT 5.0", tmp_path / "Tarkov"
    spt.mkdir(), live.mkdir()
    dirs = [spt / "Logs", live / "Logs"]
    _session(live, "log_2025.11.14_15-45-23_1.2.0.0.41760", APP)
    _session(spt, "log_2025.11.15_15-45-23_1.2.0.0.41760", APP)
    import os
    os.utime(dirs[1] / "log_2025.11.14_15-45-23_1.2.0.0.41760", (1, 1))

    def start():
        b = raidkit.RaidKit(autoload=False)
        b._sources = [{"path": str(d), "spt": d == dirs[0], "on": True} for d in dirs]
        tail = gw.LogTail(dirs, known=b._known)
        for kind, value in tail.poll():
            if kind in ("session", "source", "mode", "logmode"):
                b._on_game(kind, value)
        return b, tail
    b, _ = start()
    assert b.s["mode"] == "spt"            # allererster Start: erkennen
    b.setGameMode("pve")
    b._save()
    for _i in range(3):
        b, tail = start()
        assert b.s["mode"] == "pve" and b._log_mode == "spt"
        b._save()
    b._tasks = {Q1: {"id": Q1, "requires": [], "name": {"en": "x", "de": "x"}}}
    b._on_game("quest", (Q1, "done"))      # SPT-Quest landet bei SPT, nicht bei PvE
    assert Q1 not in b._done and Q1 in b.s["stash"]["spt"]["done"]
    s = json_load(b._settings_file)
    s["lastSession"] = ""                  # Einstellungen einer älteren Version: Auswahl bleibt ebenfalls
    b._settings_file.write_text(__import__("json").dumps(s))
    b, tail = start()
    assert b.s["mode"] == "pve"
    _session(spt, "log_2025.11.16_10-00-00_1.2.0.0.41760", APP)
    os.utime(dirs[0] / "log_2025.11.16_10-00-00_1.2.0.0.41760", (4e9, 4e9))
    for e in tail.poll():
        if e[0] in ("session", "source", "mode", "logmode"):
            b._on_game(*e)
    assert b.s["mode"] == "spt"            # Spiel neu gestartet: wechseln
    b.toggleOption("autoMode")
    b.setGameMode("pvp")
    b._on_game("mode", "pve")
    assert b.s["mode"] == "pvp"


def json_load(p):
    import json
    return json.loads(p.read_text(encoding="utf-8"))
