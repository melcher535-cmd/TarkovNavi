"""Version 4: Mods, Plugin-Anbindung, Rechner, Kacheln."""
import json
import shutil
import sys
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import intel  # noqa: E402
import localapi  # noqa: E402
import mapimage  # noqa: E402
import price_scan  # noqa: E402
import spt_mods as M  # noqa: E402

DLL = Path(__file__).resolve().parent.parent / "assets" / "spt" / "TarkovNavi.dll"


@pytest.fixture
def root(tmp_path, monkeypatch):
    r = tmp_path / "SPT 5.0"
    (r / "BepInEx/plugins/Navi").mkdir(parents=True)
    (r / "SPT_Runtime/user/mods/navi").mkdir(parents=True)
    shutil.copy(DLL, r / "BepInEx/plugins/Navi/alt.dll")
    (r / "SPT_Runtime/user/mods/navi/config.json").write_text('{"mein": 1}')
    monkeypatch.setattr(M, "busy", lambda: False)
    return r


MOD = {"guid": "de.deadcliff.tarkovnavi", "name": "Navi", "version": "0.9", "files": ["BepInEx/plugins/Navi/alt.dll"]}


def pack(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    return path


def test_plugin_is_read_without_running():
    import dllinfo
    assert dllinfo.read(DLL) == {"guid": "de.deadcliff.tarkovnavi", "name": "Tarkov Navi", "version": "1.0.0", "kind": "client"}


def test_install_keeps_config_and_undo(root, tmp_path):
    a = pack(tmp_path / "m.zip", {"BepInEx/plugins/Navi/neu.dll": DLL.read_bytes(), "SPT/user/mods/navi/config.json": '{"neu": 2}', "user/mods/navi/x.txt": "x", "README.md": "hi"})
    r = M.install(root, MOD, a)
    assert (root / "BepInEx/plugins/Navi/neu.dll").exists() and not (root / "BepInEx/plugins/Navi/alt.dll").exists()
    cfg = root / "SPT_Runtime/user/mods/navi/config.json"
    assert json.loads(cfg.read_text()) == {"mein": 1} and json.loads(cfg.with_name("config.json.neu").read_text()) == {"neu": 2}
    assert (root / "SPT_Runtime/user/mods/navi/x.txt").exists() and M.backups(root)[0]["version"] == "0.9"
    M.restore(root, Path(r["backup"]))
    assert (root / "BepInEx/plugins/Navi/alt.dll").exists() and not (root / "BepInEx/plugins/Navi/neu.dll").exists() and not M.backups(root)


@pytest.mark.parametrize("files,key", [({"../evil.dll": b"x"}, "modUnsafe"), ({"C:/x.dll": b"x"}, "modUnsafe"), ({"EscapeFromTarkov.exe": b"x"}, "modLayout"),
                                       ({"BepInEx/core/a.dll": b"x"}, "modLayout"), ({"BepInEx/plugins/fremd.dll": b"x"}, "modOther")])
def test_bad_archives_change_nothing(root, tmp_path, files, key):
    before = sorted(p for p in root.rglob("*"))
    with pytest.raises(M.ModError, match=key):
        M.install(root, MOD, pack(tmp_path / "m.zip", files))
    assert sorted(p for p in root.rglob("*")) == before


def test_updates_follow_the_documented_answer(monkeypatch):
    seen = []

    def get(path, **q):
        seen.append(q)
        return {"updates": [{"current_version": {"mod_id": 5, "guid": "com.A"}, "recommended_version": {"version": "1.5.0", "link": "https://forge.sp-mod.com/x", "content_length": 9}}],
                "blocked_updates": [{"current_version": {"guid": "com.b"}, "latest_version": {"version": "3.0.0"}, "blocking_mods": [{"mod_name": "Dep"}]}],
                "up_to_date": [{"guid": "com.c"}], "incompatible_with_spt": [{"guid": "com.d", "latest_compatible_version": None}]}
    monkeypatch.setattr(M, "_get", get)
    r = M.check([{"guid": g, "version": "1.0"} for g in ("com.a", "com.b", "com.c", "com.d")], "5.0.0")
    assert [r[k]["state"] for k in ("com.a", "com.b", "com.c", "com.d")] == ["update", "blocked", "current", "old"]
    assert r["com.a"]["link"].startswith("https://") and r["com.b"]["why"] == "Dep" and len(seen) == 1 and seen[0]["mods"].startswith("com.a:1.0.0,")


def test_game_endpoint_only_for_local_programs():
    got = []
    sh = localapi.Shared(lambda n: None)
    sh.game, sh.reply = got.append, {"goals": [1]}
    srv = localapi.serve("local", sh, 0)
    url = f"http://127.0.0.1:{srv.server_port}/game"

    def post(data, **h):
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **h}), timeout=5) as r:
            return json.loads(r.read())
    assert post(b'{"raid": true}') == {"goals": [1]} and got == [{"raid": True}]
    for data, h in ((b"{}", {"Origin": "https://evil.example"}), (b"{}", {"Host": "evil.example"}), (b"{}", {"Content-Type": "text/plain"}), (b"[1]", {}), (b"kaputt", {})):
        with pytest.raises(urllib.error.HTTPError):
            post(data, **h)
    assert len(got) == 1
    threading.Thread(target=srv.shutdown).start()


def test_shots_and_outfit():
    s = intel.shots(54, 31, 37, 1, 0, 85)
    assert s["typical"] == 2 and intel.shots(54, 31, 37, 1, 6, 85)["typical"] > intel.shots(54, 31, 37, 1, 3, 85)["typical"]
    g = [{"id": "a", "price": 50, "score": 0.3}, {"id": "b", "price": 90, "score": 0.9}]
    o = intel.outfit(100, g, [{"id": "v", "price": 45, "score": 0.5}], [], "balanced")
    assert o["total"] <= 100 and intel.outfit(10, g, [], [], "balanced") is None


def test_loot_tour_stays_in_time():
    rows = [{"id": str(i), "x": i * 40.0, "y": 0, "z": 0.0, "value": 1000 + i, "what": [("box", 0)]} for i in range(30)]
    path, used = intel.tour((0, 0), rows, [(0, 0)], 5, 3.2)
    assert path and used <= 300 and len({s["id"] for s in path}) == len(path)


def test_levels():
    lv = [0, 1000, 3000]
    assert intel.total_exp(lv, 3) == 4000 and intel.level_of(lv, 999) == 1 and intel.level_of(lv, 4000) == 3


def test_price_names():
    n = price_scan.Names({"1": {"name": {"en": "Graphics card", "de": "Grafikkarte"}}, "2": {"name": {"en": "LEDX Skin Transilluminator"}}, "3": {"name": {"en": "Gas analyzer", "de": "Gasanalysator"}}})
    assert n.find(["xx", "Gratikkarte"]) == "1" and n.find(["LEDX Skin", "Transillumlnator"]) == "2" and n.find(["Raid", "Inventar"]) == ""


def test_detail_tiles_match_base_image():
    cfg = {"tilePath": "https://x/{z}/{x}/{y}.png", "tileSize": 256, "transform": [0.24, 168.6, 0.24, 136.4], "coordinateRotation": 180, "bounds": [[705, -305], [-365, 235]], "layers": []}
    geo = mapimage.geometry(cfg)
    url, px, py = mapimage.tile_list(cfg, 0)[5]
    z, x, y = map(int, url[10:-4].split("/"))
    rows = {r["url"]: r for r in mapimage.detail(cfg, geo, 0, 6, (px, py, px + 256, py + 256), 2)}
    r = rows[f"https://x/{z + 1}/{x * 2}/{y * 2}.png"]
    assert abs(r["x"] - px) < 1 and abs(r["y"] - py) < 1 and r["size"] == 128
    assert mapimage.detail(cfg, geo, 0, 6, (0, 0, 900, 900), 1) == []


def test_squad_shares_finished_quests():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
    import squad
    import squad_server
    c = squad_server.clean({"name": "Kai", "map": "", "done": ["0123456789", "BÖSE", 5], "open": ["a" * 24, "x"]})
    assert c["done"] == ["0123456789"] and c["open"] == ["a" * 24]
    m = squad._member({**c, "id": "1", "online": True})
    assert "0123456789" in m["done"] and squad._member({"id": "1", "online": True, "name": "alt", "map": "", "quests": [], "story": []})["done"] == set()
