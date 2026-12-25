// Austausch mit der App über 127.0.0.1. Läuft in einem eigenen Thread und fasst nie Spielobjekte an.
using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;

namespace TarkovNavi
{
    public class Goal
    {
        public string kind { get; set; } = "";   // quest | story | extract | ping
        public string text { get; set; } = "";
        public string nr { get; set; } = "";
        public bool main { get; set; }           // aktuelles Ziel
        public float x { get; set; }
        public float? y { get; set; }
        public float z { get; set; }
        public string color { get; set; } = "";
    }

    public class Reply
    {
        public List<Goal> goals { get; set; } = new();
        public string look { get; set; } = "";      // Bewertung des angesehenen Items
        public bool keep { get; set; }
        public string lookId { get; set; } = "";
        public bool panic { get; set; }
        public Dictionary<string, string> names { get; set; } = new();   // interner Extract-Name -> Klartext
    }

    internal static class Link
    {
        static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(2) };
        static Dictionary<string, object> _next;
        static readonly AutoResetEvent Wake = new(false);
        static volatile Reply _reply;
        static volatile bool _stop;
        static long _lastOk;
        static string _url;

        public static Reply Reply => Environment.TickCount64 - Interlocked.Read(ref _lastOk) < 5000 ? _reply : null;

        public static void Start(int port)
        {
            _url = $"http://127.0.0.1:{port}/game";
            new Thread(Loop) { IsBackground = true, Name = "TarkovNavi" }.Start();
        }

        public static void Stop() { _stop = true; Wake.Set(); }

        /// Nur reine .NET-Werte übergeben. Dauerhafte Angaben gehen erst verloren, wenn die App sie bestätigt hat.
        public static void Post(Dictionary<string, object> d)
        {
            lock (Wake)
            {
                if (_next != null) foreach (var p in _next) if (!d.ContainsKey(p.Key)) d[p.Key] = p.Value;
                _next = d;
            }
            Wake.Set();
        }

        static void Loop()
        {
            while (!_stop)
            {
                Wake.WaitOne();
                Dictionary<string, object> d;
                lock (Wake) { d = _next; _next = null; }
                if (d == null) continue;
                try
                {
                    using var body = new StringContent(JsonSerializer.Serialize(d), Encoding.UTF8, "application/json");
                    using var r = Http.PostAsync(_url, body).GetAwaiter().GetResult();
                    r.EnsureSuccessStatusCode();
                    _reply = JsonSerializer.Deserialize<Reply>(r.Content.ReadAsStringAsync().GetAwaiter().GetResult());
                    Interlocked.Exchange(ref _lastOk, Environment.TickCount64);
                }
                catch (Exception)   // App läuft nicht: Angaben aufheben und es ruhiger weiter versuchen
                {
                    lock (Wake)
                    {
                        if (_next == null) _next = d;
                        else foreach (var p in d) _next.TryAdd(p.Key, p.Value);
                    }
                    Thread.Sleep(1500);
                }
            }
        }
    }
}
