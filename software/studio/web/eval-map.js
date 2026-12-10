import { html, useState, useEffect } from './vendor/preact-htm.module.js';
import { copyErrorReport } from './agent-bridge.js';

const STATUS_STYLE = {
  ok: { bg: 'rgba(67,181,129,0.14)', border: '#43b581', fg: '#43b581', label: 'OK' },
  active: { bg: 'var(--accent-soft)', border: 'var(--accent)', fg: 'var(--accent)', label: 'ACTIVE' },
  warn: { bg: 'var(--accent-soft)', border: 'var(--accent)', fg: 'var(--accent)', label: 'WARN' },
  blocked: { bg: 'var(--danger-soft)', border: 'var(--estop-bg)', fg: 'var(--danger)', label: 'BLOCKED' },
  failed: { bg: 'var(--danger-soft)', border: 'var(--estop-bg)', fg: 'var(--danger)', label: 'FAILED' },
  idle: { bg: 'var(--panel-2)', border: 'var(--hair)', fg: 'var(--fg-2)', label: 'IDLE' },
};

function badgeFor(status) {
  const s = STATUS_STYLE[status] || STATUS_STYLE.idle;
  return html`<span style="display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;letter-spacing:.03em;background:${s.bg};color:${s.fg};border:1px solid ${s.border}">${s.label}</span>`;
}

export function FailureDiagnosisCard({ err, onAction, busyAction }) {
  if (!err) return null;
  const isError = err.severity === 'error';
  return html`<div class="board" data-eval-error-code=${err.code} style="padding:16px 18px;border-color:${isError ? 'var(--estop-bg)' : 'var(--accent)'};display:flex;flex-direction:column;gap:10px">
    <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
        ${badgeFor(isError ? 'failed' : 'warn')}
        <strong style="font-size:14px">${err.code}</strong>
        <span style="font-size:12px;color:var(--fg-2)">at <code>${err.pipeline}.${err.stage}</code></span>
      </div>
    </div>
    <div style="font-size:14px;font-weight:600">${err.what_went_wrong}</div>
    <div style="font-size:13px;color:var(--fg-2)"><strong>Why:</strong> ${err.why_it_happened}</div>
    ${err.user_doubts?.length ? html`<div style="padding:8px 10px;border-radius:6px;background:var(--bg);border:1px solid var(--hair);font-size:12px;color:var(--fg-2)">
      <div style="font-weight:600;color:var(--fg);margin-bottom:4px">Clearing Doubts</div>
      <ul style="margin:0;padding-left:18px;display:flex;flex-direction:column;gap:2px">
        ${err.user_doubts.map((d) => html`<li>${d}</li>`)}
      </ul>
    </div>` : null}
    ${err.recovery_steps?.length ? html`<div style="font-size:13px">
      <div style="font-weight:600;margin-bottom:4px">How to Recover</div>
      <ol style="margin:0;padding-left:18px;display:flex;flex-direction:column;gap:4px;color:var(--fg-2)">
        ${err.recovery_steps.map((s) => html`<li>${s}</li>`)}
      </ol>
    </div>` : null}
    ${err.actions?.length ? html`<div style="display:flex;gap:8px;flex-wrap:wrap;padding-top:4px">
      ${err.actions.map((act) => html`<button type="button"
        data-agent-action=${act.id}
        disabled=${busyAction === act.id}
        onClick=${() => onAction?.(act)}
        style=${act.kind === 'primary'
          ? 'height:34px;padding:0 14px;border:0;border-radius:var(--radius);background:var(--accent);color:#111110;font-size:13px;font-weight:600;cursor:pointer'
          : ''}
        class=${act.kind === 'primary' ? '' : 'btn-light'}>
        ${busyAction === act.id ? 'Running…' : act.label}
      </button>`)}
    </div>` : null}
  </div>`;
}

export function EvalMapPage({ api, onNavigate }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);
  const [selectedPipe, setSelectedPipe] = useState('flash');
  const [busyAction, setBusyAction] = useState('');
  const [notice, setNotice] = useState('');

  const load = async () => {
    setLoading(true);
    setErr(null);
    try {
      const r = await api('/api/eval-map?route=/eval');
      if (!r.ok) setErr(r.error || 'Failed to load Eval Map');
      else {
        setData(r.data);
        const firstFailed = (r.data?.pipelines || []).find((p) => p.status === 'failed' || p.status === 'warn');
        if (firstFailed) setSelectedPipe(firstFailed.id);
      }
    } catch {
      setErr('Failed querying Eval Map endpoint');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleAction = async (act) => {
    setNotice('');
    if (act.id === 'eval.copy_report') {
      setBusyAction(act.id);
      try {
        await copyErrorReport(api, 'markdown');
        setNotice('Copied AI Error Report (Markdown) to clipboard.');
      } finally {
        setBusyAction('');
      }
      return;
    }
    if (act.id.startsWith('open_route:')) {
      const target = act.id.slice('open_route:'.length);
      if (onNavigate) onNavigate(target);
      else location.hash = `#${target}`;
      return;
    }
    if (act.id === 'flash.inspect') {
      location.hash = '#/flash';
      return;
    }
    setBusyAction(act.id);
    try {
      const res = await api('/api/agent/act', { action: act.id, params: {} });
      if (!res.ok) setErr(res.error || `Action ${act.id} failed`);
      else {
        if (act.id === 'robot.tweak_handoff') {
          setNotice('Opened Terminal.app to sync Studio, run phone-tls, and restart microduck-studio. Monitor progress in Flasher (#/flash).');
        } else if (act.id === 'flash.rebuild') {
          setNotice('Started rebuilding microduck-armature-v2.0.img.xz from repo. Monitor progress in Flasher (#/flash).');
        } else {
          setNotice(`Executed ${act.label}.`);
        }
        await load();
      }
    } finally {
      setBusyAction('');
    }
  };

  const summary = data?.summary || { overall_status: 'idle', failed_stages: 0, warning_stages: 0, error_count: 0 };
  const pipelines = data?.pipelines || [];
  const errors = data?.detected_errors || [];
  const activePipe = pipelines.find((p) => p.id === selectedPipe) || pipelines[0] || null;

  return html`<div style="display:flex;flex-direction:column;gap:16px;max-width:1020px" data-eval-overall=${summary.overall_status}>
    <div class="board" style="padding:20px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
      <div>
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <h1 style="margin:0;font-size:22px;font-weight:600">Studio Eval Map & Failure Diagnosis</h1>
          ${badgeFor(summary.overall_status)}
        </div>
        <div style="font-size:13px;color:var(--fg-2);margin-top:4px">
          Mode: <strong>${data?.mode || '—'}</strong> · Failed stages: <strong>${summary.failed_stages}</strong> · Warnings: <strong>${summary.warning_stages}</strong>
        </div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button type="button" class="btn-light" data-agent-action="eval.copy_report" onClick=${() => handleAction({ id: 'eval.copy_report', label: 'Copy AI Error Report' })}>
          Copy AI Error Report
        </button>
        <button type="button" class="btn-light" data-agent-action="eval.rescan" onClick=${load} disabled=${loading}>
          ${loading ? 'Scanning…' : 'Rescan Eval Map'}
        </button>
      </div>
    </div>

    ${err ? html`<div class="board" style="padding:12px 16px;border-color:var(--estop-bg);color:var(--danger)">${err}</div>` : null}
    ${notice ? html`<div class="board" style="padding:12px 16px;border-color:var(--accent);color:var(--fg)">${notice}</div>` : null}

    ${errors.length > 0 ? html`<div style="display:flex;flex-direction:column;gap:10px">
      <h2 style="margin:0;font-size:16px;font-weight:600">Detected Failure Context (${errors.length})</h2>
      ${errors.map((e) => html`<${FailureDiagnosisCard} err=${e} onAction=${handleAction} busyAction=${busyAction} />`)}
    </div>` : html`<div class="board" style="padding:16px 20px;font-size:13px;color:var(--fg-2)">
      No active failures detected across the 8 monitored pipelines.
    </div>`}

    <div class="board" style="padding:20px;display:flex;flex-direction:column;gap:14px">
      <h2 style="margin:0;font-size:16px;font-weight:600">Process & Feature Eval Map (8 Pipelines)</h2>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px">
        ${pipelines.map((p) => {
          const selected = activePipe?.id === p.id;
          return html`<button type="button"
            data-eval-pipeline=${p.id}
            data-eval-status=${p.status}
            onClick=${() => setSelectedPipe(p.id)}
            style="text-align:left;padding:12px;border-radius:var(--radius);background:${selected ? 'var(--panel-elevated)' : 'var(--bg)'};border:1px solid ${selected ? 'var(--accent)' : 'var(--hair)'};color:var(--fg);cursor:pointer;display:flex;flex-direction:column;gap:6px">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
              <span style="font-size:13px;font-weight:600">${p.title}</span>
              ${badgeFor(p.status)}
            </div>
            <div style="font-size:11px;color:var(--fg-2)">${p.stages.length} stages · Route <code>#${p.route}</code></div>
          </button>`;
        })}
      </div>

      ${activePipe ? html`<div style="margin-top:6px;padding-top:12px;border-top:1px solid var(--hair);display:flex;flex-direction:column;gap:8px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
          <strong style="font-size:14px">${activePipe.title} — Stage Verification Chain</strong>
          <a href=${`#${activePipe.route}`} style="font-size:13px">Open Page →</a>
        </div>
        ${activePipe.stages.map((st, idx) => html`<div
          data-eval-stage=${`${activePipe.id}.${st.id}`}
          data-eval-status=${st.status}
          style="padding:10px 12px;border-radius:6px;background:var(--bg);border:1px solid ${st.status === 'failed' || st.status === 'blocked' ? 'var(--estop-bg)' : 'var(--hair)'};display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
          <div>
            <div style="font-size:13px;font-weight:600">${idx + 1}. ${st.label} ${st.status === 'failed' || st.status === 'blocked' ? html`<span style="color:var(--danger)">← FAILED HERE</span>` : null}</div>
            <div style="font-size:12px;color:var(--fg-2)">Probe: <code>${st.probe}</code> · Proof: ${st.verification}</div>
          </div>
          ${badgeFor(st.status)}
        </div>`)}
      </div>` : null}
    </div>
  </div>`;
}
