// ”Battery” column on the settings page(battery-plan.md v2 §4): Model(2S Lithium battery / Bench power supply), reminder line, red line, load voltage line, reading calibration
// (With ”I measured the battery voltage”), prompt sound, and maintenance reminder. Settings are stored on the duck(state Directory battery-settings.json, Backend battery.op Verification),
// It will take effect immediately after saving. Just a warning: nothing here to move a duck.
import { html, useState, useEffect } from './vendor/preact-htm.module.js';
import { loadMute, saveMute } from './battery.js';
import { Stepper } from './stepper.js';

const f2 = (v) => (typeof v === 'number' && isFinite(v) ? v.toFixed(2) : '—');
const sign = (v) => (typeof v === 'number' && isFinite(v) ? `${v >= 0 ? '+' : ''}${v.toFixed(2)}` : '—');
const CLS = { rest: 'Relieve force', light: 'standing / Sitting', heavy: 'Walking / Make an action' };

const CSS = `
.bset { padding: 16px 20px; display: flex; flex-direction: column; gap: 12px; }
.bset h2 { margin: 0; font-size: 15px; font-weight: 600; }
.bset .now { font-size: 13px; color: var(--text-2); }
.bset .row { display: grid; grid-template-columns: 120px 1fr; gap: 6px 14px; align-items: center; }
.bset .row > label, .bset .row > .k { font-size: 14px; }
.bset .note { grid-column: 2; font-size: 13px; line-height: 1.55; color: var(--text-2); }
.bset input[type=number] { width: 96px; height: 32px; padding: 0 8px; border: 1px solid #D2D2D7; border-radius: 8px; font: inherit; font-size: 15px; }
.bset .radio { display: flex; flex-wrap: wrap; gap: 4px 18px; }
.bset .radio label { display: flex; align-items: center; gap: 8px; height: 32px; font-size: 14px; }
.bset .btn { height: 34px; padding: 0 16px; border: 0; border-radius: 999px; background: #E5E5EA; font: inherit; font-size: 14px; cursor: pointer; }
.bset .btn.primary { background: var(--blue); color: #FFF; }
.bset .btn:disabled { opacity: .45; cursor: default; }
.bset .msg { font-size: 13px; line-height: 1.55; }
.bset .msg.bad { color: var(--danger); }
.bset .msg.ok { color: var(--ok); }
.bset .tips { margin: 0; padding-left: 18px; font-size: 13px; line-height: 1.65; color: var(--text-2); }
.bset .cal { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
@media (max-width: 560px) { .bset .row { grid-template-columns: 1fr; } .bset .note { grid-column: 1; } }
`;
if (!document.getElementById('bset-css')) {
  const s = document.createElement('style');
  s.id = 'bset-css';
  s.textContent = CSS;
  document.head.appendChild(s);
}

export function BatterySettings({ link, st }) {
  const [data, setData] = useState(null);         // Given by the backend: settings, defaults, ranges, presets
  const [form, setForm] = useState(null);
  const [msg, setMsg] = useState(null);           // {kind, text}
  const [busy, setBusy] = useState(false);
  const [meter, setMeter] = useState('');
  const [cal, setCal] = useState(null);           // calibrate acknowledgment of
  const [muted, setMuted] = useState(loadMute());

  const load = async () => {
    await link.whenOpen();
    const r = await link.cmd('battery.op', { op: 'get' }, 8000);
    if (r.ok) { setData(r.data); setForm({ ...r.data.settings }); } else setMsg({ kind: 'bad', text: `Unable to read battery settings: ${r.reason || r.error}` });
  };
  useEffect(() => { load(); }, []);

  if (!form) {
    return html`<div class="board bset" aria-label="Battery"><h2>Battery</h2><div class="now">${msg ? msg.text : 'Reading…'}</div>${msg ? html`<button class="btn" onClick=${load}>Reread settings</button>` : null}</div>`;
  }
  const s0 = data.settings, rg = data.ranges || {};
  const bench = form.preset === 'bench';
  const dirty = Object.keys(s0).some((k) => s0[k] !== form[k]);
  const b = st?.battery || {};
  const set = (k, v) => { setForm({ ...form, [k]: v }); setMsg(null); };
  const num = (k, step, unit) => html`<${Stepper} value=${form[k]} min=${rg[k]?.[0]} max=${rg[k]?.[1]} step=${step}
    aria-label=${k} unit=${unit} onChange=${(v) => set(k, v)} />`;

  const save = async (values) => {
    setBusy(true);
    const r = await link.cmd('battery.op', { op: 'set', values }, 8000);
    setBusy(false);
    if (r.ok) { setData(r.data); setForm({ ...r.data.settings }); setMsg({ kind: 'ok', text: 'Saved, effective immediately' }); setCal(null); return true; }
    setMsg({ kind: 'bad', text: `Not saved: ${r.reason || r.error}` });
    return false;
  };
  const measure = async () => {
    const v = Number(meter);
    setCal(null);
    setMsg(null);
    const r = await link.cmd('battery.op', { op: 'calibrate', measured_v: meter === '' ? null : v }, 8000);
    if (!r.ok) { setCal({ ok: false, reason: r.reason || r.error }); return; }
    setCal(r.data);
  };

  const now = b.mode === 'no_data' ? 'The servo voltage cannot be read now'
    : b.mode === 'estimating' ? 'Now: Estimating'
      : `Now: servo reading ${f2(b.volts)} V(${CLS[b.cls] || 'Unknown status'})${bench || b.mode === 'bench' ? '' : `, Approx. power ${b.pct ?? '—'}%`}`;
  return html`<div class="board bset" aria-label="Battery">
    <h2>Battery</h2><p class="console-caption">HD-1910 highest 8.4 V, can only be used 2S; The bench power supply does not estimate the power, and the reminder will not automatically stop the device..</p>
    <div class="now num">${data.presets?.[s0.preset] || s0.preset} · ${s0.preset === 'bench' ? 'Only display voltage' : 'General lookup table'} · Calibration ${sign(s0.cal_offset_v)} V ${now}</div>

    <div class="row">
      <span class="k">Model</span>
      <div class="radio">
        ${Object.entries(data.presets || {}).map(([k, label]) => html`<label>
          <input type="radio" name="bat-preset" value=${k} checked=${form.preset === k} onChange=${() => set('preset', k)} /> ${label}</label>`)}
      </div>

    </div>

    ${bench ? null : html`
    <div class="row">
      <label>Reminder line (yellow)</label>
      <span>${num('warn_pct', 1, '%')}</span>

    </div>
    <div class="row">
      <label>red line</label>
      <span>${num('red_pct', 1, '%')}</span>

    </div>`}
    <div class="row">
      <label>Load voltage line</label>
      <span>${num('load_floor_v', 0.1, 'V')}</span>

    </div>
    <div class="row">
      <label>Reading calibration</label>
      <span>${num('cal_offset_v', 0.01, 'V')}</span>

    </div>
    <div class="row">
      <span class="k">I measured the battery voltage</span>
      <div class="cal">
        <${Stepper} value=${meter} min=${6} max=${8.4} step=${0.01} placeholder="7.62" aria-label="Multimeter reading" unit="V"
          onChange=${(v) => { setMeter(v); setCal(null); }} />
        <button class="btn" type="button" disabled=${meter === ''} onClick=${measure}>Do the math</button>
      </div>

      ${cal ? html`<div class=${'note msg ' + (cal.ok ? '' : 'bad')}>${cal.reason}
        ${cal.ok ? html`<div style="margin-top:6px"><button class="btn primary" type="button" disabled=${busy}
          onClick=${() => save({ cal_offset_v: cal.offset })}>${cal.confirm ? 'OK, ' : ''}Use this calibration(${sign(cal.offset)} V)</button></div>` : null}</div>` : null}
    </div>

    <div class="row">
      <span class="k">Alert tone</span>
      <label style="font-size:14px"><input type="checkbox" checked=${!muted}
        onChange=${(e) => { const m = !e.target.checked; setMuted(m); saveMute(m); }} /> There will be a sound when the red line is crossed and the voltage is very low.</label>

    </div>

    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px">
      <button class="btn primary" type="button" disabled=${!dirty || busy} onClick=${() => save(form)}>Save</button>
      <button class="btn" type="button" disabled=${busy} onClick=${() => { setForm({ ...data.defaults }); setMsg(null); }}>Restore default</button>
      ${msg ? html`<span class=${'msg ' + msg.kind}>${msg.text}</span>` : null}
    </div>

    <details class="console-help battery-guidance"><summary>Setup Instructions and Battery Care</summary><p>${bench
        ? 'Bench power supply (adjustable power supply): only displays voltage, not counting percentage, and does not report power. voltage continuous 30 If the load voltage line is lower than the following for seconds, it will still remind you (the power supply is current-limited and the line will fall if it is too thin).)'
        : 'HD-1910 highest 8.4 V, can only be used 2S.The electric power is estimated by looking up the servo voltage table (there is no electric power meter), and the error is about ±15%, Conservative when not calibrated (reported lower than actual)'}</p><p>Default ${data.defaults.warn_pct}%.table lookup 30% Main program is straighter than before 30% high voltage(7.42 V Yes 7.08 V), The yellow bar will light up earlier than before</p><p>Default ${data.defaults.red_pct}%, At least lower than the reminder line 5%.You can still stand and walk on the red line, just a reminder</p><p>Default ${data.defaults.load_floor_v} V(per core 3.45 V).Voltage continuous 30 The most eye-catching reminder will appear if the second is less than this</p><p>Battery terminal voltage − Servo reading, default 0.15 Each servo has its own ±0.1 V The deviation may be a little lower overall.</p><p>Let the duck rest first. 30 More than seconds, measure with a multimeter HAT Fill in the battery input terminal and automatically calculate the reading calibration..
        When connecting to an adjustable power supply, you can check the voltage on the power screen and here (when the duck does not move))</p><p>Only sounds on the open web page (cannot be heard when the page is closed); follow IMU The mute switch of the page is the same</p><ul class="tips">
      ${bench ? null : html`<li>Just a warning: the duck will not stop by itself when there is no power. Turn off the power and unplug the battery after use (hanging and unloading also consumes power). Forgetting to turn it off will over-discharge the battery.,
        Protective plate (if present) approx. 5 V Power outage, motherboard loses power accordingly</li>
      <li>Recharge as soon as possible after emptying; do not store half of the battery for a long time (approx. 7.4–7.6 V)</li>`}
      <li>Settings are stored on the duck(${data.path}), It’s the same whether you change your computer or your mobile phone</li>
    </ul></details>
  </div>`;
}
