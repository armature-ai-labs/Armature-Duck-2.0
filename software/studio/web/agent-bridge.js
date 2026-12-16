// Browser-use / Antigravity / Computer-use Agent Bridge for Armature Studio.

export async function copyErrorReport(api, fmt = 'markdown') {
  const url = `/api/agent/report?format=${encodeURIComponent(fmt)}&route=${encodeURIComponent((location.hash || '#/').slice(1) || '/')}`;
  const res = await fetch(url, { credentials: 'same-origin' });
  const text = await res.text();
  let output = text;
  if (fmt !== 'markdown') {
    try {
      const parsed = JSON.parse(text);
      output = JSON.stringify(parsed.data || parsed, null, 2);
    } catch { /* keep raw */ }
  }
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(output);
  }
  return output;
}

export function installAgentBridge(api) {
  const bridge = {
    version: 'armature-agent-bridge/2',
    getRoute() {
      const h = location.hash || '#/';
      return h.startsWith('#') ? h.slice(1) : h;
    },
    navigate(route) {
      const clean = route.startsWith('#') ? route : `#${route.startsWith('/') ? route : `/${route}`}`;
      location.hash = clean;
      return clean;
    },
    listActions() {
      return [
        'eval.rescan',
        'flash.refresh',
        'flash.terminal_handoff',
        'flash.rebuild',
        'flash.imu.probe',
        'flash.sync_robot',
        'robot.tweak_handoff',
        'robot.ping',
        'agent.run',
      ];
    },
    describeDom(opts = { compact: true }) {
      return window.__ARMATURE_DOM__?.describe(opts) || { ok: false, error: 'Semantic DOM not initialized' };
    },
    actDom(id, value) {
      return window.__ARMATURE_DOM__?.act(id, value) || { ok: false, error: 'Semantic DOM not initialized' };
    },
    async getProfile() {
      const r = await api('/api/system/profile');
      return r.ok ? r.data : r;
    },
    async getVersionManifest() {
      const r = await api('/api/system/version');
      return r.ok ? r.data : r;
    },
    async runOperator(goal, opts = {}) {
      return api('/api/agent/run', { goal, use_browser: opts.use_browser ?? true, playbook: opts.playbook, harness: opts.harness || 'bridge' }, 45000);
    },
    async askOperator(message, opts = {}) {
      return api('/api/agent/ask', { message, session_id: opts.session_id, context_route: opts.route || this.getRoute(), playbook: opts.playbook, harness: opts.harness || 'bridge' }, 45000);
    },
    async getPipelineStatus() {
      const r = await api(`/api/agent/pipeline?route=${encodeURIComponent(this.getRoute())}`);
      return r.ok ? r.data : r;
    },
    async getContextBundle() {
      const r = await api(`/api/agent/context?route=${encodeURIComponent(this.getRoute())}`);
      return r.ok ? r.data : r;
    },
    async getEvalMap() {
      const route = encodeURIComponent(this.getRoute());
      const r = await api(`/api/eval-map?route=${route}`);
      return r.ok ? r.data : r;
    },
    async getErrorReport(format = 'markdown') {
      const route = encodeURIComponent(this.getRoute());
      const fmt = format === 'json' ? 'json' : 'markdown';
      const r = await fetch(`/api/agent/report?format=${fmt}&route=${route}`, { credentials: 'same-origin' });
      const text = await r.text();
      if (fmt === 'json') {
        try { return JSON.parse(text); } catch { return { ok: false, raw: text }; }
      }
      return text;
    },
    async act(action, params = {}) {
      return api('/api/agent/act', { action, params });
    },
  };
  window.__ARMATURE_AGENT__ = bridge;
  return bridge;
}
