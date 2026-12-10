// IMU Page: Look at the current posture, select the chip, and check the installation direction while standing.
// User 10-18: ‘Start collecting readings. When standing in the official position, collect left and right movements, forward and backward movements, and let the code calibrate itself. If the calibration is successful, write it in and save it; there are ducks next to it. 3D’;
// Access Studio Later, the process was determined: ”Click Start Collection to start collection, then click Collection End. After collection is completed, then automatic calibration” ”Everyone’s installation is different and needs to be re-installed.” offset A moment’.
//
// - A big button with three states: Start collecting → Collecting... (Click here to end)→ Calculating… → Output results.
// - Collecting: Stop on the table first 3 seconds; then tilt forward, backward, left, and right once each (in any order), and the tip of each step stops flat for half a second as the zero point, then tilts and stops again 1 seconds.
//   3D The previous curved arrow demonstrates where to lean next; if you do enough in one direction, the dot in that direction will light up and make a short beep.(Web Audio Synthesize by yourself, can mute).
//   It ends automatically when all five steps are completed; it ends at the halfway point. If there is a missing step, just mention it and continue or start over..
// - Finished: 3D Changes to ”Before Calibration / After calibration, two side by side, vertical reference line + The inclination angle of the large characters, the following is written by how many degrees it is; the following is written (the backend is rejecting it now, and it will be accepted only after the duck is reached)).
//   Complete the proofreading while standing, the direction is different from the current one used by the main program. < 2°, Steering tilt ≤ 5°: The backend writes ”checked” to the overview list.’(res.check; Just record,
//   Don’t write anything to the duck: Overview rearrangement review O4).
//   Failed: Write down the reason, and only ask people to make up the steps that you failed (reply from the backend) redo).
// - ‘”Did you stop?” ”That moment of balance” two rules follow studio/imu_calib.py of find_hold / find_ref One sentence corresponds to another, and the parameters have the same name.(RULES Upper half);
//   The front end is just tighter (leaning ≥12°, ≤30°, Full 1 seconds, direction from front to back, left or right ≤35°), The back end released by the front end must be collected.
//   The direction is calculated by the backend: link.cmd('imu.op', {op:'solve', samples}), samples is a tiled list [{step, t, g}].
//   End-to-end testing: tests/imu_wizard_e2e.mjs Feed readings to the guide here, tests/test_imu_wizard_e2e.py Give what you picked to Python Calculate.
// - Backend(studio/imu.py)Accept solve / coarse-capture / verify: Used in factory calibration mode busStatus.last_sample.imu
//   Take ”stillness” + Lean forward”, after calculation, it is handed over to the main program verify-imu(Straighten ≤5°, 20 Lower your head forward within seconds 15–30°)Write into calibration file.
//   The bus board is automatically recognized when started by the main program; I²C Chip detection is still used microduck-firstboot.
import { html, useState, useEffect, useRef } from './vendor/preact-htm.module.js';
import { Duck3D } from './duck3d.js';
import { TwoStep } from './confirm.js';
import { imuDiagnosticCopy } from './startup-status.js';

const RULES = {
  // ---- Follow imu_calib.py RULES Same name and same value (if you change one side, you must change the other side. The end-to-end test will catch) ----
  still_min_n: 15,
  still_max_spread_deg: 1.5,
  level_deg: 5,              // Duanping: within this distance from the table
  ref_min_n: 5,              // Duanping must have at least this many consecutive readings.
  ref_spread_deg: 1.5,       // Duan usually shakes this much at most
  hold_band_deg: 1.8,        // Stop segment: within this much difference from the last reading (a single random jumping reading is skipped)
  // ---- Front-end own (stricter than back-end) ----
  still_s: 3.0,              // Still mining 3 seconds
  hold_min_n: 8,             // Backend 5
  hold_s: 1.0,               // Full 1 Enough has been done in this direction in a matter of seconds.
  tilt_go_deg: 12,           // Minimum backend 10°
  tilt_target_deg: 15,
  tilt_max_deg: 30,          // Backend has the most 35°
  dir_max_deg: 35,           // The direction of tilt is one of the front, rear, left and right (according to the current direction)≤ It takes so much to admit it
  stale_ms: 1000,
  dedupe_ms: 40,             // No state_t_ns Hour: The ”generation time” of the two frames is so different that it is regarded as the same reading.
  max_step_n: 600,           // Maximum number of readings allowed in each segment(10 Hz Down 1 minutes)
};

const STEPS = ['still', 'fwd', 'back', 'left', 'right'];
const TILTS = ['fwd', 'back', 'left', 'right'];
// dir: Where does the gravity deflect when tilting this way? (Click ”Current Direction”, from the fuselage +x Starting counterclockwise, degrees). It is only used to identify directions and draw arrows, and does not participate in calculations.
const STEP = {
  still: { cn: 'Stand still', short: 'Still' },
  fwd: { cn: 'Lean forward', short: 'front', dir: 0, how: 'Head side down' },
  back: { cn: 'Lean back', short: 'After', dir: 180, how: 'Butt side down' },
  left: { cn: 'Left leaning', short: 'Left', dir: 90, how: 'The duck’s own left side is down (if you stand behind it and look at it, it is your left side))' },
  right: { cn: 'Right leaning', short: 'Right', dir: -90, how: 'The duck’s own right side is down (if you stand behind it and look at it, it is your right side))' },
};
const DIRV = { fwd: [1, 0, 0], back: [-1, 0, 0], left: [0, 1, 0], right: [0, -1, 0] };   // Fuselage system(= 3D The world system of the scene)

const CHIP_CN = { bus: 'Bus board(ID 200)', bno08x: 'BNO085(I²C)', lsm6dsv16x: 'LSM6DSV16X(I²C)' };
const BUS_BOARD_CN = { ft6: 'FT6', imu_to_dxl: 'IMU-to-DXL', sflp_124_12: 'SFLP 124/12', qinmo: 'Qinmo(configured)' };
const BUS_PROTOCOL_CN = { feetech: 'Feetech', dxl2: 'Dynamixel 2.0' };
const unsupportedProfile = info => info && info.profile !== undefined && !['legacy', 'qinmo'].includes(info.profile);
const unsupportedTransport = info => info && (!['feetech', 'dxl2'].includes(info.protocol) || unsupportedProfile(info));
function chipLabel(imu, live = true, diagnosticElapsed = 0) {
  if (imu?.source !== 'bus') return CHIP_CN[imu?.source] || imu?.source || '—';
  if (live === false) return CHIP_CN.bus;
  const diagnostic = imuDiagnosticCopy(imu?.diagnostic, live, diagnosticElapsed);
  if (diagnostic.board) return diagnostic.board;
  const info = imu.imu_bus;
  if (imu?.profile_error || unsupportedTransport(info)) return 'IMU Agreement / Type to be confirmed';
  return info ? `${BUS_BOARD_CN[info.board] || info.board || 'Bus board'} · ${BUS_PROTOCOL_CN[info.protocol] || info.protocol}(ID 200)`
    : CHIP_CN.bus;
}
function imuContext(mode, imu) {
  return JSON.stringify([mode, imu?.source, imu?.source === 'bus' ? imu.imu_bus || null : null,
    imu?.configured_imu_profile ?? null, imu?.metadata_error ?? null, imu?.profile_error ?? null,
    imu?.redo?.session_id || null, !!imu?.redo?.active]);
}

// ---------------- Little arithmetic (followed by imu_calib.py Same set) ----------------

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const len = (a) => Math.sqrt(dot(a, a));
const unit = (a) => { const n = len(a); return Number.isFinite(n) && n > 1e-9 ? [a[0] / n, a[1] / n, a[2] / n] : null; };
const deg = (r) => r * 180 / Math.PI;
const rad = (d) => d * Math.PI / 180;
const angle = (a, b) => { const ua = unit(a), ub = unit(b); return ua && ub ? deg(Math.acos(Math.max(-1, Math.min(1, dot(ua, ub))))) : null; };
const meanDir = (vs) => (vs.length ? unit(vs.reduce((s, v) => [s[0] + v[0], s[1] + v[1], s[2] + v[2]], [0, 0, 0])) : null);
const spread = (vs) => { const m = meanDir(vs); return m ? Math.max(0, ...vs.map((v) => angle(v, m) ?? 0)) : 0; };
// 90% Quantile(imu_calib.spread_p90_deg): Use it for the still step. Jumping around for one or two frames does not count as shaking.
const spreadP90 = (vs) => {
  const m = meanDir(vs);
  if (!m) return 0;
  const ds = vs.map((v) => angle(v, m) ?? 0).sort((a, b) => a - b);
  return ds[Math.floor(0.9 * (ds.length - 1))];
};
// imu_calib.trimmed_mean_dir: Remove the ones farthest from the average 10% Re-average (the step of stillness is determined by ”upper”))
const trimmedMeanDir = (vs) => {
  const m = meanDir(vs);
  if (!m) return null;
  const lim = spreadP90(vs);
  return meanDir(vs.filter((v) => (angle(v, m) ?? 0) <= lim + 1e-9)) || m;
};
const okVec = (g) => Array.isArray(g) && g.length === 3 && g.every((x) => typeof x === 'number' && Number.isFinite(x));
const DOWN = [0, 0, -1];

/** relative g0 How much is it tilted and which way (in g0 in a certain horizontal plane from +x Starting counterclockwise, degrees). follow imu_calib.tilt_of Same. */
function tiltOf(g0, g) {
  const t = angle(g0, g);
  const up = [-g0[0], -g0[1], -g0[2]];
  const d = sub(g, g0);
  const h = sub(d, up.map((u) => u * dot(d, up)));
  const x0 = sub([1, 0, 0], up.map((u) => u * up[0]));
  if (!unit(h) || !unit(x0)) return { t, d: null };
  const a = unit(x0), b = unit(h);
  return { t, d: deg(Math.atan2(dot(cross(a, b), up), dot(a, b))) };
}

function qRotate(q, v) {
  const [w, x, y, z] = q;
  const r = [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
    [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
    [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]];
  return r.map((row) => dot(row, v));
}

const fmt = (v, d = 1) => (typeof v === 'number' && Number.isFinite(v) ? v.toFixed(d) : '—');
const sgn = (v, d = 1) => (typeof v === 'number' && Number.isFinite(v) ? `${v > 0 ? '+' : ''}${v.toFixed(d)}` : '—');
const dirDiff = (a, b) => Math.abs(((a - b) % 360 + 540) % 360 - 180);
const names = (ks) => ks.map((k) => STEP[k].cn).join(', ');

// ---------------- Stop section, end level datum(imu_calib.py of _run_back / find_hold / find_ref, Sentence-by-sentence correspondence) ----------------

function runBack(gs, end, band) {
  const last = gs[end];
  const idx = [end];
  let skipped = 0, j = end - 1;
  while (j >= 0) {
    if (angle(gs[j], last) <= band) { idx.push(j); j--; }
    else if (j - 1 >= 0 && angle(gs[j - 1], last) <= band) { skipped++; j--; }   // Single random jump: skip
    else break;
  }
  return { idx: idx.sort((a, b) => a - b), skipped };
}

function findHold(gs) {
  if (!gs.length) return { idx: [], skipped: 0 };
  let best = runBack(gs, gs.length - 1, RULES.hold_band_deg);
  if (gs.length >= 2) {
    const alt = runBack(gs, gs.length - 2, RULES.hold_band_deg);
    if (alt.idx.length > best.idx.length + 1) best = alt;
  }
  return best;
}

function findRef(gs, g0, before) {
  const n = RULES.ref_min_n;
  for (let end = before; end >= n; end--) {
    const win = gs.slice(end - n, end);
    if (win.every((v) => (angle(g0, v) ?? 0) <= RULES.level_deg)) {
      const m = meanDir(win);
      if (m && spread(win) <= RULES.ref_spread_deg) return m;
    }
  }
  return null;
}

// ---------------- Collection (status placed in ref inside, every frame st Feed once) ----------------
// phase: idle → collect →(All ready)solving → done / error; End at halfway point, missing step → short(Next pick / Start over)

function freshWizard() {
  return { phase: 'idle', t0: 0, g0: null,
    buf: { still: [], fwd: [], back: [], left: [], right: [] },          // When enough is done in each direction, that section of the reading (the rear end finds the end from the inside and stops evenly))
    done: { still: false, fwd: false, back: false, left: false, right: false },
    seg: [],                 // Readings from the past to the present after doing enough in the previous direction
    ref: null, level: 0, cand: null, inZone: false, repeat: null, needLevel: false,
    live: null, progress: 0, hold: 0, paused: null, moved: false, over: false,
    lastKey: null, lastBirth: null, events: [], missing: [], result: null, error: null };
}

const missingSteps = (W) => STEPS.filter((k) => !W.done[k]);
const nextTodo = (W) => TILTS.find((k) => !W.done[k]) || null;

/** Feed one frame.live: The page provides ”whether the connection to the duck is real-time” (the same judgment as the overview); if not, check it out joints_age_ms.Back true = Redraw.
 *  Do enough in one direction W.events Put one in('still' / 'fwd' … / 'all'), Take the page and make a sound. */
function feed(W, st, live) {
  if (W.phase !== 'collect') return false;
  const g = st?.gravity;
  const fresh = live !== false && st && st.joints_age_ms != null && st.joints_age_ms < RULES.stale_ms;
  if (!okVec(g) || !fresh) { const p = W.paused; W.paused = 'The reading is interrupted, wait for it to come back (don’t lose what has been collected))'; return p !== W.paused; }
  const gu = unit(g);
  if (!gu) return false;
  // Remove duplicates: Studio 10 Hz Push status, robot.state Yes too 10 Hz, The same reading may be pushed twice(robotd Will keep pushing the same one when stuck).
  // Yes state_t_ns(robot.state of t_ns)Just recognize it; if not, use ”Generation Time”’= Time received − joints_age_ms
  const birth = performance.now() - st.joints_age_ms;
  if (st.state_t_ns != null) {
    if (st.state_t_ns === W.lastKey) return false;
    W.lastKey = st.state_t_ns;
  } else {
    if (W.lastBirth != null && Math.abs(birth - W.lastBirth) < RULES.dedupe_ms) return false;
    W.lastBirth = birth;
  }
  W.paused = null;
  const s = { t: +(birth / 1000 - W.t0).toFixed(3), g: gu.map((x) => +x.toFixed(6)) };
  if (!W.done.still) {
    const b = W.buf.still;
    b.push(s);
    if (spreadP90(b.map((x) => x.g)) > RULES.still_max_spread_deg) { W.buf.still = [s]; W.moved = true; }
    const b2 = W.buf.still;
    W.progress = Math.min(1, (b2[b2.length - 1].t - b2[0].t) / RULES.still_s);
    if (W.progress >= 1 && b2.length >= RULES.still_min_n) {
      W.g0 = trimmedMeanDir(b2.map((x) => x.g));
      W.done.still = true; W.moved = false; W.progress = 0; W.seg = []; W.ref = null;
      finishStep(W, 'still');
    }
    return true;
  }
  // Steps of leaning: in any order. The readings are kept at seg When you stop, look where you are leaning and whether you have done it in this direction.
  const b = W.seg;
  b.push(s);
  if (b.length > RULES.max_step_n) b.splice(0, b.length - RULES.max_step_n);
  const gs = b.map((x) => x.g);
  // Duanping: Finally ref_min_n Readings are stationary away from the table ≤ level_deg, Shake by yourself ≤ ref_spread_deg → Zero point of the next tilt (subject to the last tilt))
  const n = RULES.ref_min_n;
  const tail = gs.slice(-n);
  const levelNow = tail.length === n && tail.every((v) => angle(W.g0, v) <= RULES.level_deg) && spread(tail) <= RULES.ref_spread_deg;
  if (levelNow) W.ref = meanDir(tail);
  let k = 0;
  for (let i = gs.length - 1; i >= 0 && k < n && angle(W.g0, gs[i]) <= RULES.level_deg; i--) k++;
  W.level = levelNow ? 1 : k / n;
  W.live = tiltOf(W.ref || W.g0, gu);
  W.over = W.live.t > RULES.tilt_max_deg;
  W.hold = 0; W.inZone = false; W.cand = null; W.repeat = null; W.needLevel = false;
  // Stop: Same as the backend (stop section + the last time it was leveled); plus the front end’s own: tilt 12–30°, One of the front, back, left and right ≤35°, Full 1 seconds
  const { idx } = findHold(gs);
  const hold = idx.map((i) => b[i]);
  const hm = meanDir(hold.map((x) => x.g));
  if (!hm) return true;
  const href = findRef(gs, W.g0, idx[0]);
  const ht = tiltOf(href || W.g0, hm);
  if (!(ht.t >= RULES.tilt_go_deg && ht.t <= RULES.tilt_max_deg) || ht.d == null) return true;
  const dirK = TILTS.find((x) => dirDiff(ht.d, STEP[x].dir) <= RULES.dir_max_deg) || null;
  W.cand = dirK;
  if (!dirK) return true;
  if (W.done[dirK]) { W.repeat = dirK; return true; }
  if (!href) { W.needLevel = true; return true; }
  W.inZone = true;
  const span = hold.length > 1 ? hold[hold.length - 1].t - hold[0].t : 0;
  W.hold = Math.min(1, (span + 1e-6) / RULES.hold_s);
  if (hold.length >= RULES.hold_min_n && W.hold >= 1) {
    W.buf[dirK] = b.slice();
    W.done[dirK] = true;
    W.seg = []; W.ref = null; W.hold = 0; W.inZone = false; W.cand = null;
    finishStep(W, dirK);
  }
  return true;
}

function finishStep(W, k) {
  if (!missingSteps(W).length) { W.phase = 'solving'; W.events.push('all'); }
  else W.events.push(k);
}

/** Start collecting (a new one). */
function startCollect(W, now) {
  Object.assign(W, freshWizard(), { phase: 'collect', t0: now });
}

/** Click ”End”: if everything is complete, go to the calculation, if there are missing steps, stop. short, Tell me what steps are missing. */
function endCollect(W) {
  if (W.phase !== 'collect') return;
  const miss = missingSteps(W);
  if (!miss.length) { W.phase = 'solving'; return; }
  W.phase = 'short'; W.missing = miss;
}

/** Then pick it up (keep what you have done)). */
function resumeCollect(W) {
  W.phase = 'collect'; W.seg = []; W.ref = null; W.paused = null; W.missing = []; W.result = null; W.error = null;
  if (!W.done.still) { W.buf.still = []; W.progress = 0; }
}

/** Just do these few steps (returned from the backend) redo): Clear them and continue harvesting. */
function redoSteps(W, steps) {
  for (const k of steps) { if (k in W.done) { W.done[k] = false; W.buf[k] = []; } }
  resumeCollect(W);
}

/** Readings handed to backend: tiled list, each band step(studio/imu.py want list) */
function payload(W) {
  return STEPS.flatMap((k) => W.buf[k].map((x) => ({ step: k, t: x.t, g: x.g })));
}

// ---------------- Alert tone(Web Audio Composed by myself, very short and light; mute recorded in localStorage) ----------------

const MUTE_KEY = 'studio.imu.mute';
function loadMute() { try { return localStorage.getItem(MUTE_KEY) === '1'; } catch { return false; } }
function saveMute(v) { try { localStorage.setItem(MUTE_KEY, v ? '1' : '0'); } catch { /* Privacy mode: only valid on this page */ } }
let actx = null;
/** The browser requires ”user click” to make a sound: adjust it once in the click of ”Start Collection”. */
function audioUnlock() {
  try {
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    actx = actx || new C();
    if (actx.state === 'suspended') actx.resume();
  } catch { actx = null; }
}
function beep(kind) {
  if (!actx) return;
  try {
    const t = actx.currentTime + 0.01;
    // Do enough in one direction: one sound 990 Hz; Still: Lower 660 Hz; All together: go up twice
    const tones = kind === 'all' ? [[880, 0], [1320, 0.13]] : [[kind === 'still' ? 660 : 990, 0]];
    for (const [f, dt] of tones) {
      const o = actx.createOscillator(), gn = actx.createGain();
      o.type = 'sine';
      o.frequency.value = f;
      gn.gain.setValueAtTime(0.0001, t + dt);
      gn.gain.exponentialRampToValueAtTime(0.06, t + dt + 0.012);
      gn.gain.exponentialRampToValueAtTime(0.0001, t + dt + 0.11);
      o.connect(gn); gn.connect(actx.destination);
      o.start(t + dt); o.stop(t + dt + 0.12);
    }
  } catch { /* Forget it if you can’t make a sound */ }
}

// ---------------- 3D ----------------

const reduceMotion = () => { try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch { return false; } };

/** in 3D Draw above: vertical reference line, demonstration arrow (bend from the top of the head to the direction to tilt, swing back and forth). Use the duck’s own camera to project and change the angle of view accordingly. */
function drawOverlay(d, canvas, svg, arrow, plumb, now) {
  if (!svg) return;
  if (!d || !d.ready || !d.home || !d.blob) { svg.innerHTML = ''; return; }
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  const V = d.camera.position.constructor;           // three.js of Vector3(No need to add anything else import three)
  d.camera.updateMatrixWorld();
  const P = d.blob.position;                          // Center of foot (ground)
  const H = 2 * (d.home.target.z - P.z);              // duck height
  const pr = (x, y, z) => { const v = new V(x, y, z).project(d.camera); return [(v.x + 1) / 2 * w, (1 - v.y) / 2 * h]; };
  let out = '';
  if (plumb) {
    const [x1, y1] = pr(P.x, P.y, P.z), [x2, y2] = pr(P.x, P.y, P.z + H * 1.12);
    out += `<line class="plumb" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;
  }
  if (arrow && DIRV[arrow]) {
    const u = DIRV[arrow], R = H * 1.08;
    const swing = reduceMotion() ? 1 : 0.55 + 0.45 * Math.sin(now / 260);
    const end = 6 + 20 * swing;                        // Arc from overhead(0°)Swing to 6–26°
    const pts = [];
    for (let a = 0; a <= end + 1e-6; a += 2) {
      const s = Math.sin(rad(a)), c = Math.cos(rad(a));
      pts.push(pr(P.x + R * s * u[0], P.y + R * s * u[1], P.z + R * c));
    }
    if (pts.length >= 2) {
      const [ex, ey] = pts[pts.length - 1], [px, py] = pts[pts.length - 2];
      const dx = ex - px, dy = ey - py, L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L, sz = Math.max(12, h * 0.03);
      const head = `${ex + ux * sz},${ey + uy * sz} ${ex - uy * sz * 0.6},${ey + ux * sz * 0.6} ${ex + uy * sz * 0.6},${ey - ux * sz * 0.6}`;
      // Demonstration of ”leaning duck”: a dotted line from the foot to the tip of the arrow (where the center line of the fuselage is tilted)
      const [gx, gy] = pr(P.x, P.y, P.z);
      out += `<line class="ghost" x1="${gx}" y1="${gy}" x2="${ex}" y2="${ey}"/>`;
      out += `<polyline class="arc" points="${pts.map((p) => p.join(',')).join(' ')}"/><polygon class="head" points="${head}"/>`;
      // Place the characters a little below the tip of the arrow; don’t press the inclination of the big characters in the upper left corner, and don’t go out of the frame.
      const lx = Math.min(w - 50, Math.max(50, ex)), ly = Math.min(h - 50, Math.max(120, ey + sz + 26));
      out += `<text class="lbl" x="${lx}" y="${ly}">To${STEP[arrow].short}tilt</text>`;
    }
  }
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  svg.innerHTML = out;
}

/** Change machine position. For string Duck3D Comes with it(front34 / front / back34 / back); {az, el} It’s the angle you set (degree, with Duck3D of VIEWS The same algorithm:
 *  az 0 = Directly ahead, −90 = the right side of the duck), press first front Calculate the distance and viewing point, and then move the camera over (”return to normal” also return here). */
function applyView(d, view) {
  if (typeof view === 'string') { d.setView(view); return; }
  d.setView('front');
  const h = d.home;
  if (!h) return;
  const t = h.target, dist = h.pos.distanceTo(t), az = rad(view.az), el = rad(view.el);
  h.pos.set(t.x + dist * Math.cos(el) * Math.cos(az), t.y + dist * Math.cos(el) * Math.sin(az), t.z + dist * Math.sin(el));
  d.camera.position.copy(h.pos);
  d.controls.target.copy(t);
  d.controls.update();
  d.dirty = true;
}

function DuckView({ g, joints, stale, arrow, plumb, view = 'front34', children }) {
  const canvasRef = useRef(null), duckRef = useRef(null), svgRef = useRef(null);
  const [ready, setReady] = useState(false);
  const [moved, setMoved] = useState(false);
  const [err, setErr] = useState(null);

  useEffect(() => {
    const d = new Duck3D(canvasRef.current, { view: 'front34', centerX: 0.5, centerY: 0.56, fill: 0.7 });
    duckRef.current = d;
    d.onUserMove = () => setMoved(true);
    d.load('model/').then(() => setReady(true)).catch((e) => setErr(`3D Model not loaded: ${e.message}`));
    return () => d.dispose();
  }, []);

  useEffect(() => {
    const d = duckRef.current;
    if (!d || !ready) return;
    if (Array.isArray(joints)) d.setJoints(joints);
    d.setGravity(g);
  }, [g, joints, ready]);

  const viewKey = JSON.stringify(view);
  useEffect(() => {
    if (!ready || !duckRef.current) return;
    applyView(duckRef.current, view);
    setMoved(false);
  }, [ready, viewKey]);

  useEffect(() => {
    if (!ready) return undefined;
    if (!arrow && !plumb) { if (svgRef.current) svgRef.current.innerHTML = ''; return undefined; }
    let raf = 0;
    const tick = (now) => { drawOverlay(duckRef.current, canvasRef.current, svgRef.current, arrow, plumb, now || 0); raf = requestAnimationFrame(tick); };
    tick(performance.now());
    return () => cancelAnimationFrame(raf);
  }, [ready, arrow, plumb]);

  return html`<div class="imu-view">
    <canvas ref=${canvasRef} class=${stale ? 'stale' : ''}></canvas>
    <svg class="imu-overlay" ref=${svgRef} aria-hidden="true"></svg>
    ${err ? html`<span class="imu-note" role="alert">${err}</span>` : children}
    ${moved ? html`<button class="reset-view" onClick=${(e) => { e.currentTarget.blur(); duckRef.current?.resetView(); setMoved(false); }}>Back to normal</button>` : null}
  </div>`;
}

/** Usually a duck (with demonstration arrow during collection); after calculating one left and one right ”before calibration” / After calibration”. The first one is always the same instance(key unchanged), switch without reloading.
 *  Camera position: Viewed from behind during collection (duck’s left = Screen left = Left side of steering wheel = Left of the person standing behind it);
 *  When comparing, if the correction is mainly from the front and back, look at it from the side (forward and backward tilts cannot be seen from the front), and if the correction is mainly from the left to right, look at it from the front.. */
function ImuStage({ st, stale, corr, parts, collecting, arrow, cue }) {
  const g = okVec(st?.gravity) ? st.gravity : null;
  const joints = st?.joints;
  const after = g && corr ? qRotate(corr, g) : null;
  const tb = g ? angle(g, DOWN) : null, ta = after ? angle(after, DOWN) : null;
  const old = stale || !g;
  const sideways = corr && Math.abs(parts?.pitch_deg ?? 0) >= Math.abs(parts?.roll_deg ?? 0);
  const view = corr ? (sideways ? { az: -80, el: 6 } : 'front') : collecting ? 'back34' : 'front34';
  const noteLive = old ? html`<span class="imu-note">${g ? 'The reading is old and not what it is now.' : 'No attitude data'} · The main program is only available in motion mode</span>`
    : html`<span class="imu-note">real time · The fuselage follows IMU tilt</span>`;
  return html`<div class="imu-stage-wrap">
    <div class=${'imu-stage' + (corr ? ' duo' : '')}>
      <${DuckView} key="before" g=${g} joints=${joints} stale=${old} arrow=${corr ? null : arrow} plumb=${!!corr} view=${view}>
        <div class="imu-stage-read num"><span>${corr ? 'Before calibration' : 'Body inclination angle (compared to vertical)'}</span><b>${fmt(tb)}°</b></div>
        ${!corr && cue ? html`<span class="imu-cue">${cue}</span>` : null}
        ${corr ? html`<span class="imu-note">Current saving direction</span>` : noteLive}
      <//>
      ${corr ? html`<${DuckView} key="after" g=${after} joints=${joints} stale=${old} plumb=${true} view=${view}>
        <div class="imu-stage-read num after"><span>After calibration</span><b>${fmt(ta)}°</b></div>
        <span class="imu-note">Press new direction · Not written yet</span>
      <//>` : null}
    </div>
    ${corr ? html`<p class="imu-diff num">When standing: calibrate forward lean <b>${fmt(tb)}°</b> → After calibration <b>${fmt(ta)}°</b>, Poor <b>${fmt(g && after ? angle(g, after) : null)}°</b>.
      Both ducks are current real-time readings, the dotted line is vertical; ${sideways ? 'Viewed from the side (this time mainly from front to back))' : 'Viewed from the front (this time mainly tilted from left to right))'}.</p>` : null}
  </div>`;
}

// ---------------- Steering wheel: four points front, rear, left and right + Still in the middle; make it bright enough, the next flash will show where the blue dot is leaning now. ----------------

function DirPad({ W }) {
  const C = 100, R = 80, MAX = 32;
  const r = (t) => Math.min(t, MAX) / MAX * R;
  const pt = (t, d) => [C - r(t) * Math.sin(rad(d)), C - r(t) * Math.cos(rad(d))];   // Head up: forward → Up, left of the duck → Left
  const collecting = W.phase === 'collect';
  const next = collecting && W.done.still ? nextTodo(W) : null;
  const L = collecting && W.done.still ? W.live : null;
  const p = L && L.t != null ? pt(L.t, L.d ?? 0) : [C, C];
  const ring = (t) => html`<circle cx=${C} cy=${C} r=${r(t)} class="pad-ring" />`;
  return html`<svg class="imu-pad" viewBox="0 0 200 200" role="img"
    aria-label=${`Done: ${names(STEPS.filter((k) => W.done[k])) || 'Not yet'}`}>
    <circle cx=${C} cy=${C} r=${R + 6} class="pad-bg" />
    ${ring(RULES.tilt_go_deg)}${ring(RULES.tilt_max_deg)}
    ${TILTS.map((k) => {
      const [x, y] = pt(20, STEP[k].dir), [lx, ly] = pt(33, STEP[k].dir);
      const cls = W.done[k] ? 'done' : k === next ? 'next' : (k === W.cand && W.inZone ? 'hot' : '');
      return html`<g class=${'pad-dot ' + cls}><circle cx=${x} cy=${y} r="13" />
        ${W.done[k] ? html`<path d=${`M${x - 5.5},${y} l4,4 l7,-8`} class="tick" />` : null}
        <text x=${lx} y=${ly + 4} class="pad-lbl">${STEP[k].short}</text></g>`;
    })}
    <g class=${'pad-dot center ' + (W.done.still ? 'done' : collecting ? 'next' : '')}>
      <circle cx=${C} cy=${C} r="11" />
      ${W.done.still ? html`<path d=${`M${C - 5},${C} l3.5,3.5 l6.5,-7.5`} class="tick" />` : null}
    </g>
    ${L && W.hold > 0 ? html`<circle cx=${p[0]} cy=${p[1]} r="12" class="pad-hold"
      style=${`stroke-dasharray:${(W.hold * 75.4).toFixed(1)} 76`} transform=${`rotate(-90 ${p[0]} ${p[1]})`} />` : null}
    ${L ? html`<circle cx=${p[0]} cy=${p[1]} r="6" class=${'pad-live' + (W.over ? ' over' : W.inZone ? ' on' : '')} />` : null}
  </svg>`;
}

// ---------------- A few pieces on the right ----------------

// No direction confirmation, only confirmation imu In the message mount.verified(calibration-status Read back, studio/imu.py of view).
// Don’t watch robotd The original words when you can’t get up: The same thing happens when the joints are not calibrated.‘…and verified IMU mounting’(feetech.rs:1018-1029).
// The main program only has ”Confirm / Not confirmed” two kinds; ”temporary direction” is Studio May be added in the future (plan finalized) 3 of ②), Backend gives imu.temporary Only displayed.
function statusOf(st, imu, live) {
  const s = st?.imu?.status;
  const v = imu?.mount?.verified;
  if (imu?.profile_error) return { word: 'IMU Type cannot be confirmed', kind: 'bad', hint: imu.profile_error };
  if (imu?.mount_protocol_mismatch) return { word: 'Direction needs to be recalibrated', kind: 'warn',
    hint: 'Current bus protocol / The type does not match the existing installation direction: recalibrate below and submit it to the main program for verification' };
  if (v === false) {
    return { word: 'Direction not confirmed', kind: 'warn',
      hint: st?.posture === 'starting' ? 'The main program does not allow you to enter the sports mode (cannot stand up): do a rough calibration first' : 'If you pretend to be crooked, you will rush forward when walking: calibrate first' };
  }
  if (imu?.temporary) return { word: 'Temporary direction', kind: 'warn', hint: 'I only recognized which side is up, but I haven’t checked which side is facing forward: if you can stand, don’t walk.' };
  if (live !== false && s === 'missing') return { word: 'Cannot read IMU', kind: 'bad', hint: 'Check the module wiring, or re-identify the chip below' };
  if (live !== false && s === 'frozen') return { word: 'Reading frozen', kind: 'bad', hint: 'Posture is not updated, don’t walk' };
  // imu The news hasn’t arrived yet: in sport mode IMU If normal, it means the direction has been confirmed (not confirmed) robotd Cannot enter sport mode)
  if (v === true || (v == null && s === 'ok' && st?.mode === 'motion')) {
    const when = imu?.stand_calib_at;
    return { word: 'Direction confirmed', kind: 'ok', hint: when ? `Last calibration while standing: ${when}` : 'The main program has checked ”which side is facing up and which side is facing forward”; the posture has not been corrected while standing.' };
  }
  return { word: 'Don’t know', kind: null, hint: 'The installation direction of the main program has not been read yet.' };
}

function freshText(st, live, age) {
  if (live === false) return { live: false, text: Number.isFinite(age) ? `${Math.round(age / 1000)} seconds not updated` : 'Can’t connect to the duck' };
  const a = st?.joints_age_ms;
  if (a == null) return { live: false, text: 'No' };
  if (a >= RULES.stale_ms) return { live: false, text: `${Math.round(a / 1000)} seconds not updated` };
  return { live: true, text: `real time · ${(a / 1000).toFixed(1)} seconds ago` };
}

function StatusCard({ st, imu, live, age, diagnosticElapsed }) {
  const S = statusOf(st, imu, live);
  const F = freshText(st, live, age);
  const src = imu?.source;
  const guard = st?.guard;
  return html`<section class=${'board imu-card' + (F.live ? '' : ' imu-stale')}>
    <h3>Control and installation direction${F.live ? '' : html` <span class="sv-small">(Attitude reading: ${F.text})</span>`}</h3>
    <div class="imu-kv">
      <span>Direction</span><b class=${'imu-word ' + (S.kind || '')}>${S.kind === 'warn' || S.kind === 'bad' ? html`<span class=${'badge ' + S.kind}>${S.kind === 'bad' ? '×' : '!'}</span>` : S.kind === 'ok' ? '✓ ' : ''}${S.word}</b>
      <span></span><span class="sv-small">${S.hint}</span>
      <span>Chip</span><b>${chipLabel(imu, live, diagnosticElapsed)}</b>
      ${src === 'bus' ? html`<span>Configuration type</span><b>${imu?.configured_imu_profile === 'qinmo' ? 'Qinmo(configured)'
        : imu?.configured_imu_profile === 'legacy' ? 'Automatic identification of existing boards'
        : imu?.metadata_error || unsupportedTransport(imu?.imu_bus) ? 'Pending confirmation (diagnostic data not supported)'
        : imu?.configured_imu_profile != null ? 'Unsupported type (need to confirm)' : 'Existing board (old moderator program)'}</b>
        <span>Actual connection</span><b>${imuDiagnosticCopy(imu?.diagnostic, live, diagnosticElapsed).board || (imu?.imu_bus ? chipLabel(imu, live, diagnosticElapsed) : 'Not connected yet')}</b>
        <span>Angular velocity unit</span><b class="num">${imu?.profile_error || unsupportedTransport(imu?.imu_bus) ? 'Pending confirmation (diagnostic data not supported)'
          : imu?.imu_bus?.profile === 'qinmo' ? 'original value ÷ 16.4 °/s'
          : imu?.imu_bus ? 'original value × 0.0175 °/s' : 'Displayed after connection'}</b>` : null}
      <span>Inclination</span><b class="num">${fmt(st?.tilt_deg)}°<small> Compared with vertical; main program ${guard?.tilt_tolerance_deg ?? 10}° Only give up within 1 minute</small></b>
      <span>Standing posture</span><b class="num">${st?.hold ? html`away HOME Most bad ${fmt(st.hold.max_error_deg)}°<small> Calibration mode stance enable${st.hold.stage === 'holding' ? ': Stop' : ': Standing up'}</small>`
        : guard?.max_joint_error_deg != null ? html`away HOME Most bad ${fmt(guard.max_joint_error_deg)}°<small> ${guard.joint_tolerance_deg ?? 5}° Standing within 10 seconds</small>` : '—'}</b>
      <span>Reading</span><b class=${'num' + (F.live ? '' : ' imu-dim')}>${F.text}${imu?.reader?.errors ? html`<small> Wrong reading ${imu.reader.errors} times</small>` : null}</b>
    </div>
    ${src === 'bus' && imu?.imu_bus?.protocol === 'dxl2' ? html`<p class="sv-small">This type of board does not provide sampling sequence number, status bit and sensor reading age; the main program checks the reading according to the host reception freshness and whether the original bytes are frozen..</p>` : null}
    ${imu?.mount?.quat ? html`<details class="imu-details"><summary>Installation direction (quaternion w, x, y, z)</summary>
      <code class="num">${imu.mount.quat.map((x) => fmt(x, 4)).join(', ')}</code>${imu.mount.verified ? ' · Verified' : ' · Not verified'}
      <p class="sv-small">The installation method has been changed or the adjustment was not correct last time. You can check it below.‘IMU Installation direction” recalibration and reverification.</p></details>` : null}
  </section>`;
}

export function DiagnosticCard({ st, imu, live, diagnosticElapsed }) {
  const diagnostic = imu?.diagnostic || st?.imu?.diagnostic;
  if ((imu?.source ?? st?.imu?.source) !== 'bus' || (st?.posture !== 'starting' && !diagnostic?.age_ms
      && diagnostic?.responding == null)) return null;
  const d = imuDiagnosticCopy(diagnostic, live, diagnosticElapsed);
  return html`<section class="board imu-card imu-diagnostic" aria-label="Bus IMU Read-only diagnostics">
    <h3>Bus IMU Read-only diagnostics</h3>
    <p class=${'imu-word ' + d.kind}>${d.word}</p>
    ${d.board ? html`<p>${d.board}</p>` : null}
    <p class="sv-small">${d.hint}</p>
    ${live !== false && diagnostic?.error ? html`<p class="sv-small">Original text: ${diagnostic.error}</p>` : null}
    <p class="sv-small">The board response is independent of the servo; it does not mean that the installation direction has been confirmed, calibration can be collected, or it can move. Attitude and calibration still use the control readings of the main program.</p>
  </section>`;
}

function ChipCard({ imu, link, live, diagnosticElapsed }) {
  const [profile, setProfile] = useState(imu?.configured_imu_profile || 'legacy');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  useEffect(() => { setProfile(imu?.configured_imu_profile || 'legacy'); }, [imu?.configured_imu_profile]);
  const selection = imu?.profile_selection;
  const reason = live === false || link.status !== 'open' ? 'Can’t connect to the duck: wait for it to come back'
    : imu?.metadata_error || unsupportedTransport(imu?.imu_bus) ? imu?.metadata_error || imu?.profile_error || 'The main program reported an unsupported IMU Type'
    : !selection?.can_start ? selection?.reason || 'The main program does not yet support web page selection type: please update the main program by the maintainer first' : null;
  const select = async () => {
    setBusy(true); setMessage(null);
    try {
      const reply = await link.cmd('imu.op', { op: 'profile-select', profile, confirmed: true }, 180000);
      setMessage(reply.ok ? 'The type has been saved and the calibration mode is being reconnected. Hold your hands steady and keep unloading, complete the above installation direction collection and main program verification.'
        : reply.reason || reply.error || 'Type selection is not completed: check the session status, cancel and restore the original parameters');
    } finally { setBusy(false); }
  };
  return html`<section class="board imu-card">
    <h3>Chip <span class="sv-small">In use: ${chipLabel(imu, live, diagnosticElapsed)}</span></h3>
    <p class="sv-small">Existing automatic recognition support FT6, IMU-to-DXL(Feetech); SFLP 124/12(Dynamixel 2.0).FT6 Identify with your own small board based on known identity; universal DXL2 Only confirm compatible layouts.</p>
    <p class="sv-small">Qinmo Undocumented unique identity, need to be selected here once. After saving, this type and unit will be used when booting later; the page displays ”Configured” and the compatible layout will not be regarded as manufacturer certification. After the board is replaced or the installation method is changed, the installation direction must be re-verified..</p>
    ${imu?.source === 'bus' || imu?.source == null ? html`<label class="sv-small">Bus IMU Type
      <select aria-label="Bus IMU Type" value=${profile} disabled=${busy || !!imu?.redo?.active}
        onChange=${e => { setProfile(e.target.value); setMessage(null); }}>
        <option value="legacy">Automatic identification (existing board)</option><option value="qinmo">Qinmo · Feetech · original value ÷ 16.4 °/s</option>
      </select></label>
      <div class="imu-actions"><${TwoStep} key=${profile} label="Save type and reconnect"
        ask="Stabilized, confirm reconnection and recalibrate" onConfirm=${select} disabled=${busy || !!reason}
        title=${reason} busyLabel="Saving type and reconnecting…" /></div>
      <p class="sv-small">First stabilize and release the force. After saving, the main program will restart and enter the calibration mode, and the old installation direction will be invalid; it will be completed only after the verification is passed. Cancel to restore the original parameters; when the startup fails and is restored, it will stay in the calibration mode..</p>
      ${reason ? html`<p class="sv-warn">${reason}</p>` : null}
      ${message ? html`<p role="status" class="sv-small">${message}</p>` : null}` : null}
    <p class="sv-small">I²C The module must be connected before starting up for the first time. I picked it up later, use SSH Run on duck</p>
    <p><code class="num">sudo microduck-firstboot --detect-imu-only --force</code></p>
    <p class="sv-small">It will recheck IMU And fill in the startup configuration; restart the main program after running.</p>
  </section>`;
}

function blockReason(st, imu, live) {
  if (!st) return 'Not connected yet';
  if (live === false) return 'Can’t connect to the duck: wait for it to come back';
  if (imu?.profile_error) return imu.profile_error;
  if (imu?.redo?.active) return 'Recalibrating the installation direction: complete the main program verification first, or cancel and restore the original parameters';
  if (st.posture === 'servo_session') return 'The servo page still occupies the bus (it will not be automatically handed back when the servo is held): Click ”Return to the main program” on the top’';
  if (st.posture === 'absent') return 'The duck main program is not running';
  if (st.posture === 'starting') return `The main program is still starting${st.start_error ? `: ${st.start_error}` : ''}`;
  if (st.mode === 'commissioning') {
    // Calibration mode can also stand(fork hold-home, User 10-21): You can calibrate while standing, and you can calibrate without confirming the direction (calculate the entire new direction, Chapter 3 Write step by step)
    if (!st.hold) return 'Calibration mode is soft: first click the ”Standing Enable” button above to make it stand up (support it with both hands))';
    if (st.hold.stage !== 'holding') return 'Standing up: wait for it to stand firm';
    if (!okVec(st.gravity) || st.joints_age_ms == null || st.joints_age_ms > RULES.stale_ms) return 'No real-time attitude data';
    return null;
  }
  if (imu?.mount?.verified === false) return 'The direction has not been confirmed yet: do the “rough correction” above first.’';
  // Stance is not enabled: prompts you to click ”Enable Stance” above (task 17)
  if (st.posture === 'limp') return 'Soft: First click ”Enable Standing” above to make it stand up (holding both hands)';
  if (st.posture === 'homing') return 'Standing up: wait for it to stand firm';
  if (st.posture === 'walking') return 'Walking: stop first';
  if (st.posture === 'policy') return 'The policy is running, and it will move when you mention it: press the handle +, Go back to ”stand still” and do it again';
  if (st.posture === 'sitting') return 'Sitting: First click ”Enable Standing” above to make it stand up';
  if (st.posture !== 'holding') return 'Can’t read its current posture';
  if (!okVec(st.gravity) || st.joints_age_ms == null || st.joints_age_ms > RULES.stale_ms) return 'No real-time attitude data';
  if (st.imu?.status === 'missing' || st.imu?.status === 'frozen') return 'IMU The reading is abnormal, check the line first';
  return null;
}

// ---------------- Standing enable / Incapacitation (mission 17, User 10-21: ‘There must be a button to enable and disable the stance.’) ----------------
// ‘Standing posture enabled” take the remote control card ”stand up” the same way: link.cmd('pad.op', {op: 'stand'}), The rear end is judged again according to the posture (soft robot.init, Sitting sit_toggle);
// Determine whether you can press the ”stand up” button on the remote control card in the snapshot of the controller.(pd.motion.buttons.stand).‘Incapacitation (discharging force)” take the same path as the top ”discharging force”: link.cmd('relax').
// Calibration mode can also stand (user 10-21: ‘Wouldn’t it be great if we could also calibrate the standing posture? You have to switch to sports mode”): ”Standing enable” is activated imu.op hold →
// fork Calibration mode hold-home, 15 together 3 seconds to go HOME Locked (no balance, hold on)), IMU Read as usual, do standing calibration in calibration mode;
// ‘”Disable” and go to the top to ”unload” (in calibration mode robot.relax It’s the bus relax).
const POSE_CN = { holding: 'standing', policy: 'Standing (the policy is running)', walking: 'Walking', limp: 'Soft', homing: 'Standing up',
  sitting: 'Sitting', commissioning: 'Calibration mode (soft)', starting: 'The main program is starting', absent: 'The main program is not running', servo_session: 'Steering gear in progress' };
const HOLD_CN = { holding: 'Calibration mode (standing)', ramping: 'Calibration mode (standing up)' };
const HOLD_CONFIRM = 'Calibration mode stance enable: 15 The servo will be here 3 Move to standing position and lock together within seconds.\n'
  + 'The calibration mode does not care about balance. You need to hold on to something after standing up; the direction is set on the servo page (if it has not been set, use the setting in the main program file.).\n Hold the duck with both hands, are you sure??';

function StanceCard({ st, imu, pd, link, live }) {
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const commissioning = (st?.mode || imu?.mode) === 'commissioning';
  const hold = st?.hold || imu?.hold || null;
  const now = !st ? 'Not connected yet' : live === false ? 'Can’t connect to the duck' : st.posture === 'servo_session' ? POSE_CN.servo_session
    : commissioning && hold ? HOLD_CN[hold.stage] || 'Calibration mode (standing)' : (POSE_CN[st.posture] || 'Cannot read');
  const sb = pd?.motion?.buttons?.stand;              // Judgment of the remote control card ”standing up” (snapshot of the handle pushed by the backend, 1 Hz It’s enough)
  const standWhy = !st || live === false ? 'Can’t connect to the duck: wait for it to come back'
    : imu?.redo?.active ? 'Keep unloading during recalibration: support with both hands, then stand up after completion or cancellation'
    : st.posture === 'servo_session' ? 'The servo page still occupies the bus: click ”Return to the main program” on the top’'
      : st.posture === 'starting' ? 'The main program is still starting: wait for it to get up'
        : commissioning ? (hold ? (hold.stage === 'holding' ? 'Already standing' : 'Standing up') : null)
          : sb && !sb.ok ? sb.why : null;
  const stand = async () => {
    if (commissioning) {
      if (!window.confirm(HOLD_CONFIRM)) return;
      setBusy(true); setMsg(null);
      const r = await link.cmd('imu.op', { op: 'hold' }, 25000);
      setBusy(false);
      setMsg(r.ok ? { ok: true, text: 'The standing position has been maintained. Continue to stabilize during the calibration. After the calibration is completed, click ”Global Unloading” in the upper right corner.’.' }
        : { ok: false, text: r.reason || r.error || 'Didn’t stand up' });
      return;
    }
    if (typeof st?.tilt_deg === 'number' && st.tilt_deg > 30
      && !window.confirm(`It is now lying down (tilted ${Math.round(st.tilt_deg)}°).When you stand up, your legs will suddenly exert force: are you sure you have supported them properly??`)) return;
    setBusy(true); setMsg(null);
    const r = await link.cmd('pad.op', { op: 'stand' }, 10000);
    setBusy(false);
    setMsg(r.ok ? { ok: true, text: 'Stand up and send out: hold it with both hands, stand firm and then start standing calibration.' } : { ok: false, text: r.reason || r.error || 'Didn’t stand up' });
  };
  return html`<section class="board imu-card imu-stance">
    <h3>Standing posture <span class="sv-small">Calibrate while standing and ask it to stand first</span></h3>
    <div class="imu-actions">
      <button class="btn-dark imu-stand" disabled=${!!standWhy || busy} onClick=${stand}
        title=${standWhy || 'Same path as ”Stand Up” on the remote control card'}>${busy ? 'Wait for it to reply…' : 'Standing enable'}</button>
      <span class="sv-small imu-stance-now">now: <b>${now}</b></span>
    </div>
    ${standWhy ? html`<p class="sv-small imu-stance-why">${standWhy}</p>` : null}
    ${imu?.redo?.active ? null : commissioning
      ? html`<p class="sv-small">15 The servo is turned to the standing position and locked, providing no balance. Continue to stabilize, and when finished, click ”Global Relief” in the upper right corner’.</p>`
      : standWhy ? null
        : html`<p class="sv-small">The standing posture enable is the same as the remote control ”stand up”. Continue to stabilize, and when finished, click ”Global Relief” in the upper right corner’.</p>`}
    ${msg ? html`<div class=${'banner ' + (msg.ok ? 'warn' : 'bad')} role="status"><span>${msg.text}</span></div>` : null}
  </section>`;
}

/** What to say to someone at this moment in the collection (big characters)+ A supplement (small print). */
function collectWords(W) {
  if (W.paused) return [W.paused, ''];
  if (!W.done.still) {
    return [W.moved ? 'Moved, count again' : 'Place it on a flat table, let go and don’t touch it',
      `This duck is standing on its own 3 Seconds are the reference for ”official stance” · More ${Math.max(0, RULES.still_s * (1 - W.progress)).toFixed(1)} seconds`];
  }
  const next = nextTodo(W);
  const n = next ? STEP[next] : null;
  const tip = n ? `Hold both sides of the torso with both hands and lift it up a little (feet off the table) 2–3 cm), Stop for half a second, then continue${n.short}tilt(${n.how})15° Left or right, stop 1 seconds. Any order` : '';
  if (W.over) return ['Too many, please reply a little bit', tip];
  if (W.repeat) return [`${STEP[W.repeat].cn}Already noted`, `Put it back to Duanping and do${next ? STEP[next].cn : 'Next'}`];
  if (W.needLevel) return ['Stop flat at the tip', 'The zero point is not recorded: before each tilt, stop for half a second.'];
  if (W.inZone && W.cand) return [`${STEP[W.cand].cn}: Stop…`, 'Pause again and write it down.'];
  return [n ? `Next: ${n.cn}` : 'Everything is ready', tip];
}

function CollectCard({ st, imu, live, W, act, muted, setMuted }) {
  const block = blockReason(st, imu, live);
  const ph = W.phase;
  const guardErr = st?.guard?.max_joint_error_deg;
  const res = W.result;
  const mute = html`<label class="imu-mute" title="Make a sound when you complete one direction."><input type="checkbox" checked=${muted}
    onChange=${(e) => setMuted(e.target.checked)} /> mute</label>`;
  let button;
  if (ph === 'collect') button = html`<button class="imu-big rec" onClick=${act.end}><span class="rec-dot"></span>Collecting... (Click here to end)</button>`;
  else if (ph === 'solving') button = html`<button class="imu-big" disabled>Calculating…</button>`;
  else if (ph === 'short') button = html`<button class="imu-big" onClick=${act.resume}>Next pick</button>`;
  else button = html`<button class="imu-big" disabled=${!!block} onClick=${act.start}>${ph === 'idle' ? 'Start collecting' : 'Reacquisition'}</button>`;
  const [say, sub] = ph === 'collect' ? collectWords(W) : ['', ''];
  return html`<section class="board imu-card imu-collect">
    <h3>Calibration while standing <span class="sv-small">approx. 1 minutes · two hands</span>${mute}</h3>
    ${ph === 'idle' ? html`<details class="imu-instructions"><summary>Collection steps</summary><ol class="imu-howto">
      <li>The duck stands up (click ”Enable Standing” above or press the handle +, Don’t drive and walk), click “Start Collection’.</li>
      <li>Place it on a flat table, <b>Don’t touch it 3 seconds</b>.</li>
      <li>Stand behind the duck (face the same direction with it, its left is your left), hold both sides of the torso with both hands and lift it up, <b>Lean forward, backward, left and right once each</b>:
        Each time the tip stops flat for half a second, then tilts 15° Stop left and right 1 seconds. Any order, 3D The arrow on will demonstrate.</li>
      <li>When enough in one direction, the point lights up and beeps; when all four lights up, it automatically ends and counts automatically..</li>
    </ol></details>` : null}
    ${ph === 'collect' || ph === 'solving' || ph === 'short' ? html`<div class="imu-live">
      <${DirPad} W=${W} />
      <div class="imu-live-txt">
        ${ph === 'collect' ? html`<p class="imu-say"><b>${say}</b><br /><span class="sv-small">${sub}</span></p>
          ${!W.done.still ? html`<div class="imu-bar" aria-label="Static progress"><span style=${{ width: `${Math.round(W.progress * 100)}%` }}></span></div>`
            : html`<p class="imu-tilt num"><b>${fmt(W.live?.t)}°</b><span>A moment away from Duanping</span></p>`}`
        : ph === 'solving' ? html`<p class="imu-say"><b>Finished picking, counting now…</b></p>`
          : html`<p class="imu-say"><b>Not bad: ${names(W.missing)}</b><br />
            <span class="sv-small">Keep whatever you have done. Click ”Continue to Pick”${names(W.missing)}Make up; if you don’t want to do it again, just “do it again”’.</span></p>`}
      </div>
    </div>` : null}
    ${ph === 'error' ? html`<div class="banner bad" role="alert"><b>Didn’t work out</b><span class="more">${W.error}</span></div>` : null}
    ${ph === 'done' && res && !res.ok ? html`<p class="sv-warn">The calibration is not completed. The reasons and steps to be done are in the ”Results” below..</p>` : null}
    ${block && ph !== 'solving' ? html`<p class="sv-warn">${block}</p>`
      : ph === 'idle' && guardErr != null && guardErr > 5 ? html`<p class="sv-warn">Leg separation HOME Not bad ${fmt(guardErr)}°: If the stance is incorrect, the compensation will also be incorrect. First calibrate the zero position of the servo</p>` : null}
    <div class="imu-actions">${button}
      ${ph === 'short' || ph === 'collect' ? html`<button class="btn-light" onClick=${act.start} disabled=${!!block && ph !== 'collect'}>Start over</button>` : null}</div>
  </section>`;
}

const GRADE = { good: ['OK', 'ok'], ok: ['Available', 'warn'], coarse: ['Rough proof', 'warn'] };

function ResultCard({ res, imu, link, onRedo }) {
  const [checks, setChecks] = useState({});
  const [busy, setBusy] = useState(false);
  const [out, setOut] = useState(null);
  useEffect(() => { setChecks({}); setOut(null); }, [res]);
  if (!res) return null;
  const P = res.parts || {}, Q = res.quality || {}, R = res.rules || {};
  const confirms = res.confirm || [];
  const allChecked = confirms.every((_, i) => checks[i]);
  const [gw, gk] = GRADE[Q.grade] || ['—', ''];
  const redo = (res.redo || []).filter((k) => STEP[k]);
  const save = () => {
    // The backend keeps this result pending; only the shared commit dialog writes it.
    setOut({ ok: true, text: 'The calibration results have been recorded. Please preview them and write them into the main program..' });
    window.dispatchEvent(new Event('console:commit'));
  };
  const detail = html`<table class="imu-table num">
      <thead><tr><th>Steps</th><th class="r">tilted</th><th class="r">tilted</th><th class="r">Akira</th><th></th></tr></thead>
      <tbody>${STEPS.map((k) => { const s = (res.steps || {})[k] || {}; return html`<tr class=${s.ok === false ? 'bad' : ''}
        title=${s.ref ? `zero point: ${s.ref}${s.ref_offset_deg != null ? `(Still on the table ${fmt(s.ref_offset_deg)}°)` : ''}` : ''}>
        <td>${STEP[k].cn}</td><td class="r">${k === 'still' ? '—' : `${fmt(s.tilt_deg, 0)}°`}</td>
        <td class="r">${s.skew_deg != null ? `${fmt(s.skew_deg, 0)}°` : '—'}</td><td class="r">${s.spread_deg != null ? `${fmt(s.spread_deg)}°` : '—'}</td>
        <td>${s.ok ? '✓' : s.msg || (s.ok === false ? '×' : '')}</td></tr>`; })}</tbody>
    </table>
    ${res.ok && Q.grade !== 'coarse' ? html`<p class="sv-small">Self-test: Difference between before and after ${fmt(Q.fb_pair_deg)}°, Two differences left and right ${fmt(Q.lr_pair_deg)}°, Difference between front and rear and left and right ${fmt(Q.cross_deg)}°,
      The steepest step ${fmt(Q.max_skew_deg)}°(The smaller the better; each step is inclined ≤${R.good_skew_deg ?? 10}°, Two pairs of differences ≤${R.good_cross_deg ?? 6}° Comment ”Good”’,
      Oblique >${R.skew_max_deg ?? 20}° Or two pairs of differences >${R.cross_max_deg ?? 12}° Judgment failed)</p>` : null}
    ${res.standard ? html`<p class="sv-small">New directions: ${res.standard.text}${res.standard.off_deg > 0.5 ? `(Again biased ${fmt(res.standard.off_deg)}°)` : ''}</p>` : null}
    ${res.mount ? html`<details class="imu-details"><summary>New installation direction (quaternion w, x, y, z)</summary><code class="num">${res.mount.map((x) => fmt(x, 6)).join(', ')}</code></details>` : null}`;
  return html`<section class="board imu-card">
    <h3>Result ${res.ok ? html`<span class=${'imu-grade ' + gk}>${gw}</span>` : html`<span class="imu-grade bad">Failed</span>`}</h3>
    ${!res.ok ? html`<p class="sv-warn">${res.reason}</p>
      ${redo.length ? html`<div class="imu-actions"><button class="btn-dark" onClick=${() => onRedo(redo)}>Make up${names(redo)}</button>
        <span class="sv-small">Save the other steps and redo only this one${redo.length > 1 ? 'How many' : 'one'}step</span></div>` : null}` : html`
      <div class="imu-parts num">
        <div><span>before and after</span><b>${sgn(P.pitch_deg)}°</b><small>+ = Readings lean forward when standing</small></div>
        <div><span>Around</span><b>${sgn(P.roll_deg)}°</b><small>+ = Left leaning</small></div>
        <div><span>Orientation</span><b>${sgn(P.yaw_deg)}°</b><small>Around the vertical axis, cannot be seen when standing</small></div>
        <div><span>Total</span><b>${fmt(P.total_deg)}°</b><small>relative to current direction</small></div>
      </div>`}
    ${res.check ? html`<p class=${res.check.ok ? 'sv-small imu-check' : 'sv-warn imu-check'}>${res.check.ok
      ? `✓ The only difference from the current direction used by the main program is ${fmt(res.check.diff_deg)}°, Steering tilt ${fmt(res.check.tilt_deg)}°: ${res.check.recorded ? 'Note down ”Checked” (Overview Getting Started Checklist No. 2 step)' : 'Close enough, but not recorded (see log)'}`
      : `This time does not count as ”checked’: ${res.check.why}`}</p>` : null}
    ${(res.notes || []).map((n) => html`<p class="sv-small">· ${n}</p>`)}
    ${res.ok ? html`<details class="imu-details"><summary>Detailed data</summary>${detail}</details>` : detail}
    ${confirms.map((c, i) => html`<label class="imu-confirm"><input type="checkbox" checked=${!!checks[i]} onChange=${(e) => setChecks({ ...checks, [i]: e.target.checked })} /> ${c}</label>`)}
    ${res.ok ? html`<div class="imu-save">
      <button class="btn-dark" disabled=${!res.mount} onClick=${save}>Go to the Getting Started List 3 step</button>
      <span class="sv-small">Only the direction is recorded here; No. 3 Step ”Write into main program” will restart the main program and switch to sports mode.</span>
    </div>` : null}
    ${!res.mount && res.ok ? html`<p class="sv-warn">Cannot calculate the new direction (do not know the current direction), cannot write</p>` : null}
    ${out ? html`<div class=${'banner ' + (out.ok ? 'warn' : 'bad')} role="status"><b>${out.ok ? 'Written' : 'Not written'}</b><span class="more">${out.text}</span></div>` : null}
  </section>`;
}

// The results of standing fine calibration are recorded first. Studio(imu-pending.json); Write the main program in the getting started list. 3 step by step.

// ---------------- The direction is not confirmed and cannot stand up: rough calibration first ----------------

function CoarseCard({ st, imu, link, live }) {
  const [opened, setOpened] = useState(false);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const mode = st?.mode || imu?.mode;
  const redo = imu?.redo || {};
  const context = imuContext(mode, imu);
  useEffect(() => { setOpened(false); setMsg(null); }, [context]);
  const open = link.status === 'open' && live !== false;
  const commissioning = mode === 'commissioning';
  const verified = imu?.mount?.verified === true;
  const working = !!(imu?.job && !imu.job.done && !imu.job.failed);
  const canCollect = commissioning && !imu?.profile_error && (!redo.active || ['commissioning', 'finish_failed'].includes(redo.phase));
  const showSteps = canCollect && (!verified || opened || redo.active);
  const startWhy = !open ? 'Can’t connect to the duck: wait for it to come back' : imu?.profile_error ? imu.profile_error : working ? 'The previous operation has not ended yet'
    : commissioning ? null : !redo.can_start ? redo.reason || 'Temporarily unable to return to calibration mode: unload force first and wait for reading update' : null;
  const run = async (op) => {
    setBusy(true); setMsg(null);
    const r = await link.cmd('imu.op', { op, confirmed: true }, 90000);
    setBusy(false);
    setMsg({ ok: r.ok, text: r.ok ? r.data?.note || (op === 'redo-start'
      ? 'It has returned to the calibration mode, keep unloading, hold the duck with both hands and start collecting.' : 'Canceled, original installation direction and mode restored.')
      : r.reason || r.error || 'The operation is not completed: check the current status and try again' });
  };
  const start = async () => {
    if (startWhy || busy) return;
    if (commissioning) { setMsg(null); setOpened(true); }
    else await run('redo-start');
  };
  return html`<section class="board imu-card imu-coarse">
    <h3>IMU Installation direction <span class="sv-small">${redo.active ? 'Recalibration not completed' : verified ? 'Saved and can be re-verified' : 'First calibration'}</span></h3>
    <p class="sv-small">First adopt the static and forward tilt, calculate the installation direction (quaternion), and then verify it by the main program. If the installation method has been changed or the adjustment was not correct last time, you can do it again..</p>
    ${imu?.mount_protocol_mismatch ? html`<p class="sv-warn">The bus protocol does not match the existing installation direction: recalibration is required; the direction must be confirmed only after the main program has passed the verification..</p>` : null}
    ${redo.active ? html`<p class="sv-warn">${canCollect
      ? 'This recalibration has not been completed yet: hold the duck with both hands and keep unloading. After passing the verification, the original mode will be restored; you can also cancel and restore the original parameters..'
      : 'Switching or restoring the calibration session, please wait for the current operation to end; if it cannot be restored, you can cancel and restore the original parameters..'}</p>
      <div class="imu-actions"><${TwoStep} label="Cancel and restore original parameters" ask="Support the duck and confirm to restore the original direction and mode?"
        disabled=${!open || busy || working}
        onConfirm=${() => run('redo-cancel')} busyLabel="Recovering…" /></div>` : null}
    ${!showSteps && !redo.active ? html`<div class="imu-actions"><${TwoStep}
      label="Recalibrate direction" ask=${commissioning ? 'Support the duck and confirm re-collection?' : 'After supporting and releasing the force, confirm the restart and enter the calibration mode.?'}
      cls="btn-dark" disabled=${!!startWhy || busy} title=${startWhy} onConfirm=${start} busyLabel="Entering calibration mode…" /></div>
      <p class="sv-small">${commissioning
        ? 'Hold your hands steady, you can release the force to hold it, or you can enable the standing position and wait until you stand firm before collecting again..'
        : 'Steady the duck before recalibrating, and click ”Global Relief” in the upper right corner. When entering and completing, the main program will be restarted and the original IMU Direction.'}Keep the zero position, direction and limit of the servo; adopt the new direction only after passing the verification.</p>
      ${startWhy ? html`<p class="sv-warn">${startWhy}</p>` : null}` : null}
    ${showSteps ? html`<${CoarseSteps} key=${context} link=${link} disabled=${!open || busy || working} unloadedOnly=${!!redo.active}
      onBegin=${() => setOpened(true)} onDone=${(text) => setMsg({ ok: true, text })} />` : null}
    ${msg ? html`<div class=${'banner ' + (msg.ok ? 'warn' : 'bad')} role="status"><span>${msg.text}</span></div>` : null}
  </section>`;
}

function CoarseSteps({ link, disabled, unloadedOnly, onBegin, onDone }) {
  const [step, setStep] = useState('idle');       // idle / still / fwd / confirm / verifying / done / failed
  const [still, setStill] = useState(null);
  const [res, setRes] = useState(null);
  const [checks, setChecks] = useState({});
  const [out, setOut] = useState(null);
  const [busy, setBusy] = useState(false);
  const alive = useRef(true);
  useEffect(() => () => { alive.current = false; }, []);
  const grab = async (phase, seconds) => {
    if (disabled || busy) return null;
    onBegin();
    setBusy(true); setOut(null);
    const r = await link.cmd('imu.op', { op: 'coarse-capture', phase, seconds }, 15000);
    if (!alive.current) return null;
    setBusy(false);
    if (!r.ok) { setOut({ ok: false, text: r.reason || r.error || 'No reading taken' }); return null; }
    return r.data || {};
  };
  const takeStill = async () => {
    const d = await grab('still', 3);
    if (!d) return;
    setStill(d); setStep('fwd');
    setOut({ ok: true, text: `Still acquisition ${d.n} readings. Now bow your head forward 15–30°, Stop and click Next.` });
  };
  const takeFwd = async () => {
    const d = await grab('fwd', 3);
    if (!d) return;
    const samples = [...((still && still.samples) || []), ...(d.samples || [])];
    setBusy(true);
    const r = await link.cmd('imu.op', { op: 'solve', mode: 'coarse', frame: 'body', samples }, 20000);
    if (!alive.current) return;
    setBusy(false);
    if (!r.ok || !r.data || r.data.ok !== true) {
      setStep('failed');
      setOut({ ok: false, text: r.reason || (r.data && r.data.reason) || r.error || 'Can’t calculate direction' });
      return;
    }
    setRes(r.data); setStep('confirm');
    setOut({ ok: true, text: 'The direction is calculated: check the actual installation method of the module, and then submit it to the main program for verification..' });
  };
  const reset = () => { setStep('idle'); setStill(null); setRes(null); setChecks({}); setOut(null); };
  const verify = async () => {
    if (disabled || busy || !res?.mount) return;
    setBusy(true); setStep('verifying'); setOut(null);
    const r = await link.cmd('imu.op', { op: 'verify', confirmed: true, mount_wxyz: res.mount }, 90000);
    if (!alive.current) return;
    if (r.ok) onDone(r.data?.note || 'The main program has been verified and the installation direction has been saved..');
    setBusy(false);
    if (r.ok) { setStep('done'); setOut({ ok: true, text: (r.data && r.data.note) || 'The main program has been verified and the installation direction has been written into the calibration file.' }); }
    else { setStep('failed'); setOut({ ok: false, text: r.reason || r.error || 'The main program failed verification' }); }
  };
  const confirms = (res && res.confirm) || [];
  const allChecked = confirms.every((_, i) => checks[i]);
  const nowStep = step === 'idle' ? 'still' : step;
  return html`<div class="imu-coarse-steps">
    <p class="sv-small">${unloadedOnly
      ? 'This recalibration session will restore the original operating mode: remain disabled (unloading) and hold the duck with both hands..'
      : 'Coarse calibration is done in the calibration mode: you can click ”Stand Enable” first, and then hold it with both hands after standing firm; you can also hold it with both hands after being disabled (unloading force). Standing mode only locks the joints and requires constant support..'}
      First place the whole duck straight, don’t move, and pick 3 seconds; then let the entire torso lean forward 15–30° stop, pick 3 seconds; the computer calculates the direction and then gives it to the main program to check again..</p>
    ${nowStep === 'still' ? html`<div class="imu-coarse-step">
      <p class="imu-say"><b>① Hold the duck, straighten it, and don’t move.</b></p>
      <p class="sv-small">Hold the torso with both hands and let the object stand upright with the feet facing down and remain still; those who have the standing posture enabled will wait until they stand firm first. The screen will still display in the old direction, please refer to the real object for alignment..</p>
      <button class="btn-dark" disabled=${busy || disabled} onClick=${takeStill}>${busy ? 'Collecting…' : 'Still(3 seconds)'}</button>
    </div>` : null}
    ${nowStep === 'fwd' ? html`<div class="imu-coarse-step">
      <p class="imu-say"><b>② Bow forward 15–30°, Stop</b></p>
      <p class="sv-small">Hold the entire torso and lean forward, head downward, and slowly lower to 15–30°, Stay still 3 seconds. Don’t just turn your head, and don’t tilt it left or right.</p>
      <div class="imu-actions">
        <button class="btn-dark" disabled=${busy || disabled} onClick=${takeFwd}>${busy ? 'Collection / Calculating…' : 'Lean forward(3 seconds)'}</button>
        <button class="btn-light" disabled=${busy || disabled} onClick=${takeStill}>Re-mining still</button>
      </div>
    </div>` : null}
    ${nowStep === 'confirm' && res ? html`<div class="imu-coarse-step">
      <p class="sv-small">Calculate rough correction: ${res.standard ? `${res.standard.text}${res.standard.off_deg > 0.5 ? `(Again biased ${fmt(res.standard.off_deg)}°)` : ''}` : 'Direction calculated'}.
        This time only static and forward leaning are used, and the left and right have not been tested yet; then do the following ”Standing Calibration” for fine calibration..</p>
      ${(res.notes || []).map((n) => html`<p class="sv-small">· ${n}</p>`)}
      ${confirms.map((c, i) => html`<label class="imu-confirm"><input type="checkbox" checked=${!!checks[i]}
        onChange=${(e) => setChecks({ ...checks, [i]: e.target.checked })} /> ${c}</label>`)}
      <div class="imu-actions">
        <button class="btn-dark" disabled=${busy || disabled || !res.mount || !allChecked} onClick=${verify}>Leave it to the main program for verification</button>
        <button class="btn-light" disabled=${busy} onClick=${reset}>Redo</button>
      </div>
      <p class="sv-small"><b>Before clicking Verify, return the physical object to the right position and stop it..</b>After clicking, follow the prompts again. 20 Lean forward within seconds 15–30° and stop.</p>
    </div>` : null}
    ${nowStep === 'verifying' ? html`<div class="imu-coarse-step">
      <p class="imu-say"><b>Follow the main program prompts, in 20 Lean forward within seconds 15–30°</b></p>
      <p class="sv-small">Keep your hands cupped. The main program will first check the alignment and then the forward tilt; it will be saved after the verification is successful, and the recalibration session will need to wait until the original mode is restored..</p>
    </div>` : null}
    ${nowStep === 'done' ? html`<p class="sv-small">The main program has been verified and the direction has been written into the calibration file. The following ”Standing Calibration” can also be used for precise calibration..</p>` : null}
    ${nowStep === 'failed' ? html`<div class="imu-actions">
      <button class="btn-dark" onClick=${reset}>Redo</button>
      <span class="sv-small">Follow the specific reasons below; the recalibration session can be canceled and the original parameters restored..</span>
    </div>` : null}
    ${out ? html`<div class=${'banner ' + (out.ok ? 'warn' : 'bad')} role="status"><span>${out.text}</span></div>` : null}
  </div>`;
}

// ---------------- What the backend is doing (rough correction, writing, changing chips): report to the page step by step ----------------
// imu.job = { kind: 'coarse'|'save'|'set_chip'|'detect', title, msg, tilt_deg?, target_deg?, hold?, failed?, done? }
// Those few steps holding the duck (aligned ≤5°, Bow 15–30°)It depends on the inclination angle, so tilt_deg Capitalize

function JobBanner({ job }) {
  if (!job) return null;
  const kind = job.failed ? 'bad' : 'warn';
  return html`<div class=${'banner imu-job ' + kind} role="status" aria-live="polite">
    <b>${job.title || 'Doing'}</b><span class="more">${job.msg || ''}</span>
    ${job.tilt_deg != null ? html`<span class="imu-job-tilt num">${fmt(job.tilt_deg)}°${job.target_deg ? html`<small> / ${job.target_deg}</small>` : null}</span>` : null}
    ${job.hold != null && !job.done ? html`<span class="imu-bar small"><span style=${{ width: `${Math.round(Math.min(1, job.hold) * 100)}%` }}></span></span>` : null}
  </div>`;
}

// For testing purposes (you can feed a series of readings without connecting to the browser to see how the collection goes))
export const _test = { RULES, STEPS, TILTS, feed, freshWizard, startCollect, endCollect, resumeCollect, redoSteps,
  missingSteps, payload, findHold, findRef, spreadP90, tiltOf, qRotate };

// ---------------- Page ----------------

/** live / age: The same judgment as the overview(app.js of Main If it is calculated, it will be passed in); if it is not passed, just read it. st.joints_age_ms. */
export function ImuPage({ st, imu, link, live, age, diagnosticElapsed = 0, pd }) {
  const W = useRef(freshWizard());
  const [, bump] = useState(0);
  const redraw = () => bump((n) => n + 1);
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [muted, setMutedState] = useState(loadMute);
  const mutedRef = useRef(muted);
  const setMuted = (v) => { mutedRef.current = v; setMutedState(v); saveMute(v); };
  const context = imuContext(st?.mode || imu?.mode, imu);

  useEffect(() => {
    W.current = freshWizard(); setRes(null); setMsg(null); redraw();
  }, [context]);

  useEffect(() => {
    if (!feed(W.current, st, live)) return;
    for (const e of W.current.events.splice(0)) if (!mutedRef.current) beep(e);
    redraw();
  }, [st, live]);

  // The collection is finished: leave it to the backend for calculation (the backend will calculate it from the old direction) calibration-status Take it, no need to send it via page)
  const phase = W.current.phase;
  useEffect(() => {
    if (phase !== 'solving') return undefined;
    let dead = false;
    const w = W.current;
    link.cmd('imu.op', { op: 'solve', frame: 'body', mode: 'full', samples: payload(w) }, 15000).then((r) => {
      if (dead || W.current !== w) return;
      if (r.ok && r.data) { w.phase = 'done'; w.result = r.data; setRes(r.data); }
      else { w.phase = 'error'; w.error = r.reason || r.error || 'Didn’t calculate it'; }
      redraw();
    });
    return () => { dead = true; };
  }, [phase, context]);

  const act = {
    start: () => { audioUnlock(); startCollect(W.current, performance.now() / 1000); setRes(null); redraw(); },
    end: () => { endCollect(W.current); redraw(); },
    resume: () => { audioUnlock(); resumeCollect(W.current); redraw(); },
  };
  const onRedo = (steps) => { audioUnlock(); redoSteps(W.current, steps); setRes(null); redraw(); };

  const run = async (args, what, timeout = 15000) => {
    setBusy(true); setMsg(null);
    const r = await link.cmd('imu.op', args, timeout);
    setBusy(false);
    setMsg(r.ok ? { ok: true, text: `${what}: ${r.data?.note || 'OK'}` } : { ok: false, text: `${what}Failed: ${r.reason || r.error || 'No reason stated'}` });
    return r;
  };
  const w = W.current;
  const F = freshText(st, live, age);
  const arrow = w.phase === 'collect' && w.done.still ? nextTodo(w) : null;
  const cue = w.phase === 'collect' ? (!w.done.still ? 'Still 3 Seconds: Don’t touch it' : arrow ? `Next: ${STEP[arrow].cn}(Any order)` : null) : null;
  return html`<div class="imu-page">
    <details class="console-imu-explanation"><summary>Calibration and Acquisition Instructions</summary><p>IMU Tell the policy which way to tilt the fuselage. Verification of installation direction, precision calibration of stance and writing into the main program are completed separately; the acquisition quality and main program readback results shall prevail..</p></details>
    <${JobBanner} job=${imu?.job} />
    ${msg ? html`<div class=${'banner ' + (msg.ok ? 'warn' : 'bad')} role="status"><span>${msg.text}</span>
      <a href="#" onClick=${(e) => { e.preventDefault(); setMsg(null); }}>Got it</a></div>` : null}
    <div class="imu-grid">
      <${ImuStage} st=${st} stale=${!F.live} corr=${res?.ok ? res.correction : null} parts=${res?.parts}
        collecting=${w.phase === 'collect'} arrow=${arrow} cue=${cue} />
      <div class="imu-side">
        <${StatusCard} st=${st} imu=${imu} live=${live} age=${age} diagnosticElapsed=${diagnosticElapsed} />
        <${DiagnosticCard} st=${st} imu=${imu} live=${live} diagnosticElapsed=${diagnosticElapsed} />
        <${CoarseCard} st=${st} imu=${imu} link=${link} live=${live} />
        <${StanceCard} st=${st} imu=${imu} pd=${pd} link=${link} live=${live} />
        <${CollectCard} st=${st} imu=${imu} live=${live} W=${w} act=${act} muted=${muted} setMuted=${setMuted} />
        <${ResultCard} res=${w.phase === 'done' ? res || w.result : null} imu=${imu} link=${link} onRedo=${onRedo} />
        <details class="board console-imu-chip" open=${!!imu?.profile_error || !!imu?.redo?.active}><summary>Chip configuration and connection diagnosis</summary><${ChipCard} imu=${imu} link=${link} live=${live} diagnosticElapsed=${diagnosticElapsed} /></details>
      </div>
    </div>
  </div>`;
}
