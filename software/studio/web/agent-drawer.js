import { html, useEffect, useState } from './vendor/preact-htm.module.js';

const DOGFOOD_GOAL = 'First Real Dogfood Project: Audit the connected robot profile, inspect Semantic DOM & Eval Map, check CH343 USB vs Pi HAT serial state, verify dynamic suite & IMU 200 (0.2) firmware readiness, diagnose any voltage/bus/service errors, record every step in decisions.tsv, and propose any Tier-2 actions cleanly.';

export function AgentPage({ api }) {
  const [skills, setSkills] = useState([]);
  const [ledger, setLedger] = useState([]);
  const [audit, setAudit] = useState(null);
  const [profile, setProfile] = useState(null);
  const [goal, setGoal] = useState(DOGFOOD_GOAL);
  const [useBrowser, setUseBrowser] = useState(true);
  const [busy, setBusy] = useState(false);
  const [runOut, setRunOut] = useState(null);
  const [err, setErr] = useState('');

  const refresh = async () => {
    try {
      const [sk, lg, pr] = await Promise.all([
        api('/api/agent/skills'),
        api('/api/agent/ledger'),
        api('/api/system/profile'),
      ]);
      if (sk.ok && sk.data) setSkills(sk.data.skills || []);
      if (lg.ok && lg.data) { setLedger(lg.data.rows || []); setAudit(lg.data.audit || null); }
      if (pr.ok && pr.data) setProfile(pr.data.active || null);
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
      }
    } catch (e) {
      setErr(e?.message || 'Agent request failed');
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
        <h1>System Junior Operator <small style="font-size:13px;color:var(--fg-2)">pstack + Semantic Browser Skill</small></h1>
        <div class="sv-sub">
          Active Profile: <b data-armature-id="agent.profile" data-armature-role="telemetry">${profile ? `${profile.name} (${profile.id})` : 'Loading…'}</b>
          ${audit ? html` · Ledger: <span class="num">${audit.active_rows} active / ${audit.total_rows} rows</span>` : null}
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

    <section class="board" style="padding:14px 16px;margin-bottom:12px;display:flex;flex-direction:column;gap:10px">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
        <strong style="font-size:13px">Pstack Skill Set (${skills.length})</strong>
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
          ${busy ? 'Executing Playbook…' : 'Execute Operator Run'}
        </button>
      </div>
    </section>

    ${runOut ? html`<section class="board" style="padding:14px 16px;margin-bottom:12px;display:flex;flex-direction:column;gap:8px" data-armature-id="agent.run_result" data-armature-role="telemetry">
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <strong>Run ${runOut.run_id}</strong>
        <span class="sv-chip">Playbook: ${runOut.playbook}</span>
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
