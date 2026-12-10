import { html, useState, useEffect, useRef } from './vendor/preact-htm.module.js';

const JOINTS = [[20,'Left hip yaw'],[21,'Left hip roll'],[22,'Left hip pitch'],[23,'Left knee'],[24,'Left ankle'],
  [10,'Right hip yaw'],[11,'Right hip roll'],[12,'Right Hip Pitch'],[13,'Right knee'],[14,'Right ankle']];
const nameOf = id => JOINTS.find(j => j[0] === id)?.[1] || String(id);
const num = (value, digits=2) => Number.isFinite(value) ? value.toFixed(digits) : '—';
const css = document.createElement('style');
css.textContent = `
.lt{padding:20px;margin:12px 0;background:var(--card,#fff);border:1px solid var(--line,#ddd);border-radius:14px}
.lt h2{font-size:19px;margin:0 0 6px}.lt p{font-size:13px;line-height:1.65;color:var(--text-2);margin:6px 0 12px}
.lt-layout{display:grid;grid-template-columns:300px minmax(0,1fr);gap:24px}.lt fieldset{border:0;padding:0;margin:0 0 12px;min-width:0}
.lt legend{font-size:13px;font-weight:600;margin-bottom:8px}.lt-joints{display:grid;grid-template-columns:1fr 1fr;gap:7px}
.lt label{font-size:13px;display:flex;gap:6px;align-items:center}.lt select,.lt input[type=number]{font:inherit;min-height:34px;border:1px solid var(--line,#ccc);border-radius:6px;max-width:100%;padding:3px 7px}
.lt-params{display:flex;gap:10px;flex-wrap:wrap;margin:10px 0}.lt-params label{flex-direction:column;align-items:start}.lt-params input{width:70px}
.lt-pick-actions{display:flex;gap:8px;margin:0 0 9px}.lt-pick-actions button{font-size:12px;padding:5px 9px}
.lt-actions{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}.lt button{font:inherit;border:0;border-radius:8px;padding:9px 12px;cursor:pointer;background:#e9edf2;color:var(--text)}
.lt button.primary{background:#2f7cf6;color:white}.lt button.stop{background:#c33b40;color:white}.lt button:disabled{opacity:.45;cursor:default}
.lt :focus-visible{outline:3px solid #2f7cf6;outline-offset:2px}.lt-status{font-size:14px;font-weight:600;margin-bottom:10px}.lt-alert{color:#b43137;font-size:13px;overflow-wrap:anywhere}
.lt-chart{width:100%;height:auto;display:block;background:#f6f8fb;border-radius:8px}.lt-legend{font-size:12px;display:flex;gap:16px;margin:7px 0 12px}.lt-legend span:first-child{color:#2f7cf6}.lt-legend span:last-child{color:#c16a22}
.lt-results{overflow:auto;max-height:310px}.lt table{width:100%;font-size:12px;border-collapse:collapse;white-space:nowrap}.lt th,.lt td{padding:7px 9px;text-align:right;border-bottom:1px solid var(--line,#ddd)}
.lt th:first-child,.lt td:first-child{text-align:left}.lt-downloads{display:flex;gap:16px;margin-top:12px;font-size:13px}.lt small{font-size:12px;color:var(--text-2)}
@media(max-width:750px){.lt{padding:14px}.lt-layout{grid-template-columns:minmax(0,1fr);gap:16px}.lt-joints{grid-template-columns:repeat(2,minmax(0,1fr))}.lt-status{line-height:1.6}}
`;
document.head.appendChild(css);

export function comparable(a,b) {
  if (!a || !b || JSON.stringify(a.capture.plan.ids) !== JSON.stringify(b.capture.plan.ids)
      || a.capture.plan.amplitude_deg !== b.capture.plan.amplitude_deg
      || a.capture.plan.stages !== b.capture.plan.stages
      || a.capture.profile !== b.capture.profile || !!a.capture.sim !== !!b.capture.sim
      || a.capture.calibration_sha256 !== b.capture.calibration_sha256) return false;
  return a.snapshots.every(x => {
    const y=b.snapshots.find(j=>j.id===x.id);
    return y && Math.abs(x.center-y.center)<=2 && x.acceleration_raw===y.acceleration_raw
      && x.pdi[2]===y.pdi[2] && JSON.stringify(x.goal_block.slice(2))===JSON.stringify(y.goal_block.slice(2));
  });
}

function Plot({samples}) {
  if (!samples.length) return html`<svg class="lt-chart" viewBox="0 0 700 230" role="img" aria-label="Waiting for joint tracking data">
    <text x="350" y="115" text-anchor="middle" fill="#687382" font-size="14">After starting the test, display the target and feedback curve</text></svg>`;
  const latest=samples.at(-1), rows=samples.filter(r=>r.stage===latest.stage && r.id===latest.id);
  const start=rows[0].t, span=Math.max(rows.at(-1).t-start,1);
  const bound=Math.max(2,...rows.flatMap(r=>[Math.abs(r.target),Math.abs(r.actual)]))*1.15;
  const path=key=>rows.map((r,i)=>`${i?'L':'M'}${40+(r.t-start)/span*640},${110-r[key]/bound*85}`).join(' ');
  return html`<svg class="lt-chart" viewBox="0 0 700 230" role="img" aria-label=${`${nameOf(latest.id)}Target and feedback angle, unit degrees`}>
    ${[-1,0,1].map(v=>html`<g><line x1="40" x2="680" y1=${110-v*85} y2=${110-v*85} stroke="#dce2e9"/>
      <text x="35" y=${114-v*85} text-anchor="end" fill="#687382" font-size="11">${num(v*bound,1)}°</text></g>`)}
    <path d=${path('target')} fill="none" stroke="#2f7cf6" stroke-width="2" stroke-dasharray="6 4"/>
    <path d=${path('actual')} fill="none" stroke="#c16a22" stroke-width="2"/>
    <text x="40" y="219" fill="#687382" font-size="12">${nameOf(latest.id)} · Current stage</text>
    <text x="680" y="219" text-anchor="end" fill="#687382" font-size="12">${num(span,1)} seconds</text>
  </svg>`;
}

export function LegTracking({link,open}) {
  const [state,setState]=useState(null), [ids,setIds]=useState([21]);
  const [amplitude,setAmplitude]=useState(3), [pairs,setPairs]=useState(false);
  const [supported,setSupported]=useState(false), [tune,setTune]=useState(false);
  const [kp,setKp]=useState(''), [kd,setKd]=useState('');
  const [error,setError]=useState(''), [pending,setPending]=useState(false);
  const [baseline,setBaseline]=useState(null), [baselineId,setBaselineId]=useState('');
  const [selectionNote,setSelectionNote]=useState('');
  const polling=useRef(false);
  const active=!!state?.active, report=state?.report;
  useEffect(()=>{
    let alive=true;
    const poll=async()=>{
      if(polling.current || link.status!=='open') return;
      polling.current=true;
      try{
        const r=await link.cmd('tracking.op',{op:'status'},2500);
        if(alive && r.ok) setState(r.data);
        else if(alive) setError(r.reason||r.error||'Failed to read test status');
      }finally{polling.current=false;}
    };
    poll(); const timer=setInterval(poll,500);
    return()=>{alive=false;clearInterval(timer);link.cmd('tracking.op',{op:'stop'});};
  },[]);
  const start=async()=>{
    setError('');setPending(true);
    const r=await link.cmd('tracking.op',{op:'start',ids,amplitude_deg:Number(amplitude),pairs,
      supported,kp:tune && kp!==''?Number(kp):null,kd:tune && kd!==''?Number(kd):null});
    setPending(false);setSupported(false);
    if(!r.ok) setError(r.reason||r.error||'Failed to start test');
  };
  const stop=async()=>{
    const r=await link.cmd('tracking.op',{op:'stop'});
    if(!r.ok) setError(r.reason||r.error||'Failed to stop, please press release force');
  };
  const loadBaseline=async id=>{
    setBaselineId(id);setBaseline(null);
    if(!id)return;
    const r=await link.cmd('tracking.op',{op:'load',run_id:id});
    if(r.ok)setBaseline(r.data);else setError(r.reason||r.error);
  };
  const canCompare=comparable(report,baseline) && !report?.issues.length && !baseline?.issues.length;
  const matching=s=>baseline?.stages.find(b=>b.id===s.id && b.stage===s.stage && b.kind===s.kind);
  const pairedCount=pairs?[0,1,2,3,4].filter(index=>ids.includes(20+index)&&ids.includes(10+index)).length:0;
  const approxMinutes=Math.ceil(28*(ids.length+pairedCount)/60);
  const selectIds=next=>{
    setIds(next);
    if(next.length!==1 && tune){
      setTune(false);setKp('');setKd('');
      setSelectionNote('Switched back to the original parameter test: when multiple joints are selected, they will be tested one by one; temporary changes P/D Only used for single joint comparison.');
    }else setSelectionNote('');
  };
  return html`<section class="lt" aria-label="Joint tracking debugging">
    <h2>Joint tracking debugging</h2>
    <p>With your torso stabilized and your feet off the ground, use slow motion to find the joints that cannot keep up. The no-load result is used for screening. After adjustment, it is necessary to stand and walk for verification..</p>
    <div class="lt-layout"><div>
      <fieldset disabled=${active||pending}><legend>Select joints · selected ${ids.length} pellets</legend>
        <div class="lt-pick-actions"><button type="button" onClick=${()=>selectIds(JOINTS.map(j=>j[0]))}>Select all legs</button>
          <button type="button" onClick=${()=>selectIds([])}>Clear</button></div>
        <div class="lt-joints">
        ${JOINTS.map(([id,name])=>html`<label><input type="checkbox" checked=${ids.includes(id)}
          onChange=${e=>selectIds(e.target.checked?[...ids,id]:ids.filter(x=>x!==id))}/>${name} #${id}</label>`)}
      </div><div class="lt-params"><label>swing ±°<input type="number" min="1" max="5" step="1" value=${amplitude} onInput=${e=>setAmplitude(e.target.value)}/></label></div>
      <p>Multiple joints are tested one by one in sequence; checking ”Reverse phase test of left and right similar joints” will add coordination movements of the legs.</p>
      <p>Estimated approx. ${approxMinutes} minutes; it is recommended to select only one for the first time, and then select all after confirming that the action and recording are normal..</p>
      <label><input type="checkbox" checked=${pairs} onChange=${e=>setPairs(e.target.checked)}/>Add left and right similar joint inversion test</label></fieldset>
      <fieldset disabled=${active||pending}><legend>Test parameters</legend>
        <label><input type="checkbox" checked=${tune} disabled=${ids.length!==1} onChange=${e=>setTune(e.target.checked)}/>Temporary adjustment P/D(Select 1 Available when there are 1 joints)</label>
        ${tune?html`<div class="lt-params"><label>P<input type="number" min="1" max="32" value=${kp} placeholder="Reserved" onInput=${e=>setKp(e.target.value)}/></label>
          <label>D<input type="number" min="0" max="64" value=${kd} placeholder="Reserved" onInput=${e=>setKd(e.target.value)}/></label></div>`:null}
        <p>Keep the current parameters in the first round. Only change one item at a time and compare the same actions; end and restore the original P/D.</p>
        ${selectionNote?html`<p role="status">${selectionNote}</p>`:null}
        <label><input type="checkbox" checked=${supported} onChange=${e=>setSupported(e.target.checked)}/>The torso has been stabilized, and the legs and wires are not blocked</label>
      </fieldset>
      ${!open?html`<p>First take over the servo bus from above, and then unload all joints.</p>`:null}
      <div class="lt-actions"><button class="primary" disabled=${!open||active||pending||!supported||!ids.length} onClick=${start}>${pending?'Preparing…':'Start testing'}</button>
        <button class="stop" disabled=${!active&&!pending} onClick=${stop}>Stop and release force</button></div>
      <small>Page lost contact for more than 2.5 Automatically stop in seconds. For emergency stop, please use the ”Unload” button on the page..</small>
    </div><div>
      <div class="lt-status" role="status">${state?.sim?'Demonstration servo · ':''}${state?.message||'Connecting to debugging service…'}${active && state?.ids?` · ${state.ids.map(nameOf).join(', ')}`:''}</div>
      ${error?html`<div class="lt-alert" role="alert">${error}</div>`:null}
      ${state?.result?.failure?html`<details class="lt-alert"><summary>Stop reason</summary>${state.result.failure}</details>`:null}
      ${state?.result?.cleanup_errors?.length?html`<div class="lt-alert" role="alert">Force unloading or parameter recovery has not been confirmed, please maintain support and check the connection.</div>`:null}
      <${Plot} samples=${state?.tail||[]}/><div class="lt-legend"><span>Dashed line: target angle</span><span>Solid line: feedback angle (relative to test starting point)</span></div>
      <label>Compare records<select value=${baselineId} onChange=${e=>loadBaseline(e.target.value)}><option value="">Select a baseline test…</option>
        ${(state?.history||[]).map(h=>html`<option value=${h.run_id}>${new Date(h.at*1000).toLocaleString()} · ${h.plan.ids.map(nameOf).join(', ')}${h.sim?' · Demonstration':''}</option>`)}</select></label>
      ${baseline&&!canCompare?html`<p>The comparison is not ready: Please use the complete record with the same attitude, amplitude, speed limit and calibration; the difference will not be calculated for abnormal or dropped frame records..</p>`:null}
      ${report?html`<div class="lt-results"><table><thead><tr><th>Joint / Stage</th><th>Root mean square error °</th><th>Lag ms</th><th>Stop the swing °</th>${canCompare?html`<th>Error change °</th>`:null}</tr></thead>
        <tbody>${report.stages.map(s=>html`<tr><td>${nameOf(s.id)} · ${s.kind==='sine'?`${s.frequency_hz||'—'} Hz`:'Slow move to stop'}</td><td>${num(s.rms_error_deg)}</td><td>${num(s.lag_ms,0)}</td><td>${num(s.hold_tail_range_deg)}</td>
          ${canCompare?html`<td>${matching(s)?num(s.rms_error_deg-matching(s).rms_error_deg):'—'}</td>`:null}</tr>`)}</tbody></table></div>`:null}
      ${report?.issues.length?html`<p class="lt-alert">There are interruptions, frame drops, or recovery exceptions in this recording. Statistics are only for troubleshooting. Please check the records before taking the test again.</p>`:null}
      ${state?.run_id&&!active?html`<div class="lt-downloads"><a href=${`/api/tracking/${state.run_id}/capture`}>Download raw signal</a>${report?html`<a href=${`/api/tracking/${state.run_id}/report`}>Download analysis report</a>`:null}</div>`:null}
    </div></div>
  </section>`;
}
