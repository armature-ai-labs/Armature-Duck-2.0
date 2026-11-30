// Overview of ”Run and Parameter Adjustment” below’(tuning-plan.md v2 §3)Three read-only cards + ”Model” on the settings page’.
// The data comes from the back-end parameter card(studio/tune.py, {t:'tune'} Push once per second), only draw here. This version cannot be changed
// (cap.can_edit Always false, Changes need to wait until the duck is installed. root Assistant, parameter adjustment plan T4/T5).
// Only the weight form on the settings page will write something, and it writes: Studio own state Directory(duck-body.json), Don’t touch the duck.
import { html, useState, useEffect } from './vendor/preact-htm.module.js';
import { Stepper } from './stepper.js';

const CSS = `
.tune { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; align-items: start; }
/* Widescreen: The running status occupies a whole row, and the left and right columns of the hand feeling and model are adjusted below (user 10-19: ‘This part is not done well” - the previous three pictures were all spread across the entire width, and the words were squeezed on the left) */
@media (min-width: 1100px) { .tune { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); } .tune > .tn-run { grid-column: 1 / -1; } }
.tune .card { padding: 14px 16px; }
/* Three-column aligned table: name | value | Description. Draw the upper border of each cell, and use the right padding for column spacing.(gap Will disconnect the line) */
.tune .tbl { display: grid; grid-template-columns: max-content max-content minmax(0, 1fr); font-size: 13.5px; line-height: 1.6; }
.tune .tbl > * { padding: 7px 18px 7px 0; border-top: 1px solid var(--line); min-width: 0; }
.tune .tbl > :nth-child(-n+3) { border-top: 0; }
.tune .tbl > :nth-child(3n) { padding-right: 0; }
.tune .tbl .k { color: var(--text); }
.tune .tbl .v { font-weight: 600; font-variant-numeric: tabular-nums; }
.tune .tbl .d { color: var(--text-2); }
.tune .tbl .warn { color: var(--warn); }
.tune .tbl .bad { color: var(--danger); }
.tune .tn-tag { display: inline-block; white-space: nowrap; font-size: 12px; line-height: 18px; padding: 0 8px; border-radius: 999px; font-weight: 600; background: #EFEFF4; color: var(--text-2); }
.tune .tn-tag.on { background: #E7F5EC; color: var(--ok); }
.tune .tn-tag.err { background: #FDEBEC; color: var(--danger); }
.tune .cap { font-size: 13px; color: var(--text-2); margin: 0 0 10px; }
.tune .cap.bad { color: var(--warn); }
.tune h3 { margin: 0 0 10px; font-size: 15px; font-weight: 600; display: flex; align-items: center; gap: 8px; }
.tune .summary { display: flex; align-items: baseline; flex-wrap: wrap; gap: 6px 12px; font-size: 14px; }
.tune .summary .ph { font-weight: 600; }
.tune .summary .ph.warn { color: var(--warn); }
.tune .summary .ph.bad { color: var(--danger); }
.tune .group { margin-top: 12px; }
.tune .group > b { font-size: 13px; color: var(--text-2); font-weight: 600; }
.tune .kv { display: grid; grid-template-columns: 150px 1fr; gap: 3px 12px; font-size: 13.5px; line-height: 1.6; }
.tune .kv > span:first-child { color: var(--text-2); }
.tune .kv .warn { color: var(--warn); }
.tune .kv .bad { color: var(--danger); }
.tune .kv .ok { color: var(--ok); }
.tune .row { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 14px; font-size: 13.5px; line-height: 1.7; padding: 5px 0; border-top: 1px solid var(--line); }
.tune .row:first-child { border-top: 0; }
.tune .row .k { color: var(--text); font-weight: 500; }
.tune .row .d { color: var(--text-2); }
.tune .row .v { font-weight: 500; }
.tune .row .warn { color: var(--warn); }
.tune .row .bad { color: var(--danger); }
.tune .fold { margin-top: 10px; border-top: 1px solid var(--line); padding-top: 10px; }
.tune .fold > button { all: unset; cursor: pointer; font-size: 13px; color: var(--text-2); }
.tune .fold > button:hover { color: var(--text); }
.tune .foot { margin-top: 10px; font-size: 12.5px; color: var(--text-2); }
.tune .steps { display: flex; flex-direction: column; gap: 2px; font-size: 13px; }
.tune .steps .step { display: flex; gap: 8px; line-height: 1.6; }
.tune .steps .mk { width: 16px; text-align: center; font-weight: 700; }
.tune .steps .mk.s { color: var(--ok); }
.tune .steps .mk.f { color: var(--danger); }
.tune .steps .mk.p { color: var(--blue); }
.tune .steps .mk.w { color: var(--text-2); }
.tune .steps .dt { color: var(--text-2); }
/* Set page model */
.mmod { padding: 16px 20px; display: flex; flex-direction: column; gap: 12px; }
.mmod h2 { margin: 0; font-size: 15px; font-weight: 600; }
.mmod .slot { border-top: 1px solid var(--line); padding-top: 10px; font-size: 13.5px; line-height: 1.7; }
.mmod .slot:first-of-type { border-top: 0; padding-top: 0; }
.mmod .slot .nm { font-weight: 600; }
.mmod .slot .meta { color: var(--text-2); font-size: 12.5px; }
.mmod .slot.err .nm { color: var(--danger); }
.mmod .rol { font-size: 13px; color: var(--text-2); display: flex; flex-wrap: wrap; gap: 4px 16px; }
.mmod .body { display: grid; grid-template-columns: 120px 1fr; gap: 6px 14px; align-items: center; }
.mmod .body > label, .mmod .body > .k { font-size: 14px; }
.mmod .body .note { grid-column: 2; font-size: 13px; line-height: 1.55; color: var(--text-2); }
.mmod input[type=number], .mmod input[type=text] { width: 120px; height: 32px; padding: 0 8px; border: 1px solid #D2D2D7; border-radius: 8px; font: inherit; font-size: 15px; }
.mmod input[type=text] { width: 100%; max-width: 340px; }
.mmod .btn { height: 34px; padding: 0 16px; border: 0; border-radius: 999px; background: #E5E5EA; font: inherit; font-size: 14px; cursor: pointer; }
.mmod .btn.primary { background: var(--blue); color: #FFF; }
.mmod .btn:disabled { opacity: .45; cursor: default; }
.mmod .msg { font-size: 13px; line-height: 1.55; }
.mmod .msg.bad { color: var(--danger); }
.mmod .msg.ok { color: var(--ok); }
@media (max-width: 560px) {
  .tune .kv { grid-template-columns: 1fr; }
  .tune .kv > span:first-child { color: var(--text); font-weight: 500; }
  .tune .tbl { grid-template-columns: max-content minmax(0, 1fr); }
  .tune .tbl > * { padding-right: 12px; }
  .tune .tbl > :nth-child(-n+3) { border-top: 1px solid var(--line); }
  .tune .tbl > :nth-child(-n+2) { border-top: 0; }
  .tune .tbl > .d { grid-column: 1 / -1; border-top: 0; padding-top: 0; }
  .mmod .body { grid-template-columns: 1fr; }
  .mmod .body .note { grid-column: 1; }
}
`;
if (!document.getElementById('tune-css')) {
  const s = document.createElement('style');
  s.id = 'tune-css';
  s.textContent = CSS;
  document.head.appendChild(s);
}

// ---- Format ----
const num = (v, d = 1) => (typeof v === 'number' && isFinite(v) ? v.toFixed(d) : '—');
const rnd = (v) => (typeof v === 'number' && isFinite(v) ? String(Math.round(v)) : '—');
const txt = (v) => (v === null || v === undefined || v === '' ? '—' : String(v));

// ---- card 1 Running status ----
function StepMark({ status }) {
  const c = { success: 's', failed: 'f', starting: 'p', waiting: 'w' }[status] || 'w';
  const g = { success: '✓', failed: '✗', starting: '●', waiting: '○' }[status] || '·';
  return html`<span class=${'mk ' + c}>${g}</span>`;
}

function RunCard({ run }) {
  const [open, setOpen] = useState(false);
  const ph = run?.phase || {};
  const auto = ph.kind === 'warn' || ph.kind === 'bad' || ph.error;
  const shown = open || auto;
  const toggle = () => setOpen(!open);
  const hz = run?.loop?.hz;
  const can = run?.can_walk;
  const walk = run?.net?.walk_model;
  const actual = run?.scale?.actual;
  const st = run?.startup;
  return html`<section class="board card tn-run" aria-label="Running status">
    <button style=${'all:unset;display:block;width:100%;cursor:pointer'} onClick=${toggle} aria-expanded=${shown}>
      <div class="summary">
        <span class=${'ph ' + (ph.kind || '')}>${txt(ph.word)}</span>
        <span>·</span>
        <span class="num">${num(hz)} Hz</span>
        ${can !== null ? html`<span>·</span><span>${can ? 'Can start walking' : 'Can’t leave yet'}</span>` : null}
        ${walk ? html`<span>·</span><span>Walking model ${walk}</span>` : null}
        ${actual !== null && actual !== undefined ? html`<span>·</span><span>This beat ratio ${num(actual, 2)}</span>` : null}
        <span style="color:var(--text-2);margin-left:auto">${shown ? 'Close ▲' : 'Details ▼'}</span>
      </div>
    </button>
    ${shown ? html`
      ${st && st.known ? html`<div class="group"><b>Start four steps</b>
        <div class="steps">${(st.rows || []).map((r) => html`<div class="step">
          <${StepMark} status=${r.status} /><span>${r.name}</span>
          ${r.detail ? html`<span class="dt">${r.detail}</span>` : null}
          ${r.at_s !== null && r.at_s !== undefined ? html`<span class="dt">(Power on ${num(r.at_s)} s)</span>` : null}
        </div>`)}</div>
        ${st.unsupported ? html`<div class="foot">${st.unsupported}</div>` : null}
      </div>` : null}
      <div class="group"><b>Control</b>
        <div class="kv">
          <span>Target / actual frequency</span><span class="num">${num(run?.loop?.target)} / ${num(hz)} Hz</span>
          <span>Timeout number of beats</span><span class="num">${rnd(run?.loop?.missed)}${run?.loop?.missed_per_min != null ? `(Last minute +${rnd(run?.loop?.missed_per_min)})` : ''}</span>
          <span>How long ago was the last shot?</span><span class="num">${num(run?.loop?.last_tick_age_ms, 0)} ms</span>
          <span>Which network are you using?</span><span>${txt(run?.net?.active_model)}${run?.net?.scale_use_cn ? ` · ${run?.net?.scale_use_cn}` : ''}</span>
          <span>This beat ratio</span><span class="num">${num(actual, 2)} = Basics ${num(run?.scale?.base, 2)} × Voltage ${num(run?.scale?.volt_mult, 2)}</span>
        </div>
      </div>
      ${run?.guard ? html`<div class="group"><b>Can I leave?</b>
        <div class="kv">
          <span>Maximum deviation of joints</span><span class="num">${num(run.guard.max_joint_error_deg, 2)}° / Tolerance ${num(run.guard.joint_tolerance_deg, 2)}°</span>
          <span>Body inclination angle</span><span class="num">${num(run.guard.tilt_deg, 2)}° / Tolerance ${num(run.guard.tilt_tolerance_deg, 2)}°</span>
          ${run.guard.reason ? html`<span>Reason</span><span>${run.guard.reason}</span>` : null}
          ${run?.refusal ? html`<span>Last rejected</span><span class="warn">${run.refusal}</span>` : null}
        </div>
      </div>` : null}
      <div class="group"><b>Hardware</b>
        <div class="kv">
          <span>IMU</span><span>${txt(run?.imu?.source)} · ${run?.imu?.ready === true ? 'Ready' : run?.imu?.ready === false ? 'Not ready' : '—'}${run?.imu?.age_ms !== undefined ? ` · ${num(run?.imu?.age_ms, 0)} ms front` : ''}${run?.imu?.fusion?.verdict ? ` · Fusion ${run.imu.fusion.verdict}` : ''}</span>
          <span>Bus</span><span>${rnd(run?.bus?.consecutive_errors)} consecutive failures${run?.bus?.startup_failures ? ` · ${rnd(run?.bus?.startup_failures)} Start failed` : ''}</span>
          ${(run?.bus?.worst || []).length ? html`<span>The servo with the most timeouts</span><span>${run.bus.worst.map((w) => `${w.name}(Timeout ${w.timeout} · Missing package ${w.missing})`).join(' · ')}</span>` : null}
          ${run?.cpu_c !== undefined && run?.cpu_c !== null ? html`<span>Motherboard temperature</span><span class="num">${num(run.cpu_c, 0)} °C</span>` : null}
        </div>
      </div>
      <div class="foot">${txt(run?.infer_note)}</div>
    ` : null}
  </section>`;
}

// ---- card 2 Adjust the feel (read only) ----
function FeelCard({ feel, cap }) {
  const [adv, setAdv] = useState(true);
  const walk = feel?.walk || {};
  const vals = walk.values || {};
  const active = feel?.active;
  const pad = feel?.pad || {};
  const cur = pad.current || {};
  const servo = feel?.servo || {};
  const eff = servo.effective || {};
  // Three spaces in a row: name | value | Description (the description box is always there, and it occupies space even if it is empty, so that the table will be aligned.)
  const row = (k, v, d, kind) => html`<span class="k">${k}</span><span class="v">${v}</span><span class=${'d ' + (kind || '')}>${d || ''}</span>`;
  // Walking Three: Value = The one in use by the main program (use the one in the file if it cannot be read); only remind if it is written in the file and it is different from the one in use (it is not written in the file) = Use default, not inconsistent)
  const wv = (key, label, def) => {
    const x = vals[key] || {};
    const v = x.loaded != null ? x.loaded : x.file;
    const dflt = def != null ? `Default ${num(def, 2)}` : '';
    if (x.file != null && x.loaded != null && x.file !== x.loaded) {
      return row(label, num(v, 2), `${dflt ? `${dflt} · ` : ''}The file was changed to ${num(x.file, 2)}, The main program is still in use ${num(x.loaded, 2)}(Restart the main program to take effect)`, 'warn');
    }
    return row(label, num(v, 2), dflt);
  };
  const pdi = (gs) => (gs || []).map((g) => `P${g.pdi[0]} D${g.pdi[1]} ×${g.n}`).join(' / ') || '—';
  return html`<section class="board card" aria-label="Adjust the feel">
    <h3>Adjust the feel</h3>
    <p class=${'cap ' + (cap?.can_edit === false ? '' : 'bad')}>${cap?.why || 'Still reading the duck configuration…'}</p>
    <div class="tbl">
      ${wv('action_scale', 'Walking distance', walk.default?.action_scale)}
      ${wv('head_lowpass', 'Head Smoothing', walk.default?.head_lowpass)}
      ${wv('legs_lowpass', 'Leg smoothing', walk.default?.legs_lowpass)}
      ${active ? row('This shot is actually used', `${num(active.action_scale, 2)} · ${num(active.head_lowpass, 2)} · ${num(active.legs_lowpass, 2)}`,
        `Amplitude · Head · Legs${active.use ? `(${active.use})` : ''}`) : null}
      ${row('Mouth opening', `${num(cur.mouth_percent, 0)}%`,
        pad.mouth_warn ? 'Barely able to open: web handle LT / RT Opening the mouth will be multiplied by this ratio; the ”open mouth” action will not be affected.' : '', pad.mouth_warn ? 'warn' : '')}
      ${row('Head width', `${num(cur.head_rad, 1)} rad`, '')}
    </div>
    <div class="fold">
      <button onClick=${() => setAdv(!adv)} aria-expanded=${adv}>${adv ? '▾' : '▸'} Steering gear soft and hard · Advanced</button>
      ${adv ? html`<div class="tbl" style="margin-top:8px">
        ${row('P', rnd(eff.kp), servo.src ? `Effective source: ${servo.src}` : '')}
        ${row('D', rnd(eff.kd), '')}
        ${row('Force limit', rnd(eff.torque_limit), '')}
        ${servo.written_p ? row('written when applying force P', servo.written_p.p != null ? rnd(servo.written_p.p) : '—',
          `${servo.written_p.src || ''}${servo.written_p.applied ? ' · Written' : ''}`) : null}
        ${servo.regs ? row('In the upper front servo', '', `RAM ${pdi(servo.regs.ram_before_arm)} · EEPROM ${pdi(servo.regs.eeprom)}`) : null}
        ${(servo.warn || []).map((w) => row('', '', w, 'warn'))}
      </div>` : null}
      ${adv && servo.regs_why ? html`<div class="foot">${servo.regs_why}</div>` : null}
    </div>
  </section>`;
}

// ---- card 3 Model (read only) ----
function ModelsCard({ models }) {
  const slots = models?.slots || [];
  const rollers = models?.rollers || [];
  // If the name cannot be read (the description file in the model directory on the duck has not been read), tell the truth, followed by the file fingerprint; do not just write ”not read” (user 10-19 Can’t understand)
  const what = (s) => (s.name ? `${s.name}${s.rounds ? ` · ${s.rounds} wheel` : ''}` : s.path ? 'Unable to read model description' : 'Not installed');
  const rolOn = rollers.filter((r) => r.installed);
  return html`<section class="board card" aria-label="Model">
    <h3>Model <a href="#/models" aria-label="Model Management" style="font-size:12px;font-weight:400;color:var(--blue);text-decoration:none">Management…</a></h3>
    <div class="tbl">
      ${slots.map((s) => html`<span class="k">${s.label}</span>
        <span>${s.error ? html`<span class="tn-tag err">Not loaded</span>` : s.active ? html`<span class="tn-tag on">Executing</span>`
          : s.loaded ? html`<span class="tn-tag on">Loaded</span>` : html`<span class="tn-tag">${s.path ? 'Not loaded' : 'Not installed'}</span>`}</span>
        <span class="d">${what(s)}${s.sha12 ? html` · <span title="File fingerprint(sha256 front 12 Bit)">${s.sha12}</span>` : null}
          ${s.error ? html`<br /><span class="bad">${s.error}</span>` : null}
          ${s.exec ? html`<br />Amplitude ${num(s.exec.action_scale, 2)} · Head ${num(s.exec.head_lowpass, 2)} · Legs ${num(s.exec.legs_lowpass, 2)}` : null}
          ${s.buttons?.length ? html`<br />Controller key: ${s.buttons.join(' ')}` : null}</span>`)}
      ${rollers.length ? html`<span class="k">Roller Skating(${rollers.length} Only the servo with number 0001: can completely receive this command and return the response message.)</span>
        <span><span class=${'tn-tag' + (rolOn.length ? ' on' : '')}>${rolOn.length ? `Installed ${rolOn.length} Only the servo with number 0001: can completely receive this command and return the response message.` : 'Not installed'}</span></span>
        <span class="d">${rolOn.length
          ? rollers.map((r) => `${r.label.replace(/^Pulley · /, '')} ${r.installed ? (r.rounds ? `${r.rounds} wheel` : 'Installed') : 'Not installed'}`).join(' · ')
          : 'Use only if wheels are installed'}</span>` : null}
    </div>
  </section>`;
}

// ---- Overview of three cards ----
export function TuneSection({ tune }) {
  if (!tune || !tune.ready) return html`<div class="board card tune"><h3>Run and adjust parameters</h3><div class="cap">Still reading the duck configuration…</div></div>`;
  return html`<div class="tune" id="tune-block">
    <${RunCard} run=${tune.run} />
    <${FeelCard} feel=${tune.feel} cap=${tune.cap} />
    <${ModelsCard} models=${tune.models} />
  </div>`;
}

// ---- Settings page › Model ----
const BODY_FIELDS = [
  ['total_g', 'Whole duck weight', 'g'],
  ['trunk_g', 'Torso', 'g'],
  ['head_g', 'Head', 'g'],
  ['leg_left_g', 'Left leg', 'g'],
  ['leg_right_g', 'Right leg', 'g'],
];

export function ModelSettings({ tune, link }) {
  const [body, setBody] = useState(null);
  const [form, setForm] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    await link.whenOpen();
    const r = await link.cmd('tune.op', { op: 'body' }, 8000);
    if (r.ok) {
      const b = r.data || {};
      setBody(b);
      setForm(Object.fromEntries(BODY_FIELDS.map(([k]) => [k, b[k] ?? '']).concat([['foot', b.foot ?? ''], ['note', b.note ?? '']])));
    } else {
      setMsg({ kind: 'bad', text: `Unable to read weight: ${r.reason || r.error}` });
    }
  };
  useEffect(() => { load(); }, []);

  const save = async () => {
    setBusy(true);
    const b = {};
    for (const [k] of BODY_FIELDS) {
      const v = form[k];
      b[k] = (v === '' || v === null || v === undefined) ? null : Number(v);
    }
    b.foot = (form.foot || '').trim() || null;
    b.note = (form.note || '').trim() || null;
    const r = await link.cmd('tune.op', { op: 'save_body', body: b }, 8000);
    setBusy(false);
    if (r.ok) { setBody(r.data); setMsg({ kind: 'ok', text: 'Saved (only exists Studio , bring it when exporting the file)' }); }
    else setMsg({ kind: 'bad', text: `Not saved: ${r.reason || r.error}` });
  };

  const slots = tune?.models?.slots || [];
  const rollers = tune?.models?.rollers || [];
  return html`<div class="board mmod" aria-label="Model">
    <h2>Model and Machine Archives</h2>
    <a href="#/models/library" style="font-size:12px;color:var(--blue)">Return to model library →</a>
    <details class="console-help"><summary>Model, execution parameters and version information</summary>
    ${slots.map((s) => html`<div class=${'slot' + (s.error ? ' err' : '')}>
      <div><span class="nm">${s.label}</span>${s.active ? ' · In use' : s.loaded ? ' · Loaded' : ' · Not installed'}${s.rounds ? ` · ${s.rounds} wheel` : ''}</div>
      <div class="meta">${s.name ? s.name : '—'}${s.task ? ` · ${s.task}` : ''}${s.sha12 ? ` · ${s.sha12}` : ''}${s.commit ? ` · ${s.commit}` : ''}</div>
      ${s.exec ? html`<div class="meta">Execute Configuration: Amplitude ${num(s.exec.action_scale, 2)} · Head ${num(s.exec.head_lowpass, 2)} · Legs ${num(s.exec.legs_lowpass, 2)}</div>` : null}
      ${s.error ? html`<div class="meta" style="color:var(--danger)">${s.error}</div>` : null}
    </div>`)}
    ${rollers.length ? html`<div class="rol">${rollers.map((r) => html`<span>${r.label}: ${r.installed ? (r.rounds ? `${r.rounds} wheel` : 'Installed') : 'Not installed'}</span>`)}</div>` : null}
    </details>

    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px">
      <a class="btn primary" href="/api/profile" style="display:inline-flex;align-items:center;text-decoration:none">Export duck file(JSON)</a>
      <span class="msg" style="color:var(--text-2)">For training: duck IMU Direction, servo zero position, P/D/Force limit, walking model and underlying weight</span>
    </div>

    <div class="body">
      ${BODY_FIELDS.map(([k, label, unit]) => html`
        <label>${label}</label>
        <span style="display:flex;align-items:center;gap:8px">
          <${Stepper} value=${form ? form[k] : ''} min=${0} max=${5000} step=${0.1}
            aria-label=${label} unit=${unit} onChange=${(v) => setForm({ ...form, [k]: v })} />
        </span>`)}
      <span class="k">Sole material</span>
      <span><input type="text" maxlength="40" value=${form ? form.foot : ''} aria-label="Sole material"
        onInput=${(e) => setForm({ ...form, foot: e.target.value })} /></span>
      <span class="k">Remarks</span>
      <span><input type="text" maxlength="200" value=${form ? form.note : ''} aria-label="Remarks"
        onInput=${(e) => setForm({ ...form, note: e.target.value })} /></span>
      <span></span>
      <div class="note">The weight is in the exported file. If it cannot be read, write it. null(Don’t write 0).Just fill in a rough outline, for training purposes.</div>
    </div>

    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px">
      <button class="btn primary" type="button" disabled=${!form || busy} onClick=${save}>Save weight</button>
      ${msg ? html`<span class=${'msg ' + msg.kind}>${msg.text}</span>` : null}
      ${!form ? html`<button class="btn" onClick=${load}>Reread file</button>` : null}
    </div>
  </div>`;
}
