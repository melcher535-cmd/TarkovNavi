"""Version 4.1: PvP Season, Quests aus dem Wiki, neue Karte, Uhr, Abgleich mit der Spielstatistik."""
import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import gamestats
import gamewatch
import mapimage
import newquests

QUEST, OTHER, THIRD = "5ae448f286f77448d73c0131", "596a0e1686f7741ddf17dbee", "59689fbd86f7740d137ebfc4"


def session(root: Path, name: str, app: list[str], push: list[str]) -> Path:
    d = root / "Logs" / name
    d.mkdir(parents=True)
    (d / f"{name} application_000.log").write_text("\n".join(app) + "\n", encoding="utf-8")
    (d / f"{name} push-notifications_000.log").write_text("\n".join(push) + "\n", encoding="utf-8")
    return root / "Logs"


def app(t, text):
    return f"{t}.000|1.4.0.0.1|Info|application|{text}"


def push(t, qid, what="successMessageText"):
    return f"{t}.000|1.4.0.0.1|Info|push-notifications|x\n  \"templateId\": \"{qid} {what}\","


RAID = ["Session mode: Pve", "Session mode: PvpSeason", "scene preset path:maps/sandbox_start_preset.bundle rcid:x", "GameStarted:20.58(0) real:27.47(0) diff:6.88"]


def test_season_is_its_own_mode(tmp_path):
    logs = session(tmp_path, "log_2026.12.26_19-21-50_1.4.0.0.49581",
                   [app("2026-12-26 19:21:56", RAID[0]), app("2026-12-26 19:22:10", RAID[1]), app("2026-12-26 19:25:33", RAID[2]), app("2026-12-26 19:26:00", RAID[3]),
                    app("2026-12-26 19:36:39", "PrepareSelectedProfileLocally ProfileId:a AccountId:1"), app("2026-12-26 19:41:45", RAID[0])],
                   [push("2026-12-26 19:22:00", OTHER), push("2026-12-26 19:30:00", QUEST), push("2026-12-26 19:42:00", THIRD, "description")])
    assert [(r["mode"], r["minutes"]) for r in gamewatch.raids([logs])] == [("season", 11)]
    h = gamewatch.history([logs])
    assert h["season"] == {QUEST: "done"} and h["pve"] == {OTHER: "done", THIRD: "started"}
    assert gamewatch.history([logs], season_start=time.time() + 86400 * 9999)["season"] == {}


def test_tail_assigns_quests_to_the_mode_of_their_time(tmp_path):
    logs = session(tmp_path, "log_2026.12.26_19-21-50_1.4.0.0.49581", [app("2026-12-26 19:22:10", RAID[1]), app("2026-12-26 19:41:45", RAID[0])], [push("2026-12-26 19:30:00", QUEST)])
    ev = gamewatch.LogTail([logs]).poll()
    q = ev.index(("quest", (QUEST, "done")))
    assert ev[q - 1] == ("logmode", "season") and ev[q + 1] == ("logmode", "pve")


def test_long_session_keeps_mode_across_files(tmp_path):
    name = "log_2026.12.26_19-21-50_1.4.0.0.49581"
    logs = session(tmp_path, name, [app("2026-12-26 19:22:10", RAID[0])], [])
    (logs / name / f"{name} application_001.log").write_text("\n".join([app("2026-12-26 19:25:33", RAID[2]), app("2026-12-26 19:26:00", RAID[3]), app("2026-12-26 19:46:00", "PrepareSelectedProfileLocally x")]), encoding="utf-8")
    assert [r["mode"] for r in gamewatch.raids([logs])] == ["pve"]


CABLE = """{{Infobox quest
|given by        =[[Peacekeeper]]
|location        =[[Customs]], [[Interchange]]
|LL requirement  =2
|previous        =[[Peace Begins with Me]]
|leads to        =[[Rerouting...]]
}}
==Requirements==
* Must be playing in the [[Season 2: UNTAR Control|Seasonal mode]].

==Objectives==
* Stash any item at the UN Checkpoint extract on [[Customs]]
* Hand over 3 found [[Found in raid|<font color="red">in raid</font>]] items: [[Can of green peas]]
* (''Optional'') Eliminate 2 [[Scavs]] during 22:00 to 06:00 on [[Interchange]]
* Do not attack [[UNTAR]] officers

==Rewards==
* +13,000 [[EXP]]
"""
MAPS = [{"id": "customs", "name": "Customs", "extracts": [{"name": {"en": "UN Checkpoint"}, "pos": {"x": 1, "z": 2}}], "transits": []}, {"id": "interchange", "name": "Interchange", "extracts": [], "transits": []}]
SEASON = {"n": 2, "name": "UNTAR Control", "start": 1, "quests": ["Peace Begins with Me"]}


def test_wiki_quest():
    pages = {"Lay the Cable": CABLE, "Peace Begins with Me": CABLE.replace("|previous        =[[Peace Begins with Me]]", "|previous        ="), "Party": "{{Event content}}" + CABLE}
    rows = {q["name"]["en"]: q for q in newquests.build(pages, SEASON, [], MAPS, {"abc Name": "Can of green peas"}, {})}
    q = rows["Lay the Cable"]
    assert set(rows) == {"Lay the Cable", "Peace Begins with Me"} and q["modes"] == ["season"] and q["trader"] == "Peacekeeper"
    assert q["requires"] == [rows["Peace Begins with Me"]["id"]] and q["xp"] == 13000 and q["tl"] == 2
    a, b, c = q["objectives"]
    assert a["spots"] == {"customs": [{"x": 1, "z": 2}]} and (b["type"], b["count"]) == ("giveItem", 3) and c["optional"] and c["time"] == [22, 6] and c["maps"] == ["interchange"]
    assert q["items"][0]["fir"] and q["items"][0]["count"] == 3 and q["items"][0]["id"] == "abc"
    # mit der nächsten Season gilt die Einschränkung nicht mehr
    assert newquests.build({"Lay the Cable": CABLE}, {"n": 3, "quests": []}, [], MAPS, {}, {})[0]["modes"] == newquests.LIVE
    # tarkov.dev hat sie inzwischen
    assert newquests.build({"Lay the Cable": CABLE}, SEASON, [{"id": "x", "name": {"en": "Lay the Cable"}, "modes": ["season"]}], MAPS, {}, {}) == []


def test_only_season_quests_are_seasonal():
    plain = CABLE.replace("* Must be playing in the [[Season 2: UNTAR Control|Seasonal mode]].", "")
    names = ("The Guiding Hand - Trails", "Junction Station", "Peace Begins with Me", "UNTAR Control: In and Out")
    rows = {q["name"]["en"]: q["modes"] for q in newquests.build({n: plain for n in names}, SEASON, [], MAPS, {}, {})}
    assert rows == {names[0]: newquests.LIVE, names[1]: newquests.LIVE, names[2]: ["season"], names[3]: ["season"]}


def test_landmark_is_not_the_map():
    text = CABLE.replace("* Stash any item at the UN Checkpoint extract on [[Customs]]", "* Stash any item near the truck at the [[Customs]] transit on [[Interchange]]\n* Extract from [[Interchange]] through the Exit to [[Customs]]\n* Find traces between [[Customs]] and [[Interchange]]")
    o = newquests.build({"Lay the Cable": text}, SEASON, [], MAPS, {}, {})[0]["objectives"]
    assert [x["maps"] for x in o[:3]] == [["interchange"], ["interchange"], ["customs", "interchange"]]


def test_parse_season():
    s = newquests.parse_season("Season 2: UNTAR Control", "'''x''' started on December 26, 2026 and will end.\n==Seasonal Quests==\n* [[Peace Begins with Me]]\n* [[Rerouting...]]\n\n==Leagues==\n[[No]]")
    assert (s["n"], s["name"], s["quests"]) == (2, "UNTAR Control", ["Peace Begins with Me", "Rerouting..."]) and time.gmtime(s["start"])[:3] == (2026, 12, 26)


def test_sketch_map(tmp_path):
    import data_fetch
    pts = [{"position": {"x": x, "y": 0, "z": z}} for x in range(-100, 120, 40) for z in (-50, 60)]
    cfg = data_fetch._sketch_cfg({"spawns": pts, "coordinateToCardinalRotation": 180})
    geo = mapimage.geometry(cfg)
    for x, z in cfg["sketch"]:
        px = mapimage.to_px(cfg, geo, x, z)
        assert 0 < px[0] < geo["w"] and 0 < px[1] < geo["h"]
        assert mapimage.from_px(cfg, geo, *px) == pytest.approx((x, z))
    mapimage.render_sketch(cfg, "dark", tmp_path / "a.jpg")
    assert (tmp_path / "a.jpg").stat().st_size > 5000
    assert data_fetch._sketch_cfg({"spawns": []}) == {}


def test_stats_sum():
    assert gamestats.fits({"raids": 88, "ok": 72, "dead": 15, "mia": 0, "left": 0, "run": 1}) and not gamestats.fits({"raids": 88, "ok": 72})


@pytest.fixture
def app_(tmp_path, monkeypatch):
    monkeypatch.setenv("TARKOVNAV_CACHE", str(tmp_path))
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication
    qt = QGuiApplication.instance() or QGuiApplication([])
    from extras import Extras
    b = Extras(autoload=False)
    yield b, qt
    b.shutdown()


def quest(i, name, modes, **kw):
    return {"id": i, "name": {"en": name, "de": name}, "trader": "Prapor", "wiki": "", "level": 0, "xp": 1, "gate": False, "tl": 0, "kappa": False, "lightkeeper": False, "faction": "",
            "requires": [], "maps": [], "objectives": [], "items": [], "keys": [], "modes": modes, **kw}


def data(tasks, n=2):
    return {"schema": 8, "time": time.time(), "maps": [], "tasks": tasks, "story": [], "hideout": [], "items": {}, "check": {}, "trades": {"barters": [], "crafts": []}, "presets": {}, "intel": {}, "season": {"n": n, "start": 0}, "wikiError": ""}


def test_modes_quests_and_new_season(app_):
    b, _ = app_
    wiki = quest(newquests.stand_in("Lay the Cable"), "Lay the Cable", ["season"], fromWiki=True)
    b._apply(data([quest(QUEST, "A", ["pvp", "pve", "season"]), quest(OTHER, "B", ["pve"]), wiki]))
    seen = lambda: {t["name"]["en"] for t in b.d["tasks"]}
    assert seen() == {"A"}
    b.setGameMode("pve")
    assert seen() == {"A", "B"}
    b.setGameMode("season")
    assert seen() == {"A", "Lay the Cable"} and b.modeName == "PvP Season" and b._market() == "season"
    b.toggleQuestDone(wiki["id"])
    b.setGameMode("spt")
    assert seen() == {"A"} and b._market() == "pvp"
    # tarkov.dev liefert die echte Kennung nach: Fortschritt zieht mit
    b._apply(data([quest(QUEST, "A", ["pvp"]), quest(THIRD, "Lay the Cable", ["season"])]))
    b.setGameMode("season")
    assert b._done == {THIRD}
    b._apply(data([quest(QUEST, "A", ["pvp", "season"])], n=3))
    assert not b._done and b.s["season"] == 3


def test_new_map_everywhere_but_spt(app_):
    b, _ = app_
    m = {"name": "End of the Line", "id": "end-of-the-line", "players": "", "duration": 40}
    b._apply(data([]) | {"maps": [m, m | {"id": "customs", "name": "Customs"}]})
    seen = {}
    for mode in ("pvp", "pve", "spt", "season"):
        b.setGameMode(mode)
        seen[mode] = [x["id"] for x in b.mapList]
    assert seen["season"] == seen["pvp"] == seen["pve"] == ["end-of-the-line", "customs"] and seen["spt"] == ["customs"]
    b.setGameMode("spt")
    assert b._mapname("end-of-the-line") == "End of the Line"


def test_clock_live_and_spt(app_, monkeypatch):
    b, _ = app_
    import backend
    monkeypatch.setattr(backend.time, "time", lambda: 1755621231)     # Prüfwert aus den Tests des SPT-Servers
    b.setGameMode("spt")
    assert b._ingame()[0] == 22 * 3600 + 56 * 60 + 57
    monkeypatch.setattr(backend.time, "time", lambda: 1798373412)     # Spiel zeigte 13:11:32
    for mode in ("pve", "pvp", "season"):
        b.setGameMode(mode)
        assert abs(b._ingame()[0] - (13 * 3600 + 11 * 60 + 32)) < 10
    b.setClockShift(3)
    assert b.clock["a"].startswith("16:")


def test_stats_are_carried_on(app_):
    b, _ = app_
    b._apply(data([]))
    b.setGameMode("pve")
    b.setGameStats({"raids": 88, "ok": 72, "dead": 10, "mia": 0, "left": 0, "run": 1})
    assert not b.diary["stats"]
    b.setGameStats({"raids": 88, "ok": 72, "dead": 15, "mia": 0, "left": 0, "run": 1})
    s = b.diary["stats"]
    assert (s["raids"], s["rate"], s["logged"]) == (88, 81, 0)
    b._diary = [{"id": "a", "start": time.time() - 9e6, "minutes": 9, "map": "x", "mode": "pve"}, {"id": "b", "start": time.time() + 60, "minutes": 9, "map": "x", "mode": "pve", "result": "ok"}]
    s = b.diary["stats"]
    assert (s["raids"], s["ok"], s["logged"]) == (89, 73, 2)
    b.dropRaid("a")
    assert b.diary["count"] == 1 and b.dropped
    b.undropRaid()
    assert b.diary["count"] == 2 and not b.dropped
    b.setGameMode("season")
    assert not b.diary["stats"]


def test_map_without_image_uses_sketch(tmp_path, monkeypatch):
    """Eine Karte ohne Kartenbild bekommt den geschätzten Grundriss und braucht dafür kein Netz."""
    import data_fetch
    pts = [{"x": 0, "z": 0}, {"x": 100, "z": 0}, {"x": 100, "z": 60}, {"x": 0, "z": 60}, {"x": 50, "z": 30}]
    monkeypatch.setattr(data_fetch, "_spot", lambda p: p)
    monkeypatch.setattr(data_fetch, "cache_dir", lambda: tmp_path)
    monkeypatch.setattr(data_fetch.wiki, "http_get", lambda *a, **k: pytest.fail("Netzzugriff"))
    cfg = data_fetch._sketch_cfg({"spawns": [{"position": p} for p in pts * 3], "extracts": [], "transits": []})
    assert cfg and not data_fetch.EXTRA_MAPS
    for theme in ("dark", "satellite"):
        assert "-skizze-" in data_fetch.map_image({"id": "end-of-the-line", "cfg": cfg}, 0, theme).name
