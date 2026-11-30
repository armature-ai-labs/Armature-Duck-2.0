// Live console shell: preserve the installed transport, authentication and command safety.
import {html,render,useState,useEffect,useRef,useCallback} from './vendor/preact-htm.module.js';
import {HandBackButton} from './servo.js';
import {padActivity} from './pad.js';
import {ConsoleLayout} from './console-layout.js';
import {ConsoleOverview} from './console-overview.js';
import {ConsoleDevices} from './console-devices.js';
import {ConsoleRemote,ConsoleSensing} from './console-experience.js';
import {ConsoleModels,ConsoleSettings} from './console-system.js';
import {ConsoleLogs} from './console-logs.js';
import {useStartupFlow} from './console-startup.js';
import {applyStage,loadStage} from './console-preferences.js';
import {normalizeRoute,serverRoute,routeInfo} from './console-routes.js';

class Link {
  constructor() {
    this.ws = null;
    this.seq = 0;
    this.pending = new Map();
    this.listeners = new Set();
    this.status = 'connecting';
    this.lastAt = 0;
    this.backoff = 1000;
    this._hb = null;
    this.padCapture = false;
    document.addEventListener('visibilitychange', () => this.heartbeat());
  }

  on(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }
  emit(m) { for (const fn of this.listeners) fn(m); }
  setStatus(s) { this.status = s; this.emit({ t: '_status', status: s }); }

  connect() {
    clearTimeout(this._retry);
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${location.host}/ws`);
    this.ws = ws;
    let opened = false;
    this.setStatus('connecting');
    ws.onopen = () => {
      opened = true;
      this.backoff = 1000;
      this.setStatus('open');
      this.heartbeat();
      clearInterval(this._hb);
      this._hb = setInterval(() => this.heartbeat(), 1000);
    };
    ws.onmessage = (ev) => {
      if (this.ws !== ws) return;            // The old connection has been replaced: the thing it pushed is not needed
      let m;
      try { m = JSON.parse(ev.data); } catch { return; }
      this.lastAt = performance.now();
      // In the background tab page setInterval It only runs once a minute, and there are no restrictions on receiving messages: when the heartbeat of the server comes, it will reply with one, so as not to be regarded as disconnected.
      if (m.t === 'hb') this.heartbeat();
      if (m.t === 'result' && this.pending.has(m.id)) {
        this.pending.get(m.id)(m);
        this.pending.delete(m.id);
      }
      this.emit(m);
    };
    ws.onclose = async (ev) => {
      if (this.ws !== ws) return;            // Old connection(reconnect Replaced): Do not touch the heartbeat of the new connection
      clearInterval(this._hb);
      for (const done of this.pending.values()) done({ ok: false, error: 'and Studio The connection is broken' });
      this.pending.clear();
      if (ev.code === 4401) { this.setStatus('auth'); return; }   // Login expired
      if (!opened) {
        // The handshake failed: the login may have expired (old version Studio Rejected during the handshake phase, the browser only sees 1006)
        try { if ((await api('/api/session', undefined, 2000)).status === 401) { this.setStatus('auth'); return; } } catch { /* Studio Absent */ }
        if (this.ws !== ws) return;          // While waiting, the user clicked ”Reconnect”: hand over to the new connection
      }
      this.setStatus('closed');
      this._retry = setTimeout(() => this.connect(), this.backoff);
      this.backoff = Math.min(this.backoff * 2, 8000);
    };
  }

  /** Wait and follow Studio The connection is established (when refreshing, the page comes out first and connects later: don’t send commands before connecting)) */
  whenOpen() {
    if (this.status === 'open') return Promise.resolve();
    return new Promise((resolve) => { const off = this.on((m) => { if (m.t === '_status' && m.status === 'open') { off(); resolve(); } }); });
  }

  reconnect() { this.backoff = 1000; try { this.ws && this.ws.close(); } catch { /* Already closed */ } this.connect(); }

  send(obj) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) { this.ws.send(JSON.stringify(obj)); return true; }
    return false;
  }

  // pad_visible: Is the controller part now on the screen (overview rearrangement review O1).The backend only looks at it to decide the controller snapshot 10 Hz Still 1 Hz;
  // #/pad It is now the anchor point on the overview. The address does not mean that it can be seen (slide up to return to the stage, and the address bar is still #/pad)
  heartbeat() {
    this.send({ t: 'hb', seq: ++this.seq, visible: document.visibilityState === 'visible', route: serverRoute(location.hash),
      pad_visible: padActivity.active || this.padCapture });
  }

  // Model rekey read-only bypass: request snapshot, no change padActivity, Nor does it accept web remote control.
  setPadCapture(active) { this.padCapture = Boolean(active); this.heartbeat(); }

  cmd(name, args = {}, timeoutMs = 15000) {
    const id = `c${++this.seq}`;
    return new Promise((resolve) => {
      if (!this.send({ t: 'cmd', id, name, args })) { resolve({ ok: false, error: 'and Studio The connection is broken' }); return; }
      this.pending.set(id, resolve);
      setTimeout(() => {
        if (this.pending.has(id)) { this.pending.delete(id); resolve({ ok: false, error: 'Duck did not reply (timed out)' }); }
      }, timeoutMs);
    });
  }
}

const link = new Link();
padActivity.bind(link);                  // A heartbeat will be sent immediately when the handle area is moved in and out.

let csrf = '';   // /api/session given; change type POST Bring it with you(X-CSRF), In conjunction with the backend Origin Verification
async function api(path, body, timeoutMs = 10000, signal) {
  const opt = body === undefined ? { credentials: 'same-origin' }
    : { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-CSRF': csrf }, body: JSON.stringify(body) };
  const ctl = new AbortController();
  const abort = () => ctl.abort();
  if (signal?.aborted) ctl.abort();
  signal?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(() => ctl.abort(), timeoutMs);   // Mobile phone WiFi The request may hang for dozens of seconds when there is jitter.
  let r;
  let data = {};
  try {
    r = await fetch(path, { ...opt, signal: ctl.signal });
    try { data = await r.json(); } catch (error) { if (ctl.signal.aborted) throw error; }
  } finally { clearTimeout(timer); signal?.removeEventListener('abort', abort); }
  return { status: r.status, ...data };
}


function useNow(ms = 250) {
  const [now, setNow] = useState(performance.now());
  useEffect(() => { const t = setInterval(() => setNow(performance.now()), ms); return () => clearInterval(t); }, [ms]);
  return now;
}


const TEXT_TYPES = ['text', 'password', 'search', 'email', 'number', 'tel', 'url'];
const typing = (el) => !!el && (el.isContentEditable || el.tagName === 'TEXTAREA'
  || (el.tagName === 'INPUT' && TEXT_TYPES.includes((el.type || 'text').toLowerCase())));
// Ctrl / Alt / Win + Space is a system shortcut key for switching input methods and should not be used as a force release.
const plainSpace = (e) => e.code === 'Space' && !e.ctrlKey && !e.altKey && !e.metaKey;

function EStop({ st, live, open }) {
  const [sentAt, setSentAt] = useState(0);
  const [err, setErr] = useState(null);
  const fire = useCallback(async () => {
    if (performance.now() - sentAt < 200) return;           // Hold space to auto-repeat: up to every second 5 times
    setSentAt(performance.now()); setErr(null);
    const r = await link.cmd('relax', {}, 7000);       // Backend is the worst 3 + 0.1 + 3 seconds
    if (!r.ok) setErr(r.reason || r.error || 'Not sent out');
  }, [sentAt]);

  useEffect(() => {
    const down = (e) => {
      if (!plainSpace(e) || typing(e.target)) return;
      e.preventDefault(); e.stopPropagation();
      if (!e.repeat) fire();
    };
    const up = (e) => { if (plainSpace(e) && !typing(e.target)) { e.preventDefault(); e.stopPropagation(); } };
    window.addEventListener('keydown', down, true);
    window.addEventListener('keyup', up, true);
    return () => { window.removeEventListener('keydown', down, true); window.removeEventListener('keyup', up, true); };
  }, [fire]);

  const es = st?.estop || {};
  // Confirmed that the force has been relieved. The previous sentence ”was not sent out.” / ”Timeout” is obsolete.
  useEffect(() => { if (es.state === 'confirmed') setErr(null); }, [es.state]);
  const click = (e) => { e.currentTarget.blur(); fire(); };
  const note = (text) => (text ? html`<span class="why" role=${err ? 'alert' : undefined}>${text}</span>` : null);
  const fallback = st?.mode === 'commissioning' ? 'Can only turn off the power' : 'Use handle − Or turn off the power';
  if (!open) {
    // Follow Studio The connection is broken: even if I press it, I can’t send it.
    return html`<span class="estop-wrap">${note(fallback)}
      <button class="estop unavailable" disabled>Relieve force · Not available</button></span>`;
  }
  if (st?.servo_orphan) {
    // Last time Studio The servo session was open when exiting and was not taken over this time (review D1): robotd Not here, the bus is not taken over, and it cannot be sent out even if you click here - take it to the servo page to take over.
    // (The servo page will take over the bus as soon as it enters, and after taking over, it will unload and take the bus). The space is still sent, and the backend returns ”Go to the servo page to take over first.”’
    return html`<span class="estop-wrap">${note(err || 'There may still be servos left.')}
      <button class="estop unavailable" onClick=${(e) => { e.currentTarget.blur(); location.hash = '#/devices/servos'; }}
        title="Last time Studio The servo session was open when exiting, but it was not taken over this time: Go to the servo page to take over the bus before you can unload the force on the bus.">Relieve force · First go to the servo page to take over</button></span>`;
  }
  if (es.state === 'unavailable') {
    return html`<span class="estop-wrap">${note(err || es.why || fallback)}
      <button class="estop unavailable" onClick=${click}>Relieve force · Not necessarily effective</button></span>`;
  }
  if (live && es.state === 'confirmed') {
    return html`<span class="estop-wrap">${note(err)}
      <button class="estop done" onClick=${click} title=${es.why}>Global relief · Discharged</button></span>`;
  }
  // Data is old(!live)Also give the red button: press it and it will still be sent, Studio The power unloading line over there might be good.
  return html`<span class="estop-wrap">${note(err || (!live ? 'The status is unknown, you can still press' : ''))}
    <button class="estop" onClick=${click} title="Let 15 All servos are unloaded. The duck will soften, hold on.">
      ${es.state === 'pending' ? 'Relieving force…' : 'Global relief'}<span class="kbd">Space</span></button></span>`;
}


function ServoBar({ st, onServos }) {
  const ss = st?.servo_session;
  if (ss) {
    if (onServos) return null;
    const unk = ss.unknown ? ` · ${ss.unknown} Torque cannot be read (may also be maintaining)` : '';
    return html`<div class="banner warn servo-bar" role="status">
      <b>Steering gear in progress · ${ss.holding ?? '?'} Keep it${unk} · The main program is stopped (handle, remote control, standing and walking cannot be used))</b>
      <span class="sb-acts"><a href="#/devices/servos">Return to servo page</a><${HandBackButton} link=${link} /></span>
      <span class="more sb-more">${ss.restored ? 'Studio Restarted and continued the last session..' : ''}Emergency stop using the top red button or space (handle Select It doesn’t work at this time); don’t start it manually robotd, First click ”Return the main program”’</span>
      ${st.servo_marker_error ? html`<span class="more sb-more">${st.servo_marker_error}</span>` : null}</div>`;
  }
  // The main program was manually started during the session (review D9): When it gets up, it releases all the servos and still follows Studio Grab the serial port; Studio The bus has been turned off (the servo has not been written)
  if (st?.servo_conflict_s != null) {
    return html`<div class="banner bad servo-bar" role="alert"><b>The main program is started manually: it will release all the servos and follow Studio Grab the serial port</b>
      <span class="more sb-more">Studio The servo bus has been turned off (the servo has not been written). Don’t do it by hand next time robotd: First click ”Return the main program” on the page’</span></div>`;
  }
  // Last time Studio The servo session was open when exiting and was not taken over this time (review D1)
  if (st?.servo_orphan) {
    return html`<div class="banner bad servo-bar" role="alert"><b>The servo may still be retained when you exited last time. You can unload the servo after going to the servo page to take over.</b>
      ${onServos ? null : html`<a href="#/devices/servos">Go to the servo page to take over</a>`}
      <span class="more sb-more">Studio Did not take over when restarting${st.servo_orphan.why ? `(${st.servo_orphan.why})` : ''}; Turn off the power if urgent</span></div>`;
  }
  // Returned, the main program is not connected yet: prompt until the main program is connected (clear it after the backend is connected, and no longer 10 Minutes disappear on their own: review D12)
  if (st?.servo_handback_s != null) {
    if (st.servo_giveback_error) {
      return html`<div class="banner bad servo-bar" role="alert"><b>Returned, but the main program did not start up</b>
        <span class="more sb-more">${st.servo_giveback_error}${st.servo_giveback_hint ? `: ${st.servo_giveback_hint}` : ''}</span></div>`;
    }
    return html`<div class="banner warn servo-bar" role="status"><b>returned.</b>
      ${st.servo_helper ? html`<span class="more">Starting up the main program…</span>`
        : html`<span class="more">This item will be closed after the main program is connected. It was never connected (the main program was stopped manually) and it just got up on the duck.: <code>sudo systemctl start robotd</code></span>`}
      ${st.servo_handback_note ? html`<span class="more sb-more">${st.servo_handback_note}</span>` : null}</div>`;
  }
  return null;
}


export const leaveGuards = {};
function useRoute() {
  const get = () => normalizeRoute(location.hash);
  const [r, setR] = useState(get());
  const cur = useRef(r);
  useEffect(() => {
    const f = () => {
      const next = get();
      const guard = leaveGuards[cur.current];
      if (next !== cur.current && guard && !guard()) { history.replaceState(null, '', '#' + cur.current); return; }
      cur.current = next;
      // First synchronize the calculation of ”whether in the controller area” (review O1): Release and release everything the moment you switch to another page. drive off, Redraw without waiting, without waiting IntersectionObserver
      padActivity.setRoute(next);
      setR(next);
      link.heartbeat();                   // Tell me immediately Studio Page changed (returned / Take over without waiting for the next heartbeat)
    };
    window.addEventListener('hashchange', f);
    return () => window.removeEventListener('hashchange', f);
  }, []);
  return r;
}

// Where to scroll when changing pages or clicking navigation: #/pad Roll to the handle(scroll-margin-top Remove the top bar of the ceiling) and return everything else to the top

const PAD_HEAVY = ['skills','actions','combos','sounds'];
function Main({duck}) {
  const route=useRoute(), info=routeInfo(route);
  const [st,setSt]=useState(null),[sv,setSv]=useState(null),[imu,setImu]=useState(null),[tune,setTune]=useState(null),[pd,setPd]=useState(null);
  const [stAt,setStAt]=useState(0),[imuAt,setImuAt]=useState(0),[status,setStatus]=useState(link.status);
  const imuContext=useRef(null), now=useNow(250);
  useEffect(()=>{
    const off=link.on(m=>{
      if(m.t==='_status'){setStatus(m.status);if(m.status!=='open'){setImu(null);setImuAt(0);}}
      else if(m.t==='state'){
        const context=JSON.stringify([m.mode,m.build,m.imu?.source,m.imu?.configured_imu_profile,m.posture==='starting',m.imu?.context_current,m.imu?.generation]);
        if(imuContext.current!==null&&imuContext.current!==context){setImu(null);setImuAt(0);}
        imuContext.current=context;
        setSt(prev=>m.onboarding_same&&prev?{...m,onboarding:prev.onboarding}:m);setStAt(performance.now());
      } else if(m.t==='servo')setSv(m);
      else if(m.t==='imu'){setImu(m);setImuAt(performance.now());}
      else if(m.t==='tune')setTune(m);
      else if(m.t==='pad')setPd(prev=>{
        if(!m.lists_same||!prev?.motion)return m;
        const keep=Object.fromEntries(PAD_HEAVY.filter(key=>key in prev.motion).map(key=>[key,prev.motion[key]]));
        return {...m,motion:{...m.motion,...keep}};
      });
    });
    link.connect();return off;
  },[]);
  useEffect(()=>{window.scrollTo(0,0);},[route]);
  const age=st?(now-stAt)+(st.robotd_age_ms||0):Infinity;
  const live=status==='open'&&age<3000&&st?.robotd_ok!==false;
  const startup=useStartupFlow({st,sv,imu,tune,pad:pd,live,open:status==='open',link});
  if(status==='auth'){location.reload();return null;}
  let page=null;
  if(info.page==='devices')page=html`<${ConsoleDevices} section=${info.section} sv=${sv} st=${st} imu=${imu&&st?.imu?.diagnostic?{...imu,diagnostic:st.imu.diagnostic}:imu} link=${link} live=${live} age=${age} diagnosticElapsed=${now-(st?.imu?.diagnostic?stAt:imuAt)} pd=${pd} leaveGuards=${leaveGuards}/>`;
  else if(info.page==='remote')page=html`<${ConsoleRemote} section=${info.section} st=${st} pad=${pd} link=${link} api=${api} live=${live}/>`;
  else if(info.page==='sensing')page=html`<${ConsoleSensing} section=${info.section} st=${st} pad=${pd} link=${link} api=${api} live=${live} open=${status==='open'}/>`;
  else if(info.page==='models')page=html`<${ConsoleModels} section=${info.section} api=${api} csrf=${csrf} link=${link} live=${live} tune=${tune}/>`;
  else if(info.page==='settings')page=html`<${ConsoleSettings} section=${info.section} api=${api} csrf=${csrf} link=${link} st=${st} tune=${tune}/>`;
  else if(info.page==='logs')page=html`<${ConsoleLogs} api=${api} link=${link}/>`;
  document.title=`${info.title} · ${duck?.label||'Smart Duck'}`;
  return html`<${ConsoleLayout} route=${route} duck=${duck} st=${st} live=${live} open=${status==='open'} emergency=${html`<${EStop} st=${st} live=${live} open=${status==='open'}/>`}>
    <${ServoBar} st=${st} onServos=${route==='/devices/servos'||route==='/overview'}/>
    <div hidden=${info.page!=='overview'}><${ConsoleOverview} st=${st} pad=${pd} tune=${tune} live=${live} guide=${startup.card}/></div>
    ${startup.context(route)}${page}${startup.dialogs}
  <//>`;
}

function Login({ onDone, duck, noPassword }) {
  const [pw, setPw] = useState('');
  const [remember, setRemember] = useState(true);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setErr(null);
    let r;
    try { r = await api('/api/login', { password: pw, remember }); } catch { r = { error: 'Unable to connect to the duck, check the network and try again' }; }
    setBusy(false);
    if (r.ok) onDone(); else setErr(r.error || 'Login failed');
  };
  return html`<form class="login board" onSubmit=${submit} autocomplete="on">
    <h1>${duck?.label || 'Microduck Studio'}</h1>
    <input type="text" name="username" autocomplete="username" value="admin" hidden readOnly />
    <label>Administrator password
      <input type="password" name="password" autocomplete="current-password" value=${pw} onInput=${(e) => setPw(e.target.value)} required autoFocus />
    </label>
    <label class="row"><input type="checkbox" checked=${remember} onChange=${(e) => setRemember(e.target.checked)} /> Remember me(30 days)</label>
    ${noPassword ? html`<div class="err">The administrator password has not been set yet. run on duck: <code>python3 -I run.py set-password</code></div>` : null}
    ${err ? html`<div class="err" role="alert">${err}</div>` : null}
    <button type="submit" disabled=${busy || !pw}>Login</button>
  </form>`;
}

function App() {
  const [sess, setSess] = useState(undefined);
  const [noPw, setNoPw] = useState(false);
  const [down, setDown] = useState(false);
  const load = () => api('/api/session')
    .then((r) => { setDown(false); csrf = r.csrf || ''; setNoPw(r.has_password === false); setSess(r.status === 200 ? r : null); })
    .catch(() => { setDown(true); setTimeout(load, 2000); });   // Studio Restarting: 2 Ask again in seconds
  useEffect(() => { applyStage(loadStage()); load(); }, []);
  if (sess === undefined) {
    return down ? html`<div class="login board"><h1>Microduck Studio</h1><p>Can’t connect to the duck Studio, Retrying…</p></div>` : null;
  }
  if (!sess) return html`<${Login} onDone=${load} duck=${null} noPassword=${noPw} />`;
  return html`<${Main} duck=${sess.duck} />`;
}

render(html`<${App} />`, document.getElementById('app'));
