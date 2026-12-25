"""Erkennung der im Spiel sichtbaren, aktuell verfuegbaren Extracts per Screenshot+OCR.

Escape from Tarkov zeigt auf Tastendruck 'O' (Standardbelegung) oben rechts eine Liste der
aktuell erreichbaren Ausgaenge ein. TarkovNav erkennt einen schnellen Doppeldruck dieser
Taste global (auch wenn das Spiel im Vordergrund ist), macht einen Screenshot der oberen
rechten Bildschirmecke und liest per OCR (Tesseract), welche der fuer die aktuelle Karte
bekannten Extract-Namen darin vorkommen - das Extract-Dropdown wird danach auf genau diese
Treffer eingeschraenkt.

Tesseract-OCR selbst wird mitgeliefert (siehe `vendor/tesseract/` und `find_tesseract()`) -
die Engine + Laufzeit-DLLs + englische Sprachdaten wurden aus dem offiziellen Windows-
Installer (https://github.com/tesseract-ocr/tesseract/releases) extrahiert, damit
Nutzer:innen nichts separat installieren muessen. Falls eine eigene Tesseract-Installation
vorhanden ist, wird die bevorzugt (siehe Reihenfolge in `find_tesseract()`).
"""
from __future__ import annotations

import difflib
import re
import shutil
import sys
import time
from pathlib import Path

from PIL import Image, ImageGrab, ImageOps

try:
    import pytesseract
except ImportError:  # pragma: no cover - nur falls requirements.txt nicht installiert wurde
    pytesseract = None

try:
    import keyboard
except ImportError:  # pragma: no cover
    keyboard = None

# Anteil der Bildschirmflaeche oben rechts, in dem Tarkov die Extract-Liste einblendet
# (Taste 'O') - grosszuegig bemessen, damit auch laengere Listen mit vielen Ausgaengen
# vollstaendig erfasst werden. Bei Bedarf hier anpassen, falls die Erkennung bei anderer
# UI-Skalierung/Aufloesung daneben liegt.
REGION_X0_FRAC = 0.55
REGION_Y0_FRAC = 0.0
REGION_X1_FRAC = 1.0
REGION_Y1_FRAC = 0.75

DOUBLE_TAP_WINDOW = 0.4  # Sekunden zwischen zwei 'O'-Anschlaegen, um als Doppeldruck zu zaehlen


class TesseractNotFoundError(RuntimeError):
    pass


def _bundled_tesseract_path() -> Path:
    """Pfad zur mitgelieferten Tesseract-Kopie - im gebauten Onefile-.exe liegt sie im
    temporaeren Entpackungsverzeichnis (`sys._MEIPASS/tesseract/`, siehe --add-data beim
    Bauen), im Quellcode-Betrieb direkt unter `vendor/tesseract/` relativ zum Projektordner."""
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "tesseract" / "tesseract.exe"
    return Path(__file__).resolve().parent.parent / "vendor" / "tesseract" / "tesseract.exe"


def _candidate_tesseract_paths() -> list[Path]:
    return [
        _bundled_tesseract_path(),
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
    ]


def find_tesseract() -> str | None:
    # Mitgelieferte Kopie zuerst - unabhaengig davon, ob/was lokal separat installiert ist,
    # damit die Erkennung "einfach funktioniert" ohne Voraussetzungen beim Nutzer.
    for p in _candidate_tesseract_paths():
        if p.exists():
            return str(p)
    found = shutil.which("tesseract")
    if found:
        return found
    return None


def _ensure_tesseract_configured() -> None:
    if pytesseract is None:
        raise TesseractNotFoundError("pytesseract nicht installiert")
    if pytesseract.pytesseract.tesseract_cmd == "tesseract":
        path = find_tesseract()
        if not path:
            raise TesseractNotFoundError("Tesseract-OCR wurde nicht gefunden")
        pytesseract.pytesseract.tesseract_cmd = path


def capture_extract_panel() -> Image.Image:
    """Screenshot der oberen rechten Bildschirmecke (dort zeigt Tarkov per Taste 'O' die
    Liste der aktuell erreichbaren Extracts an)."""
    full = ImageGrab.grab(all_screens=False)
    w, h = full.size
    box = (int(w * REGION_X0_FRAC), int(h * REGION_Y0_FRAC),
           int(w * REGION_X1_FRAC), int(h * REGION_Y1_FRAC))
    return full.crop(box)


def _preprocess_for_ocr(img: Image.Image) -> Image.Image:
    """Hochskalieren + Kontrast anheben - Tarkovs HUD-Text ist klein und liegt auf
    halbtransparentem, dunklem Grund, was Tesseract ohne Vorverarbeitung oft nicht liest."""
    img = img.convert("L")
    img = ImageOps.autocontrast(img, cutoff=1)
    w, h = img.size
    return img.resize((w * 3, h * 3), Image.Resampling.LANCZOS)


def ocr_extract_panel(img: Image.Image | None = None) -> str:
    _ensure_tesseract_configured()
    if img is None:
        img = capture_extract_panel()
    processed = _preprocess_for_ocr(img)
    return pytesseract.image_to_string(processed, lang="eng")


_NORMALIZE_RE = re.compile(r"[^a-z0-9]+")


def _normalize(text: str) -> str:
    return _NORMALIZE_RE.sub(" ", text.lower()).strip()


_MIN_LINE_LEN = 4  # kuerzere OCR-Fragmente (Stoerzeichen, Icons) sind zu unspezifisch


def match_extract_names(ocr_text: str, known_names: list[str], cutoff: float = 0.72) -> list[str]:
    """Prueft fuer jeden bekannten Extract-Namen, ob eine aehnliche Textzeile im OCR-Ergebnis
    vorkommt (Fuzzy-Match statt exaktem Vergleich, da OCR bei kleinem HUD-Text oft einzelne
    Zeichen verliest). Gibt die Teilmenge von `known_names` zurueck, die erkannt wurde -
    Reihenfolge wie in `known_names`.

    Kurze OCR-Zeilen (< `_MIN_LINE_LEN` Zeichen, z.B. einzelne Stoerbuchstaben) werden
    verworfen, bevor verglichen wird - sonst waere z.B. eine einzeln erkannte "A" als
    Teilstring von so ziemlich jedem Extract-Namen ein Treffer ("Crossroads" enthaelt ein
    "a") und wuerde massenhaft Fehltreffer erzeugen."""
    lines = [l for l in (_normalize(l) for l in ocr_text.splitlines()) if len(l) >= _MIN_LINE_LEN]
    matched = []
    for name in known_names:
        norm_name = _normalize(name)
        if not norm_name:
            continue
        if any(norm_name in line for line in lines):
            matched.append(name)
            continue
        if difflib.get_close_matches(norm_name, lines, n=1, cutoff=cutoff):
            matched.append(name)
    return matched


class DoubleTapListener:
    """Ueberwacht global (auch bei anderem Vordergrundfenster, z.B. dem Spiel) einen
    schnellen Doppeldruck einer Taste und ruft dann `callback` auf. Laeuft im Hook-Thread
    der `keyboard`-Bibliothek - der Aufrufer muss selbst fuer Thread-Sicherheit sorgen
    (z.B. ueber eine Queue statt direktem Tkinter-Zugriff)."""

    def __init__(self, key: str, callback, window: float = DOUBLE_TAP_WINDOW):
        self.key = key
        self.callback = callback
        self.window = window
        self._last_press = 0.0
        self._handle = None

    def start(self) -> bool:
        if keyboard is None:
            return False
        try:
            self._handle = keyboard.on_press_key(self.key, self._on_key)
        except Exception:
            return False
        return True

    def stop(self):
        if self._handle is not None and keyboard is not None:
            try:
                keyboard.unhook(self._handle)
            except Exception:
                pass
            self._handle = None

    def _on_key(self, event):
        now = time.time()
        if now - self._last_press <= self.window:
            self._last_press = 0.0
            self.callback()
        else:
            self._last_press = now
