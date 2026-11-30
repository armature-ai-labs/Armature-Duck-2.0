import {html,useState,useEffect} from '/shared/vendor/preact-htm.module.js';
import {Badge,Icon} from './ui.js';
import {request} from './client.js';
import {resourceNumber,resourceMemory,resourceStatus,dateText} from './state.js';

function Reading({label,value,reason}) {
  return html`<div class="resource-reading"><dt>${label}</dt><dd>${value}</dd>${reason&&html`<small>${reason}</small>`}</div>`;
}
function Meter({used,total,label}) {
  if(typeof used!=='number'||typeof total!=='number'||!Number.isFinite(used)||!Number.isFinite(total)||used<0||total<=0)return null;
  const percent=Math.max(0,Math.min(100,used/total*100));
  return html`<div class="resource-meter" role="meter" aria-label=${label} aria-valuemin="0" aria-valuemax="100" aria-valuenow=${Math.round(percent)}><span style=${`width:${percent}%`}/></div>`;
}
export function ResourcePanel({run}) {
  const [reading,setReading]=useState(null),[error,setError]=useState(''),[,setClock]=useState(0);
  useEffect(()=>{
    let live=true,timer,controller;
    const poll=async()=>{
      controller=new AbortController();
      const timeout=setTimeout(()=>controller.abort(),5000);
      try {
        const value=await request('/api/resources',{signal:controller.signal});
        if(live){setReading({sample:value,receivedAt:performance.now()});setError('');}
      } catch(e) { if(live)setError(e.name==='AbortError'?'Resource sampling request timed out':e.message); }
      finally {clearTimeout(timeout);if(live){setClock(performance.now());timer=setTimeout(poll,3000);}}
    };
    const refreshAge=()=>{if(live&&!document.hidden)setClock(performance.now());};
    window.addEventListener('focus',refreshAge);document.addEventListener('visibilitychange',refreshAge);
    poll();return()=>{live=false;clearTimeout(timer);controller?.abort();window.removeEventListener('focus',refreshAge);document.removeEventListener('visibilitychange',refreshAge);};
  },[]);
  const sample=reading?.sample,secondsSinceReceipt=reading?Math.max(0,(performance.now()-reading.receivedAt)/1000):0;
  const status=resourceStatus(sample,error,secondsSinceReceipt),cpu=sample?.cpu||{},memory=sample?.memory||{},gpus=sample?.gpus||[];
  const active=['starting','running','paused','stopping'].includes(run.status),latest=run.metrics?.at(-1)||{};
  return html`<section class=${'panel resource-panel '+(status.stale?'is-stale':'')} aria-labelledby="resource-title"><div class="panel-head"><div><h2 id="resource-title">Computing resources</h2><p class="muted small-copy">Current overall resources of the execution end${sample?.is_wsl?' · WSL Visible CPU and memory':''}</p></div><${Badge} tone=${status.tone}>${status.label}<//></div><div class="resource-grid">${gpus.length?gpus.map(gpu=>html`<section class="resource-device" key=${gpu.index}><div class="resource-device-heading"><${Icon} name="chip" size=${20}/><div><span>GPU ${gpu.index}</span><h3>${gpu.name||'The model cannot be read temporarily.'}</h3></div></div><dl class="resource-readings"><${Reading} label="GPU Utilization" value=${resourceNumber(gpu.utilization_pct,0,'%')} reason=${gpu.utilization_pct==null?gpu.unavailable_reasons?.utilization_pct||'Not readable yet':null}/><${Reading} label="GPU Temperature" value=${resourceNumber(gpu.temperature_c,0,' °C')} reason=${gpu.temperature_c==null?gpu.unavailable_reasons?.temperature_c||'Not readable yet':null}/><${Reading} label="Video memory usage / Total amount" value=${resourceMemory(gpu.memory_used_mib,gpu.memory_total_mib,'mib')} reason=${gpu.memory_used_mib==null?gpu.unavailable_reasons?.memory_used_mib||'Not readable yet':null}/></dl><${Meter} used=${gpu.memory_used_mib} total=${gpu.memory_total_mib} label=${`GPU ${gpu.index} Video memory usage ratio`}/></section>`):html`<section class="resource-device"><div class="resource-device-heading"><${Icon} name="chip" size=${20}/><div><span>GPU</span><h3>${sample?.status==='pending'||!sample?'Waiting for device sampling':'Not readable yet'}</h3></div></div><p class="resource-reason">${sample?.gpu_reason||'Reading execution end GPU Model, Utilization, Temperature and Memory.'}</p></section>`}<section class="resource-device"><div class="resource-device-heading"><${Icon} name="chip" size=${20}/><div><span>CPU${cpu.count?` · ${cpu.count} logical core`:''}</span><h3>${cpu.model||'The model cannot be read temporarily.'}</h3></div></div><dl class="resource-readings"><${Reading} label="CPU Utilization" value=${resourceNumber(cpu.utilization_pct,0,'%')} reason=${cpu.utilization_pct==null?cpu.utilization_reason||'Not readable yet':null}/><${Reading} label="CPU Temperature" value=${resourceNumber(cpu.temperature_c,0,' °C')} reason=${cpu.temperature_c==null?cpu.temperature_reason||'Not readable yet':null}/><${Reading} label="Memory usage / Total amount" value=${resourceMemory(memory.used_bytes,memory.total_bytes)} reason=${memory.used_bytes==null?memory.reason||'Not readable yet':null}/></dl><${Meter} used=${memory.used_bytes} total=${memory.total_bytes} label="Memory usage ratio"/></section></div><div class="resource-footer"><div class="resource-run-stats"><span>This experimental round <b>${resourceNumber(run.progress?.iteration??0,0)} / ${resourceNumber(run.progress?.total??run.config?.iterations,0)}</b></span><span>${active?'The most recently recorded sampling rate':'Last sampling speed before ending'} <b>${resourceNumber(latest.fps,0,' step/seconds')}</b></span><span>Parallel environment <b>${resourceNumber(run.config?.num_envs,0)}</b></span></div><p>${sample?.scope_note||'This is the current overall occupation of the execution end, including other processes.'}${!active?' This experiment has ended, these real-time readings are not the historical occupancy while it was running.':''}${run.mode==='demo'?' The training indicators of this experiment are demonstration data, and the resource sampling comes from the actual execution end..':''}</p><div class="resource-sample-time"><span>${sample?.sampled_at?`Recent sample ${dateText(sample.sampled_at)}`:'Waiting for first sampling'} · approx. 3 Update in seconds</span>${error&&html`<span role="status">${error}</span>`}</div>${sample?.errors?.length>0&&html`<details class="resource-errors"><summary>Sampling instructions · ${sample.errors.length} Item</summary><ul>${sample.errors.map(item=>html`<li>${item.component}: ${item.reason}</li>`)}</ul></details>`}</div></section>`;
}
