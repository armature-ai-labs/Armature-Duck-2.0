import { html, useEffect, useState } from './vendor/preact-htm.module.js';

export function PipelineRail({ api, st, sv, copilotOpen, onToggleCopilot, onAskAgent }) {
  const [pipe, setPipe] = useState(null);

  const load = async () => {
    try {
      const route = (typeof location !== 'undefined' ? (location.hash || '#/').replace(/^#/, '') : '/') || '/';
      const r = await api(`/api/agent/pipeline?route=${encodeURIComponent(route)}`);
      if (r.ok && r.data) setPipe(r.data);
    } catch { /* ignore transient offline errors */ }
  };

  useEffect(() => { load(); }, [st?.mode, st?.posture, sv?.state]);

  const stages = pipe?.stages || [];
  const volts = st?.battery?.volts;
  const online = st?.servos?.online ?? sv?.online;
  const total = st?.servos?.total ?? sv?.total ?? 15;
  const overall = pipe?.overall_status || 'idle';
  const topBlocker = (pipe?.blockers || [])[0] || null;
  const pendingN = pipe?.pending_confirmations_count || 0;

  return html`<aside class="pipe-rail" aria-label="Studio Engineering Pipeline"
    data-armature-id="global.pipeline.rail"
    data-armature-role="telemetry"
    data-armature-value=${`${overall}:${pipe?.current_stage_id || 'idle'}:blockers=${(pipe?.blockers || []).length}`}>
    <div class="pipe-steps">
      ${stages.length ? stages.map((s) => html`<a
        key=${s.id}
        href=${`#${s.route}`}
        class=${`pipe-step ${s.status || 'idle'}${pipe?.current_stage_id === s.id ? ' active' : ''}`}
        data-armature-id=${`global.pipeline.${s.id}`}
        data-armature-role="telemetry"
        data-armature-value=${`${s.status}:${s.summary}`}
        title=${`${s.title}: ${s.summary}`}>
        <span>${s.short}</span>
      </a>`) : html`<span style="color:var(--fg-2)">Pipeline scanning…</span>`}
    </div>
    <div class="pipe-meta">
      <span class="num" data-armature-id="global.telemetry.bus" data-armature-role="telemetry" data-armature-value=${`${volts ?? '?'}V,${online ?? '?'}/${total}`}>
        ${typeof volts === 'number' ? `${volts.toFixed(1)}V` : '—V'} · ${online ?? '—'}/${total}
      </span>
      ${topBlocker ? html`<button type="button" class="eval-chip ${topBlocker.severity === 'error' ? 'bad' : 'warn'}"
        style="cursor:pointer"
        data-armature-id="global.pipeline.blocker"
        title=${topBlocker.summary}
        onClick=${() => onAskAgent?.(`Diagnose blocker ${topBlocker.code} at ${topBlocker.stage_title}: ${topBlocker.summary}`)}>
        ${topBlocker.code} · Diagnose
      </button>` : null}
      <button type="button" class=${copilotOpen ? 'btn-dark' : 'btn-light'} style="height:26px;padding:0 10px;font-size:11px"
        data-armature-id="global.copilot.toggle"
        onClick=${onToggleCopilot}>
        ${copilotOpen ? 'Close Co-Pilot' : `Co-Pilot${pendingN ? ` (${pendingN})` : ''}`}
      </button>
    </div>
  </aside>`;
}
