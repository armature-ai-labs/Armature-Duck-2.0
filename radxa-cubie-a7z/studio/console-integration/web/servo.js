// Servo page: servo-web Entire income Studio(User 10-18: ‘The servo is a tool that incorporates external tools, exactly the same’).
//
// layout (user 10-18: ‘The layout is not well written” “Everything is misaligned and messy” “Single mid-point calibration is enough, nothing else is needed”’):
// - left: 3D Fixed on the screen (scroll down without moving), below is a ”frequently used” card: one-click calibration, undo, go to official posture, keep all / Release, stop;
// - Right: 15 Press the left leg / Right leg / The head and neck are divided into three groups, all rows have the same set of fixed column widths, headers, and are aligned up and down.;
//   Click a row to expand voltage, load, current, and offset., P/D, Direction ±;
// - The ”More” folded at the bottom: movement methods, saved postures, advanced tools (export registers, change ID……), Log.
// When the bus is not taken over, the data comes from the main program and can only be viewed; click ”Start to adjust the servo” to Studio Take over the bus (main program stops, handle cannot be used)).
// The backend is studio/servo_ops.py(Copy servo-web of server.py).
import { html, Component, useState, useEffect, useRef, useCallback } from './vendor/preact-htm.module.js';
import { Duck3D, JOINT_NAMES } from './duck3d.js';
import { drawServoLabels } from './labels.js';
import { TwoStep } from './confirm.js';
import { Stepper } from './stepper.js';
import { servoReplyStatus } from './startup-status.js';

// Official reference pose: microduck_rl scene.xml keyframe of(servo-web same copy), radian, model convention, press JOINT_NAMES Sequence.
const POSES = {
  zero: { label: 'Zero position', rad: Array(15).fill(0) },
  stand: { label: 'Station', rad: [0, -0.0873, -0.4579, -0.0049, 0.453, 0.3491, 0.3491, 0, 0, 0, 0, 0.0873, 0.4579, 0.0049, -0.453] },
  sit: { label: 'sit', rad: [0, 0, -0.5236, 1.0472, 0, 0.5, 1.6, 0, 0, 0, 0, 0, 0.5236, -1.0472, 0] },
  fold: { label: 'Fold', rad: [0, 0, 1.57, 1.57, 0, 1, 1, 0, 0, 0, 0, 0, -1.57, -1.57, 0] },
};
const IDS = [20, 21, 22, 23, 24, 30, 31, 32, 33, 34, 10, 11, 12, 13, 14];       // = JOINT_NAMES The order of
const ID_OF = Object.fromEntries(JOINT_NAMES.map((n, i) => [n, IDS[i]]));
const NAME_OF = Object.fromEntries(IDS.map((id, i) => [id, JOINT_NAMES[i]]));
const GROUP_OF = (id) => (id >= 30 ? 'H' : id >= 20 ? 'L' : 'R');
const SEL_COLOR = { R: '#E5484D', L: '#2F7CF6', H: '#F5B400' };
const GROUPS = [['L', 'Left leg', '20–24'], ['R', 'Right leg', '10–14'], ['H', 'Head and neck', '30–34']];
const DANGER = { 5: 'ID: If you change it, it will conflict with the number. You can only connect this one on the bus and then change it.', 6: 'Baud rate: If changed, the connection will be lost.', 8: 'Response level: changed to 0 No packet will be returned after writing the command',
  9: 'Minimum angle limit', 11: 'Maximum angle limit', 19: 'Unloading conditions (protection switch): Turn off overheating and overcurrent and there will be no automatic unloading.', 33: 'Running mode: Change to speed mode and the servo will keep rotating.' };
const REGS = [[41, 'Acceleration', 1, 'SRAM'], [46, 'Running speed', 2, 'SRAM'], [48, 'Torque limit', 2, 'SRAM'],
  [50, 'Position loop P(Running)', 1, 'SRAM'], [51, 'Position loop D(Running)', 1, 'SRAM'], [21, 'Position loop P', 1, 'EEPROM'],
  [22, 'Position loop D', 1, 'EEPROM'], [23, 'Position loop I', 1, 'EEPROM'], [13, 'Maximum temperature limit', 1, 'EEPROM'], [19, 'Uninstall conditions', 1, 'EEPROM'],
  [28, 'Protection current', 2, 'EEPROM'], [9, 'Minimum angle limit', 2, 'EEPROM'], [11, 'Maximum angle limit', 2, 'EEPROM'], [8, 'Response level', 1, 'EEPROM'],
  [33, 'Operation mode', 1, 'EEPROM'], [5, 'ID', 1, 'EEPROM'], [6, 'Baud rate', 1, 'EEPROM']];

const fmt = (v, d = 0) => (typeof v === 'number' && isFinite(v) ? v.toFixed(d) : '—');
const sign = (v, d = 1) => (typeof v === 'number' ? `${v > 0 ? '+' : ''}${v.toFixed(d)}` : '—');
let calibHandler = null;      // ServoPage Settings: Use the same preview dialog box for ”Median Calibration” everywhere

// ---------------- 3D ----------------

function ServoStage({ sv, pose, setPose, selected, onSelect, fixed = false }) {
  const boxRef = useRef(null), canvasRef = useRef(null), duckRef = useRef(null);
  const [ready, setReady] = useState(false);
  const [moved, setMoved] = useState(false);

  useEffect(() => {
    const d = new Duck3D(canvasRef.current, { view: 'front', centerX: 0.5, centerY: 0.52, fill: 0.82 });
    duckRef.current = d;
    d.onUserMove = () => setMoved(true);
    d.onPick = (name) => ID_OF[name] && onSelect(ID_OF[name]);
    d.load('model/').then(() => setReady(true)).catch(() => {});
    return () => d.dispose();
  }, []);

  // Real-time: The reading is converted into radians (direction ×(Reading − 2048)× 2π / 4096); Reference pose: official keyframe
  useEffect(() => {
    const d = duckRef.current;
    if (!d || !ready) return;
    if (pose === 'live') {
      if (sv?.diagnostic) return;   // Raw startup feedback does not establish a calibrated pose.
      if (!sv?.rows?.length) return;
      d.setJoints(sv.rows.map((r) => (r.raw == null ? 0 : r.dir * (r.raw - 2048) * 2 * Math.PI / 4096)));
    } else {
      d.setJoints(POSES[pose].rad);
    }
    d.setGravity(null);
  }, [sv, pose, ready]);

  useEffect(() => {
    if (!ready) return;
    duckRef.current.select(selected ? NAME_OF[selected] : null, selected ? SEL_COLOR[GROUP_OF(selected)] : null);
  }, [selected, ready]);

  useEffect(() => {
    if (!ready || pose !== 'zero') return undefined;
    return drawServoLabels(duckRef.current, boxRef.current);
  }, [ready, pose]);

  return html`<div class="sv-stage" ref=${boxRef}>
    <canvas ref=${canvasRef} style=${{ visibility: pose === 'live' && sv?.diagnostic ? 'hidden' : 'visible' }}></canvas>
    ${!fixed ? html`<div class="sv-poses" role="tablist" aria-label="3D Display">
      ${[['live', 'real time'], ...Object.entries(POSES).map(([k, p]) => [k, p.label])].map(([k, label]) =>
        html`<button role="tab" aria-selected=${pose === k} class=${pose === k ? 'on' : ''} onClick=${(e) => { e.currentTarget.blur(); setPose(k); }}>${label}</button>`)}
    </div>` : null}
    ${!ready ? html`<span class="sv-loading">3D Model loading…</span>` : null}
    <span class="sv-note">${pose !== 'live' ? 'Reference pose · Not what the duck looks like now' : sv?.diagnostic ? 'Only raw feedback is available when starting diagnosis, and the calibration attitude is not displayed for the time being.' : 'Drag to rotate angle · Click the servo to select'}</span>
    ${moved ? html`<button class="reset-view" onClick=${(e) => { e.currentTarget.blur(); duckRef.current?.resetView(); setMoved(false); }}>Back to normal</button>` : null}
  </div>`;
}

// The first line of the page ”soft and hard”: P5 · D0 · Force limit 1000(Same as main program · Source)” (User 10-19: Strong P/D/The force limit is the same as the main program).
// If it is manually modified in the register panel, or if it is different but it is different, mark it in yellow and say something. backend servo_ops.gains_view
function GainsLine({ g }) {
  const man = g.manual || [], off = g.differ_on || [];
  return html`<div class="sv-sub sv-gains" title=${g.detail + (g.warn ? '\n' + g.warn : '')}>
    Soft and Hard: P${g.kp} · D${g.kd} · Force limit ${g.limit}(Same as main program · ${g.source})${
    g.warn ? html` · <span class="sv-warn">The parameter file is illegal, first press the main program default (see the log)</span>` : null}${
    man.length ? html` · <span class="sv-warn">Manually modified, different from the main program: ${man.map((m) => `#${m.id} ${m.what || 'Register'}=${m.value}(Register ${m.addr})`).join(', ')}</span>`
      : off.length ? html` · <span class="sv-warn">${off.map((i) => '#' + i).join(' ')} Apply force but the softness and hardness are different (release it first and then hold it, change it to this))</span>` : null}
  </div>`;
}

function Why() {
  return html`<section class="board sv-card sv-why">
    <h3>Why do we need people to set and mark the zero position?</h3>
    <ol>
      <li>There is an encoder in each servo. One revolution is 0–4095 Total 4096 grid. The steering wheel is installed one tooth at a time, and the angle at which each wheel is installed is different. A difference of one or two teeth is several degrees..</li>
      <li><b>Calibration</b>Just follow the picture above, put the duck into the official zero position (legs straight, head straight, mouth closed), and tell each servo ”Your current position is <b>2048</b>’, Write into the servo.</li>
      <li>After marking, the machine reads 2048 Just know that this joint is exactly at the zero position. Official procedures and trained walking strategies, Studio, <b>All with 2048 is zero</b>Let’s calculate the angle.</li>
      <li>If it is not marked correctly, the policy assumes that the legs are straight, but how many degrees are actually bent: they will be crooked when walking, rub against the ground, and fall easily..</li>
      <li>The machine itself does not know how the parts are installed. It can only be placed according to the official zero position, so this step needs to be done by people..</li>
    </ol>
  </section>`;
}

// ---------------- 15 Number: same set of column widths, aligned top and bottom ----------------

function commDot(r) {
  const reply = servoReplyStatus(r);
  if (reply) return html`<span class=${'sv-dot ' + reply.kind} title=${reply.word} aria-label=${reply.word}></span>`;
  const c = r.comm || {};
  const tip = c.asked == null
    ? `Total lost ${c.missed} times · Lost continuously now ${c.streak} times (main program statistics)`
    : `Ask ${c.asked} · Return ${c.ok} · lost ${c.missed} · Most consecutive losses ${c.max_streak}${c.alarm ? ` · Alarm ${c.alarm}` : ''}`;
  const kind = !r.fresh || c.streak >= 3 ? 'bad' : c.asked != null && c.missed > 0 && c.missed / Math.max(c.asked, 1) > 0.01 ? 'warn' : 'ok';
  return html`<span class=${'sv-dot ' + kind} title=${tip}></span>`;
}

function tempClass(r) {
  if (typeof r.temp !== 'number' || typeof r.temp_limit !== 'number' || !r.temp_limit) return '';
  if (r.temp >= r.temp_limit) return 'bad';
  if (r.temp >= r.temp_limit - 10) return 'warn';
  return '';
}

function Row({ r, open, selected, onSelect, op, follow, setHint }) {
  const [drag, setDrag] = useState(null);
  const last = useRef(0), release = useRef(null);
  useEffect(() => () => clearTimeout(release.current), []);
  const fresh = r.fresh === true && Number.isFinite(r.raw);
  const send = (v, force) => {
    if (!open || !fresh) return;
    if (!Number.isInteger(v) || v < 0 || v > 4095) { setHint('The target position must be 0–4095 Integer'); return; }
    if (r.torque !== 1) { setHint(`${r.id} ${r.cn} It has not been saved yet. Click ”Save” on this one first.’`); return; }
    const now = performance.now();
    if (!force && now - last.current < 50) return;
    last.current = now;
    op({ op: 'goal', id: r.id, pos: v }, 3000, true);
  };
  const onInput = (e) => { const v = +e.target.value; setDrag(v); clearTimeout(release.current); if (follow) send(v, false); };
  const onDone = (e) => { send(+e.target.value, true); clearTimeout(release.current); release.current = setTimeout(() => setDrag(null), 600); };
  const val = drag ?? r.raw ?? 2048, c = r.comm || {}, reply = servoReplyStatus(r);
  const read = (value, digits = 0) => fresh ? fmt(value, digits) : '—';
  return html`<article class=${'console-servo-item' + (selected ? ' expanded' : '') + (fresh ? '' : ' stale')}>
    <div class="console-servo-summary">
      <button class="console-servo-main" aria-expanded=${selected} aria-controls=${'servo-detail-' + r.id}
        onClick=${() => onSelect(selected ? null : r.id)}>
        <span class="console-servo-id">#${r.id}</span><span class="console-servo-name">${r.cn}
          <small>${fresh ? `${read(r.raw)} step` : reply?.word || 'Waiting for readback'}</small></span>
        <span class="console-servo-position num">${read(r.raw)}<small>step</small></span><span aria-hidden="true">${selected ? '⌄' : '›'}</span>
      </button>
      <div class="console-servo-actions" aria-label=${`${r.id} ${r.cn}Operation`}>
        <button class=${'btn-light' + (fresh && r.torque === 0 ? ' current' : '')} disabled=${!open}
          onClick=${() => op({ op: 'torque', on: 0, ids: [r.id] })} aria-label=${`#${r.id} Release`}>Release</button>
        <button class=${'btn-light' + (fresh && r.torque === 1 ? ' current' : '')} disabled=${!open || !fresh}
          onClick=${() => op({ op: 'torque', on: 1, ids: [r.id] })} aria-label=${`#${r.id} keep`}>keep</button>
        <button class="btn-light" disabled=${!open || !fresh} onClick=${() => calibHandler && calibHandler(String(r.id))}
          aria-label=${`#${r.id} Median calibration`}>Median</button>
      </div>
    </div>
    ${selected ? html`<div id=${'servo-detail-' + r.id} class="console-servo-detail">
      <div class="console-servo-metrics"><span>Temperature<b class=${tempClass(r)}>${read(r.temp)} °C</b></span>
        <span>Voltage<b>${read(r.volt, 1)} V</b></span><span>Current<b>${read(r.current_ma)} mA</b></span><span>Load<b>${read(r.load)}</b></span></div>
      <div class="console-servo-target"><label for=${'servo-target-' + r.id}>target position</label><b class="num">${fmt(val)} step</b>
        <div class="console-servo-target-line"><input id=${'servo-target-' + r.id} type="range" min="0" max="4095" step="1" value=${val} disabled=${!open || !fresh}
          aria-label=${`${r.cn} target position`} onInput=${onInput} onChange=${onDone} />
          <input type="number" min="0" max="4095" step="1" value=${val} disabled=${!open || !fresh} aria-label=${`${r.cn} Target original position`}
            onInput=${e => setDrag(e.target.value === '' ? '' : Number(e.target.value))} />
          <button class="btn-light" disabled=${!open || !fresh || !Number.isInteger(val)} onClick=${() => send(val, true)}>Move</button></div></div>
      <details><summary>Parameters and detailed readback</summary><div class="console-servo-parameters">
        <span>Running P / D / Force limit<b>${read(r.p_run)} / ${read(r.d_run)} / ${read(r.limit)}</b></span>
        <span>EEPROM P / D<b>${read(r.p)} / ${read(r.d)}</b></span><span>Zero offset<b>${fresh && r.offset != null ? r.offset : '—'}</b></span>
        <span>Original speed / Current<b>${read(r.speed_raw)} / ${read(r.current_raw)}</b></span>
        <span>Communication<b>${reply?.word || (fresh ? `lost ${c.missed ?? '—'} / Ask ${c.asked ?? '—'}` : 'Waiting for valid readback')}</b></span>
        <span>Status<b>${fresh && r.status != null ? r.status || 'No alarm' : '—'}</b></span>
        <span>Direction<button class="btn-light" disabled=${!open} onClick=${() => op({ op: 'set_dir', id: r.id, dir: -r.dir })}>${r.dir > 0 ? '+1' : '−1'}</button></span>
      </div></details>
    </div>` : null}
  </article>`;
}

// Servo data pushed every second 10 Times: If the content displayed in this line does not change, it will not be redrawn.(15 Line with slider, redrawing the entire page will make 3D Turn up the card)
const rowSig = (p) => { const r = p.r, c = r.comm || {};
  return [r.raw, r.deg, r.volt, r.temp, r.load, r.current_ma, r.current_raw, r.speed_raw, r.responding, r.torque, r.fresh, r.dir, r.offset, r.p, r.d, r.status,
    r.p_run, r.d_run, r.limit, r.gains_ok, c.missed, c.streak, p.open, p.selected, p.follow].join('|'); };
class RowPure extends Component {
  shouldComponentUpdate(next) { return rowSig(next) !== rowSig(this.props) || next.op !== this.props.op; }
  render(props) { return html`<${Row} ...${props} />`; }
}

function ServoList({ sv, open, selected, onSelect, op, follow, setHint }) {
  const rows = sv.rows || [];
  return html`<section class="board sv-list console-servo-list"><div class="console-card-head"><h2>Servo list</h2><span>${sv.online ?? '—'} / ${sv.total ?? '—'} Online</span></div>
    ${rows.length ? GROUPS.map(([g, label, range]) => html`<section class="console-servo-group"><h3>${label}<small>${range}</small></h3>
      ${rows.filter(r => r.group === g).map(r => html`<${RowPure} key=${r.id} r=${r} open=${open} selected=${r.id === selected}
        onSelect=${onSelect} op=${op} follow=${follow} setHint=${setHint} />`)}</section>`)
      : html`<p class="console-empty">Waiting for servo readback.</p>`}
  </section>`;
}

// ---------------- Commonly used(3D below) ----------------

// Select the drop-down box of a servo: follow 3D, Table linkage (whichever side is selected, the other two sides will change accordingly))
function ServoPick({ selected, onSelect, rows }) {
  return html`<select class="sv-pick" value=${selected ?? ''} onChange=${(e) => onSelect(e.target.value === '' ? null : +e.target.value)}>
    <option value="">Choose a servo</option>
    ${GROUPS.map(([g, label]) => html`<optgroup label=${label}>${(rows || []).filter((r) => r.group === g).map((r) =>
      html`<option value=${r.id}>${r.id} · ${r.cn}</option>`)}</optgroup>`)}
  </select>`;
}

// Photo servo-web Top row (user 10-18: ‘Follow servo-web Same, left 3D, Various functions on the right, aligned’)
function Toolbar({ open, op, motion, setMotion, idle, setIdle, follow, setFollow, poses, setHint, syncSliders }) {
  const ms = { seconds: motion.seconds, mode: motion.mode, acc: motion.acc };
  const goNamed = (word, fallback) => {
    const pose = poses.find(p => p.name.includes(word));
    if (pose) op({ op: 'go_pose', file: pose.file, ...ms });
    else if (fallback) op({ op: 'official', key: fallback, ...ms });
    else setHint(`Not saved yet‘${word}’Posture`);
  };
  return html`<div class="console-motion-controls"><div class="sv-ctrl">
    <button class="btn-light" disabled=${!open} onClick=${() => op({ op: 'official', key: 'zero', ...ms })}>All return to zero position</button>
    <button class="btn-light" disabled=${!open} onClick=${() => goNamed('Standing posture', 'stand')}>Standing posture</button>
    <button class="btn-light" disabled=${!open} onClick=${() => goNamed('Shrink up')}>Shrink up</button>
    <button class="btn-light" disabled=${!open} onClick=${() => op({ op: 'official', key: 'sit', ...ms })}>Sitting position</button>
    <button class="btn-light" disabled=${!open} onClick=${() => { if (window.confirm('Folding will rotate the joint; confirm the zero position and mechanical space before continuing.?')) op({ op: 'official', key: 'fold', ...ms }); }}>Fold</button>
    <button class="btn-light" disabled=${!open} onClick=${async () => { const r = await op({ op: 'idle', on: !idle }); if (r.ok) setIdle(!idle); }}>${idle ? 'Stop moving' : 'Flexible head'}</button>
    <button class="btn-light" onClick=${syncSliders}>Synchronize current location</button>
  </div><div class="sv-ctrl"><span>Time used <${Stepper} value=${motion.seconds} min=${0} max=${30} step=${0.5} onChange=${v => setMotion({ ...motion, seconds: v === '' ? 0 : v })} unit="seconds" /></span>
    <label><input type="checkbox" checked=${follow} onChange=${e => setFollow(e.target.checked)} /> Follow drag</label></div></div>`;
}

// ---------------- More (Collapse) ----------------

function MoreArea({ open, op, motion, setMotion, follow, setFollow, poses, setPoses, idle, setIdle, setHint, syncSliders }) {
  const [name, setName] = useState('');
  const ms = { seconds: motion.seconds, mode: motion.mode, acc: motion.acc };
  return html`<details class="board console-motion-area"><summary>Posture and Movement</summary><div class="console-motion-body">
    <${Toolbar} ...${{ open, op, motion, setMotion, idle, setIdle, follow, setFollow, poses, setHint, syncSliders }} />
    <div class="sv-form"><span class="sv-label">Movement method</span><div class="sv-ctrl"><select value=${motion.mode} onChange=${e => setMotion({ ...motion, mode: e.target.value })}>
      <option value="profile">Smooth · Servo trapezoidal curve</option><option value="stream">Streaming · Send in steps</option></select>
      <span>Acceleration <${Stepper} value=${motion.acc} min=${1} max=${254} onChange=${v => setMotion({ ...motion, acc: v === '' ? 0 : v })} /></span></div>
      <span class="sv-label">Saved gesture</span><div class="sv-ctrl sv-chips">${poses.map(pose => html`<span class="sv-chip"><button disabled=${!open} onClick=${() => op({ op: 'go_pose', file: pose.file, ...ms })}>${pose.name}</button>
        <button class="x" disabled=${!open} title="Delete gesture" onClick=${async () => { if (!window.confirm(`Delete‘${pose.name}’?`)) return; const r = await op({ op: 'delete_pose', file: pose.file }); if (r.ok) setPoses(r.data.poses); }}>×</button></span>`)}</div>
      <span></span><div class="sv-ctrl"><input value=${name} placeholder="gesture name" onInput=${e => setName(e.target.value)} />
        <button class="btn-light" disabled=${!open || !name.trim()} onClick=${async () => { const r = await op({ op: 'save_pose', name }); if (r.ok) { setPoses(r.data.poses); setName(''); } }}>Save current position</button>
        <button class="btn-light" disabled=${!open} onClick=${async () => { const r = await op({ op: 'poses' }); if (r.ok) setPoses(r.data.poses); }}>Refresh posture</button></div>
    </div></div></details>`;
}

function Tools({ open, op, selected, onSelect, sv, dirs }) {
  const sel = selected ?? 20;
  const [newId, setNewId] = useState('');
  const [reg, setReg] = useState(41);
  const [size, setSize] = useState(1);
  const [val, setVal] = useState('');
  const [unlock, setUnlock] = useState(false);
  const [scanIds, setScanIds] = useState('20-24,30-34,10-14');
  const [out, setOut] = useState(null);
  const online = new Set((sv.rows || []).filter((r) => r.fresh).map((r) => r.id));
  const run = async (args, t) => { const r = await op(args, t); if (r.ok && r.data) setOut({ op: args.op, ...r.data }); };
  const copyDirs = () => {
    const line = 'directions = [' + IDS.map((id) => ((dirs[id] ?? -1) < 0 ? -1 : 1)).join(', ') + ']';
    navigator.clipboard?.writeText(line);
    setOut({ op: 'note', text: `Copied: ${line}(robotd.toml of [bus.feetech] directions, Sequence 20–24, 30–34, 10–14)` });
  };
  return html`<section class="sv-form">
    <span class="sv-label">servo</span>
    <div class="sv-ctrl"><${ServoPick} selected=${sel} onSelect=${(id) => onSelect(id ?? 20)} rows=${sv.rows} /></div>
    <span class="sv-label">Advanced</span>
    <div class="sv-ctrl">
      <button class="btn-light" disabled=${!open} onClick=${() => run({ op: 'dump', id: sel })}>Export register</button>
      <button class="btn-light" disabled=${!open} onClick=${() => { if (window.confirm(`Restart ${sel}(Turn off the torque first, approx. 0.8 Come back in seconds)?`)) run({ op: 'reboot', id: sel }); }}>Restart</button>
      <button class="btn-light" onClick=${copyDirs}>Copy robotd Direction meter</button>
    </div>
    <span class="sv-label">Change ID</span>
    <div class="sv-ctrl"><span>${sel} →</span>
      <select value=${newId} onChange=${(e) => setNewId(e.target.value)}>
        <option value="">Select new ID</option>
        ${Array.from({ length: 254 }, (_, i) => i).filter((i) => i !== sel).map((i) => html`<option value=${i}>${i}${online.has(i) ? '(occupied)' : ''}</option>`)}
      </select>
      <button class="btn-danger" disabled=${!open || newId === ''} onClick=${() => {
        if (online.has(+newId)) { window.alert(`ID ${newId} There is already a servo in use, which will cause a collision.`); return; }
        if (window.confirm(`put ${sel} Change to ${newId}?When changing, it is best to only connect this one to the bus..`)) run({ op: 'set_id', old: sel, new: +newId });
      }}>Write ID</button></div>
    <span class="sv-label">Write register</span>
    <div class="sv-ctrl"><select value=${reg} onChange=${(e) => { const r = REGS.find((x) => x[0] === +e.target.value); setReg(+e.target.value); setSize(r ? r[2] : 1); setUnlock(r ? r[3] === 'EEPROM' : false); }}>
        ${REGS.map(([a, n, s, area]) => html`<option value=${a}>${a} · ${n}(${s} Byte ${area})</option>`)}</select>
      <input type="number" value=${val} onInput=${(e) => setVal(e.target.value)} placeholder="value" style="width:80px" />
      <label class="sv-inline"><input type="checkbox" checked=${unlock} onChange=${(e) => setUnlock(e.target.checked)} /> Unlock write</label>
      <button class=${DANGER[reg] ? 'btn-danger' : 'btn-light'} disabled=${!open || val === ''} onClick=${() => {
        const numeric = Number(val);
        if (!Number.isInteger(numeric) || numeric < 0 || numeric > (size === 1 ? 255 : 65535)) { window.alert('Write value exceeds field byte range'); return; }
        if (DANGER[reg] && !window.confirm(`Danger: ${DANGER[reg]}\n OK ${sel} Register of ${reg} written as ${val}?`)) return;
        run({ op: 'write_reg', id: sel, addr: +reg, size, value: numeric, unlock });
      }}>Write</button></div>
    ${DANGER[reg] ? html`<span></span><p class="sv-warn">Register ${reg}: ${DANGER[reg]}</p>` : null}
    <span class="sv-label">Bus</span>
    <div class="sv-ctrl">
      <button class="btn-light" disabled=${!open} onClick=${() => run({ op: 'timing', n: 200 }, 30000)}>Timing test ×200</button>
      <button class="btn-light" disabled=${!open} onClick=${() => run({ op: 'scan_all' }, 30000)}>Whole network scan 0–253</button>
      <input type="text" value=${scanIds} onInput=${(e) => setScanIds(e.target.value)} style="width:140px" />
      <button class="btn-light" disabled=${!open} onClick=${() => run({ op: 'scan', ids: scanIds })}>Scan</button>
    </div>
    ${out ? html`<span></span><${ToolOut} out=${out} />` : null}
  </section>`;
}

function ToolOut({ out }) {
  if (out.op === 'note') return html`<p class="sv-small">${out.text}</p>`;
  if (out.op === 'timing') return html`<p class="sv-out num">Timing: ${out.n} times × ${out.ids} pellets · Fastest ${out.min_ms} ms · average ${out.avg_ms} ms · p99 ${out.p99_ms} ms · slowest ${out.max_ms} ms · Missed reading ${out.fails}</p>`;
  if (out.op === 'scan' || out.op === 'scan_all') return html`<p class="sv-out">Online ${out.found.length} pellets: ${out.found.join(', ') || 'None'}${out.lost?.length ? `; Not online: ${out.lost.join(', ')}` : ''}</p>`;
  if (out.op === 'set_id') return html`<p class="sv-out">${out.ok ? 'modified, new ID ping OK' : 'new ID ping No way'}</p>`;
  if (out.op === 'write_reg') return html`<p class="sv-out">original ${out.old} → Read back ${out.new}${out.same ? ' ✓' : '(Reading back is different from writing)'}</p>`;
  if (out.op === 'dump') {
    const md = ['| Address | Name | District | value |', '|---|---|---|---|', ...out.rows.map((r) => `| ${r.addr} | ${r.name} | ${r.area} | ${r.value} |`)].join('\n');
    const download = () => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], { type: 'application/json' }));
      a.download = `HD-1910-id${out.id}-regs-${new Date().toISOString().slice(0, 10)}.json`; a.click();
    };
    return html`<div class="sv-out">
      <div class="sv-ctrl"><b>#${out.id} Register</b><button class="btn-light" onClick=${download}>Download JSON</button>
        <button class="btn-light" onClick=${() => navigator.clipboard?.writeText(md)}>Copy Markdown Table</button></div>
      <div class="sv-dump">${out.rows.map((r) => html`<span class=${DANGER[r.addr] ? 'danger' : ''}><i>${r.addr}</i> ${r.name} <b class="num">${r.value}</b></span>`)}</div>
    </div>`;
  }
  return null;
}

function LogBox({ link }) {
  const [items, setItems] = useState([]);
  useEffect(() => link.on((m) => {
    if (m.t === 'log' && ['Bus', 'Calibration', 'Safe', 'Command'].includes(m.entry.cat)) setItems((xs) => [m.entry, ...xs].slice(0, 60));
  }), []);
  return html`<div class="sv-logwrap">
    <div class="sv-label">Log <span class="sv-small">(Bus, calibration, safety; all on the ”Log” page on the left)</span></div>
    <div class="sv-log">${items.length ? items.map((e) => html`<div key=${e.n} class=${e.level}><span class="num">${e.t}</span> [${e.cat}] ${e.msg}${e.raw ? html` <small>${e.raw}</small>` : null}</div>`)
      : html`<span class="sv-small">Not yet</span>`}</div>
  </div>`;
}

function CalibDialog({ plan, onOk, onCancel }) {
  const big = plan.rows.filter((r) => r.diff_deg != null && Math.abs(r.diff_deg) > plan.big_deg);
  return html`<div class="sv-modal" role="dialog" aria-modal="true">
    <div class="board sv-modal-box">
      <h2>Neutral calibration (official zero 2048)</h2>
      <p class="sv-small">The duck should be in the official zero position: legs straight, head square, mouth closed. Each one only turns off the torque for a few milliseconds; it will be automatically maintained after calibration..${plan.sim ? '(Demonstration: The servo is not connected and the calibration is fake.)' : ''}</p>
      <table class="sv-plan"><thead><tr><th>servo</th><th class="r">now</th><th class="r">written as</th><th class="r">Poor</th></tr></thead>
        <tbody>${plan.rows.map((r) => html`<tr class=${big.includes(r) ? 'big' : ''}><td>${r.id}</td><td class="r num">${fmt(r.pos)}</td>
          <td class="r num">2048</td><td class="r num">${r.diff_deg == null ? 'Cannot read' : sign(r.diff_deg) + '°'}</td></tr>`)}</tbody></table>
      ${big.length ? html`<p class="sv-warn">Yes ${big.length} Error ${plan.big_deg}° Above. It doesn’t matter if it turns half a turn when installing the steering wheel; if the direction ± If the setting is reversed, the zero point entered is wrong..</p>` : null}
      <div class="sv-modal-btns"><button class="btn-light" onClick=${onCancel}>Cancel</button>
        <button class="btn-dark" onClick=${() => { if (!big.length || window.confirm(`Yes ${big.length} Error ${plan.big_deg}° Above, make sure to calibrate according to the current position.?`)) onOk(); }}>Confirm, calibrate ${plan.rows.length} pellets</button></div>
    </div>
  </div>`;
}

// ---------------- Page ----------------

// ‘Return the main program: two-step confirmation on the page(confirm.js of TwoStep, Skip sharing with emergency stop: review D4)——A confirmation button pops up next to the first click,
// 700 ms After, 3 Click it within seconds before returning it (it is used in the prompt bar at the top of the servo page and at the top of each page)).
// Return the backend hand_back: First wait for the servo operation on the road to be completed, then unload all the force on the bus and read back to confirm, close the bus, and start the main program (if the assistant is here)).
// Hand over or not Studio Relieve force on the spot (censorship D7: It was wrong to write ”the main program will loosen when it rises” before; the handover without releasing force has to wait. fork of robotd Deployment)
const HANDBACK_ASK = 'Return: Immediately 15 Release all the ducks and the duck will soften - hold it or lay it flat first';
export function HandBackButton({ link, disabled = false }) {
  const [err, setErr] = useState(null);
  const confirm = async () => {
    setErr(null);
    if (disabled || link.status !== 'open') { setErr('The connection or handover status is not ready yet'); return; }
    const r = await link.cmd('servo.close', {}, 90000);     // The assistant has to wait four steps (up to 60 seconds)
    if (!r.ok) setErr(r.reason || r.error || 'Not returned yet');
  };
  return html`<span class="sv-handback"><${TwoStep} label="Return the main program" ask=${HANDBACK_ASK} busyLabel="Returning…" disabled=${disabled || link.status !== 'open'} onConfirm=${confirm} />${
    err ? html`<span class="sv-warn">${err}</span>` : null}</span>`;
}

export function ServoPage({ sv, link, leaveGuards, tracking, live }) {
  const [tab, setTab] = useState('calibration');
  const [selected, setSelected] = useState(null), [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null), [hint, setHint] = useState(null);
  const [motion, setMotion] = useState({ seconds: 2, mode: 'profile', acc: 30 });
  const [follow, setFollow] = useState(true), [poses, setPoses] = useState([]), [idle, setIdle] = useState(false);
  const [plan, setPlan] = useState(null), [syncKey, setSyncKey] = useState(0);
  const [ports, setPorts] = useState(null), [pick, setPick] = useState('');
  const latest = useRef({ sv, link }); latest.current = { sv, link };
  const open = sv?.state === 'open' && link.status === 'open' && !sv.closing;
  const syncSliders = useCallback(() => { setSyncKey(k => k + 1); setHint('The slider is aligned to the current position'); }, []);
  const onSelect = useCallback(id => setSelected(id), []);
  const dirs = Object.fromEntries((sv?.rows || []).map(r => [r.id, r.dir]));
  const readSv = link.status === 'open' && (sv?.state === 'open' || live !== false) ? sv : { ...sv, online: null, rows: (sv?.rows || []).map(row => ({ ...row, fresh: false })) };
  const op = useCallback(async (args, timeout = 15000, quiet = false) => {
    const current = latest.current;
    if (current.link.status !== 'open' || current.sv?.state !== 'open' || current.sv.closing) {
      const error = 'Maintenance control or connection not yet ready'; setMsg(error); return { ok: false, error };
    }
    const r = await current.link.cmd('servo.op', args, timeout);
    if (!r.ok) setMsg(r.reason || r.error || 'Operation not completed'); else if (!quiet) setMsg(null);
    if (r.ok && args.op === 'stop') setIdle(false);
    return r;
  }, []);
  const run = async (name, args = {}) => {
    setBusy(true); setMsg(null);
    try { const r = await link.cmd(name, args, 15000); if (!r.ok) setMsg(r.reason || r.error || 'Operation not completed'); }
    finally { setBusy(false); }
  };
  const loadPorts = async () => {
    const r = await link.cmd('servo.ports', {}, 5000);
    if (r.ok) { setPorts(r.data); setPick(p => p || (r.data.sim ? 'sim' : r.data.port || '')); }
  };
  useEffect(() => {
    let alive = true;
    // Port enumeration is read-only; entering this page never takes the bus.
    link.whenOpen().then(() => { if (alive) loadPorts(); });
    // Keep the original backend-owned handoff rule: held or unknown joints stay owned.
    return () => { alive = false; link.cmd('servo.close', { if_idle: true }, 15000); };
  }, []);
  calibHandler = useCallback(async ids => {
    const text = Array.isArray(ids) ? ids.join(',') : String(ids);
    const r = await op({ op: 'calib_plan', ids: text });
    if (r.ok) setPlan({ ...r.data, ids: text });
  }, []);
  useEffect(() => { if (open) op({ op: 'poses' }).then(r => { if (r.ok) setPoses(r.data.poses); }); else setIdle(false); }, [open]);
  useEffect(() => { if (sv?.latched || sv?.relaxing || sv?.closing) setIdle(false); }, [sv?.latched, sv?.relaxing, sv?.closing]);
  useEffect(() => { if (!hint) return; const timer = setTimeout(() => setHint(null), 4000); return () => clearTimeout(timer); }, [hint]);
  return html`<div class="sv-page console-servo-page">
    <div class="console-servo-toolbar"><div class="sv-ctrl">
      ${sv?.state === 'open' ? html`<${HandBackButton} link=${link} disabled=${!!sv.closing} />`
        : html`<button class="btn-dark" disabled=${busy || link.status !== 'open' || sv?.state === 'opening'} onClick=${() => run('servo.open', pick ? { port: pick } : {})}>${busy || sv?.state === 'opening' ? 'Taking over…' : 'Take over the bus'}</button>`}
      <button class="btn-light" disabled=${!open} onClick=${() => op({ op: 'scan', ids: '20-24,30-34,10-14' })}>Scan</button>
      <button class="btn-light" disabled=${!open} onClick=${() => op({ op: 'torque', on: 1 })}>Keep all</button>
      <button class="btn-light" disabled=${!open} onClick=${() => op({ op: 'stop' })}>Stop transition</button>
      <button class="btn-light" disabled=${!open} onClick=${() => { if (window.confirm('Write back the last backed up servo offset and cancel the last calibration?')) op({ op: 'undo' }, 30000); }}>Undo last time</button>
    </div><span>${sv?.closing ? 'Returning' : sv?.state === 'open' ? 'Studio Under control' : 'Main program readback · Read-only'}</span></div>
    ${msg || sv?.error ? html`<div class="banner bad" role="alert">${msg || sv.error}<button class="btn-light" onClick=${() => setMsg(null)}>Close</button></div>` : null}
    ${sv?.marker_error ? html`<div class="banner warn" role="status">Session token not saved: ${sv.marker_error}</div>` : null}
    ${sv?.gains?.warn || sv?.gains?.manual?.length || sv?.gains?.differ_on?.length ? html`<p class="console-device-hint" role="status">Some joint parameters need to be checked with the main program configuration..<button class="btn-light" onClick=${() => setTab('advanced')}>View operating parameters</button></p>` : null}
    ${hint ? html`<p class="console-device-hint" role="status">${hint}</p>` : null}
    <div class="console-servo-tabs" role="tablist" aria-label="Servo function">${[['calibration','Servo calibration'],['tracking','Joint tracking'],['advanced','Advanced Tools']].map(([key,label]) => html`<button role="tab" aria-selected=${tab === key} class=${tab === key ? 'active' : ''} onClick=${() => setTab(key)}>${label}</button>`)}</div>
    <div hidden=${tab !== 'calibration'} class="console-servo-calibration">
      <aside class="console-zero-reference"><section class="board"><div class="console-card-head"><h2>Zero reference</h2><span>15 Joint · 0 rad</span></div>
        <${ServoStage} sv=${sv} pose="zero" selected=${selected} onSelect=${onSelect} fixed />
        <details class="console-reference-help"><summary>Zero position description</summary><${Why} /></details></section></aside>
      <div class="console-servo-controls"><${ServoList} key=${'list' + syncKey} sv=${readSv || { rows: [] }} open=${open} selected=${selected} onSelect=${onSelect} op=${op} follow=${follow} setHint=${setHint} />
        <${MoreArea} ...${{open,op,motion,setMotion,follow,setFollow,poses,setPoses,idle,setIdle,setHint,syncSliders}} /></div>
    </div>
    ${tab === 'tracking' ? tracking || html`<section class="board console-empty">Trace capability not read yet.</section>` : null}
    ${tab === 'advanced' ? html`<div class="board console-servo-advanced"><details><summary>Serial port and operating parameters</summary><div class="sv-ctrl console-port-controls">
      <select value=${pick} onFocus=${loadPorts} onChange=${e => setPick(e.target.value)} disabled=${sv?.state === 'open'} aria-label="Maintain serial port"><option value="">Use configured serial port</option>
        ${(ports?.ports || []).map(p => html`<option value=${p.device}>${p.device}${p.desc ? ' · ' + p.desc : ''}</option>`)}
        ${ports?.port && !(ports.ports || []).some(p => p.device === ports.port) ? html`<option value=${ports.port}>${ports.port}</option>` : null}<option value="sim">Analog serial port (explicit selection)</option></select>
      <button class="btn-light" disabled=${sv?.state === 'open' || busy || !pick} onClick=${() => run('servo.open', { port: pick })}>Take over the selected serial port</button></div>
      <div class="console-maintenance-stats"><span>Average voltage <b>${fmt(sv?.avg_volts, 1)} V</b></span><span>Collection <b>${open ? fmt(sv?.hz) : '—'} Hz</b></span><span>keep <b>${sv?.holding ?? '—'}</b></span><span>Frame dropped <b>${open && sv?.drop_rate != null ? fmt(sv.drop_rate * 100, 1) : '—'} %</b></span></div>
      ${sv?.gains ? html`<${GainsLine} g=${sv.gains} />` : null}</details>
      <${Tools} open=${open} op=${op} selected=${selected} onSelect=${onSelect} sv=${sv || { rows: [] }} dirs=${dirs} />
      <details><summary>Maintenance log</summary><${LogBox} link=${link} /></details></div>` : null}
    ${plan ? html`<${CalibDialog} plan=${plan} onCancel=${() => setPlan(null)} onOk=${async () => {
      const ids = plan.ids; setPlan(null); const r = await op({ op: 'calibrate', ids }, 60000);
      if (r.ok) { const d = r.data, bad = Object.keys(d.bad || {}); setHint(`Calibration completed ${d.ok.length} pellets${bad.length ? ', Not completed: ' + bad.join(', ') : ''}; Successful joint maintained`); }
    }} />` : null}
  </div>`;
}
