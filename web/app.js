"use strict";
const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const FOV = Math.PI / 3; // half-angle of the fan
const PULSE_MS = 1100;

const store = {
  get(key, fallback) { try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* storage blocked */ } },
};

let state = null; // latest message from the tracker
let stateAt = 0;
let socket = null;
let retryTimer = 0;
let demo = params.has("demo");
let formDirty = false;

// ---------- connection ----------

function connect() {
  clearTimeout(retryTimer);
  if (socket) { socket.onclose = socket.onmessage = null; socket.close(); socket = null; }
  if (demo) return;
  const host = $("host").value.trim();
  const ws = new WebSocket(`ws://${host.includes(":") ? host : host + ":81"}/`);
  socket = ws;
  // .local lookups can hang, so give up and retry.
  const timeout = setTimeout(() => ws.close(), 6000);
  ws.onopen = () => clearTimeout(timeout);
  ws.onmessage = (e) => { try { receive(JSON.parse(e.data)); } catch (err) { console.error(err); } };
  ws.onclose = () => { clearTimeout(timeout); retryTimer = setTimeout(connect, 2000); };
}

function receive(message) {
  state = message;
  stateAt = performance.now();
  if (!formDirty) fillConfig();
  if (!$("panel").hidden) drawSensors();
}

const live = () => state && performance.now() - stateAt < 1500;

// ---------- demo ----------

function demoTick() {
  if (!demo) return;
  const t = performance.now() / 1000;
  const r = 330 + 190 * Math.sin(t * 0.23), a = 0.7 * Math.sin(t * 0.41);
  const targets = [{ id: 1, x: r * Math.sin(a), y: r * Math.cos(a), err: r * 0.1, moving: true }];
  if (t % 30 > 18) targets.push({ id: 2, x: -150, y: 420, err: 45, moving: false });
  // Shows what a single LD2450 would report.
  receive({ fw: "demo", rssi: -50,
    config: { sensor: 2, mode: 0, baseline: 10, splay: 30, gain: 1.5, trim: 0, turnLimit: 60, swap: false, screen: 1, flip: false, range: 6, sound: 0, volume: 50, vibration: 100 },
    imu: { enabled: true, ready: true, swinging: false, rate: 0 },
    sensors: [{ ok: true, eng: false, state: 1, move: Math.round(r), still: 0 }], targets });
}
setInterval(demoTick, 100);

// ---------- settings ----------

// The layout settings only apply to a pair of boards.
function showPairSettings() {
  $("pairOnly").hidden = $("config").elements.sensor.value === "2";
}

function fillConfig() {
  for (const el of $("config").elements) {
    if (!el.name || !(el.name in state.config)) continue;
    const v = state.config[el.name];
    if (el.type === "checkbox") el.checked = v;
    else if (document.activeElement !== el) el.value = typeof v === "number" ? +v.toFixed(2) : v;
  }
  showPairSettings();
}

function drawSensors() {
  $("sensors").innerHTML = state.sensors.map((s, i) => {
    const name = state.config.sensor === 2 ? "LD2450" : i ? "Right board" : "Left board";
    if (!s.ok) return `<div class="sensor offline">${name}: no data. Check power and swap TX/RX.</div>`;
    const gates = s.mg ?? [];
    const bars = gates.map((v, g) => `<i style="height:${+v}%"></i><i class="still" style="height:${+s.sg[g]}%"></i>`).join("");
    const what = s.state & 1 ? `moving at ${(s.move / 100).toFixed(1)} m`
      : s.state & 2 ? `still at ${(s.still / 100).toFixed(1)} m` : "clear";
    return `<div class="sensor">${name}: ${what}${gates.length ? `<div class="bars">${bars}</div>` : state.config.sensor === 2 ? "" : `<br>Signal strength: ${Math.round(s.energy)}`}</div>`;
  }).join("");
  const imu = state.imu;
  $("imu").textContent = "Motion sensor (MPU6050): " + (!imu?.enabled ? "disabled, not connected"
    : !imu.ready ? "calibrating, rest the tracker on a table for 2 seconds" : `on, turning at ${imu.rate}°/s`);
  $("info").textContent = `${state.sensors.some((s) => s.mg) ? "Bars run near to far: bright is moving, dark is still. " : ""}Firmware ${state.fw}${state.board ? ` on ${state.board}` : ""}, WiFi ${state.rssi} dBm.`;
}

$("config").oninput = () => { formDirty = true; showPairSettings(); };
$("config").onsubmit = (e) => {
  e.preventDefault();
  if (socket?.readyState !== WebSocket.OPEN) return;
  const config = {};
  for (const el of e.target.elements)
    if (el.name) config[el.name] = el.type === "checkbox" ? el.checked : Number(el.value);
  socket.send(JSON.stringify({ config }));
  // Let the tracker apply it before showing its values again.
  setTimeout(() => { formDirty = false; }, 500);
};
$("connect").onsubmit = (e) => { e.preventDefault(); store.set("host", $("host").value.trim()); setDemo(false); };
$("toggle").onclick = () => {
  $("panel").hidden = !$("panel").hidden;
  $("toggle").setAttribute("aria-expanded", String(!$("panel").hidden));
  if (!$("panel").hidden && state) drawSensors();
};
function setDemo(on) {
  demo = on;
  state = null;
  formDirty = false;
  $("demo").textContent = on ? "Demo on" : "Demo off";
  $("demo").setAttribute("aria-pressed", String(on));
  connect();
}
$("demo").onclick = () => setDemo(!demo);
$("maxRange").onchange = () => store.set("maxRange", $("maxRange").value);
$("movingOnly").onchange = () => store.set("movingOnly", $("movingOnly").checked ? "1" : "");

// ---------- sound ----------

let audio = null, soundOn = false;
$("sound").onclick = () => {
  audio ??= new AudioContext();
  audio.resume();
  soundOn = !soundOn;
  $("sound").textContent = soundOn ? "Sound on" : "Sound off";
  $("sound").setAttribute("aria-pressed", String(soundOn));
};
function tone(freq, length, volume, type) {
  const osc = audio.createOscillator(), gain = audio.createGain(), t = audio.currentTime;
  osc.type = type;
  osc.frequency.setValueAtTime(freq, t);
  gain.gain.setValueAtTime(volume, t);
  gain.gain.exponentialRampToValueAtTime(0.0001, t + length);
  osc.connect(gain).connect(audio.destination);
  osc.start(t);
  osc.stop(t + length);
}
// A dull tick every pulse, plus a ping that rises as the target gets closer.
function pulseSound(nearest) {
  if (!soundOn) return;
  tone(110, 0.05, 0.15, "square");
  if (nearest != null) tone(600 + 1100 * Math.max(0, 1 - nearest / 6), 0.22, 0.2, "sine");
}

// ---------- display ----------

const canvas = $("radar"), g = canvas.getContext("2d");
let pulseStart = 0;

const distance = (t) => Math.hypot(t.x, t.y) / 100;
const visibleTargets = () => live()
  ? state.targets.filter((t) => t.moving || !$("movingOnly").checked) : [];

function updateReadout(targets) {
  const nearest = targets.length ? Math.min(...targets.map(distance)) : null;
  $("range").textContent = nearest == null ? "--.-" : nearest.toFixed(1).padStart(4, "0");
  let text, bad = false;
  if (!live()) [text, bad] = demo ? ["Starting demo", false] : [`Searching for ${$("host").value}`, true];
  else if (state.sensors.some((s) => !s.ok)) {
    const off = state.sensors.map((s, i) => (s.ok ? "" : i ? "right" : "left")).filter(Boolean);
    [text, bad] = [state.config.sensor === 2 ? "No data: LD2450" : `No data: ${off.join(" and ")} board`, true];
  } else if (state.imu?.swinging) text = "Hold steady";
  else if (!targets.length) text = "Clear";
  else text = targets.length > 1 ? `${targets.length} contacts` : targets[0].moving ? "Movement" : "Contact, still";
  if ($("message").textContent !== text) $("message").textContent = text;
  $("message").classList.toggle("bad", bad);
  $("save").disabled = demo || !live();
  return nearest;
}

function draw(now) {
  requestAnimationFrame(draw);
  const ratio = devicePixelRatio || 1;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) {
    canvas.width = Math.round(w * ratio);
    canvas.height = Math.round(h * ratio);
  }
  g.setTransform(ratio, 0, 0, ratio, 0, 0);
  g.clearRect(0, 0, w, h);

  const max = Number($("maxRange").value);
  const radius = Math.min(h * 0.88, (w / 2 - 10) / Math.sin(FOV));
  const cx = w / 2, cy = h * 0.95, up = -Math.PI / 2;
  const targets = visibleTargets();
  const nearest = updateReadout(targets);

  if (now - pulseStart > PULSE_MS) { pulseStart = now; pulseSound(nearest); }
  const phase = Math.min(1, (now - pulseStart) / PULSE_MS);

  // grid
  g.lineWidth = 1;
  g.strokeStyle = "#1f6b47";
  g.fillStyle = "#5fbf8b";
  g.font = "12px ui-monospace, Menlo, monospace";
  for (let m = max / 4; m <= max; m += max / 4) {
    const r = (m / max) * radius;
    g.beginPath(); g.arc(cx, cy, r, up - FOV, up + FOV); g.stroke();
    g.fillText(m + " m", cx + 4, cy - r + 14);
  }
  for (let a = -60; a <= 60; a += 15) {
    const t = up + (a * Math.PI) / 180;
    g.beginPath();
    g.moveTo(cx + 0.08 * radius * Math.cos(t), cy + 0.08 * radius * Math.sin(t));
    g.lineTo(cx + radius * Math.cos(t), cy + radius * Math.sin(t));
    g.stroke();
  }

  g.save();
  g.beginPath(); g.moveTo(cx, cy); g.arc(cx, cy, radius, up - FOV, up + FOV); g.closePath(); g.clip();

  // expanding pulse
  const pr = Math.max(1, phase * radius);
  const grad = g.createRadialGradient(cx, cy, pr * 0.75, cx, cy, pr);
  grad.addColorStop(0, "rgba(125,255,176,0)");
  grad.addColorStop(1, `rgba(125,255,176,${0.35 * (1 - phase)})`);
  g.fillStyle = grad;
  g.beginPath(); g.arc(cx, cy, pr, 0, Math.PI * 2); g.fill();

  // Targets are drawn as arcs: range is fairly good, bearing is approximate.
  for (const t of targets) {
    const d = distance(t);
    if (d > max) continue;
    const r = (d / max) * radius, a = up + Math.atan2(t.x, t.y);
    const spread = Math.min(0.6, Math.atan2(t.err / 100, Math.max(d, 0.1)));
    // flares as the pulse passes, then fades
    const since = (phase - d / max + 1) % 1;
    const glow = 0.45 + 0.55 * Math.exp(-3 * since);
    g.lineCap = "round";
    for (const [k, width, alpha] of [[1, 20, 0.12], [0.6, 16, 0.25], [0.25, 13, 0.6]]) {
      g.strokeStyle = t.moving ? `rgba(190,255,215,${alpha * glow})` : `rgba(80,190,130,${alpha * glow})`;
      g.lineWidth = width;
      g.beginPath(); g.arc(cx, cy, r, a - spread * k, a + spread * k); g.stroke();
    }
    g.fillStyle = t.moving ? `rgba(240,255,246,${glow})` : `rgba(125,220,165,${glow})`;
    g.beginPath(); g.arc(cx + r * Math.cos(a), cy + r * Math.sin(a), 7, 0, Math.PI * 2); g.fill();
  }
  g.restore();
}

$("host").value = params.get("host") || store.get("host", "motion-tracker.local");
$("maxRange").value = store.get("maxRange", "6");
$("movingOnly").checked = store.get("movingOnly", "") === "1";
setDemo(demo);
requestAnimationFrame(draw);
