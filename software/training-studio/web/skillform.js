import {html,useState,useEffect,useRef} from '/shared/vendor/preact-htm.module.js';
import {Icon,Badge} from './ui.js';
import {metersToCm,cmToMeters,formatNumber,skillSummary,evaluationStats,recipeTitle} from './state.js';

export function ActionLabEntry({recipes=[],onBrowse}) {
  const examples=recipes.slice(0,3).map(recipe=>recipeTitle(recipe)).join(' · ');
  return html`<section class="panel action-lab" aria-labelledby="action-lab-title"><div class="action-lab-heading"><div><span class="eyebrow">Duckling’s next skill</span><h2 id="action-lab-title">Action Lab</h2><p>Browse the already written recipes and choose the movements you want to practice.</p></div><div class="action-lab-badges"><${Badge}>No need to write code<//><${Badge}>${recipes.length} available recipes<//></div></div><div class="action-lab-body"><div class="action-lab-goal"><span class="action-glyph"><${Icon} name="balance" size=${34}/></span><div><h3>Start with a practice target</h3><p>${examples||'View the recipes provided by the current training service'}</p><span class="muted small-copy">Read the target preview and action description first, and then set up your own experiment.</span></div></div><button class="btn primary" onClick=${onBrowse}>Browse Action Recipes<${Icon} name="arrow" size=${16}/></button></div><ol class="action-lab-steps"><li><b>1</b><span>Browse recipes and understand goals</span></li><li><b>2</b><span>Set parameters and train after short test run</span></li><li><b>3</b><span>Evaluate checkpoints and observe actual results</span></li></ol><p class="action-lab-note">Preview helps to understand the action; whether it has been learned depends on the checkpoint evaluation results after training..</p></section>`;
}

export function SkillTargetPreview({skill}) {
  const canvas=useRef(null),duck=useRef(null),jointNames=useRef([]),[ready,setReady]=useState(false),[error,setError]=useState('');
  useEffect(()=>{
    let active=true,instance;
    import('/shared/duck3d.js').then(async({Duck3D,JOINT_NAMES})=>{
      if(!active)return;
      jointNames.current=JOINT_NAMES;
      instance=new Duck3D(canvas.current,{view:'front34',centerX:.5,centerY:.47,fill:.8,pageScroll:true});duck.current=instance;
      await instance.load('/shared/model/');
      if(active)setReady(true);
    }).catch(e=>{if(active)setError(e.message);});
    return()=>{active=false;instance?.dispose();duck.current=null;};
  },[]);
  useEffect(()=>{
    if(!ready)return;
    // Named joints refer to the robot's own side. This pose illustrates a goal;
    // it is neither inverse kinematics nor an output of the learned policy.
    const lifted=skill.support_side==='right'?'left':'right',left=lifted==='left';
    const amount=.22+Math.max(0,Math.min(.02,Number(skill.lift_height_m)||.01))*8;
    const direction=left?1:-1;
    const pose={[`${lifted}_hip_pitch`]:direction*amount,[`${lifted}_knee`]:direction*amount*1.6,[`${lifted}_ankle`]:direction*amount*.6};
    duck.current?.setJoints(jointNames.current.map(name=>pose[name]||0));
  },[ready,skill.support_side,skill.lift_height_m]);
  const support=skill.support_side==='right'?'Right':'Left',lifted=support==='Left'?'Right':'Left';
  return html`<figure class="skill-preview"><div class="duck-stage skill-stage"><canvas ref=${canvas} aria-label=${`One-legged balance target indication: the robot itself${support}Foot support, ${lifted}Feet raised. Draggable rotation angle.`}/><span class="stage-label">Target indication · Non-training results</span>${!ready&&!error&&html`<div class="stage-loading"><span class="spinner"/>Loading target indicator…</div>`}${error&&html`<div class="stage-loading">3D representation is temporarily unavailable<small>The text below still fully describes the current goal.</small></div>`}<div class="skill-stage-caption"><span>${support}Foot support</span><span>${lifted}Lift your feet ↑</span></div><button class="icon-button white skill-reset-view" type="button" aria-label="Reset the target’s visual angle" onClick=${()=>duck.current?.resetView()} disabled=${!ready}><${Icon} name="refresh" size=${15}/></button></div><figcaption><b>${skillSummary(skill)}</b><span>The left and right are based on the robot itself. Posture only aids in understanding the target and does not indicate physical balance or precise foot lift..</span></figcaption></figure>`;
}

export function SkillFields({recipe,skill,onChange}) {
  const limits=recipe.skill_limits,height=limits.lift_height_m,hold=limits.hold_seconds;
  return html`<div class="skill-form"><div class="skill-experimental"><${Badge} tone="amber">Experimental · Not yet verified on actual machine<//></div><fieldset class="skill-support"><legend class="field-label">Supporting feet</legend><div class="skill-side-options">${limits.support_side.map(side=>html`<label class=${'skill-side '+(skill.support_side===side?'chosen':'')}><input type="radio" name="support_side" value=${side} checked=${skill.support_side===side} onChange=${()=>onChange({...skill,support_side:side})}/><b>${side==='left'?'Left foot':'Right foot'}Support</b><small>Lift${side==='left'?'Right':'Left'}feet</small></label>`)}</div><p class="field-help">Left and right are based on the robot itself and have nothing to do with the left and right on the screen..</p></fieldset><div class="skill-number-fields"><label class="advanced-field"><span>Raise the other foot <span class="muted">cm</span></span><input type="number" name="lift_height_cm" inputmode="decimal" value=${metersToCm(skill.lift_height_m)} min=${metersToCm(height.min)} max=${metersToCm(height.max)} step=${metersToCm(height.step)} required onInput=${e=>onChange({...skill,lift_height_m:cmToMeters(e.target.value)})}/><small>${formatNumber(metersToCm(height.min),2)}–${formatNumber(metersToCm(height.max),2)} cm, It is recommended to start with ${formatNumber(metersToCm(recipe.skill_defaults.lift_height_m),2)} cm Start.</small></label><label class="advanced-field"><span>Target holding time <span class="muted">seconds</span></span><input type="number" name="hold_seconds" inputmode="numeric" value=${skill.hold_seconds} min=${hold.min} max=${hold.max} step=${hold.step} required onInput=${e=>onChange({...skill,hold_seconds:e.target.value})}/><small>${hold.min}–${hold.max} seconds, maintained after reaching the target altitude.</small></label></div><${SkillTargetPreview} skill=${skill}/><div class="skill-phases"><span>Stand firm</span><i>→</i><span>Lift your feet</span><i>→</i><span>keep</span><i>→</i><span>Settlement</span><i>→</i><span>Stand firm on both feet</span></div><p class="field-help">Training will practice the complete movement. After modifying the action target, you need to retry the short test run with the new target..</p><button class="text-button" type="button" onClick=${()=>onChange({...recipe.skill_defaults})}>Recommended values for recovery actions</button></div>`;
}

export function SkillSummary({skill}) {
  if(!skill)return null;
  return html`<div class="skill-saved-goal"><span class="field-label">Target of this action</span><p>${skillSummary(skill)}</p><small>The target has been saved with the experiment. Adjust the target to create a new training session.</small></div>`;
}

export function EvaluationSummary({checkpoint,demo=false}) {
  const result=checkpoint?.evaluation_summary;
  if(!result)return null;
  demo=demo||result.demo===true;
  const stats=evaluationStats(result,demo),trials=Array.isArray(result.trial_results)?result.trial_results:[];
  const reasons={cycle_incomplete:'Action ended prematurely',non_finite_state:'Abnormal status',physics_termination:'Fell down or triggering a failure condition',sample_gap:'Incomplete assessment record',hold_incomplete:'Insufficient hold time',return_incomplete:'Failed to stand firm after landing'};
  return html`<div class=${'evaluation-summary '+(demo?'is-demo':'')}><div><b>${demo?'DEMO · Demonstration Evaluation Record':'One-leg balance assessment'}</b><${Badge} tone=${demo?'amber':'neutral'}>${demo?'Not used as physical verification':'Checkpoint '+checkpoint.iteration}<//></div><p>${demo?'Currently in demonstration mode, there is no actual physical evaluation success rate..':stats?html`<strong>${stats.successes} / ${stats.trials}</strong> Complete the complete action in 1 time · Success rate ${formatNumber(stats.success_rate*100,1)}%`:'This evaluation did not provide a valid number of successes.'}</p>${result.skill&&html`<p class="small-copy muted">${skillSummary(result.skill)}</p>`}<small>${demo?'Demo data is only used to experience the interface and does not mean that the policy has been learned or the physical balance has been passed.':'Success requires completion of hold and landing recovery. This is a simulation evaluation and has not been verified on the actual machine; please judge based on the video of the selected checkpoint..'}</small>${!demo&&trials.length>0&&html`<details class="evaluation-trials"><summary>View each attempt · ${trials.length} times<${Icon} name="down" size=${14}/></summary><ol>${trials.map((trial,index)=>html`<li><div><b>No. ${trial.trial??index+1} times</b><${Badge} tone=${trial.success===true?'green':'amber'}>${trial.success===true?'Complete':'Not completed'}<//></div><p>keep ${formatNumber(trial.hold_achieved_s,1)} / ${formatNumber(result.skill?.hold_seconds,1)} seconds · Stand firm after landing ${formatNumber(trial.return_achieved_s,1)} seconds</p>${trial.success!==true&&html`<small>${Array.isArray(trial.failure_reasons)&&trial.failure_reasons.length?trial.failure_reasons.map(code=>reasons[code]||'The conditions for this evaluation are not met.').join('; '):'This time the complete action requirements are not met.'}</small>`}</li>`)}</ol></details>`}</div>`;
}
