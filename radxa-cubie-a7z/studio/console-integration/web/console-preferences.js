import { html, useState } from './vendor/preact-htm.module.js';

const STAGES = [['mid', 'medium gray'], ['graphite', 'Graphite'], ['light', 'light gray']];
export function applyStage(value) {
  const stage = STAGES.some(([key]) => key === value) ? value : 'light';
  if (stage === 'mid') document.documentElement.removeAttribute('data-stage');
  else document.documentElement.setAttribute('data-stage', stage);
}
export function loadStage() {
  try {
    const stage = localStorage.getItem('studio.stage');
    return STAGES.some(([key]) => key === stage) ? stage : 'light';
  } catch { return 'light'; }
}
export function DisplaySettings() {
  const [value, setValue] = useState(loadStage());
  const [message, setMessage] = useState('');
  const pick = stage => {
    setValue(stage); applyStage(stage);
    try { localStorage.setItem('studio.stage', stage); setMessage('Saved to this browser.'); }
    catch { setMessage('Background has been switched; the current browser cannot save preferences.'); }
  };
  return html`<section class="board console-display"><h2>Stage background</h2>
    <div class="console-stage-options">${STAGES.map(([key, label]) => html`<label>
      <input type="radio" name="console-stage" value=${key} checked=${value === key} onChange=${() => pick(key)} />${label}</label>`)}</div>
    <p class="console-caption">Only affects this browser 3D Stage display.</p>
    ${message ? html`<p role="status">${message}</p>` : null}
  </section>`;
}
