// Liest den eigenen Spielstand. Jeder Teil ist einzeln abgesichert: Ändert ein Spiel-Update etwas, fällt nur dieser Teil aus.
using System;
using System.Collections.Generic;
using System.Linq;
using CommonAssets.Scripts.Game;
using Comfort.Common;
using EFT;
using EFT.Interactive;
using EFT.InventoryLogic;
using EFT.Quests;
using Il2CppInterop.Runtime;
using UnityEngine;

namespace TarkovNavi
{
    internal class Extract { public string Name; public Vector3 Pos; public bool Open; public string Status; }
    internal class Zone { public string Quest, Text; public Vector3 Pos; }
    internal class Mate { public string Name; public Vector3 Pos; }

    internal class Reader
    {
        public GameWorld World;
        public Player Me;
        public Vector3 Pos;
        public float Yaw, North;
        public bool InRaid;
        public readonly List<Extract> Extracts = new();
        public readonly List<Zone> Zones = new();        // offene Quest-Ziele, auch ohne App nutzbar
        public readonly List<Mate> Mates = new();
        public string LookId = "", LookName = "";

        readonly Dictionary<string, List<Vector3>> _zones = new(), _questItems = new();
        readonly Dictionary<string, int> _errors = new();
        readonly Dictionary<string, float> _due = new();
        float _raidSince;
        bool _alive = true;
        string _map = "";

        void Try(string name, Action a)
        {
            _errors.TryGetValue(name, out var n);
            if (n >= 5) return;
            try { a(); }
            catch (Exception e)
            {
                _errors[name] = n + 1;
                if (n == 0 || n == 4) Plugin.Out.LogWarning($"{name}: {e.GetType().Name} {e.Message}{(n == 4 ? " (Teil abgeschaltet)" : "")}");
            }
        }

        bool Due(string name, float every)
        {
            var t = Time.realtimeSinceStartup;
            if (_due.TryGetValue(name, out var next) && t < next) return false;
            _due[name] = t + every;
            return true;
        }

        public void Tick()
        {
            var d = new Dictionary<string, object>();
            Try("Raid", () =>
            {
                World = Singleton<GameWorld>.Instantiated ? Singleton<GameWorld>.Instance : null;
                Me = World != null ? World.MainPlayer : null;
            });
            var game = false;
            Try("Status", () => game = Me != null && Singleton<AbstractGame>.Instantiated && Singleton<AbstractGame>.Instance.Status == GameStatus.Started
                                       && World.LocationId != null && World.LocationId.ToLowerInvariant() != "hideout");
            if (game != InRaid)
            {
                InRaid = game;
                if (game) Begin(); else End(d);
            }
            if (InRaid) Raid(d); else Menu(d);
            if (d.Count > 0)
            {
                d["v"] = Plugin.Version;
                d["raid"] = InRaid;
                Link.Post(d);
            }
        }

        void Begin()
        {
            _raidSince = Time.realtimeSinceStartup;
            _alive = true;
            _map = World.LocationId;
            _due.Clear(); _errors.Clear(); _zones.Clear(); _questItems.Clear();
            Extracts.Clear(); Zones.Clear(); Mates.Clear();
            Plugin.Out.LogInfo($"Raid erkannt: {_map}");
        }

        void End(Dictionary<string, object> d)
        {
            d["ended"] = new Dictionary<string, object> { ["alive"] = _alive, ["map"] = _map, ["x"] = Pos.x, ["y"] = Pos.y, ["z"] = Pos.z };
            LookId = LookName = "";
            _due.Clear();
            Plugin.Out.LogInfo("Raid beendet");
        }

        void Raid(Dictionary<string, object> d)
        {
            Try("Position", () =>
            {
                Pos = Me.Position;
                Yaw = Me.Rotation.x;
                d["map"] = _map;
                d["pos"] = new[] { R(Pos.x), R(Pos.y), R(Pos.z), R(Yaw) };
                d["side"] = Me.Side == EPlayerSide.Savage ? "scav" : "pmc";
            });
            Try("Leben", () => { _alive = Me.HealthController != null && Me.HealthController.IsAlive; d["alive"] = _alive; });
            if (Due("north", 15)) Try("Norden", () =>
            {
                if (!Singleton<LevelSettings>.Instantiated) return;
                var n = Singleton<LevelSettings>.Instance.NorthVector;
                if (n.sqrMagnitude > 0.01f) North = Mathf.Atan2(n.x, n.z) * Mathf.Rad2Deg;
            });
            Try("Zeit", () =>
            {
                var t = Singleton<AbstractGame>.Instance.GameTimer;
                if (t != null) d["left"] = (int)Mathf.Clamp(GameTimerExtension.EscapeTimeSeconds(t), 0, 36000);
            });
            Try("Blick", Look);
            d["look"] = LookId;
            // Orte im Level: einmal kurz nach dem Start und noch einmal, wenn alles geladen ist
            var age = Time.realtimeSinceStartup - _raidSince;
            if (age > 2 && Due("zones", _zones.Count == 0 ? 10 : 90)) Try("Zonen", ScanZones);
            if (age > 4 && Due("items", 25)) Try("Quest-Items", ScanQuestItems);
            if (Due("extracts", 2)) { Try("Extracts", ScanExtracts); d["extracts"] = Extracts.Select(e => new Dictionary<string, object> { ["name"] = e.Name, ["x"] = R(e.Pos.x), ["y"] = R(e.Pos.y), ["z"] = R(e.Pos.z), ["open"] = e.Open, ["status"] = e.Status }).ToList(); }
            if (Due("gear", 8)) Try("Ausrüstung", () => d["gear"] = Count(Me.Inventory, EPlayerItems.Equipment));
            if (Due("quests", 3)) Try("Quests", () => Quests(d));
            if (Due("mates", 1)) Try("Mitspieler", ScanMates);
        }

        void Menu(Dictionary<string, object> d)
        {
            if (!Due("profile", 20)) return;
            Try("Profil", () =>
            {
                if (!TarkovApplication.Exist(out var app) || app == null) return;
                var session = app.GetClientBackEndSession();
                var profile = session?.TryCast<IProfileSession>()?.Profile;
                if (profile == null) return;
                d["level"] = profile.Info.Level;
                d["exp"] = profile.Info.Experience;
                d["faction"] = profile.Info.Side == EPlayerSide.Usec ? "USEC" : "BEAR";
                var quests = new Dictionary<string, int>();
                var data = profile.QuestsData;
                for (var i = 0; data != null && i < data.Count; i++) quests[data[i].Id] = (int)data[i].Status;
                d["quests"] = quests;
                Try("Versteck", () =>
                {
                    var areas = new Dictionary<string, int>();
                    foreach (var a in profile.Hideout.Areas) areas[a.Type.ToString()] = a.Level;
                    d["hideout"] = areas;
                    var crafts = new List<object>();
                    var p = profile.Hideout.Production.GetEnumerator();
                    while (p.MoveNext())
                    {
                        var v = p.Current.Value;
                        if (v != null && v.InProgress) crafts.Add(new Dictionary<string, object> { ["id"] = v.RecipeId, ["start"] = v.StartTimestamp, ["time"] = v.ProductionTime, ["progress"] = v.Progress });
                    }
                    d["crafts"] = crafts;
                });
                Try("Händler", () =>
                {
                    var t = new Dictionary<string, int>();
                    var e = profile.TradersInfo.Values.GetEnumerator();
                    while (e.MoveNext()) if (e.Current?.Id != null) t[e.Current.Id] = e.Current.LoyaltyLevel;
                    d["traders"] = t;
                });
                Try("Lager", () =>
                {
                    d["items"] = Count(profile.Inventory, EPlayerItems.Stash | EPlayerItems.Equipment);
                });
            });
        }

        static Dictionary<string, int> Count(Inventory inventory, EPlayerItems where)
        {
            var items = new Il2CppSystem.Collections.Generic.List<Item>();
            inventory.GetPlayerItemsNonAlloc(items, where);
            var have = new Dictionary<string, int>();
            for (var i = 0; i < items.Count; i++)
            {
                var id = items[i]?.StringTemplateId;
                if (id == null) continue;
                have.TryGetValue(id, out var n);
                have[id] = n + items[i].StackObjectsCount;
            }
            return have;
        }

        static float R(float v) => (float)Math.Round(v, 2);

        static void Put(Dictionary<string, List<Vector3>> map, string key, Vector3 p)
        {
            if (string.IsNullOrEmpty(key)) return;
            if (!map.TryGetValue(key, out var l)) map[key] = l = new List<Vector3>();
            if (l.Count < 12 && !l.Any(q => (q - p).sqrMagnitude < 1)) l.Add(p);
        }

        void ScanZones()
        {
            foreach (var o in UnityEngine.Object.FindObjectsOfType(Il2CppType.Of<TriggerWithId>(), true))
            {
                var t = o.TryCast<TriggerWithId>();
                if (t == null) continue;
                var c = t.GetComponent<Collider>();
                Put(_zones, t.Id, c != null && c.enabled ? c.bounds.center : t.transform.position);
            }
        }

        void ScanQuestItems()
        {
            _questItems.Clear();
            foreach (var o in UnityEngine.Object.FindObjectsOfType(Il2CppType.Of<LootItem>(), false))
            {
                var l = o.TryCast<LootItem>();
                if (l?.Item != null && l.Item.QuestItem) Put(_questItems, l.TemplateId, l.transform.position);
            }
        }

        void ScanExtracts()
        {
            var c = World.ExfiltrationController ?? ExfiltrationController.Instance;
            if (c == null) return;
            var list = new List<Extract>();
            void Add(ExfiltrationPoint p)
            {
                if (p == null || p.Settings == null || p.Status is EExfiltrationStatus.NotPresent or EExfiltrationStatus.Hidden || !p.InfiltrationMatch(Me)) return;
                list.Add(new Extract { Name = p.Settings.Name ?? "", Pos = p.transform.position, Status = p.Status.ToString(), Open = p.Status is EExfiltrationStatus.RegularMode or EExfiltrationStatus.Countdown });
            }
            if (Me.Side == EPlayerSide.Savage) { if (c.ScavExfiltrationPoints != null) foreach (var p in c.ScavExfiltrationPoints) Add(p); }
            else if (c.ExfiltrationPoints != null) foreach (var p in c.ExfiltrationPoints) Add(p);
            Extracts.Clear();
            Extracts.AddRange(list);
        }

        void ScanMates()
        {
            Mates.Clear();
            var l = World.AllAlivePlayersList;
            for (var i = 0; l != null && i < l.Count; i++)
            {
                var p = l[i];
                if (p == null || p.IsAI || p.IsYourPlayer || p.ProfileId == Me.ProfileId || p.Profile?.Info == null) continue;
                Mates.Add(new Mate { Name = p.Profile.Nickname, Pos = p.Position });
            }
        }

        void Look()
        {
            LookId = LookName = "";
            var o = Me.InteractableObject;
            var l = o != null ? o.TryCast<LootItem>() : null;
            if (l?.Item == null) return;
            LookId = l.TemplateId ?? "";
            LookName = l.Name ?? "";
        }

        /// Alle Orte einer Bedingung, auch die verschachtelter Zähler.
        void Collect(Condition c, List<Vector3> into, int depth = 0)
        {
            if (c == null || depth > 3) return;
            void Zones(IEnumerable<string> ids) { if (ids != null) foreach (var id in ids) if (id != null && _zones.TryGetValue(id, out var l)) into.AddRange(l); }
            if (c.TryCast<ConditionZone>() is { } z) Zones(z.zoneIds);
            else if (c.TryCast<ConditionInZone>() is { } iz) Zones(iz.zoneIds);
            else if (c.TryCast<ConditionVisitPlace>() is { } v) Zones(new[] { v.target });
            else if (c.TryCast<ConditionLaunchFlare>() is { } f) Zones(new[] { f.zoneID });
            else if (c.TryCast<ConditionFindItem>() is { } it && it.target != null) { foreach (var id in it.target) if (id != null && _questItems.TryGetValue(id, out var l)) into.AddRange(l); }
            else if (c.TryCast<ConditionCounterCreator>() is { } cc && cc.Conditions != null) for (var i = 0; i < cc.Conditions.Count; i++) Collect(cc.Conditions[i], into, depth + 1);
        }

        void Quests(Dictionary<string, object> d)
        {
            var book = Me.QuestController?.ConditionalBook;
            if (book == null) return;
            var status = new Dictionary<string, int>();
            var done = new List<string>();
            var spots = new Dictionary<string, object>();
            var open = new List<Zone>();
            for (var i = 0; i < book.Count; i++)
            {
                var q = book.List[i];
                if (q == null) continue;
                status[q.Id] = (int)q.QuestStatus;
                if (q.QuestStatus != EQuestStatus.Started || q.Conditions == null || !q.Conditions.ContainsKey(EQuestStatus.AvailableForFinish)) continue;
                var list = q.Conditions[EQuestStatus.AvailableForFinish];
                for (var k = 0; k < list.Count; k++)
                {
                    var c = list[k];
                    var id = c.id.ToString();
                    if (q.IsConditionDone(c)) { done.Add(id); continue; }
                    var at = new List<Vector3>();
                    Collect(c, at);
                    if (at.Count == 0) continue;
                    spots[id] = at.Take(12).Select(p => new[] { R(p.x), R(p.y), R(p.z) }).ToList();
                    open.Add(new Zone { Quest = q.Name ?? "", Text = c.FormattedDescription ?? "", Pos = at.OrderBy(p => (p - Pos).sqrMagnitude).First() });
                }
            }
            Zones.Clear();
            Zones.AddRange(open);
            d["quests"] = status;
            d["done"] = done;
            d["spots"] = spots;
        }
    }
}
