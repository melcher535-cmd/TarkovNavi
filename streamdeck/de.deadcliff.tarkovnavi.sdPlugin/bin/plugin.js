// Tarkov Navi für Stream Deck. Keine Abhängigkeiten; spricht nur mit Stream Deck und der App auf diesem PC.
"use strict";
const API = "http://127.0.0.1:47811";
const args = Object.fromEntries(process.argv.slice(2).reduce((a, v, i, l) => (i % 2 ? a : [...a, [v.replace(/^-+/, ""), l[i + 1]]]), []));
const ws = new WebSocket(`ws://127.0.0.1:${args.port}`);
const keys = new Map(); // context -> Aktion
const shown = new Map(); // context -> zuletzt gesendetes Bild
let state = null, timer = null;

const send = o => ws.readyState === 1 && ws.send(JSON.stringify(o));
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const C = { blue: "#0a84ff", green: "#30d158", purple: "#bf5af2", red: "#ff453a", orange: "#ff9f0a", gray: "#3a3a3e", dim: "#8e8e93" };

function face(bg, big, small = "", top = "", size = 0) {
  const fs = size || (String(big).length > 5 ? 32 : String(big).length > 3 ? 40 : 54);
  return `<svg xmlns="http://www.w3.org/2000/svg" width="144" height="144"><rect width="144" height="144" rx="22" fill="${bg}"/>` +
    `<g fill="#fff" text-anchor="middle" font-family="Inter,Segoe UI,Arial" font-weight="700">` +
    `<text x="72" y="34" font-size="17" opacity=".8">${esc(top)}</text><text x="72" y="${76 + fs * 0.32}" font-size="${fs}">${esc(big)}</text>` +
    `<text x="72" y="126" font-size="18" opacity=".9">${esc(small)}</text></g></svg>`;
}
function draw(kind) {
  const s = state;
  if (!s) return face("#1c1c1e", "–", "App starten", "Navi", 40);
  const r = s.raid || {}, on = r.index != null, de = s.lang !== "en", steps = s.route?.steps || [];
  switch (kind) {
    case "raid": return s.clock ? face(s.low ? C.red : "#1f3350", s.clock, on ? `${r.index}/${r.count}` : "", "RAID") : face(steps.length ? C.green : C.gray, "▶", de ? "Raid starten" : "Start raid", "", 50);
    case "next":
      if (!on) return face(C.gray, steps.length || "–", de ? "Stopps" : "stops", "");
      if (r.kind === "done") return face(C.green, "✓", de ? "Alles fertig" : "All done");
      return face(r.kind === "extract" ? C.green : r.kind === "story" ? C.purple : C.blue, r.nr || "⇥", r.live || `${r.dist} m`, r.kind === "extract" ? "EXTRACT" : de ? "NÄCHSTER" : "NEXT");
    case "back": return face(C.gray, "‹", de ? "Zurück" : "Back", "", 70);
    case "replan": return face(s.live ? C.blue : C.gray, "↻", de ? "Ab hier" : "From here", "", 60);
    case "floorup": case "floordown": {
      const f = s.floors || [], i = f.findIndex(x => x.index === s.floor), n = f[i + (kind === "floorup" ? -1 : 1)];
      return face(n ? "#33244a" : C.gray, kind === "floorup" ? "▲" : "▼", (n?.name || "–").slice(0, 14), "", 48);
    }
    case "voice": return face(s.voice ? C.orange : C.gray, s.voice ? "AN" : "AUS", de ? "Ansagen" : "Voice", "", 44);
    case "exit": return s.panic ? face(C.red, r.live || `${r.dist || 0} m`, (r.text || "").slice(0, 14), "RAUS", 36) : face(s.map ? "#5a1f1c" : C.gray, "⇥", de ? "Notausgang" : "Exit", "", 60);
    case "clock": return face("#1c1c1e", s.times?.[0] || "–", s.times?.[1] || "", "TARKOV", 38);
  }
  return face(C.gray, "?");
}
function render() {
  for (const [context, kind] of keys) {
    const svg = draw(kind);
    if (shown.get(context) === svg) continue;
    shown.set(context, svg);
    send({ event: "setImage", context, payload: { image: "data:image/svg+xml;charset=utf8," + encodeURIComponent(svg), target: 0 } });
  }
}
async function poll() {
  try {
    const r = await fetch(`${API}/state`, { signal: AbortSignal.timeout(1500) });
    state = r.ok ? await r.json() : null;
  } catch { state = null; }
  render();
}
function schedule() { // nur abfragen, solange Tasten sichtbar sind
  clearTimeout(timer);
  if (keys.size) poll().finally(() => { timer = setTimeout(schedule, state ? 1000 : 4000); });
}
const COMMAND = { raid: "raid", next: "next", back: "back", replan: "replan", floorup: "floorUp", floordown: "floorDown", voice: "voice", exit: "exit" };
async function press(context, kind) {
  if (!COMMAND[kind]) return;
  try {
    const name = kind === "next" && state?.raid?.index == null ? "raid" : COMMAND[kind];
    const r = await fetch(`${API}/cmd/${name}`, { method: "POST", signal: AbortSignal.timeout(1500) });
    if (!r.ok) throw new Error(r.status);
    setTimeout(schedule, 150);
  } catch { send({ event: "showAlert", context }); }
}
ws.addEventListener("open", () => send({ event: args.registerEvent, uuid: args.pluginUUID }));
ws.addEventListener("close", () => process.exit(0));
ws.addEventListener("message", ({ data }) => {
  const m = JSON.parse(data), kind = m.action?.split(".").pop();
  if (m.event === "willAppear") { keys.set(m.context, kind); shown.delete(m.context); schedule(); }
  else if (m.event === "willDisappear") { keys.delete(m.context); shown.delete(m.context); }
  else if (m.event === "keyDown") press(m.context, kind);
});
