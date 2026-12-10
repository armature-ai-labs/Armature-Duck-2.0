import { html, useState, useEffect } from './vendor/preact-htm.module.js';
import { TwoStep } from './confirm.js';

export function PasswordSettings({ hasPassword, api, onSaved }) {
  const [pw, setPw] = useState('');
  const [again, setAgain] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [err, setErr] = useState(null);
  const submit = async (e) => {
    e.preventDefault();
    setErr(null); setMsg(null);
    if (pw.length < 6) { setErr('Password is at least 6 Bit'); return; }
    if (pw !== again) { setErr('Two inputs are different'); return; }
    setBusy(true);
    let r;
    try { r = await api('/api/password', { action: 'set', password: pw, confirm: again }); }
    catch { r = { error: 'Unable to connect to the duck, check the network and try again' }; }
    setBusy(false);
    if (!r.ok) { setErr(r.status === 401 ? 'Login expired, refresh the page and log in again' : (r.error || 'Not changed to')); return; }
    setPw(''); setAgain(''); onSaved?.(); setMsg('The login password has been saved, and this browser is still logged in..');
  };
  const clear = async () => {
    setErr(null); setMsg(null);
    let r;
    try { r = await api('/api/password', { action: 'clear' }); }
    catch { r = { error: 'Unable to connect to the duck, check the network and try again' }; }
    if (!r.ok) { setErr(r.status === 401 ? 'Login expired, refresh the page and log in again' : (r.error || 'Not cleared')); return; }
    location.reload();
  };
  if (hasPassword == null) {
    return html`<div class="board password-settings" style="padding:16px 20px">
      <div style="font-size:15px;font-weight:600">Login password</div>
      <div style="font-size:13px;color:var(--text-2)">Reading login status…</div></div>`;
  }
  return html`<form class="board password-settings" style="padding:16px 20px;display:flex;flex-direction:column;gap:10px"
    onSubmit=${submit}>
    <div style="font-size:15px;font-weight:600">${hasPassword ? 'Login password' : 'Set a login password'}</div>
    <div style="font-size:13px;line-height:1.6;color:var(--text-2)">
      Everyone knows the hotspot password; after setting the login password, people who connect to the hotspot must log in first before they can control the duck. at least 6 Bit.
      ${hasPassword ? 'After modification, the login on other browsers will be invalid, but the login on this one will remain.' : ''}
    </div>
    <label style="display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--text-2)">
      ${hasPassword ? 'New password' : 'Password'}
      <input type="password" name="password" autocomplete="new-password" value=${pw} required minLength="6"
        onInput=${(e) => setPw(e.target.value)} style="height:40px;padding:0 10px;border:1px solid var(--line);border-radius:8px" />
    </label>
    <label style="display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--text-2)">
      Lose again
      <input type="password" name="confirm" autocomplete="new-password" value=${again} required minLength="6"
        onInput=${(e) => setAgain(e.target.value)} style="height:40px;padding:0 10px;border:1px solid var(--line);border-radius:8px" />
    </label>
    ${err ? html`<div role="alert" style="font-size:13px;color:var(--danger)">${err}</div>` : null}
    ${msg ? html`<div style="font-size:13px;color:var(--text-2)">${msg}</div>` : null}
    <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center">
      <button type="submit" disabled=${busy || !pw || !again}
        style="height:40px;padding:0 18px;border:0;border-radius:999px;background:var(--blue);color:#FFF;font-weight:600">
        ${busy ? 'Saving…' : (hasPassword ? 'Change login password' : 'Set login password')}</button>
      ${hasPassword ? html`<${TwoStep} label="Clear login password" ask="Really clear it?" onConfirm=${clear} />` : null}
    </div>
  </form>`;
}

// ‘More page SSH switch (user 10-21: ‘Something went wrong with them SSH Fix it yourself, no need to re-burn the card”). When the image leaves the factory, it only recognizes keys and does not carry anyone else’s keys.,
// There is no default password either: set a password here before opening it. You must first set a web login password (the backend also blocks).
export function SshSettings({ hasPassword, api }) {
  const [ssh, setSsh] = useState(null);
  const [loadErr, setLoadErr] = useState(null);
  const [pw, setPw] = useState('');
  const [again, setAgain] = useState('');
  const [key, setKey] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [err, setErr] = useState(null);
  const load = async () => {
    let r;
    try { r = await api('/api/ssh', { action: 'status' }, 15000); } catch { r = { error: 'Can’t connect to the duck' }; }
    if (r.ok) { setSsh(r.ssh); setLoadErr(null); } else setLoadErr(r.error || 'Cannot read SSH Status of');
  };
  useEffect(() => { load(); }, []);
  const on = ssh?.password_login === true;
  const keys = ssh?.key_list || [];
  const cmd = `ssh ${ssh?.user || 'radxa'}@${location.hostname}`;
  const call = async (body, okText) => {
    setErr(null); setMsg(null); setBusy(true);
    let r;
    try { r = await api('/api/ssh', body, 60000); } catch { r = { error: 'Unable to connect to the duck, check the network and try again' }; }
    setBusy(false);
    if (!r.ok) { setErr(r.status === 401 ? 'Login expired, refresh the page and log in again' : (r.error || 'Failed')); return null; }
    if (r.ssh) setSsh(r.ssh);
    setMsg(typeof okText === 'function' ? okText(r) : okText);
    return r;
  };
  const submitPw = async (e) => {
    e.preventDefault();
    setErr(null); setMsg(null);
    if (pw.length < 8) { setErr('SSH Password is at least 8 Bit'); return; }
    if (pw !== again) { setErr('Two inputs are different'); return; }
    const r = await call({ action: 'on', password: pw, confirm: again },
      on ? 'SSH Password changed.' : 'SSH Password login is turned on: run the above line on your computer and enter the password you just set..');
    if (r) { setPw(''); setAgain(''); }
  };
  const submitKey = async (e) => {
    e.preventDefault();
    const r = await call({ action: 'add_key', key },
      (x) => (x.added ? 'The key is registered: use this computer to run the above line without entering the password..' : 'This key has already been registered.'));
    if (r) setKey('');
  };
  const removeKey = (fp) => call({ action: 'remove_key', fp }, 'This key has been deleted.');
  const off = () => call({ action: 'off' }, 'SSH Password login is turned off, only keys are recognized.');
  const copy = async () => { try { await navigator.clipboard.writeText(cmd); setMsg('The login command has been copied.'); } catch { setMsg('Copy is not available, please select the login command above to copy.'); } };
  const input = 'height:40px;padding:0 10px;border:1px solid var(--line);border-radius:8px';
  const small = 'font-size:13px;line-height:1.6;color:var(--text-2)';
  const blue = 'height:40px;padding:0 18px;border:0;border-radius:999px;background:var(--blue);color:#FFF;font-weight:600';
  const pwState = ssh == null ? null : ssh.password_login === true ? 'Password login is on'
    : ssh.password_login === false ? 'Only recognize keys (password login is closed))' : 'Password login is turned on or not and cannot be read.';
  return html`<div class="board ssh-settings" style="padding:16px 20px;display:flex;flex-direction:column;gap:10px">
    <div style="font-size:15px;font-weight:600">SSH Remote login</div>
    <details class="console-help"><summary>SSH Instructions for use</summary><div style=${small}>
      Use the computer terminal to log in to Duck: change programs, read logs, and change files without reburning the card. The factory only recognizes the key, not the password, and there is no default password.;
      Choose one of two methods: decide one yourself SSH Open the password, or register the public key of your computer.</div></details>
    <div class="ssh-now" style="font-size:14px">now: ${ssh == null ? (loadErr || 'Reading…')
      : html`<b>${pwState}</b>, ${keys.length ? `Registered ${keys.length} key` : 'Not a single key registered'}${ssh.ssh_active === false ? '; ssh The service is not running' : ''}`}</div>
    ${on || keys.length ? html`<div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center">
      <code class="num ssh-cmd" style="padding:6px 10px;background:#F2F2F7;border-radius:8px">${cmd}</code>
      <button type="button" onClick=${copy} style="height:34px;padding:0 14px;border:0;border-radius:999px;background:#E5E5EA">Copy</button></div>
      <div style=${small}>Windows Open PowerShell, Mac Open the terminal and run the above line; the first time you will be asked yes/no, lose yes.</div>` : null}
    ${!hasPassword ? html`<div class="ssh-need-web-pw" role="note" style="font-size:13px;color:var(--warn, #B25000)">
      First set the web page login password before you can open it. SSH, Register key: Otherwise, anyone connected to the hotspot can open this webpage and easily SSH Open.</div>` : null}
    ${loadErr ? html`<button type="button" class="btn" onClick=${load}>Reread SSH Status</button>` : null}
    ${err ? html`<div role="alert" style="font-size:13px;color:var(--danger)">${err}</div>` : null}
    ${msg ? html`<div class="ssh-msg" style="font-size:13px;color:var(--text-2)">${msg}</div>` : null}

    <form class="ssh-pw" onSubmit=${submitPw} style="display:flex;flex-direction:column;gap:10px;padding-top:8px;border-top:1px solid var(--line)">
      <div style="font-size:14px;font-weight:600">Method 1: Log in with password</div>
      <div style=${small}>At least 8 Bit, cannot be microduck.This password is also a duck sudo Password used.</div>
      ${hasPassword ? html`
      <label style="display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--text-2)">
        ${on ? 'new SSH Password' : 'SSH Password'}
        <input type="password" name="ssh-password" autocomplete="new-password" value=${pw} minLength="8" maxLength="64"
          onInput=${(e) => setPw(e.target.value)} style=${input} /></label>
      <label style="display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--text-2)">
        Lose again
        <input type="password" name="ssh-confirm" autocomplete="new-password" value=${again} minLength="8" maxLength="64"
          onInput=${(e) => setAgain(e.target.value)} style=${input} /></label>` : null}
      <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center">
        <button type="submit" class="ssh-on" disabled=${busy || !hasPassword || ssh == null || !pw || !again} style=${blue}>
          ${busy ? 'Setting up…' : (on ? 'Change SSH Password' : 'Open SSH Password login')}</button>
        ${on ? html`<${TwoStep} label="Turn off SSH Password login" ask="Really turned off?" onConfirm=${off} />` : null}
      </div>
    </form>

    <form class="ssh-key" onSubmit=${submitKey} style="display:flex;flex-direction:column;gap:10px;padding-top:8px;border-top:1px solid var(--line)">
      <div style="font-size:14px;font-weight:600">Method 2: Register the key (no password required, more secure)</div>
      <details class="console-help"><summary>How to generate and register a public key</summary><div style=${small}>
        If you don’t have the key yet: Windows in PowerShell running in <code>ssh-keygen -t ed25519</code>, Enter all the way;
        Run again <code>type $env:USERPROFILE\\.ssh\\id_ed25519.pub</code>(Mac: <code>cat ~/.ssh/id_ed25519.pub</code>),
        Paste the entire typed line below..<b>Paste only .pub That</b>, The other is the private key, don’t give it to anyone.</div></details>
      ${keys.length ? html`<ul class="ssh-keys" style="margin:0;padding:0;list-style:none;display:flex;flex-direction:column;gap:6px">
        ${keys.map((k) => html`<li key=${k.fp} style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:13px">
          <span>${k.comment || '(No comment)'}</span><code class="num" style="color:var(--text-2)">${k.type} ${k.fp.slice(0, 19)}…</code>
          ${hasPassword ? html`<${TwoStep} label="Delete" ask="Really delete this one?" onConfirm=${() => removeKey(k.fp)} />` : null}</li>`)}
      </ul>` : null}
      ${hasPassword ? html`<textarea name="ssh-key" rows="3" value=${key} onInput=${(e) => setKey(e.target.value)}
        placeholder="ssh-ed25519 AAAA… Your computer name" style="padding:8px 10px;border:1px solid var(--line);border-radius:8px;font:13px/1.5 ui-monospace,monospace;resize:vertical"></textarea>` : null}
      <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center">
        <button type="submit" class="ssh-addkey" disabled=${busy || !hasPassword || !key.trim()} style=${blue}>Register this key</button>
      </div>
    </form>
  </div>`;
}


export function AccountSettings({ api, st }) {
  const [hasPassword, setHasPassword] = useState(st?.auth?.has_password);
  const [logoutError, setLogoutError] = useState('');
  useEffect(() => { setHasPassword(st?.auth?.has_password); }, [st?.auth?.has_password]);
  const logout = async () => {
    setLogoutError('');
    try {
      const result = await api('/api/logout', {});
      if (!result.ok) { setLogoutError(result.error || 'Exit not completed, please try again.'); return; }
      location.reload();
    } catch { setLogoutError('The connection was interrupted and the exit result was not confirmed..'); }
  };
  return html`<div class="console-settings-stack console-account">
    <${PasswordSettings} api=${api} hasPassword=${hasPassword} onSaved=${() => setHasPassword(true)} />
    <${SshSettings} api=${api} hasPassword=${hasPassword} />
    <section class="board console-session"><h2>Manage session</h2><button class="btn" onClick=${logout}>Log out</button>
      ${logoutError ? html`<p role="alert">${logoutError}</p>` : null}</section>
  </div>`;
}
