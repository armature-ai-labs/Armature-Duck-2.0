import {html,useEffect,useRef,useState} from './vendor/preact-htm.module.js';
import {updateMessage,updateActions,PHASES,nativeMessage,nativeActions} from './updates-ui-state.js';

const CSS=`.update-settings{padding:18px 20px;min-width:0;overflow-wrap:anywhere}.update-settings h2{font-size:20px;margin:0 0 8px}.update-settings p{font-size:13px;line-height:1.65;color:var(--text-2);margin:8px 0}.update-actions{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.update-settings button{border:0;border-radius:999px;padding:9px 14px;min-height:38px;font:inherit;font-size:14px;background:#e9e9ee;color:#242428;cursor:pointer}.update-settings button.primary{background:#007aff;color:white}.update-settings button:disabled{opacity:.4;cursor:default}.update-settings button:focus-visible{outline:2px solid #007aff;outline-offset:2px}.update-settings [role=alert]{color:var(--red,#b42318)}.update-settings pre{white-space:pre-wrap;font:inherit;font-size:13px;line-height:1.6;max-height:200px;overflow:auto}.update-settings input{max-width:100%;font-size:13px}.update-settings progress{width:100%}@media(max-width:480px){.update-settings{padding:16px 12px}.update-settings button{max-width:100%;white-space:normal}}`;
if(!document.getElementById('updates-css')){const style=document.createElement('style');style.id='updates-css';style.textContent=CSS;document.head.appendChild(style);}

export function UpdateSettings({api,csrf}){
  const [data,setData]=useState(null),[pending,setPending]=useState(false),[error,setError]=useState(''),[reconnecting,setReconnecting]=useState(false);
  const [confirmed,setConfirmed]=useState(false);
  const mounted=useRef(true),loading=useRef(false),input=useRef(null);
  const merge=result=>setData(previous=>({...previous,...result,native:result.native??previous?.native}));
  async function refresh(){
    if(loading.current)return;loading.current=true;
    try{const result=await api('/api/updates');if(!mounted.current)return;
      if(!result.ok){setError(result.error||'Temporarily unable to read update status');return;}
      merge(result);setReconnecting(false);
    }catch{if(mounted.current)setReconnecting(true);}finally{loading.current=false;}
  }
  useEffect(()=>{mounted.current=true;refresh();const timer=setInterval(refresh,2000);return()=>{mounted.current=false;clearInterval(timer);};},[]);
  async function operate(op){
    if(pending)return;setPending(true);setError('');
    const native=op==='native_install'||op==='native_recover';
    if(native&&!confirmed){setPending(false);return;}
    try{const result=await api('/api/updates',native?{op,confirmed:true}:{op},20000);if(!mounted.current)return;
      if(!result.ok)throw new Error(result.error||'Update request not completed');merge(result);
    }catch(reason){if(mounted.current)setError(reason.message||'The connection is interrupted and the task status is being reread.');}
    finally{if(mounted.current){if(native)setConfirmed(false);setPending(false);refresh();}}
  }
  async function upload(event){
    const file=event.target.files?.[0];if(!file)return;
    if(!file.size||file.size>160*1024*1024){setError('Please select 160 MiB Software update package within');event.target.value='';return;}
    setPending(true);setError('');
    try{const response=await fetch('/api/updates/upload',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/octet-stream','X-CSRF':csrf},body:file});
      const result=await response.json();if(!result.ok)throw new Error(result.error||'Upload not completed');if(mounted.current)merge(result);
    }catch(reason){if(mounted.current)setError(reason.message||'Upload interrupted, please select the file again');}
    finally{event.target.value='';if(mounted.current){setPending(false);refresh();}}
  }
  const actions=updateActions(data,pending),job=data?.job,native=data?.native,nativeOps=nativeActions(data,pending,confirmed);
  const primary=actions.install?['install','Update now']:actions.download?['download','Download updates']:actions.validate?['validate','Verify installation conditions']:['check','Check for updates'];
  return html`<section class="board update-settings" data-updates aria-label="Software update">
    <h2>Software update</h2>
    <h3>① Web page / Voice software</h3>
    <p>Current web page / Voice version: <strong data-update-installed>${data?.installed||'Not registered yet'}</strong> · Includes web console, matching assistant and local sit-stand voice.</p>
    <details class="console-help"><summary>Preparation and restart instructions before updating</summary><p>Before updating, please stop and stand according to the original process, turn off the policy, voice monitoring and music, end the servo, calibration, recording and playback sessions, and maintain sufficient power..</p>
    <p>Installation will briefly restart web and voice services. The page will automatically reconnect and read the saved task results..</p></details>
    ${!data&&!error?html`<p role="status">Read update service…</p>`:null}
    <p role="status" data-update-phase=${job?.phase||'idle'}>${updateMessage(data)}${typeof job?.percent==='number'?`(${job.percent}%)`:''}</p>
    ${reconnecting?html`<p role="status">The web page connection is interrupted and the task status of the independent update service is being re-read.…</p>`:null}
    ${data?.busy&&typeof job?.percent==='number'?html`<progress max="100" value=${job.percent} aria-label=${PHASES[job.phase]||'Update progress'} />`:null}
    ${data?.candidate?html`<p>Release version: <strong>${data.candidate.version}</strong>(Information provided for publishing source before download verification)</p><pre>${data.candidate.changelog||'This release has no update instructions filled in.'}</pre>`:null}
    ${data?.staged?html`<p>Native cache: ${data.staged.version} · ${data.ready?'Verification passed':'The current installation conditions have not been verified yet'}</p>`:null}
    <div class="update-actions">
      <button type="button" class="primary" data-update=${primary[0]} disabled=${!actions[primary[0]]} onClick=${()=>operate(primary[0])}>${primary[1]}</button>
      <button type="button" data-update="upload" disabled=${!actions.upload} onClick=${()=>input.current?.click()}>Upload offline package</button>
      <input ref=${input} type="file" aria-label="Software update package" accept=".tar" style="display:none" disabled=${!actions.upload} onChange=${upload} />
    </div>
    <details class="console-help"><summary>Other update operations and recovery</summary><div class="update-actions">
      ${[['check','Check for updates'],['download','Download updates'],['validate','Revalidate'],['install','Update now'],['rollback','Return to the previous page / Voice']].filter(([op])=>op!==primary[0]).map(([op,label])=>html`<button type="button" data-update=${op} disabled=${!actions[op]} onClick=${()=>operate(op)}>${label}</button>`)}
    </div></details>
    ${pending?html`<p role="status">Submitting request…</p>`:null}
    ${error?html`<p role="alert">${error} <button type="button" onClick=${()=>{setError('');refresh();}}>Reread</button></p>`:null}
    ${job?.id?html`<p>Mission: ${job.id}</p>`:null}
    <hr />
    <div data-native-updates style="scroll-margin-top:72px">
      <h3>② Main program update (optional))</h3>
      <details class="console-help"><summary>Support scope and main program recovery instructions</summary><p>for this version Qinmo Manual type selection. Existing boards continue to use ”automatic identification (existing boards)”, and there is no need to update the main program to retain the original usage. Only supports known 20261027 Baseline, please check with the maintainer for other versions..</p></details>
      <p role="status" data-native-phase=${native?.phase||'unavailable'}>${nativeMessage(native)}</p>
      <p>Actual operation: <strong data-native-identity>${native?.supported?'Verified':'Not verified'}</strong>${native?.mode?` · ${native.mode==='motion'?'Control mode':native.mode==='commissioning'?'Calibration mode':native.mode}`:''}</p>
      ${native?.installed_sha256||native?.transaction_id?html`<details><summary>Diagnostic information</summary>${native?.installed_sha256?html`<p>Actual SHA256: ${native.installed_sha256}</p>`:null}${native?.transaction_id?html`<p>Main program transaction: ${native.transaction_id}</p>`:null}</details>`:null}
      <p>First stabilize and support the duck and release the force, turn off the policy, voice, music and all recordings / Calibration session. The independent main program task will be started only after confirmation; you can reconnect to continue viewing if you disconnect from the web page midway. In the second step, just maintain the supporting and unloading force.</p>
      <label style="display:flex;align-items:flex-start;gap:8px;font-size:13px;line-height:1.6"><input type="checkbox" data-native-confirm checked=${confirmed} onChange=${event=>setConfirmed(event.target.checked)} disabled=${pending||!native?.service_available||!!data?.busy} /><span>I have stabilized the supporting duck, confirmed the unloading and closed the above activities; agree to install or restore the main program.</span></label>
      <div class="update-actions">
        <button type="button" class="primary" data-update="native_install" disabled=${!nativeOps.install} onClick=${()=>operate('native_install')}>Confirm the installation of the main program</button>
        <button type="button" data-update="native_recover" disabled=${!nativeOps.recover} onClick=${()=>operate('native_recover')}>Resume unfinished main program update</button>
      </div>
      ${native?.request_error?html`<p role="alert">${native.request_error}.Based on the actual status here, emergency stop can still be used..</p>`:null}
      <p>When the main program fails, it will try to restore the old binary; the ”return to the previous version” above only returns the web page. / Voice, subsequent downgrade of the main program is not within the scope of this version.Qinmo The physical product and this version of the complete machine upgrade are still pending acceptance of the actual machine..</p>
    </div>
  </section>`;
}
