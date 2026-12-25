// Tarkov Navi für SPT: liest den eigenen Raid aus, meldet ihn der App auf diesem PC und zeigt einen Kompass.
// Nur für SPT (Einzelspieler/Fika). Ändert nichts am Spiel: keine Harmony-Patches, nur Lesen und Zeichnen.
using System;
using System.IO;
using BepInEx;
using BepInEx.Configuration;
using BepInEx.Logging;
using BepInEx.Unity.IL2CPP;
using UnityEngine;

namespace TarkovNavi
{
    [BepInPlugin(Id, "Tarkov Navi", Version)]
    public class Plugin : BasePlugin
    {
        public const string Id = "de.deadcliff.tarkovnavi", Version = "1.0.0";
        internal static ManualLogSource Out;
        internal static ConfigEntry<bool> Show, ShowQuests, ShowExtract, ShowMates, ShowLook, ShowText;
        internal static ConfigEntry<HudStyle> Style;
        internal static ConfigEntry<float> X, Y, Size, Alpha, Fov;
        internal static ConfigEntry<KeyCode> KeyToggle, KeyEdit, KeyExit;
        internal static ConfigEntry<int> Port;

        public override void Load()
        {
            Out = Log;
            // Sicherheitsnetz: Das Plugin läuft nur in einer SPT-Installation.
            if (!Directory.Exists(Path.Combine(BepInEx.Paths.GameRootPath, "SPT_Runtime")) && !Directory.Exists(Path.Combine(BepInEx.Paths.GameRootPath, "SPT"))
                && !Directory.Exists(Path.Combine(BepInEx.Paths.GameRootPath, "SPT_Data")))
            {
                Out.LogWarning("Keine SPT-Installation gefunden, Plugin bleibt aus.");
                return;
            }
            const string a = "1. Kompass", b = "2. Inhalt", c = "3. Tasten", d = "4. App";
            Show = Config.Bind(a, "Anzeigen", true, "Kompass im Raid einblenden");
            Style = Config.Bind(a, "Stil", HudStyle.Leiste, "Leiste: Kompassband mit Himmelsrichtungen. Pfeil: kleiner Richtungspfeil mit Entfernung");
            X = Config.Bind(a, "Position X", 0.5f, new ConfigDescription("Waagerecht: 0 = links, 1 = rechts", new AcceptableValueRange<float>(0f, 1f)));
            Y = Config.Bind(a, "Position Y", 0.06f, new ConfigDescription("Senkrecht: 0 = oben, 1 = unten", new AcceptableValueRange<float>(0f, 1f)));
            Size = Config.Bind(a, "Größe", 1f, new ConfigDescription("1 = normal", new AcceptableValueRange<float>(0.5f, 2.5f)));
            Alpha = Config.Bind(a, "Deckkraft", 0.9f, new ConfigDescription("", new AcceptableValueRange<float>(0.2f, 1f)));
            Fov = Config.Bind(a, "Sichtfeld der Leiste", 140f, new ConfigDescription("Grad, die das Band zeigt", new AcceptableValueRange<float>(60f, 360f)));
            ShowQuests = Config.Bind(b, "Quest-Ziele", true, "Nächster Stopp und weitere Ziele");
            ShowExtract = Config.Bind(b, "Extract", true, "Nächster offener Extract");
            ShowMates = Config.Bind(b, "Mitspieler", true, "Freunde in Fika-Raids");
            ShowLook = Config.Bind(b, "Item-Wert", true, "Beim Ansehen von Loot: behalten oder verkaufen (braucht die App)");
            ShowText = Config.Bind(b, "Zieltext", true, "Name des Ziels unter dem Kompass");
            KeyToggle = Config.Bind(c, "Kompass an/aus", KeyCode.F7, "");
            KeyEdit = Config.Bind(c, "Verschieben", KeyCode.F8, "Pfeiltasten oder Maus (bei offenem Inventar), Plus/Minus für die Größe, Bild auf/ab für den Stil");
            KeyExit = Config.Bind(c, "Notausgang", KeyCode.F9, "Direkt zum nächsten Extract, nochmal: zurück zur Quest");
            Port = Config.Bind(d, "Port", 47811, "Anschluss der App auf diesem PC");
            Link.Start(Port.Value);
            AddComponent<Hud>();
            Out.LogInfo($"Tarkov Navi {Version} bereit. {KeyEdit.Value}: Kompass verschieben, {KeyToggle.Value}: an/aus, {KeyExit.Value}: Notausgang");
        }

        public override bool Unload() { Link.Stop(); return true; }
    }

    public enum HudStyle { Leiste, Pfeil }
}
