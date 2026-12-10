import {html,useEffect,useRef,useState} from './vendor/preact-htm.module.js';
import {Duck3D} from './duck3d.js';
import {Icon} from './console-icons.js';
import {walkModel} from './startup-state.js';
const num=(v,s='',digits=null)=>Number.isFinite(v)?`${digits===null?v:v.toFixed(digits)}${s}`:'—';
const POSE={limp:'Discharged',holding:'Stand',homing:'Standing up',policy:'Ready to go',walking:'Walking',sitting:'Sitting position',commissioning:'Calibrating',read_only:'Read-only',servo_session:'Under maintenance',starting:'Starting',absent:'Not running'};

function LiveDuck({st,live}) {
  const canvas=useRef(null),viewer=useRef(null),[message,setMessage]=useState('3D Model loading…');
  useEffect(()=>{
    const d=new Duck3D(canvas.current,{view:'front34',pageScroll:true,centerX:.5,centerY:.48,fill:.76});viewer.current=d;
    let alive=true;d.load('model/').then(()=>{if(alive)setMessage('');}).catch(error=>{if(alive)setMessage('3D Model not loaded: '+error.message);});
    return ()=>{alive=false;d.dispose();};
  },[]);
  useEffect(()=>{viewer.current?.setJoints(st?.joints);viewer.current?.setGravity(st?.gravity);},[st?.joints,st?.gravity]);
  const fresh=live&&Number.isFinite(st?.joints_age_ms)&&st.joints_age_ms<1000;
  return html`<section class="board"><div class="console-card-heading"><h2><${Icon} name="imu"/>Duckling Pose</h2><div><small>${fresh?'Real-time readback':'Waiting for valid readback'}</small> <button class="btn-light" onClick=${()=>viewer.current?.resetView()}>Return to perspective</button></div></div><div class="console-duck-stage"><canvas ref=${canvas} class=${fresh?'':'stale'} aria-label="Duckling’s real-time three-dimensional pose"/>${message?html`<div class="console-model-message" role="status">${message}</div>`:null}</div><div class="console-pose-values"><div>Body inclination angle<b>${live?num(st?.tilt_deg,'°',1):'—'}</b></div><div>Current posture<b>${live?POSE[st?.posture]||'Unknown':'—'}</b></div></div></section>`;
}

export function ConsoleOverview({st,pad,tune,live,guide}) {
  const model=walkModel(tune),servo=st?.servos||{},cpu=st?.cpu||{};
  const metrics=[['device','Servo online',live?`${servo.online??'—'}`:'—',servo.total!=null?`/ ${servo.total}`:'',live&&servo.hottest?`hottest ${servo.hottest.c}°C · ${servo.hottest.name}`:'Waiting for valid readback'],['imu','IMU Posture',live?({ok:'normal',unverified:'To be verified',frozen:'Freeze',missing:'Not connected'}[st?.imu?.status]||'—'):'—','',live&&st?.imu?.status==='ok'?'Installation direction confirmed':'Installation direction and collection status'],['activity','Control frequency',live?num(st?.loop?.hz,'',1):'—','Hz','Bus acquisition'],['thermometer','Motherboard temperature',live?num(cpu.c):'—','°C',cpu.throttle?.active?'Downclocking':'Motherboard readback']];
  const values=[['Operation mode',({motion:'Sport mode',commissioning:'Calibration mode',read_only:'Read-only mode'}[st?.mode]||'Waiting for readback')],['Power state',live&&st?.estop?.state==='confirmed'?'Discharged':live?POSE[st?.posture]||'Unknown':'Unknown'],['Current posture',live?POSE[st?.posture]||'Unknown':'—'],['Control',st?.servo_session?'Equipment maintenance':live?'Main program':'Unknown'],['Walking model',live&&model?`${model.name||'Walking model'} · ${model.loaded?'Loaded':'Not loaded'}`:'Waiting for readback'],['Power supply',live?num(st?.battery?.volts,' V'):'—'],['Solid handle',st?.pad?.attached||st?.pad?.active?'Connected':st?.pad?.known?'Not connected':'Status not provided']];
  const todo=(st?.todo||[]).filter(item=>!['imu_unverified','servo_session','starting'].includes(item.key)).slice(0,2);
  return html`<div class="console-overview">${guide}<div class="console-overview-metrics">${metrics.map(([icon,label,value,unit,detail])=>html`<section class="board console-metric"><div class="console-metric-label"><${Icon} name=${icon} size=${15}/>${label}</div><div class="console-metric-value">${value}<small>${unit}</small></div><p>${detail}</p></section>`)}</div><div class="console-overview-grid"><${LiveDuck} st=${st} live=${live}/><section class="board"><div class="console-card-heading"><h2>Device status</h2></div><div class="console-device-values">${values.map(([label,value])=>html`<div class="console-value-row"><strong>${label}</strong><span>${value}</span></div>`)}</div></section></div>${live&&todo.length?html`<section class="board console-attention"><h2>Run attention</h2>${todo.map(item=>html`<a href="#/logs">${item.msg}<small>${item.hint}</small></a>`)}</section>`:null}</div>`;
}
