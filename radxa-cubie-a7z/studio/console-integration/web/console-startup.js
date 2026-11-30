import {html,useState,useEffect,useRef} from './vendor/preact-htm.module.js';
import {HandBackButton} from './servo.js';
import {Icon} from './console-icons.js';
import {hardwareProblem,startupStep,startupToken} from './startup-state.js';

const PREF = 'studio.console.control';
const readChoice = ()=>{try{return localStorage.getItem(PREF)==='pad'?'pad':'web';}catch{return 'web';}};
function CommitDialog({st,link,close}) {
  const ref=useRef(null), running=useRef(false);
  const [preview,setPreview]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[supported,setSupported]=useState(false);
  useEffect(()=>{
    let alive=true;ref.current.showModal();
    link.cmd('calib.op',{op:'preview'},20000).then(r=>{if(alive){if(r.ok)setPreview(r.data);else setError(r.reason||r.error||'Unable to read calibration preview');}});
    return ()=>{alive=false;};
  },[link]);
  const commit=async()=>{
    if(running.current||!supported||!st?.commit?.ready)return;
    running.current=true;setBusy(true);setError('');
    try{const r=await link.cmd('calib.op',{op:'commit'},20000);if(!r.ok)setError(r.reason||r.error||'Submission not started');else close();}
    finally{running.current=false;setBusy(false);}
  };
  return html`<dialog ref=${ref} class="console-commit-modal" onCancel=${e=>{if(busy)e.preventDefault();}} onClose=${close}>
    <h2>Preview calibration submission</h2>
    ${(st?.commit?.items||[]).map(item=>html`<div class="console-commit-check"><b>${item.ok?'✓':'×'} ${item.label}</b><span>${item.text}</span></div>`)}
    ${preview?html`<details><summary>Calibration file and joint direction</summary><pre>${preview.toml||JSON.stringify(preview.joints||[],null,2)}</pre></details>`:!error?html`<p>Reading calibration preview…</p>`:null}
    <label><input type="checkbox" checked=${supported} onChange=${e=>setSupported(e.target.checked)} disabled=${busy}/> The fuselage has been stabilized, allowing force relief and restarting the main program</label>
    ${error?html`<p class="console-commit-error" role="alert">${error}</p>`:null}
    <div class="console-commit-actions"><button class="btn-light" disabled=${busy} onClick=${close}>Cancel</button><button class="console-btn" disabled=${busy||!supported||!preview||!st?.commit?.ready} onClick=${commit}>${busy?'Submitting…':'Write and restart'}</button></div>
  </dialog>`;
}

/** Only backend snapshots and command readbacks advance this guide; it never edits calibration on entry. */
export function useStartupFlow({st,sv,imu,tune,pad,live,open,link}) {
  const [choice,setChoice]=useState(readChoice),[checked,setChecked]=useState(false),[error,setError]=useState(''),[stopToken,setStopToken]=useState(null),[stand,setStand]=useState(null),[commitOpen,setCommitOpen]=useState(false);
  const token=startupToken(st);
  useEffect(()=>{
    if(!live||st?.servo_session){setStand(null);setStopToken(null);return;}
    // Posture is normalized by the backend from confirmed torque and the HOME guard.
    if(['holding','policy'].includes(st?.posture)&&st?.estop?.state==='ready')setStand(token);
    if(stand===token&&st?.posture==='limp'&&st?.estop?.state==='confirmed'){
      setStopToken(token);setStand(null);
    }
  },[live,st?.servo_session,st?.posture,st?.estop?.state,token,stand]);
  useEffect(()=>{const show=()=>setCommitOpen(true);window.addEventListener('console:commit',show);return()=>window.removeEventListener('console:commit',show);},[]);
  const step=startupStep({st,sv,imu,tune,live,open,checked,choice,stopVerified:stopToken===token,standObserved:stand===token});
  const act=()=>{
    setError('');
    if(step.action==='reconnect')link.reconnect();
    else if(step.action==='check'){const problem=hardwareProblem(st,live);setError(problem);setChecked(!problem);}
    else if(step.action==='commit')setCommitOpen(true);
    else if(step.route)location.hash='#'+step.route;
  };
  const control=(scope)=>step.index===5?html`<div class="console-start-choice" role="group" aria-label="Start control mode for the first time">${[['web','Web remote control'],['pad','Solid handle (optional))']].map(([value,label])=>html`<label><input type="radio" name=${"console-start-control-"+scope} value=${value} checked=${choice===value} onChange=${()=>{setChoice(value);setStand(null);setStopToken(null);try{localStorage.setItem(PREF,value);}catch{}}}/>${label}</label>`)}</div>`:null;
  const button=()=>step.action==='handoff'?html`<${HandBackButton} link=${link}/>`:html`<button class="console-btn" disabled=${step.disabled||!open&&step.action!=='reconnect'} onClick=${act}>${step.label}<${Icon} name="arrow" size=${14}/></button>`;
  const card=html`<section class="board console-start-card" aria-label="First start"><div class="console-start-icon"><${Icon} name=${step.id==='complete'?'check':'compass'} size=${23}/></div><div class="console-start-copy"><div class="console-start-caption"><span>First start</span><span>${step.id==='complete'?'Completed':`${step.index+1} / 7`}</span></div><h2>${step.title}</h2><p>${error||step.detail}</p>${control("card")}</div>${button()}</section>`;
  const context=route=>{
    if(route==='/overview'||step.id==='complete')return null;
    const own=step.route===route||step.id==='commit'&&route==='/devices/imu'||step.action==='handoff';
    return html`<aside class="console-start-progress" aria-label="Start current step for the first time"><div><small>First start · ${step.index+1} / 7</small><strong>${step.title}</strong><p>${error||step.detail}</p>${control("context")}</div>${own?null:button()}</aside>`;
  };
  return {card,context,dialogs:commitOpen?html`<${CommitDialog} st=${st} link=${link} close=${()=>setCommitOpen(false)}/>`:null};
}
