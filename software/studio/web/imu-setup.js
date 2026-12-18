// IMU Setup wizard: step rail, board placement (photos, Claude photo check, tip check), HOME level,
// write to robotd and the 30 s acceptance test. Backend: studio/imu_setup.py, imu_home.py, imu_quality.py.
// Nothing here writes calibration on its own: writes go through the existing robotd verification and commit paths.
import { html, useState, useEffect, useRef } from './vendor/preact-htm.module.js';
import { TwoStep } from './confirm.js';

export const DIRS = { forward: [1, 0, 0], back: [-1, 0, 0], left: [0, 1, 0], right: [0, -1, 0], up: [0, 0, 1], down: [0, 0, -1] };
const WORD = { forward: 'Forward (beak)', back: 'Back (tail)', left: "Duck's left", right: "Duck's right", up: 'Up (head)', down: 'Down (feet)' };
const SHORT = { forward: 'forward', back: 'back', left: 'left', right: 'right', up: 'up', down: 'down' };
const VISIBLE = new Set(['forward', 'left', 'up']);

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const add = (a, b, s = 1) => [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s];
const norm = (a) => Math.hypot(a[0], a[1], a[2]);
const unit = (a) => { const n = norm(a); return n > 1e-9 ? a.map((x) => x / n) : null; };
const deg = (r) => r * 180 / Math.PI;
const angle = (a, b) => { const ua = unit(a), ub = unit(b); return ua && ub ? deg(Math.acos(Math.max(-1, Math.min(1, dot(ua, ub))))) : null; };
const fmt = (v, d = 1) => (typeof v === 'number' && isFinite(v) ? v.toFixed(d) : '—');
const sgn = (v, d = 1) => (typeof v === 'number' && isFinite(v) ? `${v >= 0 ? '+' : ''}${v.toFixed(d)}` : '—');
const okVec = (v) => Array.isArray(v) && v.length === 3 && v.every((x) => typeof x === 'number' && isFinite(x));
export function qMul(a, b) {
  return [a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3], a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
    a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1], a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0]];
}
export const qConj = (q) => [q[0], -q[1], -q[2], -q[3]];
const perpendicular = (f, c) => Math.abs(dot(DIRS[f], DIRS[c])) < 1e-9;

// ---------------- Step rail ----------------

export function setupSteps(imu, st) {
  const s = imu?.setup || {};
  const verified = imu?.mount?.verified === true;
  const res = imu?.home_live?.residual?.deg;
  const ready = imu?.ready_for_policy?.ok === true;
  return [
    { id: 'place', n: 1, title: 'Where is the IMU?', done: !!s.picked && (s.tip?.matches === true || s.photo_check?.agrees === true && !s.photo_check?.stale) },
    { id: 'calib', n: 2, title: 'Calibrate', done: verified && typeof res === 'number' && res <= 1.0 },
    { id: 'write', n: 3, title: 'Save to robotd', done: verified },
    { id: 'accept', n: 4, title: 'Ready for policy', done: ready },
  ];
}

export function SetupRail({ imu, st }) {
  const steps = setupSteps(imu, st);
  const next = steps.find((x) => !x.done);
  const go = (id) => document.querySelector(`[data-imu-step="${id}"]`)?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  return html`<nav class="imu-rail board" aria-label="IMU setup steps" data-armature-id="imu.setup.rail">
    <div class="imu-rail-h"><b>IMU Setup</b><span class="sv-small">${next ? `Next: Step ${next.n}, ${next.title}` : 'All steps done'}</span></div>
    <ol>${steps.map((x) => html`<li key=${x.id} class=${x.done ? 'done' : x === next ? 'next' : ''}>
      <button type="button" onClick=${() => go(x.id)} data-armature-id=${`imu.setup.goto.${x.id}`}>
        <span class="imu-rail-n" aria-hidden="true">${x.done ? '✓' : x.n}</span><span>${x.title}</span></button></li>`)}</ol>
  </nav>`;
}

export function StepHead({ n, title, done, children }) {
  return html`<h3><span class=${'imu-step-n' + (done ? ' done' : '')} aria-hidden="true">${done ? '✓' : n}</span>
    <span>Step ${n} · ${title}</span>${children}</h3>`;
}

// ---------------- Board sketch (isometric trunk + board) ----------------

const H = [0.85, 0.7, 1.05];       // Trunk half sizes along x (forward), y (left), z (up)
function proj(p) { return [130 + (p[0] - p[1]) * 0.866 * 62, 128 + ((p[0] + p[1]) * 0.5 - p[2]) * 62]; }
const P = (p) => proj(p).map((v) => v.toFixed(1)).join(',');

export function BoardSketch({ face, connector }) {
  const box = [];
  const C = (sx, sy, sz) => [sx * H[0], sy * H[1], sz * H[2]];
  const faces = [
    { n: 'forward', pts: [C(1, -1, -1), C(1, 1, -1), C(1, 1, 1), C(1, -1, 1)] },
    { n: 'left', pts: [C(-1, 1, -1), C(1, 1, -1), C(1, 1, 1), C(-1, 1, 1)] },
    { n: 'up', pts: [C(-1, -1, 1), C(1, -1, 1), C(1, 1, 1), C(-1, 1, 1)] },
  ];
  for (const f of faces) box.push(html`<polygon class=${'bs-face ' + f.n} points=${f.pts.map(P).join(' ')} />`);
  let board = null;
  if (face && connector && perpendicular(face, connector)) {
    const z = DIRS[face], y = DIRS[connector].map((v) => -v), x = cross(y, z);
    const k = z.findIndex((v) => v !== 0);
    const center = z.map((v, i) => v * (H[i] + 0.03));
    const L = Math.min(0.62, (k === 0 ? Math.min(H[1], H[2]) : k === 1 ? Math.min(H[0], H[2]) : Math.min(H[0], H[1])) * 0.85);
    const W = L * 0.55;
    const corner = (a, b) => add(add(center, x, a * L), y, b * W);
    const pts = [corner(-1, -1), corner(1, -1), corner(1, 1), corner(-1, 1)];
    const hidden = !VISIBLE.has(face);
    const e0 = corner(-0.8, -1), e1 = corner(0.8, -1);     // Connector edge is the -Y edge
    const plugs = [-0.45, 0.2].map((a) => [add(corner(a - 0.14, -1), y, 0.0), add(corner(a + 0.14, -1), y, 0.0),
      add(corner(a + 0.14, -1), y, -0.16), add(corner(a - 0.14, -1), y, -0.16)]);
    const chip = [add(add(center, x, 0.12), y, 0.06), add(add(center, x, 0.32), y, 0.06), add(add(center, x, 0.32), y, 0.26), add(add(center, x, 0.12), y, 0.26)];
    board = html`<g class=${'bs-board' + (hidden ? ' hidden' : '')}>
      <polygon points=${pts.map(P).join(' ')} />
      ${plugs.map((pl) => html`<polygon class="bs-plug" points=${pl.map(P).join(' ')} />`)}
      <line class="bs-edge" x1=${proj(e0)[0]} y1=${proj(e0)[1]} x2=${proj(e1)[0]} y2=${proj(e1)[1]} />
      ${hidden ? null : html`<polygon class="bs-chip" points=${chip.map(P).join(' ')} />`}
    </g>`;
  }
  const front0 = [H[0], 0, 0], front1 = [H[0] + 0.75, 0, 0];
  const up0 = [0, 0, H[2]], up1 = [0, 0, H[2] + 0.55];
  const hiddenNote = face && !VISIBLE.has(face);
  return html`<svg class="imu-sketch" viewBox="0 0 260 268" role="img"
    aria-label=${face && connector ? `Board on the ${face} side of the trunk, chip side facing ${face}, connector edge pointing ${connector}` : 'Duck trunk'}>
    <defs><marker id="bs-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 z" class="bs-arrowhead" /></marker></defs>
    ${box}
    ${board}
    <line class="bs-axis" x1=${proj(front0)[0]} y1=${proj(front0)[1]} x2=${proj(front1)[0]} y2=${proj(front1)[1]} marker-end="url(#bs-arrow)" />
    <text class="bs-lbl" x=${proj(front1)[0] + 4} y=${proj(front1)[1] + 12}>Beak</text>
    <line class="bs-axis" x1=${proj(up0)[0]} y1=${proj(up0)[1]} x2=${proj(up1)[0]} y2=${proj(up1)[1]} marker-end="url(#bs-arrow)" />
    <text class="bs-lbl" x=${proj(up1)[0] + 6} y=${proj(up1)[1] + 4}>Head</text>
    <text class="bs-lbl" x=${proj([0, H[1], -H[2] * 0.2])[0] - 74} y=${proj([0, H[1], -H[2] * 0.2])[1]}>Duck's left</text>
    ${hiddenNote ? html`<text class="bs-note" x="130" y="262" text-anchor="middle">Board is on the far (${face}) side: dashed</text>` : null}
  </svg>`;
}

// ---------------- Photos ----------------

async function shrink(file, max = 1600) {
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = url; });
    const s = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
    const c = document.createElement('canvas');
    c.width = Math.round(img.naturalWidth * s); c.height = Math.round(img.naturalHeight * s);
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
    return c.toDataURL('image/jpeg', 0.85);
  } finally { URL.revokeObjectURL(url); }
}

function Verdict({ v, setup, onUse }) {
  if (!v) return null;
  const sugg = v.face in DIRS && v.connector in DIRS ? `chip side ${SHORT[v.face]}, connector edge ${SHORT[v.connector]}` : null;
  const flag = (k, label) => (v[k] === 'no' ? html`<li class="bad">${label}: no</li>` : v[k] === 'unsure' ? html`<li>${label}: unsure</li>` : null);
  return html`<div class=${'imu-verdict ' + (v.stale ? 'stale' : v.agrees ? 'ok' : 'warn')} role="status" data-armature-id="imu.setup.photo_verdict">
    <b>${v.stale ? 'Photos or pick changed since this check' : v.agrees ? '✓ Claude agrees with your pick' : sugg ? 'Claude sees it differently' : 'Claude is not sure'}</b>
    ${sugg && !v.agrees ? html`<span>From the photos: ${sugg} (confidence ${Math.round((v.confidence || 0) * 100)}%).</span>` : null}
    ${v.notes ? html`<span class="sv-small">${v.notes}</span>` : null}
    <ul>${flag('on_trunk', 'Fixed to the trunk')}${flag('rigid', 'Mounted rigidly')}</ul>
    ${sugg && !v.agrees && !v.stale ? html`<button class="btn-light" onClick=${() => onUse(v.face, v.connector)}>Use Claude's suggestion</button>` : null}
    <span class="sv-small">Advisory only: the tip check below measures the real orientation${v.model ? ` · ${v.model}` : ''}.</span>
  </div>`;
}

function Photos({ setup, link, api, live, aiConnected }) {
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState(null);
  const input = useRef(null);
  const photos = setup?.photos || [];
  const full = photos.length >= (setup?.max_photos || 4);
  const add = async (files) => {
    setMsg(null);
    for (const f of Array.from(files || []).slice(0, (setup?.max_photos || 4) - photos.length)) {
      setBusy('Uploading…');
      try {
        const data = await shrink(f);
        const r = await api('/api/imu/photo', { data }, 30000);
        if (!r.ok) { setMsg({ ok: false, text: r.error || 'Upload failed' }); break; }
      } catch { setMsg({ ok: false, text: 'Could not read that photo: try a JPEG or PNG' }); break; }
    }
    setBusy('');
    if (input.current) input.current.value = '';
  };
  const del = async (id) => { const r = await link.cmd('imu.op', { op: 'photo-delete', id }, 8000); if (!r.ok) setMsg({ ok: false, text: r.reason || 'Delete failed' }); };
  const check = async () => {
    setBusy('Claude is looking at your photos…'); setMsg(null);
    const r = await link.cmd('imu.op', { op: 'photo-check' }, 75000);
    setBusy('');
    if (!r.ok) setMsg({ ok: false, text: r.reason || r.error || 'Photo check failed' });
  };
  return html`<div class="imu-photos" data-armature-id="imu.setup.photos">
    <div class="imu-sub-h"><b>Photos of the board</b><span class="sv-small">${photos.length}/${setup?.max_photos || 4} · stored on this duck only</span></div>
    <p class="sv-small">Take 1 to 3 photos: the whole duck from the side with the board visible, and a close-up showing the chip side and the connector edge.
      Point the beak to the left of the frame if you can.</p>
    <div class="imu-thumbs">
      ${photos.map((p) => html`<figure key=${p.id} class="imu-thumb">
        <a href=${`/api/imu/photo?id=${p.id}`} target="_blank" rel="noopener"><img src=${`/api/imu/photo?id=${p.id}`} alt="IMU board photo" loading="lazy" /></a>
        <button type="button" class="imu-thumb-x" aria-label="Delete photo" onClick=${() => del(p.id)} disabled=${!!busy || live === false}>×</button></figure>`)}
      ${full ? null : html`<label class=${'imu-thumb add' + (busy || live === false ? ' off' : '')}>
        <input ref=${input} type="file" accept="image/*" capture="environment" multiple disabled=${!!busy || live === false}
          onChange=${(e) => add(e.target.files)} data-armature-id="imu.setup.photo_add" />
        <span>+ Add photo</span></label>`}
    </div>
    <div class="imu-actions">
      <button class="btn-dark" disabled=${!photos.length || !setup?.picked || !!busy || live === false || !aiConnected}
        onClick=${check} data-armature-id="imu.setup.photo_check">Ask Claude to check</button>
      ${busy ? html`<span class="sv-small" role="status">${busy}</span>`
        : !aiConnected ? html`<span class="sv-small">Needs an AI key: <a href="#/settings">Settings → AI</a> (Claude reads photos). You can still use the tip check.</span>`
        : !setup?.picked ? html`<span class="sv-small">Pick the placement first, then Claude compares it with the photos.</span>` : null}
    </div>
    ${msg ? html`<p class=${msg.ok ? 'sv-small' : 'sv-warn'} role="alert">${msg.text}</p>` : null}
  </div>`;
}

// ---------------- Tip check ----------------

const TIP = { still_s: 1.5, still_spread: 1.5, tilt_min: 12, tilt_max: 35, hold_s: 0.8, hold_band: 1.8 };
const freshTip = () => ({ phase: 'idle', still: [], seg: [], g0: null, tilt: 0, hold: 0, last: null, t0: 0 });

function meanDir(gs) { return unit(gs.reduce((s, g) => add(s, g), [0, 0, 0])); }

export function feedTip(T, g, now) {
  if (!['still', 'tip'].includes(T.phase) || !okVec(g)) return false;
  const key = g.map((x) => x.toFixed(5)).join(',');
  if (key === T.last) return false;
  T.last = key;
  const s = { t: now - T.t0, g: unit(g) };
  if (T.phase === 'still') {
    T.still.push(s);
    const m = meanDir(T.still.map((x) => x.g));
    if (T.still.some((x) => angle(m, x.g) > TIP.still_spread)) { T.still = [s]; return true; }
    if (s.t - T.still[0].t >= TIP.still_s && T.still.length >= 10) { T.g0 = m; T.phase = 'tip'; T.seg = []; }
    return true;
  }
  T.seg.push(s);
  if (T.seg.length > 200) T.seg.splice(0, T.seg.length - 200);
  T.tilt = angle(T.g0, s.g) || 0;
  let i = T.seg.length - 1;
  while (i > 0 && angle(T.seg[i - 1].g, s.g) <= TIP.hold_band) i--;
  const hold = T.seg.slice(i);
  const span = hold[hold.length - 1].t - hold[0].t;
  T.hold = T.tilt >= TIP.tilt_min && T.tilt <= TIP.tilt_max ? Math.min(1, span / TIP.hold_s) : 0;
  if (T.hold >= 1 && hold.length >= 5) T.phase = 'send';
  return true;
}

function tipSamples(T) {
  return [...T.still.map((x) => ({ step: 'still', t: +x.t.toFixed(3), g: x.g.map((v) => +v.toFixed(6)) })),
    ...T.seg.map((x) => ({ step: 'fwd', t: +x.t.toFixed(3), g: x.g.map((v) => +v.toFixed(6)) }))];
}

function TipCheck({ setup, st, imu, link, live, detectOnly = false, onDetected }) {
  const T = useRef(freshTip());
  const [, bump] = useState(0);
  const [out, setOut] = useState(null);
  const g = st?.joints_age_ms != null && st.joints_age_ms < 1500 && okVec(st?.gravity) ? st.gravity : okVec(imu?.gravity) ? imu.gravity : null;
  useEffect(() => { if (feedTip(T.current, g, performance.now() / 1000)) bump((n) => n + 1); }, [g?.[0], g?.[1], g?.[2]]);
  const phase = T.current.phase;
  useEffect(() => {
    if (phase !== 'send') return;
    T.current.phase = 'wait';
    link.cmd('imu.op', { op: 'setup-tip', samples: tipSamples(T.current), detect_only: detectOnly, board: setup?.board || setup?.default_board }, 15000).then((r) => {
      T.current.phase = r.ok ? 'done' : 'error';
      setOut(r.ok ? r.data : { error: r.reason || r.error || 'Tip check failed' });
      if (r.ok && detectOnly && onDetected) onDetected(r.data?.tip);
      bump((n) => n + 1);
    });
  }, [phase]);
  const start = () => { Object.assign(T.current, freshTip(), { phase: 'still', t0: performance.now() / 1000 }); setOut(null); bump((n) => n + 1); };
  const cancel = () => { T.current = freshTip(); setOut(null); bump((n) => n + 1); };
  const t = T.current;
  const tip = out?.tip;
  const near = tip?.placement;
  const running = ['still', 'tip', 'send', 'wait'].includes(t.phase);
  const words = t.phase === 'still' ? 'Hold the duck still and upright…'
    : t.phase === 'tip' ? (t.tilt < TIP.tilt_min ? `Now tip the beak down (${fmt(t.tilt, 0)}° of 15–30°)` : t.tilt > TIP.tilt_max ? 'Too far: ease back to 15–30°' : 'Hold it there…')
    : t.phase === 'send' || t.phase === 'wait' ? 'Working it out…' : '';
  return html`<div class="imu-tip" data-armature-id=${detectOnly ? 'imu.setup.detect' : 'imu.setup.tip'}>
    ${running ? html`<div class="imu-tip-live" role="status"><span>${words}</span>
        ${t.phase === 'tip' ? html`<span class="imu-bar small"><span style=${{ width: `${Math.round(t.hold * 100)}%` }}></span></span>` : null}
        <button class="btn-light" onClick=${cancel}>Cancel</button></div>`
      : html`<div class="imu-actions">
        <button class=${detectOnly ? 'btn-light' : 'btn-dark'} disabled=${live === false || !g || (!detectOnly && !setup?.picked)} onClick=${start}
          data-armature-id=${detectOnly ? 'imu.setup.detect_start' : 'imu.setup.tip_start'}>${detectOnly ? 'Detect by tipping' : 'Start tip check'}</button>
        ${!g ? html`<span class="sv-small">Waiting for IMU readings from robotd…</span>` : null}</div>`}
    ${out?.error ? html`<p class="sv-warn" role="alert">${out.error}</p>` : null}
    ${tip && !detectOnly ? html`<p class=${tip.matches ? 'imu-ok' : 'sv-warn'} role="status">${tip.matches
      ? `✓ The real tilt matches your pick (${near?.off_deg != null ? `${fmt(near.off_deg)}° from a right angle` : 'measured'}).`
      : near ? `The real tilt says: chip side ${SHORT[near.face]}, connector edge ${SHORT[near.connector]}. That does not match your pick.` : 'Studio could not place this board automatically.'}</p>
      ${!tip.matches && near ? html`<button class="btn-light" onClick=${() => link.cmd('imu.op', { op: 'setup-place', board: setup.board, face: near.face, connector: near.connector, how: 'measured' }, 8000)}>
        Use the measured placement</button>` : null}` : null}
  </div>`;
}

// ---------------- Step 1: placement ----------------

export function PlacementCard({ imu, st, link, api, live, aiConnected }) {
  const s = imu?.setup;
  const [board, setBoard] = useState(null);
  const [face, setFace] = useState(null);
  const [conn, setConn] = useState(null);
  const [msg, setMsg] = useState(null);
  useEffect(() => { setBoard(s?.board || null); setFace(s?.face || null); setConn(s?.connector || null); }, [s?.board, s?.face, s?.connector]);
  if (!s) return null;
  const b = board || s.default_board;
  const dirty = (b !== s.board) || face !== s.face || conn !== s.connector;
  const save = async (f = face, c = conn, how = 'picked') => {
    setMsg(null);
    const r = await link.cmd('imu.op', { op: 'setup-place', board: b, face: f, connector: c, how }, 8000);
    if (!r.ok) setMsg({ ok: false, text: r.reason || 'Could not save' });
  };
  const steps = setupSteps(imu, st);
  const pc = s.photo_check;
  const cur = s.current_vs_predicted_deg;
  return html`<section class="board imu-card" data-imu-step="place" data-armature-id="imu.setup.place">
    <${StepHead} n=${1} title="Where is the IMU board?" done=${steps[0].done} />
    <p class="sv-small">The policy needs to know how the IMU board sits in the trunk. Pick it on the drawing, add photos for Claude to double-check,
      then confirm with one real tilt. Nothing is written to the duck in this step.</p>
    <div class="imu-place">
      <${BoardSketch} face=${face} connector=${conn} />
      <div class="imu-place-pick">
        <label class="imu-field">Board
          <select value=${b} onChange=${(e) => setBoard(e.target.value)} data-armature-id="imu.setup.board">
            ${(s.boards || []).map((x) => html`<option value=${x.id}>${x.label}</option>`)}
          </select></label>
        <p class="sv-small">${(s.boards || []).find((x) => x.id === b)?.note || ''}</p>
        <div class="imu-field">Chip side faces
          <div class="imu-chips">${Object.keys(DIRS).map((d) => html`<button type="button" aria-pressed=${face === d}
            class=${'imu-chipbtn' + (face === d ? ' on' : '')} onClick=${() => { setFace(d); if (conn && !perpendicular(d, conn)) setConn(null); }}
            data-armature-id=${`imu.setup.face.${d}`}>${WORD[d]}</button>`)}</div></div>
        <div class="imu-field">Connector edge points
          <div class="imu-chips">${Object.keys(DIRS).map((d) => html`<button type="button" aria-pressed=${conn === d}
            disabled=${!face || !perpendicular(face, d)} class=${'imu-chipbtn' + (conn === d ? ' on' : '')} onClick=${() => setConn(d)}
            data-armature-id=${`imu.setup.connector.${d}`}>${WORD[d]}</button>`)}</div></div>
        <div class="imu-actions">
          <button class="btn-dark" disabled=${!face || !conn || !dirty || live === false} onClick=${() => save()}
            data-armature-id="imu.setup.place_save">${s.picked && !dirty ? 'Saved' : 'Save placement'}</button>
          <${TipCheck} setup=${s} st=${st} imu=${imu} link=${link} live=${live} detectOnly=${true}
            onDetected=${(tip) => { const p = tip?.placement; if (p) { setFace(p.face); setConn(p.connector); } }} />
        </div>
        ${s.picked && typeof cur === 'number' && cur > 20 ? html`<p class="sv-warn">robotd's current mount is ${fmt(cur, 0)}° away from this placement
          ${cur > 150 ? '(it would read the duck upside down)' : ''}. Step 2 measures and fixes it.</p>` : null}
        ${msg ? html`<p class="sv-warn" role="alert">${msg.text}</p>` : null}
      </div>
    </div>
    <${Photos} setup=${s} link=${link} api=${api} live=${live} aiConnected=${aiConnected} />
    <${Verdict} v=${pc} setup=${s} onUse=${(f, c) => { setFace(f); setConn(c); save(f, c, 'claude'); }} />
    <div class="imu-sub-h"><b>Confirm with one tilt</b></div>
    <p class="sv-small">Hold the duck upright for 2 seconds, then tip the beak down 15–30° and hold for a second. Studio works out how the board really sits.</p>
    <${TipCheck} setup=${s} st=${st} imu=${imu} link=${link} live=${live} />
  </section>`;
}

// ---------------- Step 2 helper: HOME level ----------------

export function HomeLevelCard({ imu }) {
  const h = imu?.home_live || {};
  const e = h.expected, r = h.residual;
  const holding = h.posture === 'holding';
  const R = 3;                       // Degrees at the rim
  const clamp = (v) => Math.max(-R, Math.min(R, v || 0));
  const x = 60 + clamp(r?.roll_deg) / R * 46, y = 60 - clamp(r?.pitch_deg) / R * 46;
  const kind = !r ? '' : r.deg <= 1 ? 'ok' : r.deg <= 2 ? 'warn' : 'bad';
  return html`<div class="imu-level" data-armature-id="imu.setup.home_level">
    <svg viewBox="0 0 120 120" class="imu-bubble" role="img" aria-label=${r ? `IMU reads ${fmt(r.deg)} degrees off the trunk` : 'No reading'}>
      <circle cx="60" cy="60" r="52" class="lv-rim" />
      <circle cx="60" cy="60" r=${46 / R} class="lv-target" />
      <line x1="60" y1="10" x2="60" y2="110" class="lv-cross" /><line x1="10" y1="60" x2="110" y2="60" class="lv-cross" />
      ${r ? html`<circle cx=${x} cy=${y} r="9" class=${'lv-bubble ' + kind} />` : null}
      <text x="60" y="8" class="lv-lbl" text-anchor="middle">beak down</text>
    </svg>
    <div class="imu-level-txt num">
      <b>${r ? `${fmt(r.deg)}° leftover` : holding ? 'Waiting for joint angles…' : 'Stand at HOME to measure'}</b>
      ${e ? html`<span class="sv-small">Joints say the trunk leans ${fmt(e.lean_deg)}° (pitch ${sgn(e.pitch_deg)}°, roll ${sgn(e.roll_deg)}°)${e.ok ? '' : `: ${e.why}`}</span>` : null}
      ${r ? html`<span class="sv-small">IMU reads pitch ${sgn(r.measured_pitch_deg)}°, roll ${sgn(r.measured_roll_deg)}° → leftover pitch ${sgn(r.pitch_deg)}°, roll ${sgn(r.roll_deg)}°</span>` : null}
      <span class="sv-small">Target: inner circle (under 1°). Real lean from the joints is not counted as error.</span>
    </div>
  </div>`;
}

// ---------------- Step 3: write ----------------

export function WriteCard({ st, imu, link, live }) {
  const [prev, setPrev] = useState(null);
  const [msg, setMsg] = useState(null);
  const job = st?.commit?.job;
  const verified = imu?.mount?.verified === true;
  const liveVerify = imu?.coarse_sampling?.live_verify === true;
  const preview = async () => {
    setMsg(null);
    if (prev) { setPrev(null); return; }
    const r = await link.cmd('calib.op', { op: 'preview' }, 20000);
    if (r.ok) setPrev(r.data || {}); else setMsg({ ok: false, text: r.reason || r.error || 'Preview failed' });
  };
  const write = async () => {
    setMsg(null);
    const r = await link.cmd('calib.op', { op: 'commit' }, 20000);
    if (!r.ok) setMsg({ ok: false, text: r.reason || r.error || 'Write failed' });
  };
  const steps = setupSteps(imu, st);
  return html`<section class="board imu-card" data-imu-step="write" data-armature-id="imu.setup.write">
    <${StepHead} n=${3} title="Save to robotd" done=${steps[2].done}>
      ${verified ? html`<span class="imu-grade ok">robotd verified</span>` : html`<span class="imu-grade warn">Not saved yet</span>`}<//>
    ${liveVerify ? html`<p class="sv-small">This duck can save in place: use <b>Verify & Save Mount</b> on the Step 2 result. robotd checks the new mount with one forward tilt before it keeps it.</p>`
      : html`<p class="sv-small">${verified ? 'robotd already has a verified mount. After a new calibration in Step 2, write the staged result here.' : 'Studio stages the result of Step 2 on the duck.'}
        Writing saves it together with the joint calibration; robotd restarts (about 20 s) and releases torque first, so support the duck.</p>`}
    <div class="imu-actions">
      <button class="btn-light" onClick=${preview} disabled=${live === false} data-armature-id="imu.setup.write_preview">${prev ? 'Hide preview' : 'Preview what will be written'}</button>
      <${TwoStep} label="Write to robotd" ask="Restart robotd and write?" cls="btn-dark" disabled=${live === false || job?.phase === 'running'} onConfirm=${write} />
    </div>
    ${prev ? html`<div class="imu-preview sv-small"><b>IMU</b> ${prev.imu?.label || ''} · ${prev.imu?.text || ''}
      <details><summary>Generated config</summary><pre>${prev.toml || ''}</pre></details></div>` : null}
    ${job ? html`<div class=${'banner ' + (job.phase === 'running' ? 'warn' : job.ok ? 'warn' : 'bad')} role="status"><b>${job.phase === 'running' ? 'Writing…' : job.ok ? 'Written' : 'Write failed'}</b>
      <span class="more">${job.msg || job.reason || ''}</span></div>` : null}
    ${msg ? html`<p class="sv-warn" role="alert">${msg.text}</p>` : null}
  </section>`;
}

// ---------------- Step 4: acceptance ----------------

export function AcceptCard({ st, imu, link, live }) {
  const a = imu?.acceptance || {};
  const run = a.running;
  const last = a.last;
  const ready = imu?.ready_for_policy || { ok: false, why: [] };
  const [msg, setMsg] = useState(null);
  const start = async () => { setMsg(null); const r = await link.cmd('imu.op', { op: 'accept-start' }, 8000); if (!r.ok) setMsg(r.reason || r.error || 'Could not start'); };
  const cancel = () => link.cmd('imu.op', { op: 'accept-cancel' }, 5000);
  const S = last?.stats || {};
  const steps = setupSteps(imu, st);
  return html`<section class="board imu-card" data-imu-step="accept" data-armature-id="imu.setup.accept">
    <${StepHead} n=${4} title="Ready for policy" done=${steps[3].done}>
      <span class=${'imu-grade ' + (ready.ok ? 'ok' : 'warn')}>${ready.ok ? 'Ready for policy' : 'Not ready'}</span><//>
    <p class="sv-small">Stand the duck at HOME on a flat floor, hands off, for ${a.seconds || 30} seconds. Studio checks the leftover error
      (under ${a.residual_max_deg || 1}°), that the gyro is quiet and that the reading never jumps. Charge the battery first: a sagging supply makes knees sag.</p>
    ${run ? html`<div class="imu-tip-live" role="status"><span>${run.msg || `Measuring… ${fmt(run.elapsed, 0)} / ${run.total}s`}</span>
        <span class="imu-bar small"><span style=${{ width: `${Math.round(Math.min(1, run.elapsed / run.total) * 100)}%` }}></span></span>
        <button class="btn-light" onClick=${cancel}>Cancel</button></div>`
      : html`<div class="imu-actions"><button class="btn-dark" onClick=${start} disabled=${live === false} data-armature-id="imu.setup.accept_start">
        ${last ? 'Run again' : 'Start 30 s test'}</button></div>`}
    ${msg ? html`<p class="sv-warn" role="alert">${msg}</p>` : null}
    ${last ? html`<div class="imu-parts num">
        <div><span>Leftover</span><b>${fmt(S.residual?.deg)}°</b><small>pitch ${sgn(S.residual?.pitch_deg)} · roll ${sgn(S.residual?.roll_deg)}</small></div>
        <div><span>Real lean</span><b>${fmt(S.expected?.lean_deg)}°</b><small>from joint angles</small></div>
        <div><span>Gyro</span><b>${fmt(S.gyro_mean, 3)}</b><small>rad/s mean · p95 ${fmt(S.gyro_p95, 3)}</small></div>
        <div><span>Jumps</span><b>${S.jumps ?? '—'}</b><small>${S.frames ?? 0} frames</small></div>
      </div>
      ${(last.fails || []).map((f) => html`<p class="sv-warn">· ${f}</p>`)}` : null}
    ${!ready.ok && ready.why?.length ? html`<ul class="imu-why sv-small">${ready.why.map((w) => html`<li>${w}</li>`)}</ul>` : null}
    ${ready.ok ? html`<p class="imu-ok">✓ The IMU matches the trunk the policy was trained on. Record the mount and today's date in the build log before training.</p>` : null}
  </section>`;
}

// ---------------- Drift banner ----------------

export function DriftBanner({ imu, link }) {
  const d = imu?.drift?.alert;
  if (!d) return null;
  return html`<div class="banner bad" role="alert" data-armature-id="imu.setup.drift">
    <span><b>IMU drift:</b> at HOME it now reads ${fmt(d.deg)}° off the trunk (pitch ${sgn(d.pitch_deg)}°, roll ${sgn(d.roll_deg)}°).
      A fall or a knock may have moved the board. Run Step 4 again; recalibrate if it fails. Studio does not change anything on its own.</span>
    <a href="#" onClick=${(e) => { e.preventDefault(); link.cmd('imu.op', { op: 'drift-dismiss' }, 5000); }}>Dismiss</a></div>`;
}

export const _setupTest = { feedTip, freshTip, setupSteps, qMul, qConj, perpendicular };
