// The model library is only updated after successful confirmation on the server; installation, selection and execution are three different states..
import { html, useState, useEffect, useLayoutEffect, useRef } from './vendor/preact-htm.module.js';
import { ConfirmBox } from './confirm.js';

if (typeof document !== 'undefined' && !document.getElementById('models-css')) {
  const sheet = document.createElement('link');
  sheet.id = 'models-css';
  sheet.rel = 'stylesheet';
  sheet.href = new URL('./models.css', import.meta.url).href;
  document.head.appendChild(sheet);
}

const BUTTONS = [
  { button: 'a', label: 'A' }, { button: 'x', label: 'X' },
  { button: 'lb', label: 'LB' }, { button: 'rb', label: 'RB' },
  { button: 'dpad_down', label: 'Under the Cross' },
];
const SKILL_SLOTS = ['sitstand', 'ground_pick', 'kick_left', 'kick_right', 'roulade'];
const CAPTURE_ROLES = { south: 'a', west: 'x', lb: 'lb', rb: 'rb', dd: 'dpad_down' };
const taskLabel = (item) => item?.task_label || ({ walk: 'Walking / keep', sitstand: 'Sit down / stand up',
  ground_pick: 'Lower your head to pick up something', kick_left: 'Left kick', kick_right: 'Right kick', roulade: 'Forward roll',
  stand: 'Standing independently' }[item?.suggested_slot || item?.task]) || item?.task || 'Use to be confirmed';
const keyLabel = (button) => BUTTONS.find(b => b.button === button)?.label || button;
const itemName = (view, id) => view?.items?.find(item => item.id === id)?.name || '';
const slotName = (view, slot) => view?.slots?.find(s => s.slot === slot)?.label || slot;
const actionLabel = (view, slot) => {
  const s = view?.slots?.find(s => s.slot === slot);
  const name = itemName(view, s?.model_id);
  return name ? `${s.label} · ${name}` : s?.label || slot || 'Not bound';
};

export function modelState(item) {
  const states = item.installed ? ['Installed'] : ['File not available'];
  if (item.slots?.length) states.push('Currently selected');
  if (item.running === true) states.push('Executing');
  return states;
}

export function modelSlots(view, item) {
  // Only provide compatible uses confirmed by the server, and do not expose all uses to any model..
  const allowed = item.allowed_slots || (item.suggested_slot ? [item.suggested_slot] : []);
  return (view?.slots || []).filter(slot => allowed.includes(slot.slot));
}

export function bindingChoice(view, button, slot) {
  if (!BUTTONS.some(b => b.button === button) || !SKILL_SLOTS.includes(slot)) {
    return { valid: false, reason: 'This purpose cannot be assigned to action keys; please use the original stand and walk controls when walking..' };
  }
  const target = view?.slots?.find(s => s.slot === slot);
  if (!target?.model_id || target.error) return { valid: false, reason: 'Please select an available model for this action first.' };
  const current = view?.bindings?.find(b => b.button === button);
  const occupied = Boolean(current?.slot || current?.skill);
  const already = current?.slot === slot;
  const currentLabel = current?.slot ? actionLabel(view, current.slot) : current?.skill || 'Not bound';
  return { valid: true, already, conflict: occupied && !already,
    currentLabel, targetLabel: actionLabel(view, slot) };
}

export function operationAvailability(view) {
  const c = view?.capabilities || {};
  return { import: c.import === true, select: c.select === true,
    rename: c.rename === true, delete: c.delete === true,
    reason: c.reason || view?.error || 'The model management status has not been read yet, please refresh and try again..' };
}

export function captureKey(previous, live) {
  if (!previous || live?.state !== 'attached' || (live.last_ms != null && live.last_ms > 1500)) return null;
  const pressed = Object.keys(CAPTURE_ROLES).filter(role => live.buttons?.[role]);
  if (pressed.length !== 1 || previous[pressed[0]]) return null;
  return CAPTURE_ROLES[pressed[0]];
}

export function createModelReader(api) {
  let revision = 0;
  return {
    invalidate() { revision += 1; },
    async read() {
      const started = revision;
      try {
        const response = await api('/api/models');
        return started === revision ? response : null;
      } catch (error) {
        if (started === revision) throw error;
        return null;
      }
    },
  };
}

export function captureAllowed(view) {
  const rows = view?.bindings || [];
  const safeSkills = new Set(['', 'ground_pick', 'sit_toggle', 'kick_left', 'kick_right', 'roulade']);
  // Bypass monitoring does not intercept padd original action of; stand_test You can directly lift up when unloading force..
  return rows.length === BUTTONS.length && BUTTONS.every(({ button }) => {
    const matches = rows.filter(row => row.button === button);
    return matches.length === 1 && !matches[0].error && safeSkills.has(matches[0].skill);
  });
}

function ModelItem({ item, view, cap, busy, onOp, onConfirm, onBind }) {
  const [renaming, setRenaming] = useState(false);
  const [name, setName] = useState(item.name || '');
  const allowed = modelSlots(view, item);
  const [chosen, setChosen] = useState(allowed[0]?.slot || '');
  useEffect(() => { if (!renaming) setName(item.name || ''); }, [item.name, renaming]);
  const selectedSlot = allowed.find(s => s.slot === chosen) || allowed[0];
  const selected = (item.slots || []).map(slot => slotName(view, slot));
  const bound = (item.buttons || []).map(b => keyLabel(typeof b === 'string' ? b : b.button));
  const bindable = (item.slots || []).filter(slot => SKILL_SLOTS.includes(slot));
  const current = selectedSlot?.model_id === item.id;
  const removeReason = item.reason || (item.slots?.length ? 'It is still in use. Please switch the model or restore the built-in before deleting it..' : 'Cannot delete now.');
  return html`<article class="models-item" data-model-id=${item.id} data-model-name=${item.name} aria-label=${`Model ${item.name}`}>
    <div class="models-item-head">
      <div class="models-item-title"><h3 data-model-title>${item.name}</h3><span class="models-source">${item.source === 'builtin' ? 'Built-in default' : 'Self-import'}</span></div>
      <div class="models-tags">${modelState(item).map(state => html`<span class=${`models-tag ${state === 'Executing' ? 'running' : state === 'Currently selected' ? 'selected' : ''}`}>${state}</span>`)}</div>
    </div>
    <p class="models-purpose">Purpose: ${taskLabel(item)}</p>
    ${selected.length ? html`<p class="models-note">currently used for: ${selected.join(', ')}${bound.length ? ` · Controller key: ${bound.join(', ')}` : ''}</p>` : null}
    ${renaming ? html`<form class="models-rename" onSubmit=${async e => {
      e.preventDefault();
      if (await onOp({ op: 'rename', id: item.id, name: name.trim() }, 'Name saved')) setRenaming(false);
    }}>
      <label>Display name<input type="text" value=${name} maxLength="80" aria-label=${`Model name ${item.name}`} onInput=${e => setName(e.target.value)} disabled=${busy} /></label>
      <button class="models-btn primary" type="submit" disabled=${busy || !cap.rename || !name.trim()}>Save name</button>
      <button class="models-btn" type="button" disabled=${busy} onClick=${() => setRenaming(false)}>Cancel name change</button>
    </form>` : null}
    <div class="models-item-actions">
      ${allowed.length > 1 ? html`<label class="models-slot-choice">used in<select value=${selectedSlot?.slot} aria-label=${`Purpose ${item.name}`} onChange=${e => setChosen(e.target.value)} disabled=${busy || !cap.select}>
        ${allowed.map(s => html`<option value=${s.slot}>${s.label}</option>`)}
      </select></label>` : null}
      <button class=${`models-btn ${current ? '' : 'primary'}`} type="button" data-model-action="select" aria-label=${`use ${item.name}`}
        disabled=${busy || !cap.select || !item.installed || !selectedSlot || current}
        title=${!cap.select ? cap.reason : current ? 'This model is currently selected for this application' : !selectedSlot ? 'No compatible uses available' : `used as${selectedSlot.label}`}
        onClick=${() => onOp({ op: 'select', id: item.id, slot: selectedSlot.slot }, `Selected‘${item.name}’; Will not start action automatically`)}>${current ? 'Selected' : 'Use this model'}</button>
      <button class="models-btn" type="button" aria-label=${`Rename ${item.name}`} disabled=${busy || !cap.rename} onClick=${() => setRenaming(!renaming)}>Change name</button>
      ${bindable.length ? html`<button class="models-btn" type="button" data-model-action="bind" aria-label=${`Set button ${item.name}`} disabled=${busy || !cap.select}
        onClick=${() => onBind(bindable[0])}>Set button</button>` : null}
      ${item.source !== 'builtin' ? html`<button class="models-btn danger" type="button" data-model-action="delete" aria-label=${`Delete ${item.name}`}
        disabled=${busy || !cap.delete || !item.can_delete} title=${!item.can_delete ? removeReason : !cap.delete ? cap.reason : undefined}
        onClick=${() => onConfirm({ title: `Delete‘${item.name}’?`, lines: ['If you want to use it again after deletion, you need to re-import the model package..'],
          label: 'Confirm deletion', args: { op: 'delete', id: item.id }, success: 'Model deleted' })}>Delete</button>` : null}
    </div>
    ${item.source !== 'builtin' && !item.can_delete ? html`<p class="models-note">Cannot delete: ${removeReason}</p>` : null}
    ${!item.installed && item.reason ? html`<p class="models-error">${item.reason}</p>` : null}
    <details class="models-details"><summary>Model details</summary><dl>
      <dt>Purpose</dt><dd>${taskLabel(item)}</dd>
      <dt>File fingerprint</dt><dd>${item.sha12 || item.sha256 || 'Not provided'}</dd>
      ${item.path ? html`<dt>File location</dt><dd>${item.path}</dd>` : null}
      ${item.rounds != null ? html`<dt>Number of training rounds</dt><dd>${item.rounds}</dd>` : null}
      ${item.commit ? html`<dt>Training version</dt><dd>${item.commit}</dd>` : null}
      <dt>Logo</dt><dd>${item.id}</dd>
    </dl></details>
  </article>`;
}

function BindingRow({ binding, view, busy, cap, preset, onBind, onOp }) {
  const candidates = (view.slots || []).filter(s => SKILL_SLOTS.includes(s.slot) && s.model_id && !s.error);
  const [slot, setSlot] = useState(binding?.slot || '');
  const button = binding.button;
  useEffect(() => { setSlot(binding.slot || ''); }, [binding.slot]);
  useEffect(() => { if (preset?.slot) setSlot(preset.slot); }, [preset?.tick]);
  const choice = bindingChoice(view, button, slot);
  const current = binding.slot ? actionLabel(view, binding.slot) : binding.skill || 'Not bound';
  return html`<div class="models-binding" data-button=${button}>
    <div class="models-binding-current"><kbd>${keyLabel(button)}</kbd><span>${current}</span></div>
    <div class="models-binding-controls">
      <select value=${slot} aria-label=${`Bind action ${keyLabel(button)}`} disabled=${busy || !cap.select} onChange=${e => setSlot(e.target.value)}>
        <option value="">Select action…</option>${candidates.map(s => html`<option value=${s.slot}>${actionLabel(view, s.slot)}</option>`)}
      </select>
      <button class="models-btn" type="button" data-model-action="bind" aria-label=${`Set button ${keyLabel(button)}`} disabled=${busy || !cap.select || !choice.valid || choice.already}
        onClick=${() => onBind(button, slot)}>${choice.already ? 'Bound' : 'Binding'}</button>
      <button class="models-btn" type="button" aria-label=${`Unbind ${keyLabel(button)}`} disabled=${busy || !cap.select || !(binding.slot || binding.skill)}
        onClick=${() => onOp({ op: 'unbind', button }, `${keyLabel(button)} Binding canceled`)}>Unbind</button>
    </div>
  </div>`;
}

export function ModelsPage({ api, csrf, link, live, tune, section = 'all' }) {
  const [view, setView] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState('');
  const [message, setMessage] = useState(null);
  const [file, setFile] = useState(null);
  const [name, setName] = useState('');
  const [upload, setUpload] = useState(null);
  const [confirm, setConfirm] = useState(null);
  const [preset, setPreset] = useState(null);
  const [capture, setCapture] = useState(null);
  const [captureNote, setCaptureNote] = useState('');
  const [seconds, setSeconds] = useState(20);
  const [stableBindings, setStableBindings] = useState('');
  const mounted = useRef(true);
  const working = useRef(false);
  const refreshing = useRef(false);
  const fileInput = useRef(null);
  const request = useRef(null);
  const reader = useRef(null);
  if (!reader.current) reader.current = createModelReader(api);
  const confirmArea = useRef(null);
  const bindingsArea = useRef(null);

  const load = async (quiet = false) => {
    if (refreshing.current || working.current) return;
    refreshing.current = true;
    if (!quiet) setLoading(true);
    try {
      const r = await reader.current.read();
      if (!r) return;
      if (!r.ok || !r.data) throw new Error(r.error || (r.status === 401 ? 'Login has expired, please log in again.' : 'Unable to read model management status.'));
      if (mounted.current) { setView(r.data); setLoadError(''); }
    } catch (e) {
      if (mounted.current) setLoadError(e.name === 'AbortError' ? 'Reading model list timed out, please refresh and try again..' : e.message || 'Connection failed, please refresh and try again..');
    } finally {
      refreshing.current = false;
      if (mounted.current) setLoading(false);
    }
  };
  useEffect(() => {
    mounted.current = true;
    load();
    const timer = setInterval(() => { if (document.visibilityState !== 'hidden') load(true); }, 5000);
    return () => { mounted.current = false; clearInterval(timer); request.current?.abort(); };
  }, []);
  useEffect(() => {
    if (confirm) { confirmArea.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
  }, [confirm]);

  const captureFingerprint = JSON.stringify((view?.bindings || []).map(({ button, skill, error }) => [button, skill, error]));
  const safeCapture = captureAllowed(view);
  useEffect(() => {
    if (!safeCapture) { setStableBindings(''); return undefined; }
    // padd Reread bindings every second to allow update time for old special actions that have been written but not yet applied.
    const timer = setTimeout(() => setStableBindings(captureFingerprint), 2000);
    return () => clearTimeout(timer);
  }, [captureFingerprint, safeCapture]);
  const rawCap = { ...operationAvailability(view), capture: safeCapture && stableBindings === captureFingerprint };
  const cap = loadError ? { ...rawCap, import: false, select: false, rename: false, delete: false, reason: loadError } : rawCap;
  const busy = Boolean(pending) || Boolean(capture);
  const onOp = async (args, success) => {
    if (working.current) return false;
    setCapture(null);
    reader.current.invalidate();
    working.current = true;
    setPending('Saving and confirming…');
    setMessage(null);
    try {
      const r = await api('/api/models/op', args, 60000);
      if (!r.ok || !r.data) throw new Error(r.error || 'The operation was unsuccessful, please refresh to confirm the current status..');
      if (mounted.current) { setView(r.data); setLoadError(''); setMessage({ kind: 'ok', text: success }); }
      return true;
    } catch (e) {
      if (mounted.current) setMessage({ kind: 'bad', text: e.name === 'AbortError' ? 'The confirmation operation result timed out, please refresh to view the current status..' : e.message || 'Connection failed, please refresh to view the current status.' });
      return false;
    } finally {
      working.current = false;
      if (mounted.current) { setPending(''); setConfirm(null); }
    }
  };

  const doImport = async (e) => {
    e.preventDefault();
    if (working.current || !cap.import || !file) return;
    setMessage(null);
    if (!/\.(zip|tar\.gz|tgz)$/i.test(file.name)) {
      setMessage({ kind: 'bad', text: 'Please select ZIP or tar.gz Model package. alone ONNX The file still lacks deployment instructions, please package it first.' });
      return;
    }
    working.current = true;
    reader.current.invalidate();
    setPending('Uploading model package…');
    setUpload(0);
    try {
      const response = await new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        request.current = xhr;
        const query = new URLSearchParams({ filename: file.name });
        if (name.trim()) query.set('name', name.trim());
        xhr.open('POST', `/api/models/import?${query}`);
        xhr.withCredentials = true;
        xhr.setRequestHeader('Content-Type', 'application/octet-stream');
        xhr.setRequestHeader('X-CSRF', csrf || '');
        xhr.timeout = 180000;
        xhr.upload.onprogress = event => {
          if (!mounted.current) return;
          const percent = event.lengthComputable ? Math.round(event.loaded / event.total * 100) : null;
          setUpload(percent);
          setPending(percent === 100 ? 'Upload completed, verifying and installing…' : 'Uploading model package…');
        };
        xhr.upload.onload = () => { if (mounted.current) { setUpload(100); setPending('Upload completed, verifying and installing…'); } };
        xhr.onload = () => {
          try { resolve({ status: xhr.status, ...JSON.parse(xhr.responseText) }); }
          catch { reject(new Error('The server did not return valid results, please refresh to confirm whether to install.')); }
        };
        xhr.onerror = () => reject(new Error('The upload connection was interrupted. Please refresh to confirm whether it is installed and try again..'));
        xhr.ontimeout = () => reject(new Error('Upload or verification timed out, please refresh and confirm whether to install before trying again..'));
        xhr.onabort = () => reject(new Error('Upload canceled.'));
        xhr.send(file);
      });
      if (!response.ok || !response.data) throw new Error(response.error || 'Model not installed, please try again.');
      if (mounted.current) {
        setView(response.data); setLoadError(''); setFile(null); setName('');
        if (fileInput.current) fileInput.current.value = '';
        setMessage({ kind: 'ok', text: 'The model is installed. The current selection will be changed only after selecting ”Use this model”, and the import will not start automatically..' });
      }
    } catch (err) {
      if (mounted.current) setMessage({ kind: 'bad', text: err.message || 'Model not installed.' });
    } finally {
      working.current = false; request.current = null;
      if (mounted.current) { setPending(''); setUpload(null); }
    }
  };

  const bind = (button, slot) => {
    const choice = bindingChoice(view, button, slot);
    if (!choice.valid) { setMessage({ kind: 'bad', text: choice.reason }); return; }
    if (choice.already) return;
    if (choice.conflict) {
      setConfirm({ title: `${keyLabel(button)} Action has been bound`,
        lines: [`now: ${choice.currentLabel}`, `Change to: ${choice.targetLabel}`, 'After replacement, the original action will no longer be triggered by this key.'],
        label: 'Replace binding', args: { op: 'bind', button, slot, replace: true }, success: `${keyLabel(button)} The binding for has been updated` });
    } else onOp({ op: 'bind', button, slot }, `${keyLabel(button)} Bound‘${choice.targetLabel}’`);
  };
  const jumpBind = slot => {
    if (!cap.select || !live || !link) {
      setMessage({ kind: 'bad', text: cap.reason || 'Please connect the duck first and confirm that the force is unloaded.' });
      return;
    }
    setPreset({ slot, tick: Date.now() });
    if (section === 'library') location.hash = '#/models/bindings';
    bindingsArea.current?.scrollIntoView({ block: 'start', behavior: 'smooth' });
    if (!cap.capture) {
      setMessage({ kind: 'warn', text: safeCapture ? 'Confirming handle configuration. You can click ”Set Button” again later, or directly use the drop-down box below.' : 'There are currently special action bindings or the key configuration is incomplete. Please use the drop-down box below to assign keys..' });
      bindingsArea.current?.querySelector('select')?.focus({ preventScroll: true });
      return;
    }
    setCapture({ slot, started: Date.now() });
    setCaptureNote('Waiting for handle input...release all buttons first, then press an action button.');
    setSeconds(20);
    bindingsArea.current?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  };
  // The listener must be ready when the capture prompt is visible to avoid the first keystroke falling between drawing and normal effect between.
  useLayoutEffect(() => {
    if (!capture || !link || section === 'library') return undefined;
    let previous = null;
    let released = false;
    let done = false;
    const cancel = text => {
      if (done) return;
      done = true;
      setCapture(null);
      if (text) setMessage({ kind: 'bad', text });
    };
    const visible = () => { if (document.visibilityState !== 'visible') cancel('Key capture canceled: page goes to background.'); };
    const watch = () => {
      if (!done && document.visibilityState === 'visible' && link.status === 'open') link.cmd('pad.op', { op: 'watch' }, 3000);
    };
    // Only borrow the snapshot frequency and bypass subscription; do not take over the remote control, nor send any action keys or motion commands.
    link.setPadCapture(true);
    watch();
    const off = link.on(message => {
      if (done) return;
      if (message.t === '_status' && message.status !== 'open') { cancel('Key capture canceled: connection to duck is broken.'); return; }
      if (message.t === 'state' && (message.estop?.state !== 'confirmed' || message.robotd_ok === false)) {
        cancel('Key capture has been cancelled: please confirm that the duck has unloaded its force first.'); return;
      }
      if (message.t !== 'pad') return;
      const input = message.live;
      if (input?.state !== 'attached') {
        previous = null; released = false;
        setCaptureNote('The physical handle has not been read yet. Press the button after connecting the handle, or use the drop-down box below to cancel.');
        return;
      }
      const buttons = input.buttons || {};
      if (!released) {
        previous = { ...buttons };
        released = !Object.values(buttons).some(Boolean);
        setCaptureNote(released ? 'Press now A, X, LB, RB Or cross, pause for a moment and then release.' : 'Please release all buttons on the handle first.');
        return;
      }
      const key = captureKey(previous, input);
      previous = { ...buttons };
      if (key) {
        done = true;
        setCapture(null);
        link.setPadCapture(false);
        bind(key, capture.slot);
      }
    });
    const timer = setInterval(() => {
      const left = Math.max(0, 20 - Math.floor((Date.now() - capture.started) / 1000));
      setSeconds(left);
      if (!left) cancel('Waiting for the key has timed out. You can click ”Set Button” again, or use the drop-down box below.');
    }, 250);
    const watchTimer = setInterval(watch, 2000);
    document.addEventListener('visibilitychange', visible);
    return () => { done = true; off(); clearInterval(timer); clearInterval(watchTimer); document.removeEventListener('visibilitychange', visible); link.setPadCapture(false); };
  }, [capture?.started, section]);
  useEffect(() => {
    if (capture && (!cap.select || !cap.capture || !live)) {
      setCapture(null);
      setMessage({ kind: 'bad', text: 'Key capture has been cancelled: please stay connected and confirm that the duck is unloaded.' });
    }
  }, [cap.select, cap.capture, live]);
  useEffect(() => { if (section === 'library') setCapture(null); else if (section === 'bindings') { setFile(null); setName(''); } }, [section]);
  const items = view?.items || [];
  const groups = [['imported', 'Self-import'], ['builtin', 'Built-in default']];

  return html`<section class="models-page" aria-label="Model Management" aria-busy=${busy || loading} data-capture-ready=${cap.capture ? 'true' : 'false'}>
    <header class="models-heading"><div><h1>${section === 'bindings' ? 'Controller buttons' : 'Model library'}</h1></div>
      <button class="models-btn" type="button" aria-label="Refresh model list" disabled=${busy || loading} onClick=${() => load()}>${loading ? 'Reading…' : 'Refresh'}</button>
    </header>
    ${loadError || view?.error ? html`<div class="models-notice bad" role="alert">${loadError || view.error}</div>` : null}
    ${view && !cap.select && cap.reason !== (loadError || view.error) ? html`<div class="models-notice warn" role="status">${cap.reason}</div>` : null}
    ${message ? html`<div class=${`models-notice ${message.kind}`} role=${message.kind === 'bad' ? 'alert' : 'status'}>${message.text}</div>` : null}
    ${busy ? html`<div class="models-notice progress" role="status">${pending}${upload != null && upload < 100 ? ` ${upload}%` : ''}
      ${upload != null ? html`<progress max="100" value=${upload} aria-label="Model upload progress"></progress>` : null}</div>` : null}
    <div ref=${confirmArea}>${confirm ? html`<${ConfirmBox} lines=${[confirm.title, ...confirm.lines]} confirmLabel=${confirm.label} cancelLabel="Cancel"
      busy=${busy} onCancel=${() => setConfirm(null)} onConfirm=${() => onOp(confirm.args, confirm.success)} cls="models-confirm" />` : null}</div>

    ${section !== 'bindings' ? html`<details class="board models-panel models-import-panel"><summary>Import model</summary>
      <p class="models-note">Select on your computer ZIP or tar.gz Model package. Built-in models are retained after installation and can be restored at any time.</p>
      <form class="models-import" onSubmit=${doImport}>
        <label class="models-file-field">Model package<input ref=${fileInput} type="file" accept=".zip,.tar.gz,.tgz" aria-label="Import model package" disabled=${busy || !cap.import}
          onChange=${e => { setFile(e.target.files[0] || null); setMessage(null); }} /></label>
        <label>Display name (optional)<input type="text" value=${name} maxLength="80" placeholder="Leave blank to use package name" aria-label="Model name" disabled=${busy || !cap.import}
          onInput=${e => setName(e.target.value)} /></label>
        <button class="models-btn primary" type="submit" aria-label="Import model" disabled=${busy || !cap.import || !file}>Import model</button>
      </form>
      ${view && !cap.import ? html`<p class="models-note models-warning">Temporarily unable to import: ${view.capabilities?.import_reason || cap.reason}</p>` : null}
      <details class="models-details"><summary>What files are needed for the model package??</summary><p>Export the same deployment policy.onnx, manifest.json, deployment-contract.json Pack together; if any deployment-execution.json, Also put in. Usage and compatibility are checked when importing.</p></details>
    </details>` : null}

    ${!view && loading ? html`<div class="board models-panel models-note">Reading model library…</div>` : null}
    ${view && section !== 'bindings' ? groups.map(([source, label]) => {
      const group = items.filter(item => item.source === source);
      return html`<section class="board models-panel" aria-label=${label}>
        <div class="models-section-head"><h2>${label}</h2><span class="models-count">${group.length} Only the servo with number 0001: can completely receive this command and return the response message.</span></div>
        ${group.length ? html`<div class="models-list">${group.map(item => html`<${ModelItem} key=${item.id} item=${item} view=${view} cap=${cap} busy=${busy}
          onOp=${onOp} onConfirm=${setConfirm} onBind=${jumpBind} />`)}</div>` : html`<p class="models-note">${source === 'imported' ? 'There is no self-imported model yet. Model packages can be selected from above.' : 'The built-in model has not been read yet.'}</p>`}
      </section>`;
    }) : null}

    ${view && section !== 'bindings' ? html`<details class="board models-panel models-current-slots" aria-label="Current use" data-model-slots><summary>Current use and restore to default</summary>
      <p class="models-note">‘”Currently selected” is a model prepared for this purpose; ”Executing” is displayed only when the action is being executed. Switching models will not automatically activate the force.</p>
      <div class="models-slot-list">${(view.slots || []).map(slot => html`<div class="models-slot" data-slot=${slot.slot}>
        <div><strong>${slot.label}</strong><p class="models-note">${itemName(view, slot.model_id) || (slot.path ? 'The current model is not included in the library' : 'Not installed')}${slot.error ? html`<br /><span class="models-error">${slot.error}</span>` : null}</p>${(() => { const runtime = live && tune?.ready ? tune.models?.slots?.find(row => row.slot === slot.slot) : null; return html`<p class="models-note">Main program purpose loading: ${runtime ? runtime.loaded ? 'Read back' : 'Not loaded' : 'Waiting for valid readback'}${runtime?.active ? ' · Executing' : ''}</p>`; })()}</div>
        <button class="models-btn" type="button" data-model-action="restore" aria-label=${`Restore built-in ${slot.label}`} disabled=${busy || !cap.select || !slot.default_id || slot.is_default || slot.default_id === slot.model_id}
          title=${!cap.select ? cap.reason : !slot.default_id ? 'The default configuration for this purpose is not saved' : slot.is_default ? 'Default configuration has been used' : undefined}
          onClick=${() => setConfirm({ title: slot.default_disabled ? `Recovery‘${slot.label}’Default disabled state?` : `Recovery‘${slot.label}’Built-in model of?`,
            lines: [slot.default_disabled ? 'No model was originally loaded for this purpose. Disable this use after recovery, and the self-imported models will still remain in the library..' : 'Self-imported models will remain in the library, and the controller button assignments will maintain their current settings..'],
            label: slot.default_disabled ? 'Restore default disabled' : 'Restore built-in model', args: { op: 'restore', slot: slot.slot },
            success: `${slot.label} Restored${slot.default_disabled ? 'Default disabled state' : 'Built-in model'}` })}>${slot.default_disabled ? 'Restore default disabled' : 'Restore built-in'}</button>
      </div>`)}</div>
    </details>` : null}

    ${view && section !== 'library' ? html`<section ref=${bindingsArea} class="board models-panel models-bindings" aria-label="Controller buttons" id="models-bindings">
      <div class="models-section-head"><h2>Controller buttons</h2><button class="models-btn" type="button" aria-label="Restore default keys" disabled=${busy || !cap.select}
        onClick=${() => setConfirm({ title: 'Restore the default assignments of these five keys?', lines: ['A, X, LB, RB, The default action of the main program will be restored under the cross. The currently selected model remains unchanged.'],
          label: 'Restore default keys', args: { op: 'reset_bindings' }, success: 'Keys have been restored to default assignments' })}>Restore default keys</button></div>
      <p class="models-note">Action keys take effect with the selected model; Select The unloading button is fixed, and the remote control page is still used for standing and walking..</p>
      ${capture ? html`<div class="models-capture" role="status" aria-label="Waiting for handle button press"><strong>for‘${slotName(view, capture.slot)}’Set button · ${seconds} seconds</strong>
        <p>${captureNote}</p><button class="models-btn" type="button" aria-label="Cancel key capture" onClick=${() => setCapture(null)}>Cancel key capture</button></div>` : null}
      ${preset ? html`<p class="models-bind-hint" role="status">Selected‘${slotName(view, preset.slot)}’, Select a button below and click ”Bind’.</p>` : null}
      ${BUTTONS.map(button => html`<${BindingRow} key=${button.button} binding=${{ ...button, ...(view.bindings || []).find(b => b.button === button.button) }}
        view=${view} busy=${busy} cap=${cap} preset=${preset} onBind=${bind} onOp=${onOp} />`)}
    </section>` : null}
  </section>`;
}
