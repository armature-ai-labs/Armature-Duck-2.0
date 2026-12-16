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

export function EvalMapPage({ api, onNavigate, onAskAgent }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);
  const [selectedPipe, setSelectedPipe] = useState('flash');
  const [selectedNode, setSelectedNode] = useState('rt_loop');
  const [loopResult, setLoopResult] = useState(null);
  const [loopBusy, setLoopBusy] = useState('');
  const [confirmActive, setConfirmActive] = useState(false);
  const [pulseId, setPulseId] = useState('');
  const [probeBusy, setProbeBusy] = useState(false);
  const [probeResult, setProbeResult] = useState(null);
  const [unjamId, setUnjamId] = useState('23');
  const [confirmUnjam, setConfirmUnjam] = useState(false);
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
        const badNode = (r.data?.control_graph?.nodes || []).find((n) => n.status === 'failed' || n.status === 'warn');
        if (badNode) setSelectedNode(badNode.id);
      }
    } catch {
      setErr('Failed querying Eval Map endpoint');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const runLoopTest = async (mode) => {
    setErr(null);
    setNotice('');
    setLoopBusy(mode);
    try {
      const payload = mode === 'active'
        ? { mode: 'active', confirm_active: true, ...(pulseId.trim() ? { pulse_id: Number(pulseId.trim()) } : {}) }
        : { mode: 'passive' };
      const r = await api('/api/eval-map/loop-test', payload, 60000);
      if (!r.ok) {
        setErr(r.error || `Loop test (${mode}) failed`);
      } else {
        setLoopResult(r.data);
        setConfirmActive(false);
        setNotice(`${mode === 'active' ? 'Active' : 'Passive'} Hardware Loop Test finished (${r.data?.status}, ${r.data?.duration_ms} ms).`);
        await load();
      }
    } catch {
      setErr(`Failed running ${mode} hardware loop test`);
    } finally {
      setLoopBusy('');
    }
  };

  const runServoProbe = async (mode, extra = {}) => {
    setErr(null);
    setNotice('');
    setProbeBusy(true);
    try {
      const r = await api('/api/eval-map/servo-probe', { mode, ...extra }, 60000);
      if (!r.ok) {
        setErr(r.error || `Servo probe (${mode}) failed`);
      } else {
        setProbeResult(r);
        setConfirmUnjam(false);
        const cnt = (r.data?.faults || r.data?.audit?.faults || []).length;
        setNotice(`Servo probe (${mode}) complete: ${cnt} fault(s) reported.`);
        await load();
      }
    } catch {
      setErr(`Failed running servo probe (${mode})`);
    } finally {
      setProbeBusy(false);
    }
  };

  const runHardenServos = async (ids = null) => {
    setErr(null);
    setNotice('');
    setProbeBusy(true);
    try {
      const r = await api('/api/eval-map/harden-servos', ids ? { ids } : {}, 60000);
      if (!r.ok) {
        setErr(r.error || 'Harden Servo Protection failed');
      } else {
        setNotice(`Hardened EEPROM protection (unload=${r.unload}, overload_torque<=${r.overload_torque}): updated ${(r.ok || []).length || 0} servo(s), already safe ${(r.skipped || []).length || 0}.`);
        await load();
      }
    } catch {
      setErr('Failed running Harden Servo Protection');
    } finally {
      setProbeBusy(false);
    }
  };

  const handleAction = async (act) => {
    setNotice('');
    if (act.id === 'eval.harden_servos') {
      await runHardenServos();
      return;
    }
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
      const endpoint = act.id.startsWith('eval.fix_') ? '/api/eval-map/remediate' : '/api/agent/act';
      const body = act.id.startsWith('eval.fix_') ? { action: act.id } : { action: act.id, params: {} };
      const res = await api(endpoint, body);
      if (!res.ok) setErr(res.error || `Action ${act.id} failed`);
      else {
        if (act.id === 'robot.tweak_handoff') {
          setNotice('Opened Terminal.app to sync Studio, run phone-tls, and restart microduck-studio. Monitor progress in Flasher (#/flash).');
        } else if (act.id === 'flash.rebuild') {
          setNotice('Started rebuilding microduck-armature-v2.0.img.xz from repo. Monitor progress in Flasher (#/flash).');
        } else {
          setNotice(res.message || `Executed ${act.label}.`);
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
  const graphNodes = data?.control_graph?.nodes || [];
  const graphEdges = data?.control_graph?.edges || [];
  const parity = data?.config_parity || {};
  const evidenceMap = data?.actuator_evidence_map || null;
  const evidenceSummary = evidenceMap?.summary || {};
  const evidenceItems = (evidenceMap?.items || []).filter((it) => it.status !== 'ok' || (it.causes || []).length > 0);
  const activeNode = graphNodes.find((n) => n.id === selectedNode) || graphNodes[0] || null;
  const activePipe = pipelines.find((p) => p.id === selectedPipe) || pipelines[0] || null;

  return html`<div style="display:flex;flex-direction:column;gap:16px;max-width:1020px" data-eval-overall=${summary.overall_status} data-armature-id="eval.graph.overall" data-armature-role="telemetry" data-armature-value=${summary.overall_status}>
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
        ${onAskAgent ? html`<button type="button" class="btn-light" data-armature-id="eval.ask_agent"
          onClick=${() => onAskAgent('Analyze current Eval Map, Control Graph, and Evidence Map blockers and tell me the next safe action.')}>
          Ask Studio Agent
        </button>` : null}
        <button type="button" class="btn-light" data-agent-action="eval.rescan" data-armature-id="eval.rescan" onClick=${load} disabled=${loading}>
          ${loading ? 'Scanning…' : 'Rescan Eval Map'}
        </button>
      </div>
    </div>

    ${graphNodes.length > 0 ? html`<div class="board" style="padding:20px;display:flex;flex-direction:column;gap:14px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
        <div>
          <h2 style="margin:0;font-size:16px;font-weight:600">Closed-Loop Control System Map (${data?.control_graph?.profile_name || 'Robot'})</h2>
          <div style="font-size:12px;color:var(--fg-2);margin-top:2px"
            data-armature-id="eval.parity"
            data-armature-role="telemetry"
            data-armature-value=${parity.ok === false ? `drifted:${(parity.drifts || []).map((d) => d.kind).join(',')}` : 'aligned'}>
            Config & Systemd Parity: <strong>${parity.ok === false ? `${(parity.drifts || []).length} drift(s)` : 'Aligned'}</strong>
            ${parity?.toml?.port ? html` · TOML port: <code>${parity.toml.port}</code>` : null}
            ${parity?.systemd?.effective_port ? html` · systemd CLI: <code>${parity.systemd.effective_port}</code>` : null}
          </div>
        </div>
        ${badgeFor(parity.ok === false ? 'failed' : 'ok')}
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px">
        ${graphNodes.map((n) => {
          const sel = activeNode?.id === n.id;
          return html`<button type="button"
            data-armature-id=${`eval.graph.${n.id}`}
            data-armature-role="telemetry"
            data-armature-value=${`${n.status}:${n.summary}`}
            onClick=${() => setSelectedNode(n.id)}
            style="text-align:left;padding:12px;border-radius:var(--radius);background:${sel ? 'var(--panel-elevated)' : 'var(--bg)'};border:1px solid ${sel ? 'var(--accent)' : 'var(--hair)'};color:var(--fg);cursor:pointer;display:flex;flex-direction:column;gap:6px">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:6px">
              <span style="font-size:12px;font-weight:600">${n.title}</span>
              ${badgeFor(n.status)}
            </div>
            <div style="font-size:11px;color:var(--fg-2)">${n.summary}</div>
          </button>`;
        })}
      </div>
      ${activeNode ? html`<div style="padding:12px;border-radius:6px;background:var(--bg);border:1px solid var(--hair);display:flex;flex-direction:column;gap:8px;font-size:12px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
          <strong>${activeNode.title} — Live Control Telemetry</strong>
          <a href=${`#${activeNode.route}`}>Open ${activeNode.route} →</a>
        </div>
        <div style="display:flex;gap:12px;flex-wrap:wrap;color:var(--fg-2)">
          ${Object.entries(activeNode.metrics || {})
            .filter(([k]) => !['servos', 'faults', 'incidents', 'errors_by_id'].includes(k))
            .map(([k, v]) => html`<span><code>${k}</code>: <strong>${Array.isArray(v) ? (v.join(', ') || 'none') : String(v ?? '—')}</strong></span>`)}
        </div>
        ${activeNode.id === 'actuators' ? html`<div style="margin-top:4px;padding-top:8px;border-top:1px solid var(--hair);display:flex;flex-direction:column;gap:8px"
          data-armature-id="eval.actuators.faults"
          data-armature-role="telemetry"
          data-armature-value=${(activeNode.metrics?.faults || []).map((f) => `#${f.id}:${f.code}`).join(',') || 'clean'}>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
            <strong>15-Joint Health Matrix (${(activeNode.metrics?.faults || []).length} fault(s))</strong>
            <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
              <button type="button" class="btn-light" data-armature-id="eval.servo.audit" disabled=${probeBusy} onClick=${() => runServoProbe('audit')}>
                ${probeBusy ? 'Auditing…' : 'Audit Servo Registers (Safe)'}
              </button>
              ${!confirmUnjam ? html`<button type="button" class="btn-dark" data-armature-id="eval.servo.unjam" disabled=${probeBusy} onClick=${() => setConfirmUnjam(true)}>
                Unjam & 15% Nudge…
              </button>` : html`<span style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                <input type="number" min="10" max="34" value=${unjamId} onInput=${(e) => setUnjamId(e.target.value)} style="width:72px;height:30px;padding:0 6px" />
                <button type="button" class="btn-dark" data-armature-id="eval.servo.unjam_confirm" disabled=${probeBusy}
                  onClick=${() => runServoProbe('unjam', { servo_id: Number(unjamId), allow_nudge: true, confirm_probe: true })}>
                  ${probeBusy ? 'Probing…' : 'Confirm Reboot + 15% Nudge'}
                </button>
                <button type="button" class="btn-light" disabled=${probeBusy} onClick=${() => setConfirmUnjam(false)}>Cancel</button>
              </span>`}
            </div>
          </div>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:6px">
            ${(probeResult?.data?.rows || probeResult?.data?.audit?.rows || activeNode.metrics?.servos || []).map((s) => html`<div
              style="padding:7px 9px;border-radius:6px;background:var(--panel);border:1px solid ${s.status === 'failed' ? 'var(--estop-bg)' : (s.status === 'warn' ? 'var(--accent)' : 'var(--hair)')};display:flex;flex-direction:column;gap:3px;font-size:11px">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:6px">
                <strong>#${s.id} ${s.joint}</strong>
                ${badgeFor(s.status)}
              </div>
              <div style="color:var(--fg-2)">
                raw=<code>${s.raw ?? '—'}</code> (${s.deg_from_zero ?? '—'}°) · ${s.volt ?? '—'}V · ${s.temp ?? '—'}°C · cur=${s.current_ma ?? '—'}mA · cal=${String(s.calibrated ?? '—')}
              </div>
              ${s.status_text ? html`<div style="color:var(--danger)">Alarm reg65: <code>${s.status_text}</code></div>` : null}
              ${(s.faults || []).map((f) => html`<div style="color:${f.severity === 'error' ? 'var(--danger)' : 'var(--accent)'}">${f.code}: ${f.summary}</div>`)}
            </div>`)}
          </div>
          ${probeResult?.data?.nudge ? html`<div style="padding:8px;border-radius:6px;background:var(--panel);border:1px solid var(--accent);font-size:12px">
            Nudge Verdict (#${probeResult.data.nudge.id} ${probeResult.data.nudge.joint}): <strong>${probeResult.data.nudge.verdict}</strong>
            · delta=${probeResult.data.nudge.delta_ticks} ticks · max_cur=${probeResult.data.nudge.max_current_ma} mA · cap=${probeResult.data.nudge.torque_cap}/1000
          </div>` : null}
        </div>` : null}
        <div style="font-size:11px;color:var(--fg-2);border-top:1px solid var(--hair);padding-top:6px">
          Signal Links: ${graphEdges.filter((e) => e.from === activeNode.id || e.to === activeNode.id).map((e) => `${e.from} -> ${e.to} (${e.signal})`).join(' · ')}
        </div>
      </div>` : null}
    </div>` : null}

    ${evidenceMap ? html`<div class="board" style="padding:20px;display:flex;flex-direction:column;gap:12px"
      data-armature-id="eval.evidence_map"
      data-armature-role="telemetry"
      data-armature-value=${evidenceMap.status || 'ok'}>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
        <div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <h2 style="margin:0;font-size:16px;font-weight:600">Servo Failure Evidence Map & Protection Audit</h2>
            ${badgeFor(evidenceMap.status)}
          </div>
          <div style="font-size:12px;color:var(--fg-2);margin-top:3px">
            Unprotected <code>unload=4</code>: <strong>${(evidenceSummary.unprotected_unload_ids || []).length}</strong>
            · Offset near ±2047: <strong>${(evidenceSummary.offset_saturation_ids || []).length}</strong>
            · TOML mismatch: <strong>${(evidenceSummary.calib_commit_mismatch_ids || []).length}</strong>
            · Faulted/Seized: <strong>${(evidenceSummary.seized_or_faulted_ids || []).length}</strong>
          </div>
        </div>
        <button type="button" class="btn-dark" data-armature-id="eval.evidence.harden_btn" disabled=${probeBusy} onClick=${() => runHardenServos()}>
          ${probeBusy ? 'Hardening…' : 'Harden Servo Protection (unload=44)'}
        </button>
      </div>
      ${evidenceItems.length === 0 ? html`<div style="font-size:12px;color:var(--fg-2)">All servos have protected EEPROM defaults and consistent calibration state.</div>` : html`<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:10px">
        ${evidenceItems.map((it) => html`<div style="padding:10px 12px;border-radius:6px;background:var(--bg);border:1px solid ${it.status === 'failed' ? 'var(--estop-bg)' : 'var(--accent)'};display:flex;flex-direction:column;gap:6px;font-size:12px">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px">
            <strong>#${it.id} ${it.joint}</strong>
            ${badgeFor(it.status)}
          </div>
          <div style="font-size:11px;color:var(--fg-2)">
            <code>unload=${it.unload ?? '—'}</code> · <code>ov_tq=${it.overload_torque ?? '—'}</code> · <code>offset=${it.offset ?? '—'}</code> · <code>raw=${it.raw ?? '—'}</code> (${it.deg_from_zero ?? '—'}°)
          </div>
          <div style="display:flex;gap:4px;flex-wrap:wrap">
            ${(it.causes || []).map((c) => html`<span class=${`eval-chip ${it.status === 'failed' ? 'bad' : 'warn'}`} title=${c}>${c}</span>`)}
          </div>
          <ul style="margin:0;padding-left:16px;font-size:11px;color:var(--fg-2)">
            ${(it.evidence || []).slice(0, 4).map((ev) => html`<li>${ev}</li>`)}
          </ul>
          <div style="font-size:11px;color:var(--fg)"><strong>Next:</strong> ${it.recommended_action}</div>
        </div>`)}
      </div>`}
    </div>` : null}

    <div class="board" style="padding:20px;display:flex;flex-direction:column;gap:12px">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
        <div>
          <h2 style="margin:0;font-size:16px;font-weight:600">Zero-Conflict Hardware Loop Test</h2>
          <div style="font-size:12px;color:var(--fg-2)">Passive reads robotd IPC + systemd/TOML parity without stopping control. Active briefly pauses robotd for 0–253 scan, RTT timing & optional pulse.</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <button type="button" class="btn-light" data-armature-id="eval.loop_test.passive" disabled=${!!loopBusy} onClick=${() => runLoopTest('passive')}>
            ${loopBusy === 'passive' ? 'Running Passive…' : 'Run Passive Loop Test'}
          </button>
          ${!confirmActive ? html`<button type="button" class="btn-dark" data-armature-id="eval.loop_test.active" disabled=${!!loopBusy} onClick=${() => setConfirmActive(true)}>
            Active Bus & Servo Test…
          </button>` : html`<span style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
            <input type="number" min="1" max="253" placeholder="Pulse ID (opt)" value=${pulseId} onInput=${(e) => setPulseId(e.target.value)} style="width:110px;height:32px;padding:0 8px" />
            <button type="button" class="btn-dark" data-armature-id="eval.loop_test.active_confirm" disabled=${!!loopBusy} onClick=${() => runLoopTest('active')}>
              ${loopBusy === 'active' ? 'Testing Bus…' : 'Confirm Pause & Test'}
            </button>
            <button type="button" class="btn-light" disabled=${!!loopBusy} onClick=${() => setConfirmActive(false)}>Cancel</button>
          </span>`}
        </div>
      </div>
      ${loopResult ? html`<div style="display:flex;flex-direction:column;gap:6px" data-armature-id="eval.loop_test.result" data-armature-role="telemetry" data-armature-value=${`${loopResult.mode}:${loopResult.status}`}>
        <div style="font-size:12px;color:var(--fg-2)">Mode: <strong>${loopResult.mode}</strong> · Overall: ${badgeFor(loopResult.status)} · Duration: <strong>${loopResult.duration_ms} ms</strong></div>
        ${(loopResult.checks || []).map((c) => html`<div style="padding:8px 10px;border-radius:6px;background:var(--bg);border:1px solid var(--hair);display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px">
          <div><strong>[${c.layer}] ${c.label}</strong> — <span style="color:var(--fg-2)">${c.summary} (${c.duration_ms} ms)</span></div>
          ${badgeFor(c.status)}
        </div>`)}
      </div>` : null}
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
