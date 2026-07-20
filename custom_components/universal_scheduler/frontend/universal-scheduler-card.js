/*! Universal Scheduler – Lovelace-Karten (Entity-Card + Overview-Card)
 *  Vanilla Web Components, kein Build nötig.  v0.9.3
 *  Wird von der Integration automatisch als Dashboard-Ressource geladen –
 *  keine manuelle Installation nötig. Kartentypen:
 *    - universal-scheduler-card           (eine Entität)
 *    - universal-scheduler-overview-card  (Übersicht + Urlaub/Anwesenheit)
 */

const WEEKDAYS = [
  ["mon", "Mo"], ["tue", "Di"], ["wed", "Mi"], ["thu", "Do"],
  ["fri", "Fr"], ["sat", "Sa"], ["sun", "So"],
];
const PRESETS = {
  daily: ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
  workday: ["mon", "tue", "wed", "thu", "fri"],
  weekend: ["sat", "sun"],
};
const DAY_FILTERS = [["ignore", "Egal"], ["only", "Nur"], ["never", "Nie"]];
const ASTRO_EVENTS = [
  ["sunrise", "Sonnenaufgang"], ["sunset", "Sonnenuntergang"],
  ["dawn", "Morgendämmerung"], ["dusk", "Abenddämmerung"], ["noon", "Sonnenhöchststand"],
];
const COMPARATORS = [
  ["greater_than", ">"], ["less_than", "<"], ["greater_or_equal", "≥"],
  ["less_or_equal", "≤"], ["equals", "="], ["not_equals", "≠"],
  ["is_on", "ist an"], ["is_off", "ist aus"],
];
const TRIGGERS = [
  ["gate", "Tor (einmal zur Zeit prüfen)"],
  ["window", "Fenster (ab Zeit, bei Erfüllung 1×)"],
  ["continuous", "Nachführung (jede Flanke)"],
];
// Prozent-artige Werte bekommen einen 0–100-Schieber.
const PERCENT_KEYS = new Set(["brightness_pct", "position", "percentage"]);

// Regelwerk: welche Sensoren sind je Zielentität sinnvoll (gleicher Raum)?
const CONDITION_RULES = {
  cover: { classes: ["temperature"], keywords: ["ventil", "valve", "heiz", "kühl", "kuehl", "heat", "cool"] },
  light: { classes: ["illuminance"], keywords: ["lux", "hell", "illum", "bright"] },
  fan: { classes: ["humidity", "carbon_dioxide"], keywords: ["co2", "feucht", "humid"] },
  climate: { classes: ["temperature", "humidity"], keywords: [] },
};
const DEFAULT_RULE = { classes: ["temperature", "humidity", "illuminance"], keywords: [] };
const CONDITION_DOMAINS = ["sensor", "binary_sensor", "number", "input_number"];

const FUNCTIONS = {
  light: [
    { id: "on", label: "Ein", service: "light.turn_on" },
    { id: "off", label: "Aus", service: "light.turn_off" },
    { id: "bri", label: "Helligkeit", service: "light.turn_on", valueKey: "brightness_pct", value: 50 },
  ],
  switch: [
    { id: "on", label: "Ein", service: "switch.turn_on" },
    { id: "off", label: "Aus", service: "switch.turn_off" },
  ],
  input_boolean: [
    { id: "on", label: "Ein", service: "input_boolean.turn_on" },
    { id: "off", label: "Aus", service: "input_boolean.turn_off" },
  ],
  fan: [
    { id: "on", label: "Ein", service: "fan.turn_on" },
    { id: "off", label: "Aus", service: "fan.turn_off" },
    { id: "pct", label: "Stufe", service: "fan.set_percentage", valueKey: "percentage", value: 50 },
  ],
  cover: [
    { id: "open", label: "Öffnen", service: "cover.open_cover" },
    { id: "close", label: "Schließen", service: "cover.close_cover" },
    { id: "pos", label: "Position", service: "cover.set_cover_position", valueKey: "position", value: 0 },
  ],
  climate: [
    { id: "mode", label: "Modus", service: "climate.set_hvac_mode", textKey: "hvac_mode", value: "heat" },
    { id: "temp", label: "Temperatur", service: "climate.set_temperature", valueKey: "temperature", value: 21 },
  ],
  media_player: [
    { id: "on", label: "Ein", service: "media_player.turn_on" },
    { id: "off", label: "Aus", service: "media_player.turn_off" },
    { id: "vol", label: "Lautstärke", service: "media_player.volume_set", valueKey: "volume_level", value: 0.3 },
  ],
  scene: [{ id: "act", label: "Aktivieren", service: "scene.turn_on" }],
  script: [{ id: "act", label: "Ausführen", service: "script.turn_on" }],
  group: [
    { id: "on", label: "Ein", service: "homeassistant.turn_on" },
    { id: "off", label: "Aus", service: "homeassistant.turn_off" },
  ],
};
function functionsFor(domain) {
  const base = FUNCTIONS[domain] || [
    { id: "on", label: "Ein", service: `${domain}.turn_on` },
    { id: "off", label: "Aus", service: `${domain}.turn_off` },
  ];
  return base.concat([{ id: "custom", label: "Benutzerdef.", custom: true }]);
}
function detectFunction(domain, action) {
  for (const f of functionsFor(domain)) {
    if (f.custom) continue;
    if (action.service !== f.service) continue;
    if (f.valueKey) { if (action.data && f.valueKey in action.data) return f.id; continue; }
    if (f.textKey) { if (action.data && f.textKey in action.data) return f.id; continue; }
    return f.id;
  }
  return "custom";
}
function functionLabel(domain, action) {
  const id = detectFunction(domain, action);
  const f = functionsFor(domain).find((x) => x.id === id);
  if (!f || f.custom) return action.service;
  let extra = "";
  if (f.valueKey && action.data && action.data[f.valueKey] != null)
    extra = " " + action.data[f.valueKey] + (PERCENT_KEYS.has(f.valueKey) ? "%" : "");
  if (f.textKey && action.data) extra = " " + action.data[f.textKey];
  return f.label + extra;
}

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function pad2(n) { return String(n).padStart(2, "0"); }
function domainOf(id) { return (id || "").split(".")[0]; }
function friendly(hass, id) {
  const st = hass && hass.states[id];
  return (st && st.attributes && st.attributes.friendly_name) || id;
}
function stateText(hass, id) {
  const st = hass && hass.states[id];
  if (!st) return "—";
  const u = st.attributes && st.attributes.unit_of_measurement;
  return esc(st.state) + (u ? " " + esc(u) : "");
}
function uid() { return "e" + Math.random().toString(36).slice(2, 10); }
function daysToText(days) {
  for (const [k, v] of Object.entries(PRESETS)) {
    if (v.length === (days || []).length && v.every((d) => days.includes(d)))
      return { daily: "Täglich", workday: "Werktags", weekend: "Wochenende" }[k];
  }
  return WEEKDAYS.filter(([k]) => (days || []).includes(k)).map(([, l]) => l).join(" ");
}
function timeToText(s) {
  if (!s) return "";
  if (s.time_mode === "clock") return (s.time || "").slice(0, 5);
  const label = (ASTRO_EVENTS.find(([k]) => k === s.time_mode) || [, s.time_mode])[1];
  const off = s.solar_offset_minutes || 0;
  return label + (off ? ` ${off > 0 ? "+" : ""}${off}m` : "");
}
// Egal = grau, Nur = fett, Nie = durchgestrichen
function flagHtml(label, mode) {
  const style = mode === "only" ? "font-weight:700"
    : mode === "never" ? "text-decoration:line-through;opacity:.6"
    : "opacity:.45";
  return `<span style="${style};margin-right:8px">${label}</span>`;
}
function hmToMin(hm) { const [h, m] = (hm || "0:0").split(":").map(Number); return h * 60 + m; }
function areaIdOf(hass, id) {
  const ent = hass.entities && hass.entities[id];
  if (ent && ent.area_id) return ent.area_id;
  const dev = ent && ent.device_id && hass.devices ? hass.devices[ent.device_id] : null;
  return (dev && dev.area_id) || null;
}
function areaName(hass, areaId) {
  const a = areaId && hass.areas ? hass.areas[areaId] : null;
  return (a && a.name) || "";
}
function dedupe(list) {
  const seen = new Set(), out = [];
  for (const it of list) { if (!it.entity_id || seen.has(it.entity_id)) continue; seen.add(it.entity_id); out.push(it); }
  return out;
}
// Gespeicherten Wert (Datum oder Datum+Uhrzeit) -> Wert für <input datetime-local>.
function toLocalInput(v) {
  if (!v) return "";
  if (/^\d{4}-\d{2}-\d{2}$/.test(v)) return v + "T00:00";
  return String(v).replace(" ", "T").slice(0, 16);
}
// Datum+Uhrzeit hübsch anzeigen (TT.MM.JJJJ HH:MM).
function fmtDateTime(v) {
  const s = toLocalInput(v);
  if (!s) return "—";
  const [d, t] = s.split("T");
  const [y, mo, da] = d.split("-");
  return `${da}.${mo}.${y} ${t || "00:00"}`;
}
function candidateOptions(cands, selected) {
  if (!cands.length) return `<option value="">(keine passende Entität)</option>`;
  return `<option value="">– wählen –</option>` + cands.map((p) =>
    `<option value="${esc(p.entity_id)}" ${selected === p.entity_id ? "selected" : ""}>${esc(p.label || p.entity_id)}${p.area ? " (" + esc(p.area) + ")" : ""}</option>`).join("");
}

const STYLE = `
  ha-card { padding: 12px 16px 16px; }
  .us-head { display:flex; align-items:center; gap:10px; margin-bottom:6px; }
  .us-title { font-size:1.2em; font-weight:700; flex:1; }
  .us-ent { display:flex; align-items:center; gap:8px; margin:2px 0 10px; }
  .us-ent ha-icon { --mdc-icon-size:22px; color:var(--state-icon-color,#f0c040); }
  .us-ent .nm { font-weight:600; } .us-ent .st { color:var(--secondary-text-color); }
  .us-row { border:1px solid var(--divider-color); border-radius:10px; padding:8px 10px; margin:6px 0; }
  .us-row-top { display:flex; align-items:center; gap:8px; }
  .us-fn { font-weight:700; flex:1; }
  .us-sub { color:var(--secondary-text-color); font-size:.9em; }
  .us-btn { cursor:pointer; border:none; border-radius:8px; padding:6px 10px; font-size:.9em; background:var(--primary-color); color:var(--text-primary-color); }
  .us-btn.secondary { background:var(--secondary-background-color); color:var(--primary-text-color); }
  .us-btn.danger { background:var(--error-color,#c1352b); color:#fff; }
  .us-icon { cursor:pointer; color:var(--secondary-text-color); background:none; border:none; font-size:1.05em; padding:4px; }
  .us-sec { margin-top:12px; } .us-sec > .lbl { font-weight:600; margin-bottom:4px; }
  .us-days { display:flex; flex-wrap:wrap; gap:4px; }
  .us-daytile { cursor:pointer; user-select:none; min-width:34px; text-align:center; padding:6px 4px; border:1px solid var(--divider-color); border-radius:8px; font-size:.9em; }
  .us-daytile.on { background:var(--primary-color); color:var(--text-primary-color); border-color:var(--primary-color); }
  .us-quick { display:flex; gap:6px; margin-top:6px; }
  .us-time input { width:56px; text-align:center; font-size:1.1em; padding:6px 4px; }
  .us-num { width:70px; }
  .matrix { display:grid; grid-template-columns:1fr auto auto auto; gap:4px 14px; align-items:center; margin-top:6px; }
  .matrix .h { text-align:center; color:var(--secondary-text-color); font-size:.85em; }
  .us-form label { display:block; font-size:.82em; color:var(--secondary-text-color); margin:8px 0 2px; }
  .us-form input, .us-form select { box-sizing:border-box; padding:6px 8px; border-radius:8px; border:1px solid var(--divider-color); background:var(--card-background-color); color:var(--primary-text-color); }
  .us-inline { display:flex; gap:8px; flex-wrap:wrap; align-items:flex-end; }
  .us-inline > * { flex:1; min-width:100px; }
  .fn-grid { display:flex; gap:6px; flex-wrap:wrap; align-items:center; }
  .fn-opt { cursor:pointer; padding:6px 14px; border:1px solid var(--divider-color); border-radius:20px; font-weight:600; }
  .fn-opt.on { background:var(--primary-color); color:var(--text-primary-color); border-color:var(--primary-color); }
  .fn-val { display:flex; align-items:center; gap:10px; margin-top:8px; }
  .fn-val input[type=range] { flex:1; }
  .fn-val .box { min-width:56px; text-align:center; font-size:1.3em; border:1px solid var(--divider-color); border-radius:8px; padding:4px 8px; }
  .us-cond { border:1px dashed var(--divider-color); border-radius:8px; padding:6px 8px; margin:6px 0; }
  .us-actions { display:flex; gap:8px; margin-top:12px; }
  .us-empty { color:var(--secondary-text-color); padding:8px 0; }
  .sun-wrap { background:rgba(0,0,0,.15); border-radius:10px; padding:8px 6px 2px; margin-top:6px; }
  .sun-lab { display:flex; justify-content:space-between; color:var(--secondary-text-color); font-size:.8em; padding:0 6px; }
  .us-filters { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:8px; }
  .us-filters select { padding:4px 6px; border-radius:8px; border:1px solid var(--divider-color); background:var(--card-background-color); color:var(--primary-text-color); }
  table.us-table { width:100%; border-collapse:collapse; }
  table.us-table td, table.us-table th { padding:6px; border-bottom:1px solid var(--divider-color); text-align:left; font-size:.9em; vertical-align:top; }
  .us-status { display:flex; flex-wrap:wrap; gap:6px 14px; align-items:center; color:var(--secondary-text-color); font-size:.9em; margin-bottom:8px; }
  .us-status .pill { padding:2px 8px; border-radius:12px; background:var(--secondary-background-color); }
  .us-status .pill.warn { background:var(--primary-color); color:var(--text-primary-color); }
  .us-search { flex:1; min-width:140px; padding:4px 8px; border-radius:8px; border:1px solid var(--divider-color); background:var(--card-background-color); color:var(--primary-text-color); }
  .vac-sec { border:1px solid var(--divider-color); border-radius:10px; padding:8px 10px; margin:10px 0; }
  .vac-row { display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin:6px 0; }
  .vac-row input[type=datetime-local] { padding:5px 8px; border-radius:8px; border:1px solid var(--divider-color); background:var(--card-background-color); color:var(--primary-text-color); }
  .vac-row .sep { color:var(--secondary-text-color); }
  .vac-empty { color:var(--secondary-text-color); padding:4px 0; }
`;

function newEntry(domain) {
  const f = functionsFor(domain)[0];
  const data = {};
  if (f.valueKey) data[f.valueKey] = f.value;
  if (f.textKey) data[f.textKey] = f.value;
  return {
    entry_id: uid(), name: "", enabled: true,
    schedule: { time_mode: "clock", time: "08:00", weekdays: ["mon", "tue", "wed", "thu", "fri"], solar_offset_minutes: 0, random_offset_minutes: 0 },
    holiday_mode: "ignore", vacation_mode: "ignore", holidays_as_sunday: false,
    conditions: { enabled: false, mode: "all", items: [] }, condition_trigger: "gate",
    action: { service: f.service, data, extra_target: {} },
  };
}

/* ---------- SVG-Sonnenverlauf ---------- */
function elevAt(sun, minute) {
  const s = sun.samples;
  for (let i = 1; i < s.length; i++) {
    if (s[i].m >= minute) {
      const a = s[i - 1], b = s[i];
      if (a.elev == null || b.elev == null) return a.elev != null ? a.elev : b.elev;
      const f = (minute - a.m) / (b.m - a.m || 1);
      return a.elev + (b.elev - a.elev) * f;
    }
  }
  return s[s.length - 1].elev;
}
function sunSvg(sun, eventKey, offsetMin) {
  const W = 460, H = 130, padB = 22, padT = 10;
  const elevs = sun.samples.map((s) => s.elev).filter((e) => e != null);
  const emax = Math.max(10, ...elevs), emin = Math.min(-18, ...elevs);
  const x = (m) => (m / 1440) * W;
  const y = (e) => padT + (1 - (e - emin) / (emax - emin)) * (H - padB - padT);
  const line = sun.samples.filter((s) => s.elev != null).map((s, i) => `${i ? "L" : "M"}${x(s.m).toFixed(1)},${y(s.elev).toFixed(1)}`).join("");
  const day = sun.samples.filter((s) => s.elev != null && s.elev >= 0);
  let area = "";
  if (day.length) area = `M${x(day[0].m).toFixed(1)},${y(0).toFixed(1)}` + day.map((s) => `L${x(s.m).toFixed(1)},${y(s.elev).toFixed(1)}`).join("") + `L${x(day[day.length - 1].m).toFixed(1)},${y(0).toFixed(1)}Z`;
  const ev = sun.events || {};
  const mk = (m, c) => `<line x1="${x(m).toFixed(1)}" y1="${padT}" x2="${x(m).toFixed(1)}" y2="${H - padB}" stroke="${c}" stroke-width="1" stroke-dasharray="3 3"/>`;
  let marks = "";
  if (ev.sunrise) marks += mk(hmToMin(ev.sunrise), "rgba(255,255,255,.35)");
  if (ev.sunset) marks += mk(hmToMin(ev.sunset), "rgba(255,255,255,.35)");
  if (sun.now_minutes != null) marks += `<line x1="${x(sun.now_minutes).toFixed(1)}" y1="${padT}" x2="${x(sun.now_minutes).toFixed(1)}" y2="${H - padB}" stroke="var(--primary-color)" stroke-width="1.5"/>`;
  let dot = "";
  if (eventKey && ev[eventKey]) {
    const m = hmToMin(ev[eventKey]) + (offsetMin || 0);
    dot = `<circle cx="${x(m).toFixed(1)}" cy="${y(elevAt(sun, m)).toFixed(1)}" r="7" fill="#f5c542" stroke="#fff" stroke-width="1.5"/>`;
  }
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" preserveAspectRatio="xMidYMid meet">
    <rect x="0" y="0" width="${W}" height="${H - padB}" fill="rgba(20,30,60,.35)"/>
    <line x1="0" y1="${y(0).toFixed(1)}" x2="${W}" y2="${y(0).toFixed(1)}" stroke="rgba(255,255,255,.3)"/>
    ${area ? `<path d="${area}" fill="rgba(90,150,240,.55)"/>` : ""}
    <path d="${line}" fill="none" stroke="rgba(255,255,255,.65)" stroke-width="1.5"/>${marks}${dot}</svg>`;
}

/* ================= BaseCard ================= */
class BaseCard extends HTMLElement {
  constructor() { super(); this._hass = null; this._editing = null; this._draft = null; this._sun = null; this._pool = []; this._showAll = false; this._poll = null; this._liveOnHass = false; }
  set hass(hass) {
    const first = !this._hass; this._hass = hass;
    if (first) { this._fetchSun(); this._load(); return; }
    if (this._liveOnHass && !this._editing) this.render();  // Live-Zustände aktualisieren
  }
  get hass() { return this._hass; }
  // Regelmäßig neu laden, damit Änderungen aus anderen Karten/Sitzungen erscheinen.
  connectedCallback() {
    if (this._poll) return;
    this._poll = setInterval(() => { if (this._hass && !this._editing) this._load(); }, 30000);
  }
  disconnectedCallback() { if (this._poll) { clearInterval(this._poll); this._poll = null; } }
  async _ws(msg) { return this._hass.callWS(msg); }
  async _saveSchedule(schedule) { return (await this._ws({ type: "universal_scheduler/save", schedule })).schedule; }
  async _fetchSun() { try { this._sun = await this._ws({ type: "universal_scheduler/sun_path" }); } catch (e) { this._sun = null; } if (this._editing) this.render(); }

  _startEdit(scheduleId, entry) { this._editing = { scheduleId, entryId: entry.entry_id }; this._draft = JSON.parse(JSON.stringify(entry)); this.render(); }
  _cancelEdit() { this._editing = null; this._draft = null; this.render(); }

  // Sinnvolle Bedingungs-Entitäten je Zielentität (Regelwerk + Raum) + Integrator-Pool.
  _conditionCandidates(targetId) {
    const hass = this._hass;
    const pool = (this._pool || []).map((p) => ({ entity_id: p.entity_id, label: p.label || friendly(hass, p.entity_id), area: p.area || "" }));
    if (this._showAll) {
      const all = Object.keys(hass.states)
        .filter((id) => CONDITION_DOMAINS.concat("input_boolean").includes(domainOf(id)))
        .map((id) => ({ entity_id: id, label: friendly(hass, id), area: areaName(hass, areaIdOf(hass, id)) }));
      return dedupe([...pool, ...all]);
    }
    const rule = CONDITION_RULES[domainOf(targetId)] || DEFAULT_RULE;
    const tArea = areaIdOf(hass, targetId);
    const out = [];
    for (const id of Object.keys(hass.states)) {
      if (!CONDITION_DOMAINS.includes(domainOf(id))) continue;
      const area = areaIdOf(hass, id);
      if (tArea && area && area !== tArea) continue; // gleicher Raum, wenn beide bekannt
      const st = hass.states[id];
      const dc = (st.attributes && st.attributes.device_class) || "";
      const hay = (id + " " + friendly(hass, id)).toLowerCase();
      if (rule.classes.includes(dc) || rule.keywords.some((k) => hay.includes(k)))
        out.push({ entity_id: id, label: friendly(hass, id), area: areaName(hass, area) });
    }
    return dedupe([...pool, ...out]);
  }

  _renderEditor(targetEntityId) {
    const e = this._draft, domain = domainOf(targetEntityId);
    const days = e.schedule.weekdays || [];
    const astroOn = e.schedule.time_mode !== "clock";
    const [hh, mm] = (e.schedule.time || "08:00").split(":");
    const off = e.schedule.solar_offset_minutes || 0, rnd = e.schedule.random_offset_minutes || 0;
    const offAbs = Math.abs(off), offH = Math.floor(offAbs / 60), offM = offAbs % 60;
    const fns = functionsFor(domain), curFn = detectFunction(domain, e.action);
    const fnObj = fns.find((f) => f.id === curFn) || {};
    // Funktion oben mit Wert/Schieber
    const fnGrid = fns.map((f) => `<div class="fn-opt ${curFn === f.id ? "on" : ""}" data-fn="${f.id}">${esc(f.label)}</div>`).join("");
    let valCtl = "";
    if (fnObj.valueKey) {
      const v = e.action.data[fnObj.valueKey] != null ? e.action.data[fnObj.valueKey] : fnObj.value;
      if (PERCENT_KEYS.has(fnObj.valueKey)) {
        valCtl = `<div class="fn-val"><input class="fn-range" type="range" min="0" max="100" value="${v}"><div class="box fn-box">${v}</div><input type="hidden" class="fn-num" value="${v}"></div>`;
      } else {
        valCtl = `<div class="fn-val"><input class="fn-num" type="number" step="any" value="${v}"><span class="us-sub">${esc(fnObj.valueKey)}</span></div>`;
      }
    } else if (fnObj.textKey) {
      valCtl = `<div class="fn-val"><input class="fn-text" value="${esc(e.action.data[fnObj.textKey] != null ? e.action.data[fnObj.textKey] : fnObj.value)}"><span class="us-sub">${esc(fnObj.textKey)}</span></div>`;
    } else if (fnObj.custom) {
      valCtl = `<div class="us-inline"><div><label>Service</label><input class="fn-service" value="${esc(e.action.service)}"></div><div><label>Daten (JSON)</label><input class="fn-data" value='${esc(JSON.stringify(e.action.data || {}))}'></div></div>`;
    }
    const tiles = WEEKDAYS.map(([k, l]) => `<div class="us-daytile ${days.includes(k) ? "on" : ""}" data-day="${k}">${l}</div>`).join("");
    const matrixRow = (name, cls, val) => `<div>${name}</div>` + DAY_FILTERS.map(([k]) => `<div style="text-align:center"><input type="radio" name="${cls}" value="${k}" ${val === k ? "checked" : ""}></div>`).join("");
    const astroSel = ASTRO_EVENTS.map(([k, l]) => `<option value="${k}" ${e.schedule.time_mode === k ? "selected" : ""}>${l}</option>`).join("");
    const trigSel = TRIGGERS.map(([k, l]) => `<option value="${k}" ${e.condition_trigger === k ? "selected" : ""}>${l}</option>`).join("");
    const cands = this._conditionCandidates(targetEntityId);
    const conds = (e.conditions.items || []).map((c, i) => `
      <div class="us-cond" data-ci="${i}">
        <div style="display:flex;justify-content:space-between;align-items:center"><label style="margin:0">Entität</label><button class="us-icon c-del" title="löschen">🗑</button></div>
        <select class="c-entity" style="width:100%">${candidateOptions(cands, c.entity_id)}</select>
        <div class="us-inline" style="margin-top:6px">
          <div style="flex:0 0 88px;min-width:0"><label>Vergleich</label><select class="c-cmp">${COMPARATORS.map(([k, l]) => `<option value="${k}" ${c.comparator === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
          <div style="flex:0 0 108px;min-width:0"><label>gegen</label><select class="c-vsrc"><option value="fixed" ${c.value_entity ? "" : "selected"}>Wert</option><option value="entity" ${c.value_entity ? "selected" : ""}>Entität</option></select></div>
          <div style="flex:1;min-width:0"><label>Wert</label>${c.value_entity ? `<select class="c-val-ent" style="width:100%">${candidateOptions(cands, c.value_entity)}</select>` : `<input class="c-val" style="width:100%" value="${esc(c.value == null ? "" : c.value)}">`}</div>
        </div>
      </div>`).join("");
    const sun = this._sun;
    const sunLabels = sun ? `<div class="sun-lab"><span>☀ Aufgang ${esc(sun.events.sunrise || "—")}</span><span>Untergang ${esc(sun.events.sunset || "—")} 🌙</span></div>
        <div class="sun-lab"><span>Dämmerung ${esc(sun.events.dawn || "—")}</span><span>Mittag ${esc(sun.events.noon || "—")}</span><span>Dämmerung ${esc(sun.events.dusk || "—")}</span></div>` : "";

    return `<div class="us-form" data-editor>
      <div class="us-sec"><div class="lbl">Funktion</div>
        <div class="fn-grid">${fnGrid}</div>${valCtl}
      </div>

      <div class="us-sec"><div class="lbl">Tage</div>
        <div class="us-days">${tiles}</div>
        <div class="us-quick">
          <button class="us-btn secondary f-preset" data-preset="workday">Werktags</button>
          <button class="us-btn secondary f-preset" data-preset="weekend">Wochenende</button>
          <button class="us-btn secondary f-preset" data-preset="daily">Täglich</button>
        </div>
      </div>

      <div class="us-sec"><div class="lbl">Zeit</div>
        <div class="us-inline" style="align-items:flex-end">
          <div style="flex:0 0 auto"><label>Art</label>
            <select class="z-mode">
              <option value="clock" ${astroOn ? "" : "selected"}>Feste Uhrzeit</option>
              <option value="astro" ${astroOn ? "selected" : ""}>Astro (Sonne)</option>
            </select>
          </div>
          ${astroOn ? `
          <div style="flex:0 0 auto"><label>Ereignis</label><select class="a-event">${astroSel}</select></div>
          <div style="flex:0 0 auto"><label>Richtung</label><select class="a-dir"><option value="+" ${off >= 0 ? "selected" : ""}>+ danach</option><option value="-" ${off < 0 ? "selected" : ""}>− davor</option></select></div>
          <div class="us-time" style="flex:0 0 auto"><label style="margin:0">Versatz Std : Min</label>
            <input class="a-oh" type="number" min="0" max="12" value="${pad2(offH)}"> :
            <input class="a-om" type="number" min="0" max="59" value="${pad2(offM)}">
          </div>` : `
          <div class="us-time" style="flex:0 0 auto"><label style="margin:0">Uhrzeit</label>
            <input class="t-hh" type="number" min="0" max="23" value="${pad2(parseInt(hh || 0, 10))}"> :
            <input class="t-mm" type="number" min="0" max="59" value="${pad2(parseInt(mm || 0, 10))}">
          </div>`}
          <div style="flex:0 0 auto"><label style="margin:0">Zufall ± (min)</label><input class="t-rnd us-num" type="number" min="0" value="${rnd}"></div>
        </div>
      </div>

      <div class="us-sec"><div class="lbl">Feiertage & Urlaub</div>
        <div class="matrix">
          <div></div><div class="h">Egal</div><div class="h">Nur</div><div class="h">Nie</div>
          ${matrixRow("Feiertage", "f-holiday", e.holiday_mode)}
          ${matrixRow("Urlaub", "f-vacation", e.vacation_mode)}
          <div>Feiertag wie Sonntag</div><div style="text-align:center"><input type="checkbox" class="f-has" ${e.holidays_as_sunday ? "checked" : ""}></div><div></div><div></div>
        </div>
      </div>

      <div class="us-sec"><div class="lbl">Sonnenverlauf ${sun && sun.date ? "(" + esc(sun.date) + ")" : ""}</div>
        <div class="sun-wrap">${sun ? sunSvg(sun, astroOn ? e.schedule.time_mode : null, off) : '<div class="us-empty">wird geladen… (Standort in HA gesetzt?)</div>'}${sunLabels}</div>
      </div>

      <div class="us-sec"><div class="lbl">Bedingungen
        <select class="f-cond-enabled" style="width:auto;margin-left:6px"><option value="0" ${e.conditions.enabled ? "" : "selected"}>aus</option><option value="1" ${e.conditions.enabled ? "selected" : ""}>an</option></select>
        </div>
        <div class="us-inline">
          <div><label>Modus</label><select class="f-trigger">${trigSel}</select></div>
          <div><label>Verknüpfung</label><select class="f-cond-mode"><option value="all" ${e.conditions.mode !== "any" ? "selected" : ""}>alle (UND)</option><option value="any" ${e.conditions.mode === "any" ? "selected" : ""}>eine (ODER)</option></select></div>
          <div style="flex:0 0 auto"><label>&nbsp;</label><label class="us-sub"><input type="checkbox" class="f-showall" ${this._showAll ? "checked" : ""}> Alle anzeigen</label></div>
        </div>
        <div class="us-sub">${this._showAll ? "Alle Entitäten wählbar." : `Passende Sensoren${areaName(this._hass, areaIdOf(this._hass, targetEntityId)) ? " aus „" + esc(areaName(this._hass, areaIdOf(this._hass, targetEntityId))) + "“" : ""} (${cands.length}). „Alle anzeigen" zeigt jede Entität.`}</div>
        <div class="f-conds">${conds}</div>
        <button class="us-btn secondary f-cond-add" ${cands.length ? "" : "disabled"}>+ Bedingung</button>
      </div>

      <div class="us-actions"><button class="us-btn f-save">Speichern</button><button class="us-btn secondary f-cancel">Abbrechen</button><span style="flex:1"></span><button class="us-btn danger f-delete" title="Diese Zeile löschen">Zeile löschen</button></div>
    </div>`;
  }

  _collectDraft(root, domain) {
    const e = this._draft, q = (s) => root.querySelector(s);
    const mode = q(".z-mode") ? q(".z-mode").value : (e.schedule.time_mode === "clock" ? "clock" : "astro");
    if (mode === "astro") {
      const evSel = q(".a-event");
      if (evSel) {
        e.schedule.time_mode = evSel.value;
        const dir = q(".a-dir") && q(".a-dir").value === "-" ? -1 : 1;
        const oh = parseInt((q(".a-oh") || {}).value || "0", 10) || 0;
        const om = parseInt((q(".a-om") || {}).value || "0", 10) || 0;
        e.schedule.solar_offset_minutes = Math.max(-720, Math.min(720, dir * (oh * 60 + om)));
      } else if (e.schedule.time_mode === "clock") {
        e.schedule.time_mode = "sunset";  // Umschalten Uhr -> Astro: sinnvoller Default
      }
    } else {
      e.schedule.time_mode = "clock";
      const hhEl = q(".t-hh"), mmEl = q(".t-mm");
      if (hhEl && mmEl) e.schedule.time = `${pad2(+hhEl.value || 0)}:${pad2(+mmEl.value || 0)}`;
    }
    const rndEl = q(".t-rnd");
    if (rndEl) e.schedule.random_offset_minutes = parseInt(rndEl.value || "0", 10);
    const rad = (name) => { const el = root.querySelector(`input[name="${name}"]:checked`); return el ? el.value : "ignore"; };
    e.holiday_mode = rad("f-holiday"); e.vacation_mode = rad("f-vacation"); e.holidays_as_sunday = q(".f-has").checked;
    // Funktion
    const on = root.querySelector(".fn-opt.on"); const fnId = on ? on.dataset.fn : null;
    const f = functionsFor(domain).find((x) => x.id === fnId) || {};
    if (f.custom) {
      if (q(".fn-service")) e.action.service = q(".fn-service").value.trim();
      try { e.action.data = JSON.parse((q(".fn-data") || {}).value || "{}"); } catch (_) { e.action.data = {}; }
    } else if (f.service) {
      e.action.service = f.service; const data = {};
      if (f.valueKey) data[f.valueKey] = parseFloat((q(".fn-num") || {}).value || f.value);
      if (f.textKey) data[f.textKey] = (q(".fn-text") || {}).value || f.value;
      e.action.data = data;
    }
    e.conditions.enabled = q(".f-cond-enabled").value === "1";
    e.conditions.mode = q(".f-cond-mode").value;
    e.condition_trigger = q(".f-trigger").value;
    e.conditions.items = Array.from(root.querySelectorAll(".us-cond")).map((r) => {
      const vsrc = r.querySelector(".c-vsrc").value;
      return {
        entity_id: r.querySelector(".c-entity").value.trim(),
        comparator: r.querySelector(".c-cmp").value, source: "state",
        value: vsrc === "entity" ? null : (r.querySelector(".c-val") ? r.querySelector(".c-val").value : ""),
        value_entity: vsrc === "entity" ? (r.querySelector(".c-val-ent") ? r.querySelector(".c-val-ent").value : "") : null,
      };
    }).filter((c) => c.entity_id);
    e.schedule.weekdays = Array.from(root.querySelectorAll(".us-daytile.on")).map((t) => t.dataset.day);
  }

  _wireEditor(root, targetEntityId, onSave, onDelete) {
    const domain = domainOf(targetEntityId);
    root.querySelectorAll(".us-daytile").forEach((t) => t.addEventListener("click", () => t.classList.toggle("on")));
    root.querySelectorAll(".f-preset").forEach((b) => b.addEventListener("click", (ev) => { ev.preventDefault(); const d = PRESETS[b.dataset.preset]; root.querySelectorAll(".us-daytile").forEach((t) => t.classList.toggle("on", d.includes(t.dataset.day))); }));
    const zmode = root.querySelector(".z-mode");
    if (zmode) zmode.addEventListener("change", () => { this._collectDraft(root, domain); this.render(); });
    ["a-event", "a-dir", "a-oh", "a-om"].forEach((c) => { const el = root.querySelector("." + c); if (el) el.addEventListener("change", () => { this._collectDraft(root, domain); this.render(); }); });
    root.querySelectorAll(".fn-opt").forEach((o) => o.addEventListener("click", () => {
      this._collectDraft(root, domain);
      const f = functionsFor(domain).find((x) => x.id === o.dataset.fn) || {};
      this._draft.action.service = f.service || this._draft.action.service; this._draft.action.data = {};
      if (f.valueKey) this._draft.action.data[f.valueKey] = f.value;
      if (f.textKey) this._draft.action.data[f.textKey] = f.value;
      this.render();
    }));
    const range = root.querySelector(".fn-range");
    if (range) range.addEventListener("input", () => { root.querySelector(".fn-box").textContent = range.value; root.querySelector(".fn-num").value = range.value; });
    root.querySelectorAll(".c-vsrc").forEach((s) => s.addEventListener("change", () => { this._collectDraft(root, domain); this.render(); }));
    const showall = root.querySelector(".f-showall");
    if (showall) showall.addEventListener("change", () => { this._collectDraft(root, domain); this._showAll = showall.checked; this.render(); });
    root.querySelectorAll(".c-del").forEach((b) => b.addEventListener("click", (ev) => { ev.preventDefault(); this._collectDraft(root, domain); this._draft.conditions.items.splice(parseInt(b.closest(".us-cond").dataset.ci, 10), 1); this.render(); }));
    const add = root.querySelector(".f-cond-add");
    if (add) add.addEventListener("click", (ev) => { ev.preventDefault(); this._collectDraft(root, domain); this._draft.conditions.enabled = true; this._draft.conditions.items.push({ entity_id: "", comparator: "greater_than", source: "state", value: "", value_entity: null }); this.render(); });
    root.querySelector(".f-save").addEventListener("click", async (ev) => {
      ev.preventDefault(); this._collectDraft(root, domain);
      if (!this._draft.action.service.includes(".")) { alert("Bitte eine Funktion wählen."); return; }
      if (!this._draft.schedule.weekdays.length) { alert("Bitte mindestens einen Wochentag wählen."); return; }
      await onSave(JSON.parse(JSON.stringify(this._draft)));
      this._editing = null; this._draft = null; await this._load();
    });
    root.querySelector(".f-cancel").addEventListener("click", (ev) => { ev.preventDefault(); this._cancelEdit(); });
    const del = root.querySelector(".f-delete");
    if (del) del.addEventListener("click", async (ev) => {
      ev.preventDefault();
      if (!confirm("Diese Zeile wirklich unwiderruflich löschen?")) return;
      if (onDelete) await onDelete();
      this._editing = null; this._draft = null; await this._load();
    });
  }
  async _load() {}
  render() {}
}

/* ================= Entity-Card ================= */
class UniversalSchedulerCard extends BaseCard {
  setConfig(config) { if (!config || !config.entity) throw new Error("Bitte 'entity' angeben, z. B. entity: light.kronleuchter_2"); this._config = config; this._schedule = null; this._liveOnHass = true; }
  getCardSize() { return 8; }
  static getStubConfig(hass, entities) { return { entity: (entities && entities[0]) || "" }; }

  async _load() {
    if (!this._hass || !this._config) return;
    try {
      const res = await this._ws({ type: "universal_scheduler/list" });
      this._pool = res.condition_pool || [];
      this._schedule = (res.schedules || []).find((s) => s.entity_id === this._config.entity) || null;
      this._error = null;
    } catch (err) { this._error = String(err && err.message ? err.message : err); }
    this.render();
  }
  async _ensureSchedule() {
    if (this._schedule) return this._schedule;
    this._schedule = await this._saveSchedule({ entity_id: this._config.entity, name: this._config.title || friendly(this._hass, this._config.entity), enabled: true, entries: [] });
    return this._schedule;
  }
  render() {
    if (!this._hass || !this._config) return;
    const s = this._schedule, eid = this._config.entity, st = this._hass.states[eid];
    const icon = (st && st.attributes && st.attributes.icon) || "mdi:calendar-clock";
    let body;
    if (this._editing && s && this._editing.scheduleId === s.schedule_id) body = this._renderEditor(eid);
    else {
      const rows = (s && s.entries || []).map((e) => this._rowHtml(e)).join("");
      body = `${(s && s.entries && s.entries.length) ? rows : `<div class="us-empty">Noch keine Einträge – lege den ersten an.</div>`}<div class="us-actions"><button class="us-btn add-row">+ Zeile hinzufügen</button></div>`;
    }
    this.innerHTML = `<ha-card><style>${STYLE}</style>
      <div class="us-head"><div class="us-title">${esc(this._config.title || "Universal-Zeitschaltuhr")}</div>
        ${s ? `<label class="us-sub">aktiv <input type="checkbox" class="master" ${s.enabled ? "checked" : ""}></label>` : ""}</div>
      <div class="us-ent"><ha-icon icon="${esc(icon)}"></ha-icon><span class="nm">${esc(friendly(this._hass, eid))}</span><span class="st">${stateText(this._hass, eid)}</span></div>
      ${this._error ? `<div class="us-empty">Fehler: ${esc(this._error)}</div>` : ""}${body}</ha-card>`;
    this._wire();
  }
  _rowHtml(e) {
    return `<div class="us-row" data-entry="${esc(e.entry_id)}">
      <div class="us-row-top"><input type="checkbox" class="row-enabled" ${e.enabled ? "checked" : ""}>
        <span class="us-fn">${esc(functionLabel(domainOf(this._config.entity), e.action))}</span>
        <button class="us-icon row-run" title="Jetzt ausführen">▶</button>
        <button class="us-icon row-edit" title="Bearbeiten">✎</button></div>
      <div class="us-sub" style="margin-top:4px">${esc(daysToText(e.schedule.weekdays))} · ${esc(timeToText(e.schedule))} · ${flagHtml("Feiertage", e.holiday_mode)}${flagHtml("Urlaub", e.vacation_mode)}${e.conditions && e.conditions.enabled && (e.conditions.items || []).length ? '<span style="font-weight:700">Bedingung</span>' : ""}</div>
    </div>`;
  }
  _wire() {
    const s = this._schedule;
    if (this._editing && s) {
      this._wireEditor(this, this._config.entity,
        async (entry) => { const i = s.entries.findIndex((e) => e.entry_id === entry.entry_id); if (i >= 0) s.entries[i] = entry; else s.entries.push(entry); await this._saveSchedule(s); },
        async () => { const eid = this._editing && this._editing.entryId; s.entries = s.entries.filter((e) => e.entry_id !== eid); await this._saveSchedule(s); });
      return;
    }
    const master = this.querySelector(".master");
    if (master) master.addEventListener("change", async () => { await this._ws({ type: "universal_scheduler/set_enabled", schedule_id: s.schedule_id, enabled: master.checked }); await this._load(); });
    const add = this.querySelector(".add-row");
    if (add) add.addEventListener("click", async () => { const sch = await this._ensureSchedule(); this._startEdit(sch.schedule_id, newEntry(domainOf(this._config.entity))); });
    this.querySelectorAll(".us-row").forEach((row) => {
      const id = row.dataset.entry, entry = s.entries.find((e) => e.entry_id === id);
      row.querySelector(".row-edit").addEventListener("click", () => this._startEdit(s.schedule_id, entry));
      row.querySelector(".row-enabled").addEventListener("change", async (ev) => { entry.enabled = ev.target.checked; await this._saveSchedule(s); await this._load(); });
      row.querySelector(".row-run").addEventListener("click", async () => { await this._ws({ type: "universal_scheduler/run_now", schedule_id: s.schedule_id, entry_id: id }); });
    });
  }
}

/* ================= Overview-Card ================= */
class UniversalSchedulerOverviewCard extends BaseCard {
  setConfig(config) { this._config = config || {}; this._filter = { domain: "", area: "", holiday: "", vacation: "", enabled: "", q: "" }; this._vacations = []; this._calendar = null; }
  getCardSize() { return 10; }
  // Abschnitts-Ansicht: standardmäßig volle Abschnittsbreite (mind. doppelt so breit).
  getGridOptions() { return { columns: 12, rows: "auto", min_columns: 6, max_columns: 12 }; }
  async _load() {
    if (!this._hass || this._editing) return;
    try {
      const res = await this._ws({ type: "universal_scheduler/list" });
      this._schedules = res.schedules || [];
      this._pool = res.condition_pool || [];
      this._vacations = res.vacations || [];
      this._calendar = res.calendar || null;
      this._error = null;
    } catch (err) { this._error = String(err && err.message ? err.message : err); }
    this.render();
  }
  _rows() {
    const out = [];
    for (const s of this._schedules || []) for (const e of s.entries || []) out.push({ s, e });
    const f = this._filter, hass = this._hass;
    const q = (f.q || "").trim().toLowerCase();
    return out.filter(({ s, e }) => {
      if (f.domain && domainOf(s.entity_id) !== f.domain) return false;
      if (f.area && (areaIdOf(hass, s.entity_id) || "") !== f.area) return false;
      if (f.holiday && e.holiday_mode !== f.holiday) return false;
      if (f.vacation && e.vacation_mode !== f.vacation) return false;
      if (f.enabled === "on" && !(s.enabled && e.enabled)) return false;
      if (f.enabled === "off" && (s.enabled && e.enabled)) return false;
      if (q) {
        const hay = (s.entity_id + " " + friendly(hass, s.entity_id) + " " +
          functionLabel(domainOf(s.entity_id), e.action)).toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }
  _vacationSection() {
    const rows = (this._vacations || []).map((v, i) => `
      <div class="vac-row" data-vi="${i}">
        <input type="datetime-local" class="vac-start" value="${esc(toLocalInput(v.start))}">
        <span class="sep">bis</span>
        <input type="datetime-local" class="vac-end" value="${esc(toLocalInput(v.end))}">
        <button class="us-icon vac-del" title="löschen">🗑</button>
      </div>`).join("");
    return `<div class="us-sec vac-sec">
      <div class="lbl">Urlaub / Anwesenheitssimulation</div>
      <div class="us-sub">Beginn und Ende jeweils mit Datum + Uhrzeit. In diesen Zeiträumen greifen die „Urlaub: Nur/Nie“-Einstellungen der Zeilen.</div>
      <div class="vac-list">${rows || '<div class="vac-empty">Kein Urlaub eingetragen.</div>'}</div>
      <div class="us-quick">
        <button class="us-btn secondary vac-add">+ Urlaub</button>
        <button class="us-btn vac-save">Urlaub speichern</button>
      </div>
      ${this._vacMsg ? `<div class="us-sub" style="margin-top:6px">${esc(this._vacMsg)}</div>` : ""}
    </div>`;
  }
  _statusLine() {
    const c = this._calendar; if (!c) return "";
    const loc = c.bundesland_name ? `${esc(c.bundesland_name)}${c.bundesland ? " (" + esc(c.bundesland) + ")" : ""}` : (c.bundesland ? esc(c.bundesland) : "—");
    const today = c.is_vacation ? '<span class="pill warn">heute: Urlaub</span>'
      : c.is_holiday ? `<span class="pill warn">heute: Feiertag${c.holiday_name ? " – " + esc(c.holiday_name) : ""}</span>`
      : '<span class="pill">heute: normal</span>';
    return `<div class="us-status"><span class="pill">📍 ${loc}${c.land ? " · " + esc(c.land) : ""}</span>${today}</div>`;
  }
  render() {
    if (!this._hass) return;
    const hass = this._hass;
    const domains = Array.from(new Set((this._schedules || []).map((s) => domainOf(s.entity_id)))).sort();
    const areaIds = Array.from(new Set((this._schedules || []).map((s) => areaIdOf(hass, s.entity_id)).filter(Boolean)));
    const areas = areaIds.map((id) => [id, areaName(hass, id) || id]).sort((a, b) => a[1].localeCompare(b[1]));
    const sel = (cls, val, opts) => `<select class="${cls}"><option value="">${opts[0]}</option>${opts.slice(1).map(([k, l]) => `<option value="${k}" ${val === k ? "selected" : ""}>${l}</option>`).join("")}</select>`;
    const rows = this._rows(), editing = this._editing;
    const tr = rows.map(({ s, e }) => {
      const base = `<tr data-sid="${esc(s.schedule_id)}" data-eid="${esc(e.entry_id)}">
        <td><input type="checkbox" class="o-enabled" ${s.enabled && e.enabled ? "checked" : ""}></td>
        <td>${esc(friendly(this._hass, s.entity_id))}<div class="us-sub">${esc(s.entity_id)}</div></td>
        <td style="font-weight:700">${esc(functionLabel(domainOf(s.entity_id), e.action))}</td>
        <td>${esc(daysToText(e.schedule.weekdays))}</td><td>${esc(timeToText(e.schedule))}</td>
        <td>${flagHtml("Feiertag", e.holiday_mode)}${flagHtml("Urlaub", e.vacation_mode)}</td>
        <td style="white-space:nowrap"><button class="us-icon o-run">▶</button><button class="us-icon o-edit">✎</button></td></tr>`;
      const ed = editing && editing.scheduleId === s.schedule_id && editing.entryId === e.entry_id;
      return ed ? base + `<tr><td colspan="7">${this._renderEditor(s.entity_id)}</td></tr>` : base;
    }).join("");
    this.innerHTML = `<ha-card><style>${STYLE}</style>
      <div class="us-head"><div class="us-title">${esc(this._config.title || "Zeitschaltuhr – Übersicht")}</div></div>
      ${this._statusLine()}
      <div class="us-filters">
        ${sel("flt-domain", this._filter.domain, ["Alle Domänen", ...domains.map((d) => [d, d])])}
        ${areas.length ? sel("flt-area", this._filter.area, ["Alle Räume", ...areas]) : ""}
        ${sel("flt-holiday", this._filter.holiday, ["Feiertag: alle", ["only", "Feiertag NUR"], ["never", "Feiertag NIE"], ["ignore", "Feiertag EGAL"]])}
        ${sel("flt-vacation", this._filter.vacation, ["Urlaub: alle", ["only", "Urlaub NUR"], ["never", "Urlaub NIE"], ["ignore", "Urlaub EGAL"]])}
        ${sel("flt-enabled", this._filter.enabled, ["Status: alle", ["on", "nur aktive"], ["off", "nur inaktive"]])}
        <input class="us-search flt-q" type="search" placeholder="Suche (Entität/Funktion)…" value="${esc(this._filter.q || "")}">
      </div>
      ${this._error ? `<div class="us-empty">Fehler: ${esc(this._error)}</div>` : ""}
      ${rows.length ? `<table class="us-table"><tr><th></th><th>Entität</th><th>Funktion</th><th>Tage</th><th>Zeit</th><th>Tagesart</th><th></th></tr>${tr}</table>` : `<div class="us-empty">Keine Einträge (oder Filter zu eng).</div>`}
      ${this._vacationSection()}</ha-card>`;
    this._wireOverview();
  }
  _collectVacations() {
    return Array.from(this.querySelectorAll(".vac-row")).map((r) => ({
      start: (r.querySelector(".vac-start").value || "").trim(),
      end: (r.querySelector(".vac-end").value || "").trim(),
    }));
  }
  async _saveVacations() {
    const all = this._collectVacations();
    if (all.some((v) => (v.start && !v.end) || (!v.start && v.end))) {
      alert("Bitte für jeden Urlaub Beginn UND Ende angeben."); return;
    }
    const vacations = all.filter((v) => v.start && v.end);
    if (vacations.some((v) => v.end < v.start)) {
      alert("Ein Urlaubsende liegt vor dem Beginn."); return;
    }
    try {
      const res = await this._ws({ type: "universal_scheduler/set_vacations", vacations });
      this._vacations = res.vacations || vacations;
      this._calendar = res.calendar || this._calendar;
      this._vacMsg = "Urlaub gespeichert.";
      this.render();
    } catch (err) { alert("Speichern fehlgeschlagen: " + (err && err.message ? err.message : err)); }
  }
  _wireOverview() {
    ["domain", "area", "holiday", "vacation", "enabled"].forEach((k) => { const el = this.querySelector(`.flt-${k}`); if (el) el.addEventListener("change", () => { this._filter[k] = el.value; this.render(); }); });
    const search = this.querySelector(".flt-q");
    if (search) search.addEventListener("input", () => {
      this._filter.q = search.value; const pos = search.selectionStart;
      this.render();
      const ns = this.querySelector(".flt-q");
      if (ns) { ns.focus(); try { ns.setSelectionRange(pos, pos); } catch (_) { } }
    });
    // Urlaub / Anwesenheitssimulation
    const vacAdd = this.querySelector(".vac-add");
    if (vacAdd) vacAdd.addEventListener("click", (ev) => { ev.preventDefault(); this._vacMsg = ""; this._vacations = this._collectVacations(); this._vacations.push({ start: "", end: "" }); this.render(); });
    const vacSave = this.querySelector(".vac-save");
    if (vacSave) vacSave.addEventListener("click", (ev) => { ev.preventDefault(); this._saveVacations(); });
    this.querySelectorAll(".vac-del").forEach((b) => b.addEventListener("click", (ev) => {
      ev.preventDefault(); this._vacMsg = ""; this._vacations = this._collectVacations();
      this._vacations.splice(parseInt(b.closest(".vac-row").dataset.vi, 10), 1); this.render();
    }));
    if (this._editing) { const s = (this._schedules || []).find((x) => x.schedule_id === this._editing.scheduleId); if (s) this._wireEditor(this, s.entity_id,
      async (entry) => { const i = s.entries.findIndex((e) => e.entry_id === entry.entry_id); if (i >= 0) s.entries[i] = entry; await this._saveSchedule(s); },
      async () => { const eid = this._editing && this._editing.entryId; s.entries = s.entries.filter((x) => x.entry_id !== eid); await this._saveSchedule(s); }); }
    this.querySelectorAll("tr[data-sid]").forEach((row) => {
      const sid = row.dataset.sid, eid = row.dataset.eid;
      const s = (this._schedules || []).find((x) => x.schedule_id === sid); if (!s) return;
      const e = (s.entries || []).find((x) => x.entry_id === eid);
      row.querySelector(".o-enabled").addEventListener("change", async (ev) => { e.enabled = ev.target.checked; await this._saveSchedule(s); await this._load(); });
      row.querySelector(".o-run").addEventListener("click", async () => { await this._ws({ type: "universal_scheduler/run_now", schedule_id: sid, entry_id: eid }); });
      row.querySelector(".o-edit").addEventListener("click", () => this._startEdit(sid, e));
    });
  }
}

if (!customElements.get("universal-scheduler-card")) customElements.define("universal-scheduler-card", UniversalSchedulerCard);
if (!customElements.get("universal-scheduler-overview-card")) customElements.define("universal-scheduler-overview-card", UniversalSchedulerOverviewCard);
window.customCards = window.customCards || [];
window.customCards.push(
  { type: "universal-scheduler-card", name: "Universal Scheduler – Entität", description: "Zeitplan einer Entität: Funktion, Tage, Zeit/Astro mit Sonnenverlauf, Bedingungen." },
  { type: "universal-scheduler-overview-card", name: "Universal Scheduler – Übersicht", description: "Alle Zeitpläne mit Filtern (Domäne, Raum, Feiertag, Urlaub, Suche) und Urlaubs-/Anwesenheitseingabe." },
);
console.info("%c universal-scheduler-card %c v0.9.3 ", "background:#0b6;color:#fff;border-radius:4px 0 0 4px", "background:#333;color:#fff;border-radius:0 4px 4px 0");
