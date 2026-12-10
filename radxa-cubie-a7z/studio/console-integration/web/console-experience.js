import { html, useEffect, useRef } from './vendor/preact-htm.module.js';
import { PadPage, padActivity } from './pad.js';
import { VoicePage } from './voice.js';
import { CameraPage, TofPage } from './sensors.js';
import { AudioInteraction } from './audio-interaction.js';

if (typeof document !== 'undefined' && !document.getElementById('console-experience-css')) {
  const sheet = document.createElement('link');
  sheet.id = 'console-experience-css'; sheet.rel = 'stylesheet';
  sheet.href = new URL('./console-experience.css', import.meta.url).href;
  document.head.appendChild(sheet);
}

const REMOTE = [['control', 'Web remote control'], ['recording', 'Recording and Action Library'], ['gamepad', 'Solid handle']];
const SENSING = [['camera', 'Camera'], ['tof', 'ToF Distance'], ['voice', 'Web voice'], ['audio', 'Monitoring and Music']];
function SectionTabs({ family, section, items }) {
  return html`<nav class="console-section-tabs" aria-label=${family === 'remote' ? 'Remote control classification' : 'Speech and Vision Classification'}>
    ${items.map(([id, label]) => html`<a key=${id} href=${`#/${family}/${id}`} aria-current=${section === id ? 'page' : undefined}>${label}</a>`)}
  </nav>`;
}

// This component keeps one PadPage below one fixed parent across all remote tabs.
export function ConsoleRemote({ section = 'control', st, pad, link, api, live }) {
  const current = REMOTE.some(([id]) => id === section) ? section : 'control';
  useEffect(() => { padActivity.useStandaloneRoutes(); }, []);
  return html`<div class="console-experience console-remote">
    <${SectionTabs} family="remote" section=${current} items=${REMOTE} />
    <${PadPage} section=${current} st=${st} pad=${pad} link=${link} api=${api} live=${live} previewActive=${false} />
  </div>`;
}

// Audio controls need page visibility, never drive-area activity or a drive lease.
function useAudioActivity(enabled) {
  const state = useRef(null);
  if (!state.current) {
    const value = { enabled, subscribers: new Set() };
    value.activity = {
      get active() { return value.enabled && document.visibilityState === 'visible'; },
      subscribe(fn) { value.subscribers.add(fn); return () => value.subscribers.delete(fn); },
    };
    state.current = value;
  }
  const value = state.current;
  value.enabled = enabled;
  useEffect(() => {
    const notify = () => value.subscribers.forEach(fn => fn({ active: value.activity.active }));
    notify();
    document.addEventListener('visibilitychange', notify);
    return () => { document.removeEventListener('visibilitychange', notify); value.subscribers.forEach(fn => fn({ active: false })); };
  }, [value, enabled]);
  return value.activity;
}

export function ConsoleSensing({ section = 'camera', st, pad, link, api, live, open }) {
  const current = SENSING.some(([id]) => id === section) ? section : 'camera';
  const activity = useAudioActivity(current === 'audio');
  let content;
  if (current === 'camera') content = html`<${CameraPage} api=${api} />`;
  else if (current === 'tof') content = html`<${TofPage} api=${api} />`;
  else if (current === 'voice') content = html`<${VoicePage} st=${st} live=${live} open=${open} link=${link} />`;
  else content = html`<section class="console-audio-page">
    <header class="sensor-heading"><div><h1>Monitoring and Music</h1><p>Use the microphone on the duck.</p></div></header>
    <${AudioInteraction} pad=${pad} link=${link} activity=${activity} />
    <section class="board console-audio-motion"><h2>Move with the music</h2><p>After listening to the music, stand firm on the remote control page and start walking, then turn on the rhythm with the music.</p><a class="btn-light" href="#/remote/control">Go to remote control</a></section>
  </section>`;
  return html`<div class="console-experience console-sensing">
    <${SectionTabs} family="sensing" section=${current} items=${SENSING} />${content}
  </div>`;
}
