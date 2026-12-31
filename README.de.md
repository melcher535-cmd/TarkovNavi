# Tarkov Navi 4.0

Quest- und Story-Routenplaner für Escape from Tarkov im Stil von Apple Karten.

## Nutzung

1. `dist\TarkovNav.exe` starten und eine Karte wählen (inkl. Icebreaker, Terminal, The Labyrinth).
2. Spawnpunkt auf der Karte anklicken, Seite (PMC/Scav) und Extract oben wählen.
   „Nächster Extract" nimmt automatisch den, der die Gesamtroute am kürzesten macht.
3. Unter **Quests** und **Story** Ziele auswählen, dann **Route planen**.
4. **Route** zeigt Stopps mit Entfernung in Metern, Schlüssel, mitzubringende und abzugebende Items.

- **Live-Position:** Im Raid die Screenshot-Taste des Spiels drücken. Tarkov schreibt Position und
  Blickrichtung in den Dateinamen; die App zeigt dich auf der Karte und kann „Ab hier" neu planen.
- **Automatik über die Spiel-Logs:** öffnet die richtige Karte, startet den Raid-Countdown, markiert
  angenommene Quests als aktiv und hakt erledigte ab. PvP und PvE werden getrennt geführt.
  „Aus Logs übernehmen" (Einstellungen) liest vorhandene Logs ab Version 1.0 ein,
  „Auch vor 1.0" zusätzlich ältere (nur sinnvoll, wenn dein Fortschritt den Wipe überlebt hat).
- **SPT-Plugin mit Kompass:** Einstellungen → Spiel → Installieren. Liest Position, Quests, Extracts und Restzeit live aus und
  blendet im Spiel Richtung und Meter zum Ziel ein. F7 an/aus, F8 verschieben (Pfeiltasten oder Maus, +/−, Bild auf/ab), F9
  Notausgang, alles Weitere unter F12. Läuft nur in SPT, auch ohne App (dann mit den nächsten offenen Quest-Orten).
- **SPT-Mods:** Reiter „Mods" im SPT-Modus. Fragt die offene Schnittstelle von sp-mod.com, lädt und installiert Updates, sichert
  vorher alles nach `TarkovNavi_Backup` und kann es zurücknehmen. Spiel und Server müssen beendet sein.
- **Loot-Runde:** Münzen-Symbol auf der Karte. **Mini-Fenster:** daneben, für den zweiten Bildschirm.
- **Treffer, Ausrüstung, Bosse:** unter Waffen. **Timer, Level, Neu:** unter Planung. **Kassenbuch:** im Tagebuch.
- **Todeskarte:** Rechtsklick → „Hier gestorben", in SPT automatisch; Doppelklick auf den Schädel entfernt ihn.
- **Preis per Taste:** Einstellungen → Extras, liest den Tooltip unter der Maus vom Bildschirm.
- **Raid-Plan:** bis zu fünf Raids, jeweils die Karte mit den meisten offenen Zielen.
- **Items / Versteck:** was du für Quests und Ausbau noch brauchst, mit Zähler und Flohmarktpreis.
- **Waffen:** Setup selbst bauen oder das beste suchen lassen (Rückstoß, Ergonomie, ausgewogen, Preis/Leistung; mit
  Budget, Visier, Schalldämpfer, Magazin, Händlerlevel). Dazu Vergleich, Einkaufsliste, Gunsmith-Aufgaben,
  Munitionstabelle und Setup-Codes zum Teilen.
- **Planung:** Heute-Plan nach Zeit, nächste Versteck-Ausbauten, Schlüsselbund, lohnende Tausch- und
  Herstellungsgeschäfte, Preisalarm.
- **Im Raid:** Vorschau vor dem Start, Zeitcheck mit „Kürzen", Notausgang (roter Knopf), Laufspur aus deinen
  Screenshots mit Wiedergabe im Tagebuch, eigene Notizen per Rechtsklick auf die Karte.
- **Tagebuch:** Raids, 22 Erfolge, Wochenrückblick als Bild. **Squad:** Rangliste der Woche.
- **Design:** Startbildschirm, Animationen (Voll/Reduziert/Aus), Soundeffekte, Akzentfarbe, Kartenstile
  (Standard, Blaupause, Nachtsicht, Papier, Luftbild) unter Einstellungen → Design.
- **Backup:** Einstellungen → Extras; Handy-Link, Squad-Code und Discord-ID bleiben aus Sicherheitsgründen draußen.
- **Discord-Status:** eigene App auf discord.com/developers anlegen, deren Application-ID unter Extras eintragen.
- **Sprachansagen:** nächster Stopp, Entfernung, Richtung und Restzeit (10/5 Min.) über die Windows-Stimme.
  Aus- und einschalten: Lautsprecher-Knopf im Raid-Modus, Einstellungen → Extras oder Stream Deck.
- **Handy-Karte:** Handy-Symbol → einschalten → QR-Code scannen (gleiches WLAN). Der Link enthält ein
  Geheimnis; „Neuer Link" macht alte ungültig. Ausgeschaltet ist kein Anschluss im Netzwerk offen.
- **Stream Deck:** Einstellungen → Extras → Installieren (ab Stream Deck 7.1). Tasten: Raid-Timer, Nächster Stopp,
  Zurück, Ab hier planen, Etage hoch/runter, Sprachansagen, Tarkov-Uhr.
- **Spielordner:** Einstellungen → Spiel zeigt jede gefundene Installation mit Live/SPT und welche gerade zählt;
  einzeln abschaltbar, weitere Ordner wählbar. PvP, PvE und SPT haben getrennten Fortschritt.
- **Squad-Pings:** Rechtsklick auf die Karte → Treffpunkt, Gegner, Loot oder Hilfe (90 Sekunden sichtbar).
- **Packliste:** Schlüssel und Mitbringsel im Route-Tab abhaken; nach dem Raid leert sie sich.
- **Fahrplan:** alle Voraussetzungen bis Kappa oder zu einer beliebigen Quest als Baum, dazu die besten nächsten Schritte.
- **Uhrzeit:** Ziele mit Zeitfenster zeigen, mit welcher Ingame-Uhr sie jetzt gehen oder wann sie öffnen.
- **Tagebuch:** Raids mit Karte und Dauer aus den Logs; ob du überlebt hast, markierst du selbst.
- **Items → Prüfen:** behalten (wofür?) oder verkaufen (wo, für wie viel?).
- **Update:** Die App meldet neue Versionen und installiert sie auf Klick (Prüfsumme wird kontrolliert).
- **Squad:** Code erstellen, an Freunde schicken; die Route deckt alle ab. Braucht einen eigenen Squad-Server (siehe unten),
  ohne VPN. Geteilt werden Name, Karte, ausgewählte Ziele und (abschaltbar) die Position.
- **Raid-Modus:** „Raid starten" führt Stopp für Stopp durch die Route, mit Raid-Countdown und Kamerafahrt.
- **Tarkov-Uhr:** beide Ingame-Zeiten live (Terminal ist nur 21–6 Uhr erreichbar).
- **Empfohlen:** Die Kartenauswahl markiert die Karte mit den meisten deiner ausgewählten Ziele.
- **Route kopieren:** als Text fürs Squad (z. B. Discord).
- **Story:** alle 10 Kapitel mit Fortschritt, Startbedingung, Anleitung und Verzweigungen. Bei
  „The Ticket" wählst du dein Ende (Savior/Debtor/Survivor/Fallen) und siehst nur dessen Ziele.
- **Ort setzen:** Ziele ohne bekannte Koordinaten lassen sich selbst auf der Karte platzieren.
- **Doppel-O im Spiel** (oder „Im Spiel erkennen"): liest die Extract-Liste vom Bildschirm und zeigt nur diese.
- Auswahl, Fortschritt, eigene Orte und Einstellungen bleiben gespeichert
  (`%LOCALAPPDATA%\TarkovNav\settings.json`, Daten in `%LOCALAPPDATA%\TarkovNav\v2`).

## Datenquellen

| Was | Quelle |
|---|---|
| Quests (DE/EN), Koordinaten, Extracts, Spawns, Bosse, Schlüssel | `json.tarkov.dev` |
| Kartenbilder, Stockwerke | tarkov.dev; SVG-Karten von Shebuka, **CC BY-NC-SA 4.0**, eingefärbt; End of the Line als geschätzter Grundriss |
| Story-Kapitel, Zugangshinweise, Bilder | Escape from Tarkov Wiki über `api.php` (CC BY-SA) |

Neue Quests nach einem Spiel-Update brauchen keine neue App-Version: Die Daten werden automatisch
aktualisiert, wenn sie älter als 24 Stunden sind, oder sofort über Einstellungen → Aktualisieren. Schlägt das fehl, bleibt der letzte Stand aktiv.
Die alte Version las Kartenmarker aus dem Wiki; dieses Format gibt es dort nicht mehr.

## Aufbau (`src/`)

- `data_fetch.py` Laden, Aufbereiten, Cache · `wiki.py` Wiki-API und Wikitext · `story.py` Story-Kapitel
- `mapimage.py` Kartenbilder und Koordinaten · `route_planner.py` Route (bis 11 Punkte exakt, darüber 2-opt)
- `gamewatch.py` Logs und Screenshot-Namen · `squad.py` Squad-Verbindung
- `features.py` Funktionen ab 3.0 · `localapi.py` Stream-Deck- und Handy-Server · `voice.py` Ansagen
- `roadmap.py` Fahrplan und Zeitfenster · `updater.py`/`version.py` Aktualisierung · `streamdeck/` Plugin
- `weapons.py`/`arsenal.py` Weapon Builder · `planner.py`/`raidkit.py` Planung, Raid-Werkzeuge, Erfolge · `sounds.py` · `discord.py`
- `sptlink.py` Anbindung des SPT-Plugins · `spt_mods.py`/`dllinfo.py` Mod-Verwaltung · `intel.py` Loot, Treffer, Ausrüstung, Level
- `extras.py` Funktionen ab 4.0 · `price_scan.py` Preis per Taste · `../spt/` Quelltext des Plugins (fertige DLL in `assets/spt/`)
- `backend.py` Zustand/Logik für die Oberfläche · `qml/` Oberfläche · `extract_scan.py` OCR · `i18n.py` Texte

## Bauen und testen

Python 3.12. Für die Texterkennung Tesseract installieren oder nach `vendor/tesseract` kopieren, dann:

```
py -m pip install -r requirements.txt
py -m pytest tests
py -m PyInstaller --noconfirm TarkovNav.spec
```

## Squad-Server

Es gibt keinen öffentlichen Server. Einer im Squad startet `server/squad_server.py` (nur Python, keine weiteren Pakete) hinter
einem HTTPS-Proxy; `server/tarkov-squad.service` ist eine Vorlage für systemd. Die Adresse trägt jeder im Squad-Fenster ein.
Der Dienst hält alles nur im Arbeitsspeicher, Räume verfallen nach 12 Stunden.

## Neue Version veröffentlichen

`src/version.py` erhöhen, `docs/release-notes.md` anpassen und hochladen (oder Actions → Release → Run workflow).
GitHub testet, baut die Exe und legt einen Entwurf unter Releases an, den man nur noch veröffentlicht. Woher die App Updates
holt, steht in `assets/endpoints.json`.

## Bekannte Grenzen

- Waffenwerte gelten ohne Fähigkeiten; Flohmarktpreise ohne Gebühr. Größe, Reichweite und Bauteilkategorie einiger
  Gunsmith-Aufgaben prüft die App nicht und weist darauf hin.
- Laufzeiten sind Schätzungen (3,2 m/s Luftlinie plus 40 s je Stopp).

- Die App liest nur Dateien, die das Spiel selbst ablegt. Eine offizielle Freigabe von Battlestate gibt es dafür nicht.

- Loot-Werte und Trefferzahlen sind Schätzungen, tarkov.dev nennt nur Art und Ort der Behälter.
- Das Plugin ist gegen SPT 5.0 (Tarkov 1.3.5.1) gebaut. Nach einem Spiel-Update muss es eventuell neu übersetzt werden.
- Entfernungen sind Luftlinie; Wände und Stockwerke zählen nicht mit.
- Story-Ziele sind übersetzt (`assets/story_de.json`), neue Wiki-Texte erscheinen bis dahin auf Englisch,
  ebenso die Anleitungen. Nur ein Teil der Story-Ziele hat bekannte Koordinaten, der Rest
  steht unter „Ohne genauen Ort" mit Anleitung.
- Liefert das Wiki Bilder nur an Browser aus, zeigt die App stattdessen „Im Wiki öffnen".


© by Deadcliff · Icons: Lucide (ISC) · Schrift: Inter (OFL)

Lizenz: GPL-3.0, siehe `LICENSE` und `THIRD_PARTY.md`. Entwickelt mit Claude (Anthropic).
