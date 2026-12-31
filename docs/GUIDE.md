# User guide

Everything you need to plan, run and review raids with Tarkov Navi. For a short start see the [README](../README.md#quick-start).

**Contents:** [First start](#first-start) · [Plan a route](#plan-a-route) · [During the raid](#during-the-raid) · [Map](#map) · [Quests, story and roadmap](#quests-story-and-roadmap) · [Items and hideout](#items-and-hideout) · [Weapons](#weapons) · [Planning](#planning) · [Diary](#diary) · [Squad](#squad) · [SPT](#spt) · [Phone, Stream Deck and extras](#phone-stream-deck-and-extras) · [Settings](#settings) · [Troubleshooting](#troubleshooting)

## First start

1. Start `TarkovNav-<version>.exe`. There is no installer. Windows may warn about an unknown publisher because the exe is not signed.
2. The app starts in German. Click the settings button at the top right, then under **Allgemein** set **Sprache** to **English**.
3. In **Settings → General** choose your faction and game mode (PvP, PvE, Season or SPT). Each mode keeps its own quests and progress. The Season mode starts from zero with every new season, just like the seasonal character.
4. In **Settings → Game** check that your game folder was found. If not, use **Choose another folder**.
5. Optional: **Import from logs** marks quests as completed that the game logs already know. **Include pre-1.0** also reads older logs. Only use it if your progress survived the wipe.
6. Set **Your level** on the start page so that the list of available quests is right.

![Start page](home.jpg)

## Plan a route

1. Pick a map. **Best pick** marks the map with most of your selected objectives, and **Your raid plan** suggests an order of up to five raids.
2. Choose PMC or Scav at the top and click your spawn point on the map.
3. Tick quests in the **Quests** tab. The filters **Available**, **Selected**, **Kappa** and **Completed** shorten the list. Story objectives are in the **Story** tab.
4. Choose an extract at the top. **Nearest extract** picks the one that keeps the whole route shortest.
5. Click **Plan route**.

The **Route** tab now shows all stops with their distance, the estimated time and a packing list with keys and items to bring. Tick what you have packed.

- **Running late:** if the route takes longer than the raid, **Shorten** drops stops. You can bring them back later.
- **No exact location:** some objectives have no known coordinates. Use **Set location** to place them on the map yourself.
- **Copy route** copies the stops as text, for example for Discord.

![Planned route](route.jpg)

## During the raid

Click **Start raid** in the Route tab and check the preview. The app then leads you from stop to stop with a countdown.

| Button | What it does |
|---|---|
| Done | next stop |
| Arrow left | previous stop |
| From here | plans the rest again from your position |
| Siren | emergency exit, shows the way to the nearest extract. Click again to return to the route |
| Loudspeaker | voice announcements on or off |

**Show your position:** press the screenshot key of the game. Tarkov writes your position and direction into the file name and the app reads it from there. In SPT the plugin does this automatically.

**Show available extracts only:** double-tap O in the game or click **Detect in game** in the extract menu. The app reads the extract list from the screen.

**From the game logs** the app opens the right map, starts the countdown and ticks off completed quests. You can switch this off in Settings → Game.

![Raid mode](raid.jpg)

## Map

- Zoom with the mouse wheel or a double click, drag to move.
- Choose floors, layers, reset and zoom at the right edge. Layers include extracts, transits, bosses, locks, place names, quest objectives and deaths.
- Click a blue dot to open its quest. Click an extract to use it as your destination.
- **Right click** opens a menu for squad pings, your own notes and **Died here**. Double click a skull to remove it.
- The **coins button** at the top plans a **loot run**: pick what you are after and how much time you have.
- The button next to it opens the **mini window** for a second screen.
- Change the look in Settings → Design → **Map style**. **Satellite** loads sharper pictures when you zoom in.

**End of the Line** is available in PvP, PvE and Season, but not in SPT. There is no detailed map image yet, so the app draws an estimated layout from known spawns, extracts and quest spots.

![Satellite style, zoomed in](aerial.jpg)

## Quests, story and roadmap

- Click a quest to see objectives, required keys and items, guide and pictures. **Mark done** completes it, **Add to route** selects it.
- **Story** lists all chapters with start condition, guide and progress. In "The Ticket" you choose your ending and only see its objectives.
- **Roadmap** shows every quest you still need for Kappa or any other quest and which next steps unlock the most.
- **New quests after a patch** come from the wiki until tarkov.dev has them. Until then you have to mark them as done yourself. Quests of the running season only show up in the Season mode.
- Some objectives only work at a certain in-game time. The app shows when that is. Both current Tarkov times are at the top. The live game and SPT use different clocks, the app follows the selected mode. If the game shows another time, use Settings → General → **Adjust Tarkov clock**.

![Roadmap](roadmap.jpg)

## Items and hideout

- **Items** lists what you still need for quests and hideout, with counters and flea market prices. **FIR** means found in raid.
- **Items → Check** tells you whether to keep an item and what for, or where to sell it.
- **Hideout:** enter what you have built. The item list adapts.

## Weapons

| Tab | Use |
|---|---|
| Build | build a weapon yourself or let **Find best build** search by recoil, ergonomics, balance or value, with limits for budget, sight, suppressor and magazine |
| My builds | saved builds. Share them with **Copy code** and **Paste code** |
| Gunsmith | cheapest build for each gunsmith task |
| Ammo | damage, penetration and price of all rounds |
| Shots | estimated hits to kill for each target and armour class |
| Loadout | weapon, ammo, armour and helmet for your budget |
| Bosses | health, location, loot and ammo that penetrates |

Weapon values do not include skills. Flea market prices do not include the fee.

![Ammo table](ammo.jpg)

## Planning

- **Today:** enter how much time you have and get the raids that fit.
- **Timer:** your own timers and trader restocks.
- **Level:** the fastest way to a level.
- **Hideout:** next upgrades, sorted by the cost of what is missing.
- **Keyring:** keys you own, keys you need and keys you can sell.
- **Barters / Crafts:** sorted by profit. The clock button on a craft starts a timer.
- **Price alerts:** tells you when an item rises above or drops below your price. Prices are checked hourly while the app is running.
- **New:** quest and price changes since the last data update.

## Diary

Raids appear automatically with map and duration. The live game does not log the outcome, so you mark **Survived**, **Run-through** or **Died** yourself. **Watch path** replays your positions. Hover an entry to remove it.

**Match with the game:** the logs only go back as far as the game keeps them, so older raids are missing. To get the real totals, open the *Overall* statistics in the game, press Win+Shift+S, select the whole statistics panel, then click **Match with the game → Read from clipboard**. This needs the English game language. You can also type the numbers. New raids are added from then on, separately for each mode.

The **Ledger** compares what you took in with what you brought out and shows which map pays. There are also achievements and a weekly review that you can save as a picture.

## Squad

Up to five players can share objectives, position, notes and pings. This version has no public server, so one of you has to run one:

1. Copy [`server/squad_server.py`](../server/squad_server.py) to a server with Python 3 and start it. It listens on `127.0.0.1:8791`. An example for systemd is in the same folder.
2. Put a web server with HTTPS (Caddy, nginx) in front of it that forwards to this port.
3. Everyone enters this `https://…` address and a name in the **Squad** panel.
4. One player clicks **Create squad** and sends the code to the others, who enter it and click **Join**.

**Include squad objectives** makes your route cover everyone. **Share my position** can be switched off. The server keeps everything in memory only.

## SPT

### Compass

Open **Settings → Game → SPT plugin with compass → Install** and restart SPT. You can also extract the plugin zip from the release into your SPT folder.

| Key in game | Action |
|---|---|
| F7 | compass on/off |
| F8 | move it: arrow keys, or mouse with the inventory open. +/- changes the size, Page Up/Down the style |
| F9 | nearest extract, press again to return to the quest |
| F12 | all settings (needs the BepInEx Configuration Manager). The entries are in German |

With the app running on the same PC, the compass follows your planned route, and the app takes position, quests, level, hideout and stash from the game. Without the app it points to the nearest open quest locations.

The plugin is new and has not been widely tested in game. It only runs in SPT. Never use it with the live game.

### Mod updates

In SPT mode there is a **Mods** tab. It compares your installed mods with sp-mod.com. **Update** or **Update all** downloads and installs new versions.

- Close the game and the SPT server first.
- Old files are saved in `TarkovNavi_Backup`. **Undo** brings them back.
- Your settings stay. New default settings are placed next to them as `.neu` files.

![Mods tab, example data](mods.jpg)

## Phone, Stream Deck and extras

- **Phone map:** click the phone button, switch it on and scan the QR code. Both devices must be on the same Wi-Fi. If Windows asks about the firewall, allow private networks. Anyone with the link can control the map. **New link** makes old links invalid.
- **Stream Deck:** Settings → Extras → **Install** (Stream Deck 7.1 or newer). There are keys for timer, stops, floors, voice and emergency exit.
- **Voice announcements:** next stop, time left and squad pings, with three volume levels.
- **Price by key:** choose a key from F6 to F10, hover over an item in the game and press it. A voice tells you to keep or sell. In SPT do not pick F7, F8 or F9 because the compass uses them.
- **Discord status:** needs the application ID of your own Discord app.
- **Backup:** saves progress, diary and settings to a file.

## Settings

| Tab | Contents |
|---|---|
| General | light or dark, language, faction, game mode, data refresh, app updates |
| Game | game folders, automatic functions, log import, SPT plugin |
| Design | animations, start screen, sounds, accent colour, map style |
| Extras | voice, price key, Stream Deck, phone map, backup, Discord |

**New quests after a game update** do not need a new app version. Data is refreshed at start if it is older than 24 hours, or right away with **Settings → General → Refresh**.

**App updates** are reported in the app and installed with one click.

## Troubleshooting

| Problem | Solution |
|---|---|
| Tarkov not found | Settings → Game → **Choose another folder**, then pick your Escape from Tarkov or SPT folder |
| Raid count is lower than in the game | Diary → **Match with the game** |
| Clock is wrong | check the game mode, then Settings → General → **Adjust Tarkov clock** |
| Wrong game mode | choose it in Settings → General and turn off **Switch mode when a game starts** in Settings → Game |
| Position does not appear | press the screenshot key that is set in the game controls. The game must save a new file |
| No extracts detected | double-tap O again and keep the extract list on screen for a moment |
| Phone does not connect | same Wi-Fi, allow private networks in the firewall, no guest network |
| Compass is missing | restart SPT, press F7, then look for errors in `BepInEx/LogOutput.log` |
| Mod update refused | close the game and the SPT server |

Your progress is stored in `%LOCALAPPDATA%\TarkovNav`. Copy this folder or use the backup before you change PCs.

Found a bug? [Open an issue](https://github.com/melcher535-cmd/TarkovNavi/issues) and describe what you did. Add a screenshot if you can.
