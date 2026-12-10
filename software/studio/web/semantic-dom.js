// Pure Semantic DOM serializer & actor for Armature Studio (browser + node --test compatible).

function fnv1a(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i += 1) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0).toString(16).padStart(8, '0');
}

function isHiddenNode(el) {
  if (!el) return true;
  if (el.hidden === true || el.getAttribute?.('hidden') !== null && el.getAttribute?.('hidden') !== undefined) return true;
  if (el.getAttribute?.('aria-hidden') === 'true') return true;
  const disp = el.style?.display;
  if (disp === 'none') return true;
  return false;
}

function isVisibleTree(el, stopAt) {
  let cur = el;
  while (cur && cur !== stopAt) {
    if (isHiddenNode(cur)) return false;
    cur = cur.parentElement || null;
  }
  return true;
}

function cleanText(raw, maxLen = 140) {
  return String(raw || '').replace(/\s+/g, ' ').trim().slice(0, maxLen);
}

export function describeSemanticDom(root, opts = {}) {
  const compact = opts.compact !== false;
  const expandSelects = opts.expandSelects === true;
  const route = opts.route || (typeof location !== 'undefined' ? (location.hash || '#/').replace(/^#/, '') || '/' : '/');
  if (!root || !root.querySelectorAll) {
    return { version: 'armature-dom/1', route, alerts: [], telemetry: [], controls: [], hash: '00000000' };
  }

  const alerts = [];
  const telemetry = [];
  const controls = [];
  const seenIds = new Set();

  const allNodes = Array.from(root.querySelectorAll('[data-armature-id], [role="alert"], .banner'));
  for (const el of allNodes) {
    if (!isVisibleTree(el, root)) continue;
    const role = el.getAttribute?.('data-armature-role') || el.getAttribute?.('role') || '';
    const aid = el.getAttribute?.('data-armature-id') || '';
    const state = el.getAttribute?.('data-armature-state') || (el.disabled ? 'disabled' : 'ready');

    if (role === 'alert' || el.classList?.contains?.('banner')) {
      const txt = cleanText(el.textContent, 200);
      if (txt) alerts.push({ id: aid || undefined, severity: el.classList?.contains?.('bad') ? 'error' : 'warn', text: txt });
      if (!aid) continue;
    }

    if (!aid || seenIds.has(aid)) continue;
    seenIds.add(aid);

    if (role === 'telemetry' || role === 'telemetry-table') {
      telemetry.push({
        id: aid,
        state,
        value: el.getAttribute?.('data-armature-value') || cleanText(el.textContent, 160),
      });
      continue;
    }

    const tag = (el.tagName || '').toUpperCase();
    const label = cleanText(
      el.getAttribute?.('aria-label') || el.getAttribute?.('title') || (tag === 'SELECT' ? aid : el.textContent),
      80,
    );
    const entry = {
      id: aid,
      role: role || tag.toLowerCase() || 'control',
      label,
      state,
      disabled: Boolean(el.disabled),
    };
    const action = el.getAttribute?.('data-armature-action');
    if (action) entry.action = action;

    if (tag === 'SELECT') {
      const options = Array.from(el.options || el.querySelectorAll?.('option') || []);
      entry.value = el.value ?? '';
      entry.optionCount = options.length;
      if (!compact || expandSelects || options.length <= 20) {
        entry.options = options.map((o) => ({ value: o.value, label: cleanText(o.textContent, 60) }));
      } else {
        entry.optionsSummary = `${options.length} options (first: ${options[0]?.value}, last: ${options[options.length - 1]?.value})`;
      }
    } else if (tag === 'INPUT' || tag === 'TEXTAREA') {
      entry.value = el.type === 'checkbox' ? Boolean(el.checked) : (el.type === 'password' ? '[REDACTED]' : String(el.value ?? ''));
    } else {
      const dv = el.getAttribute?.('data-armature-value');
      if (dv !== null && dv !== undefined) entry.value = dv;
    }
    controls.push(entry);
  }

  const payload = { version: 'armature-dom/1', route, alerts, telemetry, controls };
  const hash = fnv1a(JSON.stringify(payload));
  if (opts.since_hash && opts.since_hash === hash) {
    return { version: 'armature-dom/1', route, unchanged: true, hash };
  }
  return { ...payload, hash };
}

export function actOnSemanticDom(root, armatureId, value) {
  if (!root || !root.querySelector) return { ok: false, error: 'Missing DOM root' };
  const esc = (typeof CSS !== 'undefined' && CSS.escape) ? CSS.escape(armatureId) : String(armatureId).replace(/"/g, '\\"');
  const el = root.querySelector(`[data-armature-id="${esc}"]`);
  if (!el || !isVisibleTree(el, root)) {
    return { ok: false, error: `Control '${armatureId}' is not visible on current route` };
  }
  if (el.disabled) {
    return { ok: false, error: `Control '${armatureId}' is currently disabled` };
  }
  const tag = (el.tagName || '').toUpperCase();
  if (tag === 'SELECT') {
    el.value = String(value ?? '');
    el.dispatchEvent?.(new Event('change', { bubbles: true }));
    return { ok: true, id: armatureId, value: el.value };
  }
  if (tag === 'INPUT' || tag === 'TEXTAREA') {
    if (el.type === 'checkbox') {
      el.checked = value === undefined ? !el.checked : Boolean(value === true || value === 'true' || value === '1');
      el.dispatchEvent?.(new Event('change', { bubbles: true }));
      return { ok: true, id: armatureId, value: el.checked };
    }
    el.value = String(value ?? '');
    el.dispatchEvent?.(new Event('input', { bubbles: true }));
    el.dispatchEvent?.(new Event('change', { bubbles: true }));
    return { ok: true, id: armatureId, value: el.value };
  }
  el.click?.();
  return { ok: true, id: armatureId, clicked: true };
}

export function installSemanticDom(link) {
  let lastHash = '';
  let lastPushAt = 0;

  const apiObj = {
    version: 'armature-dom/1',
    describe(opts = {}) {
      return describeSemanticDom(document.body, opts);
    },
    act(id, value) {
      const res = actOnSemanticDom(document.body, id, value);
      if (res.ok) setTimeout(() => pushSnapshot(true), 80);
      return res;
    },
    navigate(route) {
      const clean = route.startsWith('#') ? route : `#${route.startsWith('/') ? route : `/${route}`}`;
      location.hash = clean;
      setTimeout(() => pushSnapshot(true), 80);
      return { ok: true, route: clean.slice(1) };
    },
  };

  function pushSnapshot(force = false) {
    if (!link || link.status !== 'open') return;
    const now = performance.now();
    if (!force && now - lastPushAt < 1000) return;
    const snap = apiObj.describe({ compact: true });
    if (!force && snap.hash === lastHash) return;
    lastHash = snap.hash;
    lastPushAt = now;
    link.send({ t: 'dom.snapshot', dom: snap });
  }

  if (typeof window !== 'undefined') {
    window.__ARMATURE_DOM__ = apiObj;
    window.addEventListener('hashchange', () => setTimeout(() => pushSnapshot(true), 120));
  }

  if (link?.on) {
    link.on((m) => {
      if (m.t === '_status' && m.status === 'open') setTimeout(() => pushSnapshot(true), 200);
      if (m.t === 'agent.dom.exec' && m.req_id) {
        let out;
        if (m.op === 'navigate') out = apiObj.navigate(String(m.args?.route || '/'));
        else if (m.op === 'describe') out = { ok: true, dom: apiObj.describe(m.args || { compact: true }) };
        else if (m.op === 'act') out = actOnSemanticDom(document.body, String(m.args?.id || ''), m.args?.value);
        else out = { ok: false, error: `Unknown dom.exec op: ${m.op}` };
        link.send({ t: 'agent.dom.result', req_id: m.req_id, ...out });
      }
    });
  }
  return apiObj;
}
