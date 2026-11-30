import { html, useEffect, useRef, useState } from './vendor/preact-htm.module.js';
import { audioLabel, rhythmLabel } from './audio-ui-state.js';

export function AudioInteraction({ pad, link, activity }) {
  const status = pad?.audio;
  const [active, setActive] = useState(activity.active);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);
  const alive = useRef(false), busy = useRef(false);
  useEffect(() => {
    alive.current = true;
    const off = activity.subscribe(({active:value}) => setActive(value));
    return () => { alive.current = false; off(); };
  }, [activity]);
  const change = async values => {
    if (busy.current || !activity.active || link.status !== 'open') return;
    busy.current = true; setPending(true); setError(null);
    try {
      const response = await link.cmd('pad.op', {op:'audio', ...values}, 2500);
      if (alive.current && !response?.ok) setError(response?.reason || response?.error || 'Voice switch not completed');
    } catch (err) {
      if (alive.current) setError(err?.message || 'Voice connection interrupted');
    } finally {
      busy.current = false;
      if (alive.current) setPending(false);
    }
  };
  const ready = active && link.status === 'open' && !pending;
  return html`<section id="audio-interaction" class="pd-motion" aria-label="Voice and music interaction">
    <div class="motion-heading"><h4>Voice and music interaction</h4>
      <span class="motion-state" role="status" data-audio-listening=${!!status?.listening}>${audioLabel(status)}</span>
    </div>
    <div class="motion-toolbar">
      <a class="btn-light" href="#/settings/ai" data-ai-link>AI Dialog Settings</a>
      <button type="button" class=${status?.listening ? 'motion-stop' : 'btn-primary'} data-audio="listening"
        disabled=${!ready || !status?.available} onClick=${() => change({listening:!status?.listening})}>
        ${status?.listening ? 'Turn off monitoring' : 'Turn on monitoring'}</button>
      <button type="button" class="btn-light" data-audio="music" disabled=${!ready || !status?.available}
        onClick=${() => change({music:!status?.music})}>${status?.music ? 'Exit music mode' : 'Listen to music'}</button>
    </div>
    ${error || status?.error ? html`<p class="motion-error" role="alert">${error || status.error}</p>` : null}
    ${!status?.available ? html`<p class="pd-small-p">${status?.why || 'Waiting for voice service connection'}</p>` : null}
    ${status?.listening && status?.music ? html`<p class="pd-small-p" data-audio-rhythm>${rhythmLabel(status.rhythm)}</p>` : null}
    <details class="motion-help"><summary>Passwords, music and continuous operation</summary>
    <p class="pd-small-p">In music mode, you can ask ”How do you feel?” ”Do you like this kind of song?”, but do not execute the sit-stand command or repeat the entire song..</p>
    <p class="pd-small-p motion-note">R3 Press once to turn on and make a short beep, press again to turn off; pause after the beep before speaking..
      The daily commands are ”sit down” and ”stand up”. After execution, the command will be confirmed with a bark. Ordinary words will not be played as they are. The recording replay is kept separately and can be reset later by pressing the dedicated button..</p>
    <p class="pd-small-p motion-note">Monitoring will continue until closed. After listening to music, first turn off the physical handle, stand firm and click ”Start Walking””,
      Keep the web page in the foreground and stay in the remote control area, click ”Follow the Rhythm” below. The head will follow the shot slightly; the body following effect depends on the motion model.
      After independent music rhythm is turned on, it will continue if you lose focus, switch to the background, roll out of the remote control area, or switch pages on the site; it will stop if you close the web page or the connection is disconnected..
      Return to the page to stop the rhythm. Recording and the rhythm during recording still need to remain visible in the front desk and remote area, and stop after leaving..</p></details>
  </section>`;
}
