# Tarkov Navi

Quest and story route planner for Escape from Tarkov, with an optional compass plugin for SPT (single player).
[Deutsche Beschreibung](README.de.md)

![Aerial map](docs/aerial.jpg)

## Download

Get the exe and the SPT plugin from [Releases](https://github.com/melcher535-cmd/TarkovNavi/releases/latest). They are built from this source code, see [Build](#build).

## Quick start

1. Download the exe and start it. There is no installer.
2. The app starts in German. Click the settings button at the top right and set **Sprache** to **English**.
3. Pick a map, choose PMC or Scav and click your spawn point.
4. Tick quests in the **Quests** tab, or story objectives in **Story**.
5. Click **Plan route**, then **Start raid** when you are in the game.
6. Press the screenshot key of the game to see your position on the map.

**[Read the full user guide](docs/GUIDE.md)** for all functions, squad server, SPT compass and troubleshooting.

## Features

- **Route planning** for quests and story objectives with spawn, extract, raid timer and voice announcements
- **PvP, PvE, PvP Season and SPT** with separate quests, progress and in-game clock
- **Maps** of all locations in several styles, sharp aerial view when zooming in
- **Weapon builder**, ammo table, shot calculator, loadout planner by budget, boss profiles
- **Planning:** roadmap to Kappa, level planner, hideout, keys, barters and crafts, trader timers
- **Diary** with survival rate, game statistics, ledger and death map
- **Squad:** share objectives, position and pings through your own small server
- **Phone map**, Stream Deck plugin, mini window for a second screen
- German and English, dark and light mode

| Raid | Roadmap |
|---|---|
| ![Raid](docs/raid.jpg) | ![Roadmap](docs/roadmap.jpg) |
| ![Ammo](docs/ammo.jpg) | ![Mods](docs/mods.jpg) |

## SPT plugin

Reads your own raid live and draws a compass with direction and distance to the next quest objective, extract and Fika teammates.

1. Extract the plugin zip into your SPT folder, or use *Settings → Game → Install* in the app.
2. Start SPT and, for full routes, Tarkov Navi on the same PC. Without the app the compass shows the nearest open quest locations.

| Key | Action |
|---|---|
| F7 | compass on/off |
| F8 | move it (arrow keys or mouse), +/- size, Page Up/Down style |
| F9 | nearest extract |
| F12 | all settings (BepInEx Configuration Manager) |

Built against SPT 5.0 (IL2CPP, BepInEx 6). **It has been compiled and checked against the game assemblies but not widely tested in game yet.**
It uses no Harmony patches and only runs in an SPT installation. Never use it with the live game.

## Network connections

| Who | Where | Why |
|---|---|---|
| Plugin | `127.0.0.1:47811` only | exchanges raid data with the app on the same PC |
| App | `json.tarkov.dev`, `assets.tarkov.dev`, `maps.tarkov.dev`, `raw.githubusercontent.com` | quests, items, prices, maps |
| App | `escapefromtarkov.fandom.com` | story chapters, notes and quests that tarkov.dev does not have yet |
| App | `sp-mod.com` | mod updates, only in the SPT "Mods" tab. Sends IDs and versions of installed mods |
| App | update address in `assets/endpoints.json` | new versions, can be switched off |
| App | your own squad server | only if you enter one and join a squad. Sends name, quests, notes and, if enabled, position |

There is no telemetry.

## With the live game

The app reads only log files and screenshot file names written by the game, plus screen text when you press the optional keys.
There is no official approval from Battlestate Games. Use it at your own risk.

## Build

Python 3.12 on Windows. Install [Tesseract](https://github.com/tesseract-ocr/tesseract) or copy it to `vendor/tesseract`.

```
py -m pip install -r requirements.txt
py -m pytest tests
py -m PyInstaller --noconfirm TarkovNav.spec
```

Plugin (.NET SDK 8 or newer, SPT must have been started once):

```
dotnet build spt/TarkovNavi.csproj -c Release -p:SptDir="C:\Games\SPT"
```

## License

GPL-3.0, see [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md). Developed with Claude (Anthropic).
Not affiliated with Battlestate Games, SPT or tarkov.dev.
