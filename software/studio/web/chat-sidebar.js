// Permanent chat sidebar: LLM chat with live robot context and visible, gated Studio computer use.
import { html, useEffect, useRef, useState } from './vendor/preact-htm.module.js';
import { getTabId } from './semantic-dom.js';

const MODES = [
  ['ask', 'Ask before each action'],
  ['watch', 'Watch only'],
  ['auto', 'Auto for safe steps'],
];
const HIDDEN_STEPS = new Set(['get_observability_bundle']);
const STEP_LABEL = {
  dom_navigate: (a) => `Opened ${a.route || 'page'}`,
  dom_describe: () => 'Read the page',
  dom_act: (a) => `Clicked ${a.id || 'control'}${a.value !== undefined ? ` = ${a.value}` : ''}`,
  get_logs: () => 'Read recent logs',
  inspect_servo_health: (a) => `Checked servo health${a.servo_id ? ` #${a.servo_id}` : ''}`,
  servo_evidence_map: () => 'Read servo evidence map',
  inspect_eval_map: () => 'Ran Eval Map',
  get_pipeline_status: () => 'Read pipeline status',
  servo_bus_scan: () => 'Scanned servo bus',
  preflight_check: () => 'Ran preflight check',
};

const store = {
  get(k, fallback, session = false) {
    try { const v = (session ? sessionStorage : localStorage).getItem(k); return v === null ? fallback : JSON.parse(v); } catch { return fallback; }
  },
  set(k, v, session = false) {
    try { (session ? sessionStorage : localStorage).setItem(k, JSON.stringify(v)); } catch { /* storage blocked */ }
  },
};

function stepView(s) {
  const r = s.result || {};
  const label = (STEP_LABEL[s.tool] || ((a) => `${s.tool}${a && Object.keys(a).length ? ` ${JSON.stringify(a).slice(0, 60)}` : ''}`))(s.args || {});
  const state = r.needs_confirmation ? 'wait' : r.blocked ? 'blocked' : r.ok === false ? 'fail' : 'ok';
  const shown = state === 'wait' ? `${label.replace(/^Clicked /, 'Click ')} · waiting for you` : label;
  return { label: shown, state, error: state === 'wait' ? '' : r.error };
}

const ICON = { ok: '✓', wait: '●', blocked: '⊘', fail: '✕' };
const route = () => ((typeof location !== 'undefined' ? (location.hash || '#/').replace(/^#/, '') : '/') || '/');

const MODE_HELP = {
  watch: 'It reads pages, logs and servo health, but never clicks or changes anything.',
  ask: 'It shows each click or command first and waits for your Approve. Best while you are learning.',
  auto: 'It clicks safe things (tabs, refresh, reading) on its own. Moves, servo writes, zeroing and hand-backs still wait for Approve.',
};
const STARTERS = [
  'Check every servo and tell me if anything looks wrong',
  'What is this page for, and what should I do here?',
  'Read the recent logs and explain any errors in plain words',
];

function Onboarding({ conn, mode, setMode, onTry, busy }) {
  const keyDone = !!conn;
  return html`<div class="chat-onboard" data-armature-id="chat.onboarding">
    <div class="chat-onboard-title">Getting started</div>
    <ol class="chat-onboard-steps">
      <li class=${keyDone ? 'done' : ''}>
        <b>${keyDone ? '✓ ' : ''}Connect an AI model</b>
        ${keyDone
          ? html`<span>Using ${conn.model || conn.name}. Change it any time in Settings → AI.</span>`
          : html`<span>Open <a href="#/settings">Settings → AI</a>, pick Anthropic (Claude), paste your API key from console.anthropic.com, then press Save, Test and Set Active. The key stays on this duck. Without a key, chat still answers simple questions with built-in rules.</span>`}
      </li>
      <li>
        <b>Choose how much it may do</b>
        <span class="chat-onboard-modes">
          ${MODES.map(([v, l]) => html`<button type="button" class=${'chat-onboard-mode' + (mode === v ? ' on' : '')} aria-pressed=${mode === v} onClick=${() => setMode(v)}>${l}</button>`)}
        </span>
        <span>${MODE_HELP[mode]}</span>
      </li>
      <li>
        <b>Ask something</b>
        <span>Ask about the duck, or tell it what to do on the page you are looking at. Try one:</span>
        <span class="chat-onboard-try">
          ${STARTERS.map((t) => html`<button type="button" disabled=${busy} onClick=${() => onTry(t)}>${t}</button>`)}
        </span>
      </li>
    </ol>
    <div class="chat-onboard-foot">An outline and a "Claude" label show what it is about to click. Press Esc or Stop to halt it at any time.</div>
  </div>`;
}

export function ChatSidebar({ api }) {
  const wide = typeof matchMedia === 'function' ? matchMedia('(min-width: 1100px)').matches : true;
  const [open, setOpen] = useState(() => store.get('armature-chat-open', wide));
  const [mode, setMode] = useState(() => store.get('armature-chat-mode', 'ask'));
  const [messages, setMessages] = useState(() => store.get('armature-chat-history', [], true));
  const [sessionId, setSessionId] = useState(() => store.get('armature-chat-session', null, true));
  const [pending, setPending] = useState([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [input, setInput] = useState('');
  const [conn, setConn] = useState(null);
  const [activity, setActivity] = useState('');
  const listRef = useRef(null);
  const sessionRef = useRef(sessionId);
  sessionRef.current = sessionId;

  useEffect(() => { store.set('armature-chat-open', open); document.body.classList.toggle('chat-docked', !!open); }, [open]);
  useEffect(() => { store.set('armature-chat-mode', mode); }, [mode]);
  useEffect(() => { store.set('armature-chat-history', messages.slice(-40), true); listRef.current?.scrollTo?.(0, 1e9); }, [messages]);
  useEffect(() => { store.set('armature-chat-session', sessionId, true); }, [sessionId]);

  const refreshConn = () => api('/api/ai').then((r) => {
    const view = (r && (r.data || r)) || {};
    const cur = (view.connections || []).find((c) => c.id === view.current_id);
    setConn(cur ? { name: cur.name, model: cur.model } : false);
  }).catch(() => setConn(false));

  useEffect(() => {
    refreshConn();
    window.addEventListener('hashchange', refreshConn);
    return () => window.removeEventListener('hashchange', refreshConn);
  }, [open]);

  useEffect(() => {
    const onAct = (e) => {
      const d = e.detail || {};
      if (d.op === 'act' && d.phase === 'start') setActivity(`Clicking ${d.id}`);
      else if (d.op === 'navigate') setActivity(`Opening ${d.route}`);
      else if (d.op === 'describe') setActivity('Reading the page');
    };
    window.addEventListener('armature:agent-activity', onAct);
    return () => window.removeEventListener('armature:agent-activity', onAct);
  }, []);

  const stop = async () => {
    if (!sessionRef.current) return;
    setActivity('Stopping…');
    try { await api('/api/agent/stop', { session_id: sessionRef.current }, 5000); } catch { /* reply will still return */ }
  };

  useEffect(() => {
    if (!busy) { setActivity(''); return undefined; }
    const onKey = (e) => { if (e.key === 'Escape') { e.preventDefault(); stop(); } };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [busy]);

  const ask = async (text, { silentUser = false } = {}) => {
    const q = (text ?? input).trim();
    if (!q || busy) return;
    setBusy(true); setErr(''); setPending([]);
    if (!text) setInput('');
    if (!silentUser) setMessages((m) => [...m, { role: 'user', text: q }]);
    try {
      const r = await api('/api/agent/ask', {
        message: q, session_id: sessionRef.current, context_route: route(), harness: 'studio_chat',
        control_mode: mode, tab_id: getTabId(), max_steps: 8,
      }, 120000);
      if (!r.ok || !r.data) { setErr(r.error || 'Chat request failed'); return; }
      const d = r.data;
      setSessionId(d.session_id);
      setPending(d.pending_confirmations || []);
      const steps = (d.steps || []).filter((s) => !HIDDEN_STEPS.has(s.tool)).map(stepView);
      setMessages((m) => [...m, { role: 'assistant', text: d.reply || '', steps, stopped: d.stopped, ai: d.ai_connected }]);
    } catch (e) {
      setErr(e?.name === 'AbortError' ? 'The robot took too long to answer; try a smaller request' : 'Connection to the robot lost; retry');
    } finally {
      setBusy(false);
      refreshConn();
    }
  };

  const decide = async (p, approve) => {
    setBusy(true); setErr('');
    try {
      const r = await api('/api/agent/confirm', { nonce: p.nonce, approve }, 60000);
      setPending((xs) => xs.filter((x) => x.nonce !== p.nonce));
      if (!r.ok) { setErr(r.error || 'Approval failed'); return; }
      const res = (r.data || r).result || {};
      const ok = approve && res.ok !== false;
      setMessages((m) => [...m, { role: 'note', text: approve ? `${ok ? 'Approved and ran' : 'Approved, but it failed'}: ${p.summary || p.tool}${res.error ? ` (${res.error})` : ''}` : `Declined: ${p.summary || p.tool}` }]);
      if (approve) { setBusy(false); await ask(`I approved and it ${ok ? 'ran' : 'failed'}: ${p.summary || p.tool} (${p.tool} ${JSON.stringify(p.args || {})}). Do not repeat it. Check the page, then continue with the next step.`, { silentUser: true }); }
    } finally {
      setBusy(false);
    }
  };

  const reset = () => { setMessages([]); setPending([]); setSessionId(null); setErr(''); };

  if (!open) {
    return html`<button type="button" class="chat-tab" data-armature-id="chat.open" aria-label="Open chat" onClick=${() => setOpen(true)}>
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 5h16v11H8l-4 4z"></path></svg><span>Chat</span></button>`;
  }

  return html`<aside class="chat-sidebar" aria-label="Chat" data-armature-id="chat.sidebar">
    <header class="chat-head">
      <div class="chat-head-row">
        <h2>Chat</h2>
        <div class="chat-head-btns">
          <button type="button" class="chat-icon" aria-label="New chat" title="New chat" onClick=${reset} disabled=${busy}><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 5v14M5 12h14"></path></svg></button>
          <button type="button" class="chat-icon" aria-label="Collapse chat" title="Collapse" onClick=${() => setOpen(false)}><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M9 6l6 6-6 6"></path></svg></button>
        </div>
      </div>
      <div class="chat-meta">
        ${conn ? html`<span class="chat-chip" title=${conn.name}>${conn.model || conn.name}</span>`
          : conn === false ? html`<a class="chat-chip warn" href="#/settings">No AI key · Settings → AI</a>` : html`<span class="chat-chip">…</span>`}
        <label class="chat-mode">Control
          <select value=${mode} onChange=${(e) => setMode(e.target.value)} data-armature-id="chat.control_mode" disabled=${busy}>
            ${MODES.map(([v, l]) => html`<option value=${v}>${l}</option>`)}
          </select>
        </label>
      </div>
    </header>

    <div class="chat-list" ref=${listRef} aria-live="polite">
      ${messages.length ? null : html`<${Onboarding} conn=${conn} mode=${mode} setMode=${setMode} onTry=${(t) => ask(t)} busy=${busy} />`}
      ${messages.map((m, i) => m.role === 'user'
        ? html`<div key=${i} class="chat-msg user">${m.text}</div>`
        : m.role === 'note' ? html`<div key=${i} class="chat-note">${m.text}</div>`
        : html`<div key=${i} class="chat-msg bot">
            ${m.steps?.length ? html`<ol class="chat-steps">${m.steps.map((s, j) => html`<li key=${j} class=${s.state}><span aria-hidden="true">${ICON[s.state]}</span>${s.label}${s.error && s.state !== 'ok' ? html`<em> · ${s.error}</em>` : null}</li>`)}</ol>` : null}
            <div class="chat-text">${m.text}</div>
            ${m.ai === false ? html`<div class="chat-note">Rule-based answer: add an AI key in Settings → AI for full chat.</div>` : null}
          </div>`)}
      ${pending.map((p) => html`<div key=${p.nonce} class="chat-approve" role="group" aria-label="Approval needed">
          <div class="chat-approve-tag">NEEDS YOUR OK</div>
          <div class="chat-approve-what">${p.summary || p.tool}</div>
          <div class="chat-approve-btns">
            <button type="button" class="btn-dark" onClick=${() => decide(p, true)} disabled=${busy} data-armature-id="chat.approve">Approve step</button>
            <button type="button" class="btn-light" onClick=${() => decide(p, false)} disabled=${busy}>Decline</button>
          </div>
        </div>`)}
      ${busy ? html`<div class="chat-working" role="status"><span class="chat-dot"></span>${activity || 'Working…'}
          <button type="button" class="chat-stop" onClick=${stop}>Stop</button></div>` : null}
      ${err ? html`<div class="chat-err" role="alert">${err}</div>` : null}
    </div>

    <form class="chat-compose" onSubmit=${(e) => { e.preventDefault(); ask(); }}>
      <label class="sr-only" for="chat-input">Message</label>
      <textarea id="chat-input" rows="2" value=${input} placeholder="Ask, or tell it what to do on this page…" data-armature-id="chat.input"
        onInput=${(e) => setInput(e.target.value)}
        onKeyDown=${(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(); } }}></textarea>
      <button type="submit" class="chat-send" aria-label="Send" disabled=${busy || !input.trim()} data-armature-id="chat.send">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"></path></svg></button>
    </form>
    ${busy ? html`<div class="agent-banner" role="status"><span class="chat-dot"></span>Claude is using Studio · Esc to stop
      <button type="button" class="chat-stop" onClick=${stop}>Stop</button></div>` : null}
  </aside>`;
}
