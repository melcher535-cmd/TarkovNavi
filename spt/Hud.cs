// Kompass: frei verschiebbar, als Band oder als Pfeil.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace TarkovNavi
{
    /// Unity-Hülle: nur das Nötigste, damit in die Spiel-Laufzeit keine eigenen Typen wandern.
    public class Hud : MonoBehaviour
    {
        public Hud(IntPtr ptr) : base(ptr) { }
        void Awake() => useGUILayout = false;
        void Update() => Compass.One.Frame();
        void OnGUI() => Compass.One.Paint();
    }

    internal class Compass
    {
        public static readonly Compass One = new();
        readonly Reader _r = new();
        float _next, _yaw;
        bool _edit, _drag, _exit;
        Texture2D _bar, _dot, _arrow, _pix;
        GUIStyle _big, _mid, _small;
        int _failed;

        static readonly Color Blue = new(0.04f, 0.52f, 1f), Green = new(0.19f, 0.82f, 0.35f), Purple = new(0.75f, 0.35f, 0.95f), Orange = new(1f, 0.62f, 0.04f), Red = new(1f, 0.27f, 0.23f);

        struct Mark { public string Text, Nr; public Vector3 Pos; public bool HasY, Main; public Color Color; public float Dist, Turn; public int Shape; }

        public void Frame()
        {
            if (Input.GetKeyDown(Plugin.KeyToggle.Value)) Plugin.Show.Value = !Plugin.Show.Value;
            if (Input.GetKeyDown(Plugin.KeyExit.Value)) _exit = !_exit;
            if (Input.GetKeyDown(Plugin.KeyEdit.Value)) { _edit = !_edit; _drag = false; }
            if (_edit) Edit();
            if (Time.realtimeSinceStartup < _next) return;
            _next = Time.realtimeSinceStartup + (_r.InRaid ? 0.2f : 1f);
            _r.Tick();
            if (!_r.InRaid) _exit = false;
        }

        void Edit()
        {
            var step = (Input.GetKey(KeyCode.LeftShift) ? 0.6f : 0.2f) * Time.unscaledDeltaTime;
            float dx = 0, dy = 0;
            if (Input.GetKey(KeyCode.LeftArrow)) dx -= step;
            if (Input.GetKey(KeyCode.RightArrow)) dx += step;
            if (Input.GetKey(KeyCode.UpArrow)) dy -= step;
            if (Input.GetKey(KeyCode.DownArrow)) dy += step;
            if (Input.GetKey(KeyCode.KeypadPlus) || Input.GetKey(KeyCode.Plus) || Input.GetKey(KeyCode.Equals)) Plugin.Size.Value = Mathf.Min(2.5f, Plugin.Size.Value + 0.7f * Time.unscaledDeltaTime);
            if (Input.GetKey(KeyCode.KeypadMinus) || Input.GetKey(KeyCode.Minus)) Plugin.Size.Value = Mathf.Max(0.5f, Plugin.Size.Value - 0.7f * Time.unscaledDeltaTime);
            if (Input.GetKeyDown(KeyCode.PageUp) || Input.GetKeyDown(KeyCode.PageDown)) Plugin.Style.Value = Plugin.Style.Value == HudStyle.Leiste ? HudStyle.Pfeil : HudStyle.Leiste;
            if (Cursor.visible)
            {
                var m = Input.mousePosition;
                var p = new Vector2(m.x, Screen.height - m.y);
                if (Input.GetMouseButtonDown(0) && Box().Contains(p)) _drag = true;
                if (!Input.GetMouseButton(0)) _drag = false;
                if (_drag) { dx += Input.mousePositionDelta.x / Screen.width; dy -= Input.mousePositionDelta.y / Screen.height; }
            }
            if (dx != 0 || dy != 0) { Plugin.X.Value = Mathf.Clamp01(Plugin.X.Value + dx); Plugin.Y.Value = Mathf.Clamp01(Plugin.Y.Value + dy); }
        }

        float Scale => Plugin.Size.Value * Mathf.Max(0.7f, Screen.height / 1080f);
        Vector2 Dim => Plugin.Style.Value == HudStyle.Leiste ? new Vector2(620, 74) : new Vector2(210, 150);

        Rect Box()
        {
            var s = Dim * Scale;
            return new Rect(Plugin.X.Value * (Screen.width - s.x), Plugin.Y.Value * (Screen.height - s.y), s.x, s.y);
        }

        List<Mark> Marks()
        {
            var o = new List<Mark>();
            var app = Link.Reply;
            var exit = _exit || app is { panic: true };
            void Add(string text, string nr, Vector3 p, bool hasY, bool main, Color c, int shape)
            {
                var d = p - _r.Pos;
                o.Add(new Mark { Text = text, Nr = nr, Pos = p, HasY = hasY, Main = main, Color = c, Shape = shape, Dist = new Vector2(d.x, d.z).magnitude, Turn = Mathf.DeltaAngle(_yaw, Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg) });
            }
            var near = _r.Extracts.Where(e => e.Open).OrderBy(e => (e.Pos - _r.Pos).sqrMagnitude).FirstOrDefault() ?? _r.Extracts.OrderBy(e => (e.Pos - _r.Pos).sqrMagnitude).FirstOrDefault();
            string Nice(string n) => app != null && app.names.TryGetValue(n, out var t) ? t : n.Replace("_", " ");
            var goals = app?.goals ?? new List<Goal>();
            if (Plugin.ShowQuests.Value && !exit)
            {
                if (goals.Any(g => g.kind != "ping"))
                    foreach (var g in goals.Where(g => g.kind != "ping")) Add(g.text, g.nr, new Vector3(g.x, g.y ?? 0, g.z), g.y.HasValue, g.main, g.kind == "extract" ? Green : g.kind == "story" ? Purple : Blue, g.kind == "extract" ? 1 : 0);
                else
                {
                    var first = true;   // ohne App oder Route: die nächsten offenen Quest-Orte
                    foreach (var z in _r.Zones.OrderBy(z => (z.Pos - _r.Pos).sqrMagnitude).Take(6)) { Add(z.Quest.Length > 0 ? z.Quest : z.Text, "", z.Pos, true, first, Blue, 0); first = false; }
                }
            }
            foreach (var g in goals.Where(g => g.kind == "ping")) Add(g.text, "!", new Vector3(g.x, 0, g.z), false, false, ColorUtility.TryParseHtmlString(g.color, out var c) ? c : Red, 2);
            if (near != null && (exit || Plugin.ShowExtract.Value && !o.Any(m => m.Shape == 1))) Add(Nice(near.Name) + (near.Open ? "" : " (Bedingung offen)"), "", near.Pos, true, exit || !o.Any(m => m.Main), exit ? Red : Green, 1);
            if (Plugin.ShowMates.Value) foreach (var m in _r.Mates) Add(m.Name, "", m.Pos, true, false, Orange, 3);
            return o;
        }

        public void Paint()
        {
            if (Event.current.type != EventType.Repaint || _failed > 5 || (!_r.InRaid && !_edit) || (!Plugin.Show.Value && !_edit)) return;
            try { Draw(); }
            catch (Exception e) { if (_failed++ == 0) Plugin.Out.LogWarning("Anzeige: " + e); }
        }

        void Draw()
        {
            if (_bar == null) Make();
            if (_r.InRaid && _r.Me != null) { _yaw = _r.Me.Rotation.x; _r.Pos = _r.Me.Position; }   // jedes Bild frisch, sonst ruckelt das Band
            var old = GUI.color;
            var box = Box();
            var s = Scale;
            var a = Plugin.Alpha.Value;
            _big.fontSize = Mathf.RoundToInt(22 * s); _mid.fontSize = Mathf.RoundToInt(14 * s); _small.fontSize = Mathf.RoundToInt(12 * s);
            var marks = Marks();
            if (marks.Count == 0 && _edit) marks.Add(new Mark { Text = "Beispielziel", Nr = "1", Main = true, Color = Blue, Dist = 124, Turn = 25 });
            if (Plugin.Style.Value == HudStyle.Leiste) Band(box, s, a, marks); else Arrow(box, s, a, marks);
            if (Plugin.ShowLook.Value && _r.LookId.Length > 0 && Link.Reply is { } rep && rep.lookId == _r.LookId && rep.look.Length > 0)
                Text(new Rect(Screen.width / 2f - 300 * s, Screen.height * 0.58f, 600 * s, 26 * s), rep.look, _mid, rep.keep ? Orange : Green, a);
            if (_edit)
            {
                Fill(new Rect(box.x - 3, box.y - 3, box.width + 6, 2), Orange, 1); Fill(new Rect(box.x - 3, box.yMax + 1, box.width + 6, 2), Orange, 1);
                Fill(new Rect(box.x - 3, box.y - 3, 2, box.height + 6), Orange, 1); Fill(new Rect(box.xMax + 1, box.y - 3, 2, box.height + 6), Orange, 1);
                var y = box.yMax + 34 * s > Screen.height - 30 * s ? box.y - 56 * s : box.yMax + 26 * s;
                Text(new Rect(box.center.x - 400 * s, y, 800 * s, 24 * s), "Pfeiltasten oder Maus: verschieben · +/− Größe · Bild auf/ab: Stil · " + Plugin.KeyEdit.Value + ": fertig", _small, Orange, 1);
            }
            GUI.color = old;
        }

        void Band(Rect b, float s, float a, List<Mark> marks)
        {
            var bar = new Rect(b.x, b.y, b.width, 34 * s);
            Tex(bar, _bar, Color.white, a * 0.75f);
            var fov = Plugin.Fov.Value;
            var north = _r.North;
            float At(float turn) => bar.center.x + turn / (fov / 2) * (bar.width / 2 - 14 * s);
            for (var deg = 0; deg < 360; deg += 15)
            {
                var t = Mathf.DeltaAngle(_yaw, deg + north);
                if (Mathf.Abs(t) > fov / 2) continue;
                var fade = a * Mathf.Clamp01((1 - Mathf.Abs(t) / (fov / 2)) * 4);
                if (deg % 45 == 0) Text(new Rect(At(t) - 25 * s, bar.y, 50 * s, bar.height), new[] { "N", "NO", "O", "SO", "S", "SW", "W", "NW" }[deg / 45], deg % 90 == 0 ? _mid : _small, deg == 0 ? Orange : Color.white, fade);
                else Fill(new Rect(At(t) - 0.75f * s, bar.center.y - 4 * s, 1.5f * s, 8 * s), Color.white, fade * 0.5f);
            }
            Fill(new Rect(bar.center.x - s, bar.y - 3 * s, 2 * s, bar.height + 6 * s), Orange, a);
            foreach (var m in marks.OrderBy(m => m.Main))
            {
                var x = At(Mathf.Clamp(m.Turn, -fov / 2, fov / 2));
                var r = (m.Main ? 11 : 7) * s;
                Shape(new Rect(x - r, bar.yMax - r * 0.9f, 2 * r, 2 * r), m, a * (m.Main ? 1 : 0.85f));
                if (m.Nr.Length > 0 && m.Main) Text(new Rect(x - 20 * s, bar.yMax - r * 0.9f, 40 * s, 2 * r), m.Nr, _small, Color.white, a);
                if (!m.Main) Text(new Rect(x - 40 * s, bar.yMax + 12 * s, 80 * s, 16 * s), Metres(m), _small, m.Color, a * 0.9f);
            }
            Caption(new Rect(b.x, bar.yMax + 16 * s, b.width, 24 * s), marks, a, true);
        }

        void Arrow(Rect b, float s, float a, List<Mark> marks)
        {
            var main = marks.FirstOrDefault(m => m.Main);
            if (main.Text == null) return;
            var c = new Vector2(b.center.x, b.y + 46 * s);
            Tex(new Rect(c.x - 46 * s, c.y - 46 * s, 92 * s, 92 * s), _dot, new Color(0.08f, 0.08f, 0.09f), a * 0.7f);
            foreach (var m in marks.Where(m => !m.Main)) { var q = m.Turn * Mathf.Deg2Rad; Shape(new Rect(c.x + Mathf.Sin(q) * 44 * s - 5 * s, c.y - Mathf.Cos(q) * 44 * s - 5 * s, 10 * s, 10 * s), m, a); }
            var keep = GUI.matrix;
            GUIUtility.RotateAroundPivot(main.Turn, c);
            Tex(new Rect(c.x - 26 * s, c.y - 30 * s, 52 * s, 56 * s), _arrow, main.Color, a);
            GUI.matrix = keep;
            Caption(new Rect(b.x - 80 * s, c.y + 48 * s, b.width + 160 * s, 24 * s), marks, a, false);
        }

        void Caption(Rect r, List<Mark> marks, float a, bool line)
        {
            var m = marks.FirstOrDefault(m => m.Main);
            if (m.Text == null) return;
            var text = m.Text.Length > 58 ? m.Text.Substring(0, 56) + "…" : m.Text;
            if (line) Text(r, Plugin.ShowText.Value ? $"{Metres(m)}  ·  {text}" : Metres(m), _mid, Color.white, a);
            else { Text(r, Metres(m), _big, Color.white, a); if (Plugin.ShowText.Value) Text(new Rect(r.x, r.yMax, r.width, 20 * Scale), text, _small, Color.white, a); }
        }

        string Metres(Mark m)
        {
            var dy = m.HasY ? m.Pos.y - _r.Pos.y : 0;
            return (m.Dist >= 1000 ? (m.Dist / 1000).ToString("0.0") + " km" : Mathf.RoundToInt(m.Dist) + " m") + (dy > 2.5f ? " ▲" : dy < -2.5f ? " ▼" : "");
        }

        void Shape(Rect r, Mark m, float a)
        {
            Tex(new Rect(r.x - 1.5f, r.y - 1.5f, r.width + 3, r.height + 3), m.Shape == 1 ? _pix : _dot, Color.white, a);
            Tex(r, m.Shape == 1 ? _pix : _dot, m.Color, a);
        }

        static void Tex(Rect r, Texture2D t, Color c, float a) { c.a = a; GUI.color = c; GUI.DrawTexture(r, t); }
        void Fill(Rect r, Color c, float a) => Tex(r, _pix, c, a);

        void Text(Rect r, string s, GUIStyle st, Color c, float a)
        {
            GUI.color = new Color(0, 0, 0, a * 0.8f);
            GUI.Label(new Rect(r.x + 1.2f, r.y + 1.2f, r.width, r.height), s, st);
            c.a = a;
            GUI.color = c;
            GUI.Label(r, s, st);
        }

        static Texture2D Pixels(int w, int h, Func<float, float, float> alpha)
        {
            var t = new Texture2D(w, h, TextureFormat.RGBA32, false) { hideFlags = HideFlags.HideAndDontSave, wrapMode = TextureWrapMode.Clamp };
            for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) t.SetPixel(x, y, new Color(1, 1, 1, Mathf.Clamp01(alpha(x + 0.5f, y + 0.5f))));
            t.Apply(false, false);
            return t;
        }

        void Make()
        {
            _pix = Pixels(2, 2, (_, _) => 1);
            _dot = Pixels(64, 64, (x, y) => 31.5f - Mathf.Sqrt((x - 32) * (x - 32) + (y - 32) * (y - 32)));
            // Pfeilspitze wie das Navigationssymbol der App (Textur-Ursprung ist unten)
            _arrow = Pixels(64, 64, (x, y) => { var u = Mathf.Abs(x - 32); var top = (62 - y) * 0.46f - u; var notch = y - (4 + (30 - u) * 0.42f); return Mathf.Min(top, notch); });
            var bar = new Texture2D(256, 1, TextureFormat.RGBA32, false) { hideFlags = HideFlags.HideAndDontSave, wrapMode = TextureWrapMode.Clamp };
            for (var x = 0; x < 256; x++) bar.SetPixel(x, 0, new Color(0.08f, 0.08f, 0.09f, Mathf.SmoothStep(0, 1, Mathf.Min(x, 255 - x) / 60f)));
            bar.Apply(false, false);
            _bar = bar;
            GUIStyle S(FontStyle f) { var g = new GUIStyle(GUI.skin.label) { alignment = TextAnchor.MiddleCenter, fontStyle = f, wordWrap = false, clipping = TextClipping.Overflow, richText = false }; g.normal.textColor = Color.white; return g; }
            _big = S(FontStyle.Bold); _mid = S(FontStyle.Bold); _small = S(FontStyle.Normal);
        }
    }
}
