import {html, useEffect, useRef, useState} from './vendor/preact-htm.module.js';
import {Icon} from './console-icons.js';
import {PAGES, SEARCH, normalizeRoute, routeInfo} from './console-routes.js';

const GROUPS = [['Daily use',['overview','remote','sensing']],['Equipment and Systems',['devices','models','logs','settings']]];
const num = (value, suffix='', digits=null) => Number.isFinite(value) ? `${digits===null?value:value.toFixed(digits)}${suffix}` : '—';

function Search({close}) {
  const [query,setQuery] = useState('');
  const ref = useRef(null);
  useEffect(()=>{ref.current.showModal();},[]);
  const results = SEARCH.filter(([,label])=>label.toLowerCase().includes(query.toLowerCase()));
  return html`<dialog ref=${ref} class="console-search" onClose=${close}>
    <div class="console-search-head"><h2>Search page and functions</h2><button class="console-icon-button" aria-label="Close search" onClick=${close}>×</button></div>
    <input type="search" autoFocus value=${query} placeholder="Enter page or function name" aria-label="Search page and functions" onInput=${e=>setQuery(e.target.value)} />
    <div class="console-search-results">${results.length ? results.map(([path,label])=>html`<a href=${'#'+normalizeRoute(path)} onClick=${close}>${label}<${Icon} name="chevron" size=${14}/></a>`) : html`<p>No matching function</p>`}</div>
  </dialog>`;
}

export function ConsoleLayout({route, duck, st, live, open, emergency, children}) {
  const info = routeInfo(route), [menu,setMenu] = useState(false), [search,setSearch] = useState(false);
  useEffect(()=>{setMenu(false);},[route]);
  useEffect(()=>{
    const key = e=>{if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();setSearch(v=>!v);}if(e.key==='Escape')setMenu(false);};
    window.addEventListener('keydown',key);return ()=>window.removeEventListener('keydown',key);
  },[]);
  const mode = st?.servo_session ? 'Equipment maintenance' : ({motion:'Sport mode',commissioning:'Calibration mode',read_only:'Read-only mode'}[st?.mode] || 'Waiting for readback');
  return html`<div class=${'console-frame'+(menu?' console-menu-open':'')}>
    ${menu ? html`<button class="console-scrim" aria-label="Close menu" onClick=${()=>setMenu(false)} />` : null}
    <aside class="console-sidebar"><a href="#/overview" class="console-brand"><svg viewBox="0 0 34 44" fill="none" aria-hidden="true"><path d="M16 24c-3-8-3-15 2-16 6-2 9 6 5 11 0 2 2 3 5 4 7 6 1 14-9 14C5 38 1 30 8 26l8-2Z" stroke="currentColor" stroke-width="2.3"/><circle cx="21" cy="12" r="1" fill="currentColor"/></svg><span><b>Smart Duck</b><small>SMART DUCK</small></span></a>
      <div class="console-device"><${Icon} name="device" size=${14}/><span>${duck?.label||'Connect device'}</span><i class=${open?'online':''}/></div>
      <nav aria-label="Main navigation">${GROUPS.map(([label,pages])=>html`<div class="console-nav-group"><p>${label}</p>${pages.map(page=>html`<a href=${'#'+normalizeRoute('/'+page)} aria-current=${info.page===page?'page':undefined}><${Icon} name=${PAGES[page][2]} size=${17}/>${PAGES[page][0]}</a>`)}</div>`)}</nav>
      <a class="console-account" href="#/settings/account"><span>Me</span><div>Device account<small>Local device</small></div></a>
    </aside>
    <div class="console-workspace"><header class="console-toolbar"><div class="console-breadcrumb"><button class="console-icon-button" aria-label="Expand or collapse menu" onClick=${()=>setMenu(v=>!v)}><${Icon} name="menu" size=${19}/></button><span>Intelligent duck space</span><span>/</span><b>${info.title}</b></div><div class="console-tools"><button class="console-search-trigger" aria-label="Open function search" onClick=${()=>setSearch(true)}><${Icon} name="search" size=${14}/><span>Search page and functions</span><kbd>⌘ K</kbd></button>${emergency}</div></header>
      <main class="console-main"><div class="console-page-heading"><h1>${info.title}</h1><p>${info.description}</p></div>${children}</main>
    </div>
    <nav class="console-mobile-nav" aria-label="Commonly used navigation on mobile phones">${[['overview','home','Overview'],['remote','remote','Remote control'],['devices','device','Equipment']].map(([page,icon,label])=>html`<a href=${'#'+normalizeRoute('/'+page)} aria-current=${info.page===page?'page':undefined}><${Icon} name=${icon} size=${20}/>${label}</a>`)}<button onClick=${()=>setMenu(v=>!v)}><${Icon} name="menu" size=${20}/>More</button></nav>
    <footer class="console-statusbar" aria-label="Device status"><span><${Icon} name="power" size=${12}/>Power <b>${!open||!live?'Unknown':st?.estop?.state==='confirmed'?'Discharged':live?({holding:'keep',policy:'keep',walking:'keep',homing:'Shanglizhong',limp:'Discharged'}[st?.posture]||'To be confirmed'):'Unknown'}</b></span><span><${Icon} name="device" size=${12}/>servo <b>${live?`${st?.servos?.online??'—'}/${st?.servos?.total??'—'}`:'—'}</b></span><span><${Icon} name="imu" size=${12}/>IMU <b>${live?({ok:'normal',unverified:'To be verified',frozen:'Freeze',missing:'Not connected'}[st?.imu?.status]||'—'):'—'}</b></span><span class="console-optional"><${Icon} name="activity" size=${12}/>Collection <b>${live?num(st?.loop?.hz,' Hz',1):'—'}</b></span><span class="console-optional"><${Icon} name="thermometer" size=${12}/>Temperature <b>${live?num(st?.cpu?.c,'°C'):'—'}</b></span><a href="#/settings/battery"><${Icon} name="battery" size=${12}/>${live?num(st?.battery?.pct,'%'):'—'}</a><span class="console-status-end">${mode}</span></footer>
    ${search?html`<${Search} close=${()=>setSearch(false)}/>`:null}
  </div>`;
}
