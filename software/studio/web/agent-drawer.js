import { html, useEffect, useState } from './vendor/preact-htm.module.js';

const DOGFOOD_GOAL = 'First Real Dogfood Project: Audit the connected robot profile, inspect Semantic DOM & Eval Map, check CH343 USB vs Pi HAT serial state, verify dynamic suite & IMU 200 (0.2) firmware readiness, diagnose any voltage/bus/service errors, record every step in decisions.tsv, and propose any Tier-2 actions cleanly.';

function ContextDock({ bundle }) {
  if (!bundle) return html`<div class="sv-small">Loading live Eval Map, Control Graph & Evidence context…</div>`;
  const pipe = bundle.pipeline || {};
  const evSum = (bundle.actuator_evidence_map || {}).summary || {};
  const nodes = (bundle.control_graph || {}).nodes || [];
  const warnLogs = (bundle.recent_logs || []).filter((l) => l.level === 'warn' || l.level === 'error');
  return html`<div style="padding:10px 12px;border-radius:var(--radius);background:var(--bg);border:1px solid var(--hair);display:flex;flex-direction:column;gap:8px;font-size:12px"
    data-armature-id="agent.context_dock" data-armature-role="telemetry"
    data-armature-value=${`${pipe.overall_status || 'idle'}:${pipe.current_stage_id || 'unknown'}`}>
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
      <strong>Observability Context Dock</strong>
      <span class=${`eval-chip ${pipe.overall_status === 'failed' ? 'bad' : (pipe.overall_status === 'warn' ? 'warn' : '')}`}>
        Stage ${pipe.current_stage_index ?? '?'}: ${pipe.current_stage_title || '—'}
      </span>
    </div>
    <div style="display:flex;gap:6px;flex-wrap:wrap">
      ${nodes.map((n) => html`<span key=${n.id} class=${`eval-chip ${n.status === 'failed' ? 'bad' : (n.status === 'warn' ? 'warn' : '')}`}>${n.id}: ${n.status}</span>`)}
    </div>
    <div style="color:var(--fg-2);font-size:11px">
      Evidence Map: seized=${(evSum.seized_or_faulted_ids || []).length}
      · weak_unload=${(evSum.unprotected_unload_ids || []).length}
      · sat_offset=${(evSum.offset_saturation_ids || []).length}
      · toml_mismatch=${(evSum.calib_commit_mismatch_ids || []).length}
      · warn/err logs=${warnLogs.length}
    </div>
  </div>`;
}

export function AgentCoPilotDrawer({ api, open, onClose, initialPrompt = '' }) {
  const [bundle, setBundle] = useState(null);
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [pending, setPending] = useState([]);

  const refreshContext = async () => {
    try {
      const route = (typeof location !== 'undefined' ? (location.hash || '#/').replace(/^#/, '') : '/') || '/';
      const r = await api(`/api/agent/context?route=${encodeURIComponent(route)}`);
      if (r.ok && r.data) {
        setBundle(r.data);
        setPending(r.data.pending_confirmations || []);
      }
    } catch { /* ignore */ }
  };

  useEffect(() => {
    if (open) refreshContext();
  }, [open]);

  const ask = async (text) => {
    const q = (text ?? input).trim();
    if (!q || busy) return;
    setBusy(true);
    setErr('');
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', text: q }]);
    try {
      const route = (typeof location !== 'undefined' ? (location.hash || '#/').replace(/^#/, '') : '/') || '/';
      const r = await api('/api/agent/ask', {
        message: q,
        session_id: sessionId,
        context_route: route,
        harness: 'copilot_drawer',
      }, 45000);
      if (!r.ok) {
        setErr(r.error || 'Agent ask failed');
      } else if (r.data) {
        setSessionId(r.data.session_id);
        setPending(r.data.pending_confirmations || []);
        setMessages((prev) => [...prev, { role: 'assistant', text: r.data.reply, meta: r.data }]);
        await refreshContext();
      }
    } catch (e) {
      setErr(e?.message || 'Co-Pilot request failed');
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (open && initialPrompt) {
      ask(initialPrompt);
    }
  }, [open, initialPrompt]);

  const resolveConfirm = async (nonce, approve) => {
    setBusy(true);
    try {
      const r = await api('/api/agent/confirm', { nonce, approve }, 30000);
      if (!r.ok) setErr(r.error || 'Confirmation failed');
      else await refreshContext();
    } finally {
      setBusy(false);
    }
  };

  if (!open) return null;

  return html`<aside class="copilot-drawer" role="dialog" aria-label="Studio Agent Co-Pilot" data-armature-id="copilot.drawer">
    <div class="copilot-head">
      <div>
        <strong style="font-size:14px">System Junior Co-Pilot</strong>
        <div style="font-size:11px;color:var(--fg-2)">pstack · Eval Map · Evidence · Logs · DOM</div>
      </div>
      <div style="display:flex;gap:6px">
        <button type="button" class="btn-light" style="height:28px;padding:0 8px;font-size:11px" onClick=${refreshContext} disabled=${busy}>Sync</button>
        <button type="button" class="btn-light" style="height:28px;padding:0 10px;font-size:11px" data-armature-id="copilot.close" onClick=${onClose}>Close</button>
      </div>
    </div>
    <div class="copilot-body">
      <${ContextDock} bundle=${bundle} />
      ${err ? html`<div class="banner bad" role="alert"><b>Error</b><span class="more">${err}</span></div>` : null}
      ${pending.map((c) => html`<div key=${c.nonce} class="banner warn" role="alert">
        <b>Tier-2 Approval: ${c.tool}</b><span class="more">${c.summary}</span>
        <div style="display:flex;gap:6px;margin-left:auto">
          <button type="button" class="btn-dark" onClick=${() => resolveConfirm(c.nonce, true)} disabled=${busy}>Approve</button>
          <button type="button" class="btn-light" onClick=${() => resolveConfirm(c.nonce, false)} disabled=${busy}>Reject</button>
        </div>
      </div>`)}
      <div style="display:flex;gap:6px;flex-wrap:wrap">
        <button type="button" class="btn-light" style="height:26px;padding:0 8px;font-size:11px" data-armature-id="copilot.quick.blocker" disabled=${busy}
          onClick=${() => ask('Diagnose the active pipeline blocker using Eval Map, Evidence Map, and recent warn/error logs.')}>Diagnose Blocker</button>
        <button type="button" class="btn-light" style="height:26px;padding:0 8px;font-size:11px" data-armature-id="copilot.quick.safety" disabled=${busy}
          onClick=${() => ask('Audit servo EEPROM protection, offset saturation, and calibration safety preconditions.')}>Audit Servo Safety</button>
        <button type="button" class="btn-light" style="height:26px;padding:0 8px;font-size:11px" data-armature-id="copilot.quick.next" disabled=${busy}
          onClick=${() => ask('What is the exact next safe engineering step and pstack verification criterion?')}>Next Safe Step</button>
      </div>
      <div style="display:flex;flex-direction:column;gap:8px" data-armature-id="copilot.messages">
        ${messages.length === 0 ? html`<div class="sv-small">Ask System Junior anything about the live duck, pipeline blockers, servo faults, logs, or IMU calibration.</div>` : null}
        ${messages.map((m, idx) => html`<div key=${idx} style="padding:8px 10px;border-radius:var(--radius);background:${m.role === 'user' ? 'var(--panel)' : 'var(--bg)'};border:1px solid var(--hair);font-size:12px;line-height:1.5;white-space:pre-wrap">
          <div style="font-size:10px;color:var(--fg-2);margin-bottom:3px">${m.role === 'user' ? 'Operator' : `System Junior (${m.meta?.playbook || 'pstack'})`}</div>
          ${m.text}
        </div>`)}
      </div>
    </div>
    <div class="copilot-foot">
      <div style="display:flex;gap:6px">
        <input type="text" value=${input} data-armature-id="copilot.input" placeholder="Ask System Junior with live context…"
          onInput=${(e) => setInput(e.target.value)}
          onKeyDown=${(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(); } }}
          style="flex:1;height:34px;padding:0 10px;border-radius:var(--radius);border:1px solid var(--hair-strong);background:var(--board);color:var(--fg);font-size:12px" />
        <button type="button" class="btn-dark" style="height:34px;padding:0 14px" data-armature-id="copilot.send" disabled=${busy || !input.trim()} onClick=${() => ask()}>
          ${busy ? '…' : 'Ask'}
        </button>
      </div>
    </div>
  </aside>`;
}

export function AgentPage({ api }) {
  const [skills, setSkills] = useState([]);
  const [ledger, setLedger] = useState([]);
  const [audit, setAudit] = useState(null);
  const [profile, setProfile] = useState(null);
  const [bundle, setBundle] = useState(null);
  const [goal, setGoal] = useState(DOGFOOD_GOAL);
  const [useBrowser, setUseBrowser] = useState(true);
  const [busy, setBusy] = useState(false);
  const [runOut, setRunOut] = useState(null);
  const [askInput, setAskInput] = useState('');
  const [askReply, setAskReply] = useState(null);
  const [err, setErr] = useState('');

  const refresh = async () => {
    try {
      const [sk, lg, pr, ctx] = await Promise.all([
        api('/api/agent/skills'),
        api('/api/agent/ledger'),
        api('/api/system/profile'),
        api('/api/agent/context?route=/agent'),
      ]);
      if (sk.ok && sk.data) setSkills(sk.data.skills || []);
      if (lg.ok && lg.data) { setLedger(lg.data.rows || []); setAudit(lg.data.audit || null); }
      if (pr.ok && pr.data) setProfile(pr.data.active || null);
      if (ctx.ok && ctx.data) setBundle(ctx.data);
    } catch { /* retry on user click */ }
  };

  useEffect(() => { refresh(); }, []);

  const runAgent = async (customGoal) => {
    setBusy(true); setErr('');
    try {
      const r = await api('/api/agent/run', { goal: customGoal || goal, use_browser: useBrowser, harness: 'studio' }, 45000);
      if (!r.ok) setErr(r.error || 'Agent run failed');
      else {
        setRunOut(r.data);
        setLedger(r.data.ledger_rows || []);
        setAudit(r.data.ledger_audit || null);
        await refresh();
      }
    } catch (e) {
      setErr(e?.message || 'Agent request failed');
    } finally {
      setBusy(false);
    }
  };

  const askAgent = async () => {
    if (!askInput.trim()) return;
    setBusy(true); setErr('');
    try {
      const r = await api('/api/agent/ask', { message: askInput.trim(), context_route: '/agent', harness: 'studio_page' }, 45000);
      if (!r.ok) setErr(r.error || 'Ask failed');
      else {
        setAskReply(r.data);
        setAskInput('');
        setLedger(r.data.ledger_rows || []);
        setAudit(r.data.ledger_audit || null);
      }
    } finally {
      setBusy(false);
    }
  };

  const resolveConfirm = async (nonce, approve) => {
    setBusy(true); setErr('');
    try {
      const r = await api('/api/agent/confirm', { nonce, approve }, 30000);
      if (!r.ok) setErr(r.error || 'Confirmation failed');
      else {
        setRunOut((prev) => prev ? {
          ...prev,
          pending_confirmations: (prev.pending_confirmations || []).filter((c) => c.nonce !== nonce),
          last_confirmation: r.data,
        } : prev);
        await refresh();
      }
    } finally {
      setBusy(false);
    }
  };

  return html`<div class="sv-page" data-armature-id="agent.page" data-armature-role="page">
    <header class="sv-head">
      <div class="sv-titles">
        <h1>System Junior Operator <small style="font-size:13px;color:var(--fg-2)">pstack + Embedded /mcp + Semantic Browser Skill</small></h1>
        <div class="sv-sub">
          Active Profile: <b data-armature-id="agent.profile" data-armature-role="telemetry">${profile ? `${profile.name} (${profile.id})` : 'Loading…'}</b>
          ${audit ? html` · Ledger: <span class="num">${audit.active_rows} active / ${audit.total_rows} rows</span>` : null}
          · MCP: <code>POST /mcp</code>
        </div>
      </div>
      <div class="sv-actions">
        <button type="button" class="btn-light" data-armature-id="agent.refresh" onClick=${refresh} disabled=${busy}>Refresh</button>
        <button type="button" class="btn-dark" data-armature-id="agent.dogfood.start" onClick=${() => runAgent(DOGFOOD_GOAL)} disabled=${busy}>
          ${busy ? 'Running…' : 'Run Dogfood Audit'}
        </button>
      </div>
    </header>

    ${err ? html`<div class="banner bad" role="alert" data-armature-id="agent.alert"><b>Agent Error</b><span class="more">${err}</span></div>` : null}

    <div style="margin-bottom:12px"><${ContextDock} bundle=${bundle} /></div>

    <section class="board" style="padding:14px 16px;margin-bottom:12px;display:flex;flex-direction:column;gap:10px">
      <strong style="font-size:13px">Conversational Ask (Orchestrator / Human ↔ Native Agent)</strong>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <input type="text" value=${askInput} data-armature-id="agent.ask.input" placeholder="Ask System Junior to analyze blockers, servo health, logs, or next step…"
          onInput=${(e) => setAskInput(e.target.value)}
          onKeyDown=${(e) => { if (e.key === 'Enter') { e.preventDefault(); askAgent(); } }}
          style="flex:1;min-width:240px;height:36px;padding:0 10px;border-radius:var(--radius);border:1px solid var(--hair-strong);background:var(--bg);color:var(--fg);font-size:13px" />
        <button type="button" class="btn-dark" data-armature-id="agent.ask.send" disabled=${busy || !askInput.trim()} onClick=${askAgent}>Ask Native Agent</button>
      </div>
      ${askReply ? html`<div style="padding:10px 12px;border-radius:var(--radius);background:var(--bg);border:1px solid var(--accent);font-size:12px;line-height:1.5;white-space:pre-wrap" data-armature-id="agent.ask.reply">
        ${askReply.reply}
      </div>` : null}
    </section>

    <section class="board" style="padding:14px 16px;margin-bottom:12px;display:flex;flex-direction:column;gap:10px">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
        <strong style="font-size:13px">Native pstack Skill Set (${skills.length})</strong>
        <label style="display:inline-flex;align-items:center;gap:6px;font-size:12px">
          <input type="checkbox" data-armature-id="agent.use_browser" checked=${useBrowser} onChange=${(e) => setUseBrowser(e.target.checked)} />
          Operate via Native Semantic Browser Skill
        </label>
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap">
        ${skills.map((s) => html`<span class="sv-chip" title=${s.title}>${s.id}</span>`)}
      </div>
      <textarea rows="3" value=${goal} data-armature-id="agent.goal.input" onInput=${(e) => setGoal(e.target.value)}
        style="width:100%;padding:8px 10px;border-radius:var(--radius);border:1px solid var(--hair-strong);background:var(--bg);color:var(--fg);font:inherit;font-size:13px"></textarea>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button type="button" class="btn-dark" data-armature-id="agent.run" disabled=${busy || !goal.trim()} onClick=${() => runAgent(goal)}>
          ${busy ? 'Executing Playbook…' : 'Execute Playbook Run'}
        </button>
      </div>
    </section>

    ${runOut ? html`<section class="board" style="padding:14px 16px;margin-bottom:12px;display:flex;flex-direction:column;gap:8px" data-armature-id="agent.run_result" data-armature-role="telemetry">
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <strong>Run ${runOut.run_id}</strong>
        <span class="sv-chip">Playbook: ${runOut.playbook}</span>
        <span class="sv-chip">Stage: ${runOut.pipeline?.current_stage_title || '—'}</span>
        <span class="sv-chip">Steps: ${(runOut.steps || []).length}</span>
      </div>
      <p style="margin:0;font-size:13px;line-height:1.5">${runOut.summary}</p>
      ${(runOut.pending_confirmations || []).map((c) => html`<div class="banner warn" role="alert" data-armature-id=${`agent.confirm.${c.nonce}`}>
        <b>Tier-2 Confirmation Required: ${c.tool}</b>
        <span class="more">${c.summary}</span>
        <div style="display:flex;gap:8px;margin-left:auto">
          <button type="button" class="btn-dark" onClick=${() => resolveConfirm(c.nonce, true)} disabled=${busy}>Approve</button>
          <button type="button" class="btn-light" onClick=${() => resolveConfirm(c.nonce, false)} disabled=${busy}>Reject</button>
        </div>
      </div>`)}
    </section>` : null}

    <section class="board" style="padding:14px 16px" data-armature-id="agent.ledger" data-armature-role="ledger">
      <strong style="font-size:13px;display:block;margin-bottom:8px">show-me-your-work · decisions.tsv</strong>
      ${ledger.length ? html`<div style="overflow:auto;max-height:360px">
        <table class="sv-plan" style="width:100%;font-size:12px">
          <thead><tr><th>ID</th><th>Phase</th><th>Skill</th><th>Decision</th><th>Evidence</th><th>Status</th></tr></thead>
          <tbody>${ledger.slice().reverse().map((r) => html`<tr>
            <td class="num">${r.id}</td><td>${r.phase}</td><td><code>${r.skill}</code></td>
            <td>${r.decision}</td><td>${r.evidence}</td><td><b>${r.status}</b></td>
          </tr>`)}</tbody>
        </table>
      </div>` : html`<p class="sv-small" style="margin:0">No decisions logged yet. Click "Run Dogfood Audit" to start.</p>`}
    </section>
  </div>`;
}
