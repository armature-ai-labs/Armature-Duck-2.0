const item = (st,key) => st?.commit?.items?.find(row=>row.key===key);
const row = (st,key) => st?.onboarding?.rows?.find(value=>value.key===key);
const verified = value => value?.state === 'ok' && !value.marked;
export const walkModel = tune => tune?.models?.slots?.find(value=>value.slot==='walk');

export function hardwareProblem(st, live) {
  if (!live || !st) return 'Waiting for device connection and valid readback.';
  if (st.servos?.online !== 15 || st.servos?.total !== 15) return 'The servo readback is incomplete, please check the connection and joint number.';
  if (!['ok','unverified'].includes(st.imu?.status)) return 'IMU No valid data yet, please check the connection.';
  if (!Number.isFinite(st.battery?.volts) || st.battery?.level === 'error') return 'Power supply status needs to be checked.';
  return '';
}

// This token invalidates browser-observed checks when the main controller or calibration changes.
export function startupToken(st) {
  return JSON.stringify([st?.build,st?.imu?.generation,...['servo','imu','commit'].map(key=>{const r=row(st,key);return [r?.state,r?.when,r?.text];}),st?.commit?.dirty]);
}

const step = (id,index,title,detail,label,route='',action='navigate') => ({id,index,title,detail,label,route,action});
export function startupStep({st,sv,imu,tune,live,open,checked,choice='web',stopVerified=false,standObserved=false}) {
  const job = st?.commit?.job;
  if (job?.phase === 'running') return {...step('busy',4,'Writing into the main program',job.msg||'Waiting for restart and result readback.','Waiting for results'),disabled:true};
  if (!open || !live && !st?.servo_session) return step('connection',0,'Connect device','After restoring the connection, continue the existing calibration.','Reconnect','','reconnect');
  if (st?.servo_session || !st && sv?.state === 'open') return step('handoff',2,'Calibrate servo zero position','Calibrate one by one according to the zero reference; return to the main program after completion.','Return the main program','/devices/servos','handoff');
  const problem = hardwareProblem(st,live);
  if (!checked || problem) return step('check',1,'Check equipment',problem||'Confirm 15 Servo, IMU and power supply status.','Check equipment','','check');
  const servoReady = verified(row(st,'servo')) || st?.commit?.centered === 15 && item(st,'servo')?.ok === true;
  if (!servoReady) return step('servos',2,'Calibrate servo zero position',`Recorded ${st?.commit?.centered??0} / 15.According to the zero reference, point the ”middle position” one by one”.`,'Go to servo calibration','/devices/servos');
  const pendingImu = st?.commit?.pending === true && item(st,'imu')?.ok === true && !item(st,'imu')?.default;
  if (!pendingImu && (imu?.mount?.verified === false || st?.imu?.status === 'unverified')) return step('imu-direction',3,'Confirm IMU Installation direction','Do static and forward sampling first, and then hand it over to the main program for verification..','Go to IMU Calibration','/devices/imu');
  if (!pendingImu && !verified(row(st,'imu'))) return step('imu-fine',3,'Complete stance calibration','After enabling the standing posture, collect five items including stillness, front, back, left, and right..','Continue stance calibration','/devices/imu');
  if (!verified(row(st,'commit')) || st?.commit?.dirty) return step('commit',4,'Write into the main program uniformly',job?.ok===false ? job.reason||'The last submission was not confirmed. You can check the reason and try again..' : 'Preview calibration, save and read back after unloading.','Preview and submit','','commit');
  const model = walkModel(tune);
  if (!model?.loaded || model.error) return step('models',4,'Confirm walking model',model?.error||'The main program needs to be loaded; only ”Selected” cannot be used..','View walking model','/models/library');
  if (verified(row(st,'walk'))) return step('complete',6,'First boot completed','After the power is turned on and the check is normal, you can enter the remote control.','Turn on the remote control','/remote/control');
  if (choice === 'pad' && !verified(row(st,'estop'))) return step('stop-pad',5,'Confirm that the handle can stop in an emergency','Pair, check the buttons, and then complete the handle emergency stop test.','Go to handle test','/remote/gamepad');
  if (choice === 'web' && !stopVerified) return standObserved ? step('stop-web',5,'Confirm that force can be relieved','Stance observed. Hold your torso steady and click on the upper right corner to release the force.','Go to remote control','/remote/control') : step('stop-web',5,'Make sure it can be stopped first','Stabilize the trunk, stand up first, and then verify the overall load relief.','Go to verification stop','/remote/control');
  return step('walk',6,'First step','stand up → Wait until you stand firm → Start walking → Push the joystick slightly.','Heading for first walk','/remote/control');
}
