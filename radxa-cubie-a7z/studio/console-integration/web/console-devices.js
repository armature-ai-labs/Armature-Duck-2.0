import { html, useState } from './vendor/preact-htm.module.js';
import { ServoPage } from './servo.js';
import { ImuPage, DiagnosticCard } from './imu.js';
import { startupStageCopy } from './startup-status.js';

if (typeof document !== 'undefined' && !document.getElementById('console-devices-css')) {
  const sheet = document.createElement('link');
  sheet.id = 'console-devices-css'; sheet.rel = 'stylesheet';
  sheet.href = new URL('./console-devices.css', import.meta.url).href;
  document.head.appendChild(sheet);
}

const number = (value, suffix = '') => Number.isFinite(value) ? `${value}${suffix}` : '—';
const field = (label, value) => html`<div class="console-diagnostic-field"><span>${label}</span><strong>${value}</strong></div>`;

function TrackingAvailability({ link, open }) {
  const [busy, setBusy] = useState(false), [message, setMessage] = useState('Board end capability not checked yet.');
  const [component, setComponent] = useState(null);
  const check = async () => {
    if (link.status !== 'open' || busy) return;
    setBusy(true); setMessage('Reading tracking capabilities…');
    try {
      const reply = await link.cmd('tracking.op', { op: 'status' }, 5000);
      if (!reply.ok) { setMessage(reply.reason || reply.error || 'Board end does not provide tracking status'); return; }
      // Only load the original real tool when both the installed backend and asset respond.
      const module = await import('./leg-tracking.js');
      if (typeof module.LegTracking !== 'function') throw Error('The board end has responded, but the tracking interface module is incomplete.');
      setComponent(() => module.LegTracking); setMessage('');
    } catch (error) { setMessage(error.message || 'The tracking tool is not installed or is temporarily unavailable'); }
    finally { setBusy(false); }
  };
  if (component) return html`<${component} link=${link} open=${open} />`;
  return html`<section class="board console-tracking-capability"><div class="console-card-head"><h2>Joint tracking</h2><span>Subject to board end capability</span></div>
    <div class="console-card-content"><p role="status">${message}</p><button class="btn-light" disabled=${busy || link.status !== 'open'} onClick=${check}>${busy ? 'Under inspection…' : 'Check tracking capabilities'}</button>
      <details><summary>Conditions of use</summary><p>Board tracking service and corresponding interface module are required. The unloaded results are used for screening and cannot replace the standing and walking verification with a load..</p></details></div></section>`;
}

function ConsoleDiagnostics({ st, sv, imu, link, live, age, diagnosticElapsed }) {
  const maintenance = sv?.state === 'open', fresh = link.status === 'open' && (maintenance || live === true);
  const mainFresh = live === true, rows = sv?.rows || [], stage = startupStageCopy(st);
  const servos = st?.servos || {}, bus = sv?.bus || {};
  const read = (value, suffix = '') => fresh ? number(value, suffix) : '—';
  return html`<div class="console-diagnostics-grid"><div class="console-diagnostic-stack">
    <section class="board"><div class="console-card-head"><h2>Communication and readback</h2><span>${fresh ? maintenance ? 'Maintenance bus' : 'Main program' : 'Waiting for valid readback'}</span></div><div class="console-card-content">
      ${field('Control', maintenance ? 'Studio Maintenance session' : st?.posture === 'servo_session' ? 'Other maintenance sessions' : mainFresh ? 'Main program' : 'Unknown')}
      ${field('Servo online', fresh ? `${(maintenance ? sv?.online : servos.online) ?? '—'} / ${(maintenance ? sv?.total : servos.total) ?? '—'}` : '—')}
      ${field('Maintain collection frequency', maintenance ? read(sv?.hz, ' Hz') : '—')}${field('Main program reads age', mainFresh ? number(age, ' ms') : '—')}
      ${field('Maintenance retention number', maintenance ? read(sv?.holding) : '—')}${field('Maintain frame loss rate', maintenance && Number.isFinite(sv?.drop_rate) ? read(sv.drop_rate * 100, ' %') : '—')}
      <details><summary>Bus and joint-by-joint communication statistics</summary><div class="console-stat-grid">${['tx','rx_ok','timeout','bad_checksum','bad_id'].map(key => field(key, maintenance ? read(bus[key]) : '—'))}</div>
        <div class="console-table-scroll"><table><thead><tr><th>Joint</th><th>Ask / Return / lost</th><th>Lost in a row / longest</th><th>Status</th></tr></thead><tbody>${rows.map(row => html`<tr><td>#${row.id} ${row.cn}</td>
          <td>${['asked','ok','missed'].map(key => read(row.comm?.[key])).join(' / ')}</td><td>${['streak','max_streak'].map(key => read(row.comm?.[key])).join(' / ')}</td>
          <td>${fresh && row.fresh ? row.status ?? '—' : '—'}</td></tr>`)}</tbody></table></div></details>
    </div></section>
    <section class="board"><div class="console-card-head"><h2>Main program</h2></div><div class="console-card-content">
      ${field('Operation mode', st?.mode || '—')}${field('Current stage', st?.posture || '—')}${stage ? field('Startup progress', stage.h) : null}
      ${stage?.sub ? html`<p>${stage.sub}</p>` : null}${st?.start_error ? html`<p role="alert">${st.start_error}</p>` : null}
      <a class="btn-light" href="#/logs">Operation log</a><a class="btn-light" href="/api/diag">Download diagnostic package</a>
    </div></section>
  </div><div class="console-diagnostic-stack"><${DiagnosticCard} st=${st} imu=${imu} live=${live} diagnosticElapsed=${diagnosticElapsed} />
    <section class="board"><div class="console-card-head"><h2>Attitude and installation direction</h2></div><div class="console-card-content">
      ${field('Installation direction', !mainFresh ? 'Waiting for main program to read back' : imu?.mount?.verified === true ? 'Verified' : imu?.mount?.verified === false ? 'Not verified' : 'Unknown')}
      ${field('Inclination', mainFresh ? number(st?.tilt_deg, '°') : '—')}${field('Joint Reading Age', mainFresh ? number(st?.joints_age_ms, ' ms') : '—')}
      ${field('Gravity vector', mainFresh && Array.isArray(st?.gravity) ? st.gravity.map(n => number(n)).join(' / ') : '—')}
      <a class="btn-light" href="#/devices/imu">IMU With gestures</a>
    </div></section>
  </div></div>`;
}

export function ConsoleDevices({ section = 'servos', sv, st, imu, link, live, age, diagnosticElapsed = 0, pd, leaveGuards }) {
  const selected = ['servos','imu','diagnostics'].includes(section) ? section : 'servos';
  return html`<div class="console-devices"><nav class="console-device-nav" aria-label="Equipment classification">${[['servos','Servo and joints'],['imu','IMU With gestures'],['diagnostics','Run diagnostics']].map(([key,label]) =>
    html`<a href=${'#/devices/' + key} class=${selected === key ? 'active' : ''} aria-current=${selected === key ? 'page' : undefined}>${label}</a>`)}</nav>
    ${selected === 'servos' ? html`<${ServoPage} sv=${sv} st=${st} live=${live} link=${link} leaveGuards=${leaveGuards}
      tracking=${html`<${TrackingAvailability} link=${link} open=${sv?.state === 'open' && link.status === 'open' && !sv?.closing} />`} />`
      : selected === 'imu' ? html`<${ImuPage} st=${st} imu=${imu} link=${link} live=${live} age=${age} diagnosticElapsed=${diagnosticElapsed} pd=${pd} />`
      : html`<${ConsoleDiagnostics} ...${{st,sv,imu,link,live,age,diagnosticElapsed}} />`}
  </div>`;
}
