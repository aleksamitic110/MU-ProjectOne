/* Milano · simulacija rada modela za predviđanje preopterećenja (Projekat 1).
   Model se poziva na serveru (/api/predict). Ovde su samo prikaz, scenariji i akcije. */
'use strict';

// ---------------------------------------------------------------- stanje
const S = {
  meta: null, grid: null, hour: 20, events: [], capacity: {}, focus: null, station: null,
  mode: 'p', thr: 0.43, playing: false, speed: 2, auto: false,
  data: null, focusData: null, version: 0, busy: false, pending: false,
  flashes: [], intro: 0, lastAlarmStations: new Set(), evSeq: 0,
};
const STATION_ALARM = 0.5;   // stanica je u uzbuni kad je bar polovina njenih blokova u uzbuni
const STATION_WARN = 0.25;
const CAP_STEP = 0.3, CAP_MAX = 3.0;

const PRESETS = [
  { id: 'sansiro', name: 'Utakmica na San Siru', where: 'stadion San Siro · 19–22h', lat: 45.4781, lon: 9.1240, r: 0.6,
    start: 19, end: 22, f: { internet: 6, sms: 4, call: 4 },
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 7l4 3-1.5 5h-5L8 10z"/></svg>' },
  { id: 'duomo', name: 'Veliki skup na Trgu Duomo', where: 'centar grada · 16–20h', lat: 45.4642, lon: 9.1900, r: 0.45,
    start: 16, end: 20, f: { internet: 4, sms: 3, call: 3 },
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="8" cy="8" r="3"/><circle cx="16" cy="8" r="3"/><path d="M2 20c0-3 3-5 6-5s6 2 6 5M12 20c0-3 2-5 4-5s6 2 6 5"/></svg>' },
  { id: 'centrale', name: 'Zastoj vozova · Centrale', where: 'glavna stanica · 7–10h', lat: 45.4862, lon: 9.2045, r: 0.4,
    start: 7, end: 10, f: { internet: 3, sms: 2.5, call: 4 },
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="3" width="14" height="14" rx="3"/><path d="M5 11h14M8 21l2-4M16 21l-2-4"/></svg>' },
  { id: 'forum', name: 'Koncert · Forum Assago', where: 'jug grada · 20–22h', lat: 45.4093, lon: 9.1370, r: 0.5,
    start: 20, end: 22, f: { internet: 7, sms: 3, call: 2 },
    icon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>' },
];
const SVC = [['internet', 'internet'], ['sms', 'SMS'], ['call', 'pozivi']];

// ---------------------------------------------------------------- pomoćne
const $ = (id) => document.getElementById(id);
const fmt = (x, d = 2) => (x == null || isNaN(x)) ? '–' : x.toFixed(d).replace('.', ',');
const pct = (x) => (x == null || isNaN(x)) ? '–' : Math.round(x * 100) + '%';
const hh = (h) => String(h % 24).padStart(2, '0') + ':00';
const lerp = (a, b, t) => a + (b - a) * t;
const ease = (t) => 1 - Math.pow(1 - t, 3);

const P_STOPS = [[0, [22, 48, 72]], [0.2, [28, 96, 128]], [0.35, [40, 170, 170]], [0.43, [240, 196, 70]],
  [0.65, [248, 128, 46]], [0.85, [236, 62, 62]], [1, [255, 30, 50]]];
function pColor(p) {
  for (let k = 1; k < P_STOPS.length; k++) {
    const [p1, c1] = P_STOPS[k];
    if (p <= p1) {
      const [p0, c0] = P_STOPS[k - 1], t = (p - p0) / (p1 - p0);
      return [lerp(c0[0], c1[0], t), lerp(c0[1], c1[1], t), lerp(c0[2], c1[2], t)];
    }
  }
  return P_STOPS[P_STOPS.length - 1][1];
}
const pCss = (p) => `rgb(${pColor(p).map(Math.round).join(',')})`;

async function api(path, body) {
  const r = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  const j = await r.json();
  if (j.error) throw new Error(j.error);
  return j;
}

function toast(html, kind = '') {
  const el = document.createElement('div');
  el.className = 'toast ' + kind;
  el.innerHTML = html;
  $('toasts').prepend(el);
  while ($('toasts').children.length > 4) $('toasts').lastChild.remove();
  setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 400); }, 4200);
}

function tween(el, to, d = 0, dur = 600) {
  const from = parseFloat(el.dataset.v || 0);
  el.dataset.v = to;
  const t0 = performance.now();
  const step = (now) => {
    const t = Math.min(1, (now - t0) / dur);
    el.textContent = Math.round(lerp(from, to, ease(t))).toLocaleString('sr-RS');
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// ---------------------------------------------------------------- mreža i stanice
let CELLS = [], CENTERS = [], ST_CELLS = [];
function buildGrid(g) {
  CELLS = g.cells.map((c, i) => ({ i, poly: [[c[0], c[1]], [c[2], c[3]], [c[4], c[5]], [c[6], c[7]]] }));
  CENTERS = g.cells.map((c) => [(c[0] + c[2] + c[4] + c[6]) / 4, (c[1] + c[3] + c[5] + c[7]) / 4]);
  ST_CELLS = g.stations.map(() => []);
  g.station.forEach((s, i) => ST_CELLS[s].push(i));
  g.stations.forEach((st, s) => { st.idx = s; });
}
function cellsNear(lat, lon, rKm) {
  const kx = 111.32 * Math.cos(lat * Math.PI / 180), out = [];
  CENTERS.forEach(([x, y], i) => { if (Math.hypot((x - lon) * kx, (y - lat) * 110.57) <= rKm) out.push(i + 1); });
  return out;
}
function ring(cell, r) {          // blok + r prstenova suseda
  const i = cell - 1, row = Math.floor(i / 100), col = i % 100, out = [];
  for (let dr = -r; dr <= r; dr++) for (let dc = -r; dc <= r; dc++) {
    const a = row + dr, b = col + dc;
    if (a >= 0 && a < 100 && b >= 0 && b < 100) out.push(a * 100 + b + 1);
  }
  return out;
}

function stationStats() {
  if (!S.data) return [];
  const p = S.data.p;
  return S.grid.stations.map((st, s) => {
    const cells = ST_CELLS[s];
    let n = 0, mx = 0;
    for (const i of cells) { const v = p[i] / 1000; if (v >= S.thr) n++; if (v > mx) mx = v; }
    const share = n / cells.length;
    return { s, id: st.id, n, total: cells.length, share, max: mx, cap: S.capacity[s] || 1,
      level: share >= STATION_ALARM ? 'alarm' : share >= STATION_WARN ? 'warn' : 'ok' };
  });
}

// ---------------------------------------------------------------- mapa (MapLibre + deck.gl)
let map, overlay;
const lighting = new deck.LightingEffect({
  ambient: new deck.AmbientLight({ color: [255, 255, 255], intensity: 1.0 }),
  dir1: new deck.DirectionalLight({ color: [180, 220, 255], intensity: 1.6, direction: [-3, -9, -4] }),
  dir2: new deck.DirectionalLight({ color: [255, 200, 220], intensity: 0.7, direction: [6, 4, -2] }),
});

function initMap() {
  const blank = { version: 8, sources: {}, layers: [{ id: 'bg', type: 'background', paint: { 'background-color': '#05080f' } }] };
  map = new maplibregl.Map({
    container: 'map', style: 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json',
    center: S.grid.center, zoom: 11.1, pitch: 55, bearing: -8, antialias: true, attributionControl: { compact: true },
  });
  let styled = false;
  map.on('style.load', () => { styled = true; });
  setTimeout(() => { if (!styled) map.setStyle(blank); }, 12000);   // bez interneta: tamna podloga
  overlay = new deck.MapboxOverlay({ interleaved: false, effects: [lighting], layers: [], getTooltip: tooltip,
    onClick: onMapClick, getCursor: ({ isHovering }) => isHovering ? 'pointer' : 'grab' });
  map.addControl(overlay);
  map.once('load', () => {
    map.easeTo({ bearing: -24, zoom: 11.3, duration: 5000, essential: true });
  });
}

function cellElevation(i) {
  if (!S.data) return 0;
  const L = S.data.load[i] / 100;
  return 15 + 520 * Math.pow(Math.min(L, 10), 0.85);
}
function cellColor(i) {
  if (!S.data) return [20, 40, 60, 140];
  const p = S.data.p[i] / 1000, a = S.data.actual[i];
  let c, alpha = 235;
  if (S.mode === 'p') {
    c = pColor(p); alpha = p < 0.2 ? 150 : 235;
  } else if (S.mode === 'actual') {
    c = a === 1 ? [240, 64, 80] : a === 0 ? [28, 96, 128] : [110, 110, 130]; alpha = a === 1 ? 235 : 150;
  } else {
    const pred = p >= S.thr;
    if (a === -1) { c = [110, 110, 130]; alpha = 120; }
    else if (pred && a === 1) c = [240, 64, 80];          // pogodak
    else if (pred && a === 0) c = [255, 181, 71];         // lažna uzbuna
    else if (!pred && a === 1) c = [167, 139, 250];       // propušteno
    else { c = [24, 54, 78]; alpha = 130; }
  }
  if (S.station != null && S.grid.station[i] !== S.station) { c = c.map((v) => v * 0.45); alpha *= 0.55; }
  if (S.focus === i + 1) c = c.map((v) => lerp(v, 255, 0.45));
  return [c[0], c[1], c[2], alpha];
}

const towerH = (s) => 1150 + 550 * ((S.capacity[s] || 1) - 1);
function buildLayers(now) {
  const stats = S.stats || [];
  const intro = ease(Math.min(1, S.intro));
  const layers = [
    new deck.PolygonLayer({
      id: 'cells', data: CELLS, getPolygon: (d) => d.poly, extruded: true, pickable: true, wireframe: false,
      getElevation: (d) => cellElevation(d.i), getFillColor: (d) => cellColor(d.i), elevationScale: intro,
      material: { ambient: 0.5, diffuse: 0.55, shininess: 30, specularColor: [70, 90, 120] },
      autoHighlight: true, highlightColor: [255, 255, 255, 70],
      updateTriggers: { getElevation: S.version, getFillColor: [S.version, S.mode, S.thr, S.focus, S.station] },
      transitions: { getElevation: { duration: 900, easing: ease }, getFillColor: { duration: 500 } },
    }),
    new deck.ColumnLayer({
      id: 'towers', data: S.grid.stations, diskResolution: 6, radius: 48, extruded: true, pickable: true,
      getPosition: (d) => [d.lon, d.lat], getElevation: (d) => towerH(d.idx) * intro,
      getFillColor: (d) => {
        const st = stats[d.idx];
        if (S.station === d.idx) return [255, 255, 255, 255];
        if (!st) return [62, 230, 255, 200];
        return st.level === 'alarm' ? [255, 77, 109, 255] : st.level === 'warn' ? [255, 181, 71, 240] : [62, 230, 255, 210];
      },
      material: { ambient: 0.8, diffuse: 0.4 },
      updateTriggers: { getFillColor: [S.version, S.thr, S.station], getElevation: [JSON.stringify(S.capacity), intro] },
      transitions: { getElevation: { duration: 1200, easing: ease }, getFillColor: 400 },
    }),
    new deck.ScatterplotLayer({     // svetlo na vrhu antene
      id: 'beacons', data: S.grid.stations, billboard: true, radiusUnits: 'pixels',
      getPosition: (d) => [d.lon, d.lat, towerH(d.idx) * intro + 30], getRadius: 3.2,
      getFillColor: (d) => { const st = stats[d.idx]; return !st ? [62, 230, 255] : st.level === 'alarm' ? [255, 120, 140] : st.level === 'warn' ? [255, 210, 120] : [160, 245, 255]; },
      updateTriggers: { getPosition: [JSON.stringify(S.capacity), intro], getFillColor: [S.version, S.thr] },
    }),
  ];
  // talasi uzbune oko antena u uzbuni
  const alarmed = stats.filter((s) => s.level === 'alarm').sort((a, b) => b.share - a.share || b.max - a.max)
    .slice(0, 12).map((s) => S.grid.stations[s.s]);                     // talasi samo kod 12 najugroženijih
  for (let k = 0; k < 2; k++) {
    const ph = ((now / 1600) + k * 0.5) % 1;
    layers.push(new deck.ScatterplotLayer({
      id: 'pulse' + k, data: alarmed, stroked: true, filled: false, radiusUnits: 'meters',
      getPosition: (d) => [d.lon, d.lat, towerH(d.idx) * intro], getRadius: 120, radiusScale: 1 + ph * 6,
      getLineColor: [255, 77, 109], lineWidthMinPixels: 1.6, opacity: (1 - ph) * 0.9,
      updateTriggers: { getPosition: JSON.stringify(S.capacity) },
    }));
  }
  // zeleni talas posle proširenja kapaciteta
  S.flashes = S.flashes.filter((f) => now - f.t0 < 1800);
  if (S.flashes.length) {
    layers.push(new deck.ScatterplotLayer({
      id: 'flash', data: S.flashes, stroked: true, filled: true, radiusUnits: 'meters',
      getPosition: (f) => { const st = S.grid.stations[f.s]; return [st.lon, st.lat, 60]; },
      getRadius: (f) => 150 + ease((now - f.t0) / 1800) * 2200, getFillColor: (f) => [57, 217, 138, 60 * (1 - (now - f.t0) / 1800)],
      getLineColor: (f) => [57, 217, 138, 255 * (1 - (now - f.t0) / 1800)], lineWidthMinPixels: 2.5,
      updateTriggers: { getRadius: now, getFillColor: now, getLineColor: now },
    }));
  }
  // lukovi od izabrane stanice ka njenim blokovima u uzbuni
  if (S.station != null && S.data) {
    const st = S.grid.stations[S.station];
    const arcs = ST_CELLS[S.station].filter((i) => S.data.p[i] / 1000 >= S.thr).map((i) => ({ i, p: S.data.p[i] / 1000 }));
    layers.push(new deck.ArcLayer({
      id: 'arcs', data: arcs, getSourcePosition: () => [st.lon, st.lat, towerH(S.station)],
      getTargetPosition: (d) => [...CENTERS[d.i], cellElevation(d.i)], getSourceColor: [62, 230, 255, 220],
      getTargetColor: (d) => [...pColor(d.p), 230], getWidth: 1.6, getHeight: 0.35,
      updateTriggers: { getTargetPosition: S.version, getTargetColor: S.version },
    }));
  }
  // scenariji: prsten i naziv iznad mesta događaja
  const evs = S.events.filter((e) => e.lat != null);
  if (evs.length) {
    const ph = (now / 2200) % 1;
    layers.push(new deck.ScatterplotLayer({
      id: 'ev-ring', data: evs, stroked: true, filled: false, radiusUnits: 'meters',
      getPosition: (e) => [e.lon, e.lat, 1500], getRadius: (e) => e.r * 1000, radiusScale: 1 + ph * 0.25,
      getLineColor: [167, 139, 250], lineWidthMinPixels: 2, opacity: 1 - ph * 0.7, parameters: { depthCompare: 'always' },
    }));
    layers.push(new deck.TextLayer({
      id: 'ev-text', data: evs, getPosition: (e) => [e.lon, e.lat, 1700], getText: (e) => e.name.toUpperCase(),
      getSize: 13, getColor: [230, 220, 255], fontWeight: 700, characterSet: 'auto', billboard: true,
      background: true, getBackgroundColor: [40, 20, 80, 200], backgroundPadding: [8, 4], fontFamily: 'system-ui, sans-serif',
      getTextAnchor: 'middle', getAlignmentBaseline: 'bottom', parameters: { depthCompare: 'always' },
    }));
  }
  return layers;
}

function frame(now) {
  if (S.intro < 1 && S.data) S.intro = Math.min(1, S.intro + 0.012);
  overlay.setProps({ layers: buildLayers(now) });
  requestAnimationFrame(frame);
}

function tooltip({ object, layer }) {
  if (!object || !S.data) return null;
  if (layer.id === 'cells') {
    const i = object.i, p = S.data.p[i] / 1000, a = S.data.actual[i], st = S.grid.stations[S.grid.station[i]];
    const real = a === 1 ? 'preopterećen' : a === 0 ? 'normalno' : 'nepoznato (scenario)';
    return { html: `<b>Blok #${i + 1}</b> · ${st.id}<br>predviđanje za ${hh(S.hour + 1)}: <b style="color:${pCss(p)}">p = ${fmt(p)}</b><br>` +
      `opterećenje sada: <b>${fmt(S.data.load[i] / 100)}×</b> praga<br>stvarno u ${hh(S.hour + 1)}: ${real}` };
  }
  if (layer.id === 'towers') {
    const st = S.stats[object.idx];
    return { html: `<b>${st.id}</b> · ${st.total} blokova<br>u uzbuni: <b>${st.n}</b> (${pct(st.share)})<br>kapacitet ×${fmt(st.cap, 1)}` };
  }
  return null;
}

function onMapClick(info) {
  if (!info.object) return;
  if (info.layer.id === 'cells') selectBlock(info.object.i + 1);
  else if (info.layer.id === 'towers') selectStation(info.object.idx, true);
}

// ---------------------------------------------------------------- poziv modela
async function refresh() {
  if (S.busy) { S.pending = true; return; }
  S.busy = true;
  try {
    const res = await api('/api/predict', { hour: S.hour, events: S.events, capacity: S.capacity, focus: S.focus });
    S.data = res; S.focusData = res.focus || null; S.version++;
    S.stats = stationStats();
    if (S.auto && autoOperate()) { S.busy = false; return refresh(); }
    renderAll();
  } catch (e) {
    toast('Greška servera: ' + e.message, 'alarm');
  } finally {
    S.busy = false;
    if (S.pending) { S.pending = false; refresh(); }
  }
}

function autoOperate() {
  const hit = S.stats.filter((s) => s.level === 'alarm' && s.cap < CAP_MAX);
  if (!hit.length) return false;
  hit.forEach((s) => { S.capacity[s.s] = Math.round((s.cap + CAP_STEP) * 10) / 10; S.flashes.push({ s: s.s, t0: performance.now() }); });
  toast(`<b>Auto-operater</b> proširio kapacitet ${hit.length} ${hit.length === 1 ? 'stanice' : 'stanica'} (+30%)`, 'ok');
  return true;
}

function expand(s, step = CAP_STEP) {
  const cur = S.capacity[s] || 1;
  if (cur >= CAP_MAX) { toast(`${S.grid.stations[s].id} je već na maksimumu (×${fmt(CAP_MAX, 1)})`); return; }
  S.capacity[s] = Math.round((cur + step) * 10) / 10;
  S.flashes.push({ s, t0: performance.now() });
  toast(`<b>${S.grid.stations[s].id}</b>: kapacitet proširen na ×${fmt(S.capacity[s], 1)}. Model ponovo računa…`, 'ok');
  refresh();
}
function resetCap(s) { delete S.capacity[s]; refresh(); }

// ---------------------------------------------------------------- izbor bloka / stanice
function selectBlock(cell) {
  S.focus = cell; S.station = S.grid.station[cell - 1];
  $('right').classList.remove('hidden');
  refresh();
}
function selectStation(s, fly) {
  S.station = s; S.focus = null; S.focusData = null;
  $('right').classList.remove('hidden');
  if (fly) { const st = S.grid.stations[s]; map.flyTo({ center: [st.lon, st.lat], zoom: 12.5, pitch: 58, duration: 1600 }); }
  if (S.data) { S.version++; renderAll(); }
}
function closeRight() { S.focus = null; S.station = null; S.focusData = null; $('right').classList.add('hidden'); S.version++; renderAll(); }

// ---------------------------------------------------------------- scenariji
function addPreset(pr) {
  if (S.events.some((e) => e.preset === pr.id)) { toast('Scenario je već aktivan', 'violet'); return; }
  const cells = cellsNear(pr.lat, pr.lon, pr.r);
  S.events.push({ id: ++S.evSeq, preset: pr.id, name: pr.name, cells, factors: pr.f, start: pr.start, end: pr.end, lat: pr.lat, lon: pr.lon, r: pr.r });
  S.hour = pr.start;
  map.flyTo({ center: [pr.lon, pr.lat], zoom: 12.4, pitch: 58, bearing: -30, duration: 2200 });
  toast(`<b>Scenario:</b> ${pr.name} (${cells.length} blokova) od ${hh(pr.start)}.<br>Model vidi događaj tek kad saobraćaj poraste, pa uzbunu daje za ${hh(pr.start + 1)}.`, 'violet');
  renderPresets(); refresh();
}
function addCustomEvent(cell) {
  const f = {}; SVC.forEach(([s]) => { f[s] = sliderFactor($('f_' + s).value); });
  const r = parseInt($('f_r').value, 10);
  const cells = ring(cell, r);
  const [lon, lat] = CENTERS[cell - 1];
  S.events.push({ id: ++S.evSeq, name: `Događaj · blok #${cell}`, cells, factors: f, start: S.hour, end: 99, lat, lon, r: 0.15 + r * 0.24 });
  toast(`<b>Događaj</b> u ${cells.length} ${cells.length === 1 ? 'bloku' : 'blokova'} od ${hh(S.hour)}: internet ×${fmt(f.internet, 1)}, SMS ×${fmt(f.sms, 1)}, pozivi ×${fmt(f.call, 1)}`, 'violet');
  renderPresets(); refresh();
}
const sliderFactor = (v) => Math.round(0.5 * Math.pow(20, v / 100) * 10) / 10;   // 0..100 -> ×0,5 .. ×10 (log skala)
function removeEvent(id) { S.events = S.events.filter((e) => e.id !== id); renderPresets(); refresh(); }

// ---------------------------------------------------------------- prikaz
function renderAll() {
  renderClock(); renderTimeline(); renderKpis(); renderFeed(); renderRight(); renderLegend();
}

function renderClock() {
  $('clockHour').textContent = hh(S.hour);
  $('clockNext').textContent = `${hh(S.hour + 1)}–${hh(S.hour + 2)}`;
}

function renderTimeline() {
  const tl = S.meta.timeline, mx = Math.max(...tl.map((t) => Math.max(t.alarms, t.actual)), 1);
  const el = $('timeline');
  if (!el.children.length) {
    tl.forEach((t, h) => {
      const c = document.createElement('div');
      c.className = 'tl-col';
      c.title = `${hh(h)} · uzbuna (model): ${t.alarms} · stvarno: ${t.actual}`;
      c.innerHTML = `<div class="tl-bar"></div><div class="tl-actual"></div><div class="tl-h">${h % 3 === 0 ? h : ''}</div>`;
      c.onclick = () => { S.hour = h; refresh(); };
      el.appendChild(c);
    });
  }
  [...el.children].forEach((c, h) => {
    const t = tl[h];
    const alarms = h === S.hour && S.data ? S.data.p.filter((v) => v / 1000 >= S.thr).length : t.alarms;
    c.querySelector('.tl-bar').style.height = (alarms / mx * 100) + '%';
    c.querySelector('.tl-actual').style.bottom = (t.actual / mx * 100) + '%';
    c.classList.toggle('cur', h === S.hour);
    const hasEv = S.events.some((e) => h >= e.start && h <= e.end);
    let dot = c.querySelector('.tl-ev');
    if (hasEv && !dot) { dot = document.createElement('div'); dot.className = 'tl-ev'; c.appendChild(dot); }
    if (!hasEv && dot) dot.remove();
  });
}

function renderKpis() {
  const p = S.data.p, a = S.data.actual;
  let alarms = 0, tp = 0, fp = 0, fn = 0;
  for (let i = 0; i < p.length; i++) {
    const pred = p[i] / 1000 >= S.thr;
    if (pred) alarms++;
    if (a[i] === -1) continue;
    if (pred && a[i] === 1) tp++; else if (pred) fp++; else if (a[i] === 1) fn++;
  }
  tween($('kpiAlarms'), alarms);
  const stAlarm = S.stats.filter((s) => s.level === 'alarm');
  tween($('kpiStations'), stAlarm.length);
  $('mPrec').textContent = tp + fp ? pct(tp / (tp + fp)) : '–';
  $('mRec').textContent = tp + fn ? pct(tp / (tp + fn)) : '–';
  $('mFp').textContent = fp.toLocaleString('sr-RS');
  $('mFn').textContent = fn.toLocaleString('sr-RS');
  const unknown = a.filter((v) => v === -1).length;
  $('metricHint').textContent = unknown ? `${unknown} blokova sa izmišljenim događajem nije u poređenju (stvarnost nepoznata)`
    : 'poređenje sa stvarnim podacima 07.11.2013. (test skup)';
  // obaveštenje o novim stanicama u uzbuni
  const ids = new Set(stAlarm.map((s) => s.s));
  const fresh = [...ids].filter((s) => !S.lastAlarmStations.has(s));
  if (fresh.length && S.lastAlarmStations.size + fresh.length > 0 && S.version > 1 && fresh.length <= 140) {
    if (fresh.length >= 3) toast(`<b>${hh(S.hour)}</b> · ${fresh.length} novih stanica u uzbuni za ${hh(S.hour + 1)}`, 'alarm');
    else fresh.forEach((s) => toast(`<b>${S.grid.stations[s].id}</b> u uzbuni: ${S.stats[s].n}/${S.stats[s].total} blokova, max p = ${fmt(S.stats[s].max)}`, 'alarm'));
  }
  S.lastAlarmStations = ids;
}

function renderFeed() {
  const rows = S.stats.filter((s) => s.level !== 'ok').sort((a, b) => b.share - a.share || b.max - a.max);
  $('feedHint').textContent = rows.length ? `${rows.length} stanica · prikazano ${Math.min(rows.length, 30)}` : '';
  if (!rows.length) { $('feedList').innerHTML = `<div class="feed-empty">Nema stanica u uzbuni za ${hh(S.hour + 1)}. Mreža radi normalno.</div>`; return; }
  $('feedList').innerHTML = rows.slice(0, 30).map((s) => `
    <div class="feed-row" data-s="${s.s}">
      <span class="dot ${s.level}"></span><b>${s.id}</b>
      <span>${s.n}/${s.total} blokova · max p ${fmt(s.max)}${s.cap > 1 ? ` · ×${fmt(s.cap, 1)}` : ''}</span>
      <span class="share"><i style="width:${s.share * 100}%"></i></span>
      <button data-expand="${s.s}">Proširi +30%</button>
    </div>`).join('');
  $('feedList').querySelectorAll('.feed-row').forEach((r) => {
    r.onclick = (e) => {
      const s = +r.dataset.s;
      if (e.target.dataset.expand != null) { e.stopPropagation(); expand(s); } else selectStation(s, true);
    };
  });
}

function renderLegend() {
  const L = $('legend');
  if (S.mode === 'p') {
    const g = P_STOPS.map(([p, c]) => `rgb(${c.join(',')}) ${p * 100}%`).join(',');
    L.innerHTML = `verovatnoća preopterećenja u t+1 (boja) · visina = opterećenje sada<div class="grad" style="background:linear-gradient(90deg,${g})"></div>
      <div class="ticks"><span>0</span><span>0,43</span><span>1</span></div>`;
  } else if (S.mode === 'actual') {
    L.innerHTML = cats([['#f04050', 'stvarno preopterećen u t+1'], ['#1c6080', 'normalno'], ['#6e6e82', 'nepoznato (izmišljen događaj)']]);
  } else {
    L.innerHTML = cats([['#f04050', 'pogodak: uzbuna i preopterećenje'], ['#ffb547', 'lažna uzbuna'], ['#a78bfa', 'propušteno preopterećenje'], ['#18364e', 'tačno: normalno']]);
  }
}
const cats = (list) => list.map(([c, t]) => `<div class="cat"><i style="background:${c}"></i>${t}</div>`).join('');

function renderPresets() {
  $('presets').innerHTML = PRESETS.map((p) => `
    <button class="preset ${S.events.some((e) => e.preset === p.id) ? 'active' : ''}" data-p="${p.id}">
      <span class="ic">${p.icon}</span><span>${p.name}<small>${p.where}</small></span></button>`).join('');
  $('presets').querySelectorAll('.preset').forEach((b) => { b.onclick = () => addPreset(PRESETS.find((p) => p.id === b.dataset.p)); });
  $('eventList').innerHTML = S.events.map((e) => `<div class="ev"><span>${e.name} · od ${hh(e.start)}${e.end < 99 ? ' do ' + hh(e.end) : ''}</span>
    <button data-id="${e.id}" title="Ukloni">&times;</button></div>`).join('');
  $('eventList').querySelectorAll('button').forEach((b) => { b.onclick = () => removeEvent(+b.dataset.id); });
}

// ---------- desni panel
function renderRight() {
  const R = $('rightContent');
  if (S.focus && S.focusData) R.innerHTML = blockHtml(S.focusData);
  else if (S.station != null) R.innerHTML = stationHtml(S.stats[S.station]);
  else return;
  R.querySelectorAll('[data-act]').forEach((b) => { b.onclick = () => actions[b.dataset.act](b.dataset); });
  R.querySelectorAll('.sliders input[type=range]').forEach((inp) => {
    inp.oninput = () => { $('v_' + inp.id.slice(2)).textContent = inp.id === 'f_r' ? ['samo blok', '+1 prsten', '+2 prstena'][inp.value] : '×' + fmt(sliderFactor(inp.value), 1); };
  });
}
const actions = {
  expand: (d) => expand(+d.s), reset: (d) => resetCap(+d.s), event: (d) => addCustomEvent(+d.cell),
  station: (d) => selectStation(+d.s, true), block: (d) => selectBlock(+d.cell),
};

function gauge(p) {
  const C = 2 * Math.PI * 46;
  return `<div class="gauge"><svg width="108" height="108"><circle class="track" cx="54" cy="54" r="46" fill="none" stroke-width="9"/>
    <circle class="val" cx="54" cy="54" r="46" fill="none" stroke-width="9" stroke-linecap="round" stroke="${pCss(p)}" style="color:${pCss(p)}"
    stroke-dasharray="${C}" stroke-dashoffset="${C * (1 - p)}"/></svg>
    <div class="num"><div>${fmt(p)}<small>verovatnoća</small></div></div></div>`;
}

function blockHtml(f) {
  const st = S.grid.stations[S.grid.station[f.cell - 1]], i = f.cell - 1;
  const alarm = f.p >= S.thr, a = S.data.actual[i];
  const real = a === -1 ? '<span class="chip">stvarnost nepoznata: izmišljen događaj</span>'
    : `<span class="chip ${a === 1 ? 'red' : 'green'}">stvarno u ${hh(S.hour + 1)}: ${a === 1 ? 'preopterećen' : 'normalno'}${(alarm === (a === 1)) ? ' ✓ model je u pravu' : ' ✗ model greši'}</span>`;
  const svc = SVC.map(([s, lbl]) => {
    const v = f.services[s], r = v.now / Math.max(v.cap, 1e-9), y = v.lag23 / Math.max(v.cap, 1e-9);
    const w = Math.min(r / 3, 1) * 100;
    return `<div class="svc"><span>${lbl}</span><div class="bar"><div class="fill" style="width:${w}%;background:${r > 1 ? 'var(--alarm)' : r > 0.8 ? 'var(--warn)' : 'var(--cyan)'}"></div>
      <div class="cap" style="left:${100 / 3}%" title="kapacitet (prag)"></div><div class="yday" style="left:${Math.min(y / 3, 1) * 100}%" title="juče u ciljni sat"></div></div>
      <span class="v">${fmt(r)}×</span></div>`;
  }).join('');
  const mx = Math.max(...f.contrib.map((c) => Math.abs(c.effect)), 0.01);
  const contrib = f.contrib.map((c) => {
    const w = Math.abs(c.effect) / mx * 50, pos = c.effect > 0;
    return `<div class="c"><span>${c.label}<br><small>vrednost ${fmt(c.value, 2)} · ${pos ? '+' : ''}${fmt(c.effect, 2)}</small></span>
      <div class="cb"><i style="${pos ? `left:50%;width:${w}%;background:var(--alarm);transform-origin:left` : `right:50%;width:${w}%;background:var(--ok);transform-origin:right`}"></i></div></div>`;
  }).join('');
  const cap = S.capacity[st.idx] || 1;
  return `
    <div class="r-title">Blok #${f.cell}</div>
    <div class="r-sub">stanica <a data-act="station" data-s="${st.idx}">${st.id}</a> · kapacitet ×${fmt(cap, 1)}</div>
    <div class="gauge-row">${gauge(f.p)}<div>
      <div class="status ${alarm ? 'alarm' : 'ok'}">${alarm ? 'UZBUNA' : 'NORMALNO'}</div>
      <div class="r-sub">predviđanje za ${hh(S.hour + 1)}–${hh(S.hour + 2)}<br>prag uzbune ${fmt(S.thr)}</div>${real}</div></div>

    <div class="section"><div class="section-title">Opterećenje sada (${hh(S.hour)}) / kapacitet</div>${svc}
      <div class="hint">bela crta = kapacitet (prag bloka) · ljubičasta tačka = juče u ciljni sat</div></div>

    <div class="section chart"><div class="section-title">Ceo dan za ovaj blok</div>${dayChart(f.series)}
      <div class="lg"><span style="color:var(--cyan)">━ verovatnoća modela</span><span>▮ opterećenje sada</span>
      <span style="color:var(--alarm)">● stvarno preopterećen u t+1</span></div></div>

    <div class="section contrib"><div class="section-title">Zašto model tako misli</div>${contrib}
      <div class="hint">doprinos atributa (log-šansa, LightGBM): crveno gura ka preopterećenju, zeleno ka normalnom</div></div>

    <div class="section sliders"><div class="section-title">Simuliraj događaj <span class="tag">od ${hh(S.hour)}</span></div>
      ${SVC.map(([s, lbl]) => `<div class="sl"><span>${lbl}</span><input type="range" id="f_${s}" min="0" max="100" value="${s === 'internet' ? 70 : 60}"><b id="v_${s}">×${fmt(sliderFactor(s === 'internet' ? 70 : 60), 1)}</b></div>`).join('')}
      <div class="sl"><span>područje</span><input type="range" id="f_r" min="0" max="2" step="1" value="1"><b id="v_r" style="font-size:10px">+1 prsten</b></div>
      <div class="row-btns"><button class="btn violet" data-act="event" data-cell="${f.cell}">Pokreni događaj</button></div></div>

    <div class="section"><div class="section-title">Akcija operatera</div>
      <div class="row-btns"><button class="btn green" data-act="expand" data-s="${st.idx}">Proširi kapacitet ${st.id} (+30%)</button></div>
      ${cap > 1 ? `<div class="row-btns"><button class="btn dark" data-act="reset" data-s="${st.idx}">Vrati kapacitet na ×1,0</button></div>` : ''}
      <div class="hint">Proširenje podiže nivo (prag) svih blokova stanice. Model tada vidi manji odnos saobraćaj / nivo i sam spušta verovatnoću.</div></div>`;
}

function dayChart(se) {
  const W = 328, H = 120, L = 22, B = 16, T = 8, n = se.p.length;
  const x = (k) => L + k * (W - L - 6) / (n - 1), y = (v) => T + (1 - v) * (H - T - B);
  const lmax = Math.max(1.5, ...se.load.map((v) => Math.min(v, 6)));
  const bw = (W - L - 6) / n * 0.62;
  const bars = se.load.map((v, k) => { const h = Math.min(v, 6) / lmax * (H - T - B); return `<rect x="${x(k) - bw / 2}" y="${H - B - h}" width="${bw}" height="${h}" rx="1.5" fill="rgba(140,170,210,.22)"/>`; }).join('');
  const line = se.p.map((v, k) => `${k ? 'L' : 'M'}${x(k).toFixed(1)},${y(v).toFixed(1)}`).join('');
  const dots = se.p.map((v, k) => se.actual[k] > 1 ? `<circle cx="${x(k)}" cy="${y(v)}" r="3.2" fill="#ff4d6d"/>` : `<circle cx="${x(k)}" cy="${y(v)}" r="2.4" fill="#0b1424" stroke="#3ee6ff" stroke-width="1.2"/>`).join('');
  return `<svg viewBox="0 0 ${W} ${H}">
    ${[0, 0.5, 1].map((v) => `<line x1="${L}" x2="${W - 6}" y1="${y(v)}" y2="${y(v)}" stroke="rgba(120,200,255,.08)"/><text x="2" y="${y(v) + 3}" font-size="8" fill="#8a9bb6">${fmt(v, 1)}</text>`).join('')}
    ${bars}
    <line x1="${L}" x2="${W - 6}" y1="${y(S.thr)}" y2="${y(S.thr)}" stroke="#ffb547" stroke-dasharray="3 3" opacity=".7"/>
    <rect x="${x(S.hour) - bw / 2 - 2}" y="${T - 4}" width="${bw + 4}" height="${H - T - B + 4}" rx="3" fill="rgba(62,230,255,.12)" stroke="rgba(62,230,255,.5)"/>
    <path d="${line}" fill="none" stroke="#3ee6ff" stroke-width="1.8" stroke-linejoin="round"/>
    ${dots}
    ${[0, 6, 12, 18, 22].map((k) => `<text x="${x(k)}" y="${H - 3}" font-size="8" fill="#8a9bb6" text-anchor="middle">${k}h</text>`).join('')}
  </svg>`;
}

function stationHtml(st) {
  const cells = ST_CELLS[st.s].map((i) => ({ cell: i + 1, p: S.data.p[i] / 1000 })).sort((a, b) => b.p - a.p).slice(0, 8);
  const color = st.level === 'alarm' ? 'var(--alarm)' : st.level === 'warn' ? 'var(--warn)' : 'var(--ok)';
  return `
    <div class="r-title">${st.id}</div>
    <div class="r-sub">izmišljena bazna stanica · pokriva ${st.total} blokova · kapacitet ×${fmt(st.cap, 1)}</div>
    <div class="gauge-row">${gauge(st.share)}<div>
      <div class="status" style="color:${color}">${st.level === 'alarm' ? 'UZBUNA' : st.level === 'warn' ? 'UPOZORENJE' : 'NORMALNO'}</div>
      <div class="r-sub">${st.n} od ${st.total} blokova u uzbuni za ${hh(S.hour + 1)}<br>najveća verovatnoća ${fmt(st.max)}</div></div></div>
    <div class="hint">Krug pokazuje udeo blokova stanice u uzbuni. Uzbuna stanice: bar ${pct(STATION_ALARM)} blokova, upozorenje: bar ${pct(STATION_WARN)}.</div>
    <div class="section"><div class="section-title">Akcija operatera</div>
      <div class="row-btns"><button class="btn green" data-act="expand" data-s="${st.s}">Proširi kapacitet (+30%)</button></div>
      ${st.cap > 1 ? `<div class="row-btns"><button class="btn dark" data-act="reset" data-s="${st.s}">Vrati na ×1,0</button></div>` : ''}</div>
    <div class="section"><div class="section-title">Najugroženiji blokovi</div>
      ${cells.map((c) => `<div class="list-blk" data-act="block" data-cell="${c.cell}"><span>Blok #${c.cell}</span><b style="color:${pCss(c.p)}">p = ${fmt(c.p)}</b></div>`).join('')}</div>`;
}

// ---------------------------------------------------------------- kontrole
let playTimer = null;
function setPlaying(on) {
  S.playing = on;
  $('playBtn').classList.toggle('on', on);
  $('playBtn').innerHTML = on ? '&#x23F8;' : '&#x25B6;';
  clearInterval(playTimer);
  if (on) playTimer = setInterval(() => { S.hour = (S.hour + 1) % S.meta.hours.length; refresh(); }, 3600 / S.speed);
}

function bindControls() {
  $('playBtn').onclick = () => setPlaying(!S.playing);
  $('prevBtn').onclick = () => { S.hour = (S.hour + S.meta.hours.length - 1) % S.meta.hours.length; refresh(); };
  $('nextBtn').onclick = () => { S.hour = (S.hour + 1) % S.meta.hours.length; refresh(); };
  $('speed').oninput = (e) => { S.speed = +e.target.value; if (S.playing) setPlaying(true); };
  $('thr').oninput = (e) => {
    S.thr = +e.target.value; $('thrVal').textContent = fmt(S.thr);
    S.stats = stationStats(); S.version++; renderAll();
  };
  $('modeSeg').querySelectorAll('button').forEach((b) => {
    b.onclick = () => { S.mode = b.dataset.mode; $('modeSeg').querySelectorAll('button').forEach((x) => x.classList.toggle('on', x === b)); renderLegend(); };
  });
  $('autoOp').onchange = (e) => { S.auto = e.target.checked; if (S.auto) refresh(); };
  $('resetBtn').onclick = () => { S.events = []; S.capacity = {}; renderPresets(); toast('Scenario resetovan: stvarni podaci 07.11.2013.'); refresh(); };
  $('closeRight').onclick = closeRight;
  document.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT') return;
    if (e.code === 'Space') { e.preventDefault(); setPlaying(!S.playing); }
    if (e.code === 'ArrowRight') $('nextBtn').click();
    if (e.code === 'ArrowLeft') $('prevBtn').click();
    if (e.code === 'Escape') closeRight();
  });
}

// ---------------------------------------------------------------- start
(async function main() {
  try {
    const [grid, meta] = await Promise.all([fetch('data/grid.json').then((r) => r.json()), api('/api/meta')]);
    S.grid = grid; S.meta = meta; S.thr = Math.round(meta.alarm_threshold * 100) / 100;
    $('thr').value = S.thr; $('thrVal').textContent = fmt(S.thr);
    $('modelTag').textContent = `LightGBM + selekcija (25 atr.) · AP test ${fmt(meta.ap_test, 3)}`;
    buildGrid(grid); initMap(); bindControls(); renderPresets();
    // prečice preko URL-a, npr. ?h=19&preset=sansiro&blok=5060&mode=errors (za prezentaciju)
    const q = new URLSearchParams(location.search);
    if (q.has('still')) S.intro = 1;
    if (q.has('h')) S.hour = Math.max(0, Math.min(meta.hours.length - 1, +q.get('h')));
    if (q.has('mode')) { S.mode = q.get('mode'); $('modeSeg').querySelectorAll('button').forEach((x) => x.classList.toggle('on', x.dataset.mode === S.mode)); }
    if (q.has('preset')) { const pr = PRESETS.find((p) => p.id === q.get('preset')); if (pr) addPreset(pr); }
    if (q.has('h')) S.hour = Math.max(0, Math.min(meta.hours.length - 1, +q.get('h')));
    if (q.has('stanica')) selectStation(+q.get('stanica'), true);
    if (q.has('blok')) { S.focus = +q.get('blok'); S.station = S.grid.station[S.focus - 1]; $('right').classList.remove('hidden'); }
    await refresh();
    $('loading').classList.add('done');
    requestAnimationFrame(frame);
    setTimeout(() => toast('Klikni na <b>blok</b> ili <b>antenu</b>, pokreni <b>scenario</b> levo ili pusti dan (razmak).'), 1500);
  } catch (e) {
    $('loading').innerHTML = `<div style="color:#ff4d6d">Server nije dostupan: ${e.message}</div><div>Pokreni: venv/bin/python simulacija/server.py</div>`;
  }
})();
