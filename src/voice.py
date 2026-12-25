"""Sprachansagen über die in Windows eingebauten Stimmen (kein Internet, keine Zusatzinstallation).

Ein einziger verborgener PowerShell-Prozess liest Zeilen "Sprache|Lautstärke|Text(Base64)". Der Text
wird nur als Daten übergeben, nie als Befehl. Eine neue Ansage unterbricht die laufende.
"""
from __future__ import annotations

import base64
import subprocess
import sys

_SCRIPT = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.Rate = 1
while ($null -ne ($l = [Console]::In.ReadLine())) {
  $p = $l.Split('|')
  if ($p.Length -ne 3) { continue }
  $s.SpeakAsyncCancelAll()
  if ($p[2] -eq '') { continue }
  try { $s.SelectVoiceByHints(0, 0, 0, [Globalization.CultureInfo]::new($p[0])) } catch {}
  $s.Volume = [int]$p[1]
  $t = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p[2]))
  [void]$s.SpeakAsync($t)
}
"""


class Voice:
    def __init__(self):
        self.proc: subprocess.Popen | None = None
        self.last = ""

    def say(self, text: str, lang: str = "de", volume: int = 80) -> None:
        self.last = text
        if sys.platform != "win32":
            return
        line = f"{'de-DE' if lang == 'de' else 'en-US'}|{max(0, min(100, volume))}|{base64.b64encode(text.encode()).decode()}\n"
        try:
            if self.proc is None or self.proc.poll() is not None:
                code = base64.b64encode(_SCRIPT.encode("utf-16-le")).decode()
                self.proc = subprocess.Popen(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", code], stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)  # CREATE_NO_WINDOW
            self.proc.stdin.write(line.encode("ascii"))
            self.proc.stdin.flush()
        except OSError:
            self.proc = None

    def silence(self) -> None:
        if self.proc:
            self.say("")

    def close(self) -> None:
        if self.proc:
            try:
                self.proc.stdin.close()
                self.proc.terminate()
            except OSError:
                pass
            self.proc = None
