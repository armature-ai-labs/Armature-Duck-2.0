// Controller block (incorporated into the overview, scroll down to see: Overview rearrangement plan §1.2): See how the handle is now, install a new handle (visual guide), and test emergency stop,
// Web handle (you can press the buttons on the picture), web remote control (stand up / Start walking / Sit, joystick, skill, action).#/pad It is the anchor point on the overview. When you open it, scroll to this area..
//
// All data comes from the backend studio/pad.py Pushed {t:'pad', …}(When this piece is on the screen 10 Hz, Absent 1 Hz).
// The command sent by the page is uniformly link.cmd('pad.op', {op, …}):
//   watch                 I’m looking at the controller part (continuous on the screen 0.3 every second after 2 Once per second, backend 6 Turn off if not received within seconds padd Bypass, slow down polling)
//   refresh / scan {seconds} / pair {mac?} / cancel / forget {mac} / keys_done / wizard_reset   Pairing Wizard
//   estop_test {action}   Test emergency stop: start / cancel
//   drive {open, seq}     Entering the handle area (only unlock ”Leave”, do not take the steering wheel); drive {on:false, seq} Leave; drive {on:true, force} Takeover
//                         ‘In the handle area’= Route is / or /pad ∧ The page is visible ∧ This piece is in the viewport (review O1, See below padActivity)
//   sticks {mode,lx,ly,rx,ry,seq}  The joysticks of the web controller (the two in the picture): -1..1, x Right, y Down is positive; back end press padd The formula of
//                         converted to robot.move / head / pose; Press and hold to send(10 Hz), seq is the increasing sequence number of the page
//   stop {seq}            Let go: Walking mode is sent once 0, In the head mode, the head returns to the upright position, and in the body mode, the body returns to the center position. Than stop Old frame backends are always discarded
//   mode {mode, seq}      Pictured Y / B: drive / head / body
//   mode {mode, hb:true}  In head and body mode, ”Still” is reported once every second (backend 3 Exit if you don’t hear it for seconds); just continue but not continue: the backend has exited, then return dropped
//   keys {held, down, seq}   Key pressed LT / RT / X: Trigger when pressed and released, every time when pressed and held 0.15 Report once per second (backend 0.45 seconds, X 0.3 Release after not hearing for seconds)
//   key {key, src:'svg'}  Pictured A / X / LB / RB / Press the cross (press pad.bindings do)
//   start {expect, src:'svg'}   Pictured Start: The backend picks the follow expect Reject if it’s different (status just changed))
//   reboot {src:'svg'}    Right of the cross on the picture: Restart all servos (according to the official: click to send, no need to confirm; the main program first unloads the whole body)
//   drive_mode {expect, src:'svg'}   Press and hold on the cross on the picture 3 Seconds (timer on page): Cut to walk / Roller Skating, expect It is to be cut
//   stand / walk / walk_stop / sit         stand up / Start walking / Stop (Stand still)/ Sit down (judge the rear end again according to the posture))
//   skill {name} / sound {tag}             Official skills(robot.do)/ Call out(robot.sound)
//   action_start {id, press} / action_hold {press} / action_stop   Actions and combos: Press and hold to do (each 0.15 Say ”Still pressing” once every second), then stop when you let go;
//                         press It is the serial number pressed this time. The backend only recognizes the life extension of one press (code review C7)
// Pictured Select Take the same path of unloading force from the top: link.cmd('relax'), Press to send, you can press at any time (Review 3 V3).
// The button function is as follows fork of padd(fork firmware padd/src/main.rs), Press the key name printed on the handle.
// Virtual controller: The web page sends the entire frame, and the physical controller gives way when it is connected. The code is written by myself..
import { html, useState, useEffect, useRef, useCallback } from './vendor/preact-htm.module.js';
import { Duck3D } from './duck3d.js';
import { InlineCamera } from './sensors.js';
import { MotionStudio } from './motion-studio.js';
import { AudioInteraction } from './audio-interaction.js';

const SEND_MS = 100;        // Triggers every second when the joystick is held down 10 times; let go once 0, duck 0.5 It will stop automatically if it is not received for seconds.(robotd of deadman)
const WATCH_MS = 2000;
const HOLD_MS = 150;        // Action / Each key pressed 0.15 Say ”still pressed” once every second; backend 0.45 Stop if you don’t hear it for seconds
const MODE_HB_MS = 1000;    // Head / The body mode reports ”Still there” once every second.’
const MODE_GRACE_MS = 800;  // Just pressed Y / B: Within this time, the page’s own will prevail (the back-end snapshot has not caught up yet))
const DRIVE_HOLD_MS = 3000; // Hold the cross for so long before you can walk. / Roller Skating (Official padd:247-252: It’s easy to lean on it while walking, so hold it down)
const KEY_STALE_MS = 1000;  // When the keyboard is pressed, the browser will repeatedly send the press; if it exceeds 1 If seconds are not received, it is considered to be released (stuck key: review 12)
const BUSY_MS = 3000;       // Station / Go / After pressing down while sitting, the button will first turn gray until the posture changes or 3 seconds
const DZ = 0.1;             // Joystick dead zone (followed by padd Same, padd:184-187): Each axis is smaller than this when 0
const STICK_TRAVEL = 40;    // The joystick on the picture: drag your finger this much (coordinates of the picture, picture width 400)Full stroke
const WATCH_SETTLE_MS = 300;   // The controller has been on the screen for so long. watch(Pass by and stay away padd Bypass: Review O1)
const TAP_MS = 120;         // Touch screen: It is considered pressed only after it has been pressed for so long without being moved or canceled by the browser (starting to scroll the page) (review O2)
const TAP_MOVE_PX = 8;      // Touch screen: If you press it and move so much, it is like scrolling the page.
const SCROLL_GUARD_MS = 500;   // Touch screen: Pressing and pressing within so long after the page scrolls is not recognized (this is the case when a finger touches during inertial sliding: review O2)
const STICK_GRAB = 30;      // The joystick on the picture: touch screen starting area (radius, coordinates of the picture; cap 17).Zoom into 30 Don’t touch the adjacent keys either / Cross keys
let SEQ = 0;
const nextSeq = () => ++SEQ;

// ---------------- ‘In Controller Area: Old Overview /pad or independent /remote/* ∧ The page is visible ∧ Control block in viewport ----------------
// This piece has been hanging since the handle was moved into the overview (the overview is just hidden and not uninstalled). It used to be hung in ”hang / Cleanup on ”Uninstall” (Release All, drive off,
// HoldButton Stop, mode heartbeat) will never run. So these are all hanging on active Part 1: The moment the truth changes to falsehood, let go and release everything. drive {on:false},
// Send a heartbeat immediately(pad_visible:false); From fake to real drive {open}.Route changed, app.js in hashchange sync first setRoute,
// No waiting IntersectionObserver(After hiding IO ”Disjoint” is reported one frame later. Safety cannot bet on it.).
const ACT = { route: location.hash.replace(/^#/, '') || '/', visible: document.visibilityState === 'visible',
  inView: false, active: false, standalone: false, subs: new Set(), link: null };
function actRecompute(why, routeChanged = false) {
  const legacyRoute = !ACT.standalone && (ACT.route === '/' || ACT.route === '/pad');
  const remoteRoute = legacyRoute || /^\/remote\/(control|recording|gamepad)$/.test(ACT.route);
  const a = remoteRoute && ACT.visible && ACT.inView;
  const changed = a !== ACT.active;
  ACT.active = a;
  for (const fn of ACT.subs) {
    try { fn({ active: a, inView: ACT.inView, changed, routeChanged }, why); } catch (e) { console.error('Error in subscription of controller area', e); }
  }
  if (changed && ACT.link) ACT.link.heartbeat();   // The backend knows immediately: 10 Hz ↔ 1 Hz(app.py sender Just watch pad_visible)
}
export const padActivity = {
  get active() { return ACT.active; },
  get inView() { return ACT.inView; },
  bind(link) { ACT.link = link; },
  useStandaloneRoutes() { if (!ACT.standalone) { ACT.standalone = true; actRecompute('Enable independent remote control page'); } },
  setRoute(route) { const next = route || '/'; const changed = next !== ACT.route; ACT.route = next; actRecompute(`Switch page(#${ACT.route})`, changed); },
  setInView(v) { if (v !== ACT.inView) { ACT.inView = v; actRecompute('Rolled out of the handle'); } },
  subscribe(fn) { ACT.subs.add(fn); return () => ACT.subs.delete(fn); },
};
document.addEventListener('visibilitychange', () => { ACT.visible = document.visibilityState === 'visible'; actRecompute('The page goes to the background'); });
window.__pad = padActivity;          // For troubleshooting(e2e Also watch it): Now does it count as ”in the controller area”’

// The ”do” part of the getting started list should be straight to the point (review O17): The pairing wizard, emergency stop test, matched handle, and remote control are inside this section, and the list is outside. It depends on this small event.
const GO = new Set();
export function padGo(what) { for (const fn of GO) fn(what); }

// Touch screen to prevent accidental touch (review O2): The overview is the homepage that you scroll down, and there are controls that take effect at the touch of a button.
let lastScrollAt = -1e9;
window.addEventListener('scroll', () => { lastScrollAt = performance.now(); }, { passive: true, capture: true });
const scrolledRecently = () => performance.now() - lastScrollAt < SCROLL_GUARD_MS;
const isTouch = (e) => e.pointerType === 'touch' || e.pointerType === 'pen';
// A press on the touch screen: TAP_MS Nothing moved inside(< TAP_MOVE_PX), Pressed only if it has not been canceled by the browser(press), Then let go / Canceled = release;
// TAP_MS Let go within a few seconds = Click(tap, Do nothing without giving); moved, canceled = Doing nothing (scrolling the page).
// No preventDefault: The browser can still use this to scroll the page (it will post as soon as it scrolls) pointercancel).Return a ”void” function
function touchHold(e, { press, release, tap }) {
  const pid = e.pointerId, x0 = e.clientX, y0 = e.clientY;
  let phase = 'pending';
  const off = () => {
    clearTimeout(timer);
    window.removeEventListener('pointermove', mv, true);
    window.removeEventListener('pointerup', up, true);
    window.removeEventListener('pointercancel', cc, true);
  };
  const mv = (ev) => {
    if (ev.pointerId !== pid || phase !== 'pending') return;
    if (Math.hypot(ev.clientX - x0, ev.clientY - y0) >= TAP_MOVE_PX) { phase = 'gone'; off(); }
  };
  const up = (ev) => {
    if (ev.pointerId !== pid) return;
    const was = phase; phase = 'gone'; off();
    if (was === 'pending' && tap) tap(); else if (was === 'held' && release) release();
  };
  const cc = (ev) => {
    if (ev.pointerId !== pid) return;
    const was = phase; phase = 'gone'; off();
    if (was === 'held' && release) release();
  };
  const timer = setTimeout(() => { if (phase !== 'pending') return; phase = 'held'; window.removeEventListener('pointermove', mv, true); press(); }, TAP_MS);
  window.addEventListener('pointermove', mv, true);
  window.addEventListener('pointerup', up, true);
  window.addEventListener('pointercancel', cc, true);
  return () => { if (phase === 'held' && release) release(); phase = 'gone'; off(); };
}

// ---------------- Each model: key name, appearance, how to enter the pairing state ----------------

const KINDS = {
  xbox: {
    label: 'Xbox gamepad', layout: 'xbox',
    names: { south: 'A', east: 'B', west: 'X', north: 'Y', lb: 'LB', rb: 'RB', lt: 'LT', rt: 'RT', select: 'View', start: 'Menu', home: 'Xbox', l3: 'Left joystick pressed', r3: 'Right joystick pressed' },
    how: ['short press Xbox Press the key to turn on the computer (don’t hold it down: press and hold to turn off the computer)).', 'Press the top again USB-C The small pairing key next to the mouth until Xbox The light flashes quickly. Slow flashing is on, but not pairing.', 'Xbox The handle only remembers one host: if it has been paired with a computer or mobile phone, go there and delete it first if it is not matched..'],
  },
  ps: {
    label: 'PS5 / PS4 gamepad', layout: 'ps',
    names: { south: '×', east: '○', west: '□', north: '△', lb: 'L1', rb: 'R1', lt: 'L2', rt: 'R2', select: 'Create', start: 'Options', home: 'PS', l3: 'L3', r3: 'R3' },
    how: ['Press and hold simultaneously Create and PS key until the light bar flashes quickly.', 'PS The controller has not been officially tested on a duck. After it is paired, press each button below to see if it is correct..'],
  },
  switch: {
    label: 'Switch Pro Class (including G50 Pro)', layout: 'switch',
    names: { south: 'B', east: 'A', west: 'Y', north: 'X', lb: 'L', rb: 'R', lt: 'ZL', rt: 'ZR', select: '−', start: '+', home: 'Home', l3: 'Left joystick pressed', r3: 'Right joystick pressed' },
    how: ['G50 Pro: First set the mode on the back to S File(Switch Mode).', 'Press and hold the top USB-C The small one next to the mouth Sync key until several small lights run back and forth.'],
  },
  generic: {
    label: 'Other handles', layout: 'xbox',
    names: { south: 'Down', east: 'Right', west: 'Left', north: 'Up', lb: 'L1', rb: 'R1', lt: 'L2', rt: 'R2', select: 'Select', start: 'Start', home: 'Home', l3: 'L3', r3: 'R3' },
    how: ['Follow the instructions to enter the pairing state (the light will usually flash quickly).', 'With mode switch (Android / iOS / Switch / X-input), First choice Switch or X-input: Often the keys cannot be recognized in Android mode.'],
  },
};
const kindOf = (k) => KINDS[k] || KINDS.generic;

// Button function: light up the duck fork of padd(Review Three Attached 1).role is the location: south = The bottom of the four keys on the right.
// does = Solid handle; web = The button on the web controller image is different from the physical part (if it is not written, it is the same); off = The reason why this button on the web page is grayed out
const ROLLER_NOTE = '(Roller skating mode has another function)';
const FUNCS = [
  { role: 'ls', group: 'main', name: () => 'Left joystick', does: 'Walking: forward and backward, left and right translation · Head mode: head turning, head raising · Body pattern: ups and downs',
    web: 'On the web page: drag with the pressed point as the center (not wherever you press), release and return to the center' },
  { role: 'rs', group: 'main', name: () => 'Right joystick', does: 'Walk: Turn · Head mode: neck pitch, head tilt · Body pattern: leaning forward, backward, left and right' },
  { role: 'start', group: 'main', does: 'Soft / Sitting: apply force and return to standing position in a straight line; standing and maintaining: start walking (policy on); walking: stop and return to standing position (policy off))',
    web: 'On the webpage: Choose one thing to do in your current posture (what will you do if you press it now is written below the picture); walk while sitting ”stand up”’(sitstand Get up, softer - the physical handle returns to the standing position in a straight line); when walking, it stops first and then returns to the standing position (no gradient)' },
  { role: 'select', group: 'main', does: 'Short press (when releasing): force release = Emergency stop, the duck will soften, hold on; press again Start Stand back', danger: 'Press and hold 2 Seconds: Sit down, unload, shut down',
    web: 'On the web page: press to unload force (the same path as the ”unloading force” at the top, you can press it at any time); there is no shutdown on the web page' },
  { role: 'dd', group: 'main', name: () => 'Under the Cross', does: 'Sit down ↔ stand up', bind: 'dpad_down', web: 'On the web page: Press Sit, Not Sit, Walk, ”Sit” or ”Stand up”’' },
  { role: 'south', group: 'skill', does: 'Lower your head and pick it up(ground pick)', bind: 'a' },
  { role: 'west', group: 'skill', does: 'forward roll; press and hold to roll', bind: 'x' },
  { role: 'lb', group: 'skill', does: 'Left kick', bind: 'lb' },
  { role: 'rb', group: 'skill', does: 'Right kick', bind: 'rb' },
  { role: 'rt', group: 'skill', does: 'Open your mouth and click at the same time (you can move your mouth while standing, no need to walk))' },
  { role: 'lt', group: 'skill', does: 'Open mouth; keep pressing‘wheee’' },
  { role: 'north', group: 'mode', does: 'Head mode: Change the joystick to the tube head, and the body does not move; press it again to return to walking.', imu: true },
  { role: 'east', group: 'mode', does: 'Body mode: The joystick allows the standing body to tilt and squat; press it again to return to walking.' },
  { role: 'dr', group: 'other', name: () => 'Cross right', does: 'Restart all servos (overload protection tripped): first unload the whole body and then restart, then press Start Stand back',
    web: 'On the web page: Same, click to restart, no confirmation required (according to the official). The duck will soften first, hold on' },
  { role: 'du', group: 'other', name: () => 'Cross', does: 'Press and hold 3 seconds: switch to walking / Roller skates (only used if wheels are installed). One bark means walking, two barks means roller skating; return to standing position first and then change.',
    web: 'On the web: also press and hold 3 Seconds, not yet 3 Will not cut if you let go for a second; the main program will reject the roller skating model if it is not installed.' },
  { role: 'dl', group: 'other', name: () => 'Cross left', does: 'Walking mode has no effect (roller skating mode: press and hold 2 Second switching A Is the key squatting or turning?)', off: `Walking mode does not work${ROLLER_NOTE}` },
  { role: 'home', group: 'other', does: 'There is no function on the duck (the controller’s own power button)', off: 'No effect' },
  { role: 'l3', group: 'other', does: 'Walking mode has no effect (roller skating mode: test when falling to the ground and getting up from roller skating))', off: `Walking mode does not work${ROLLER_NOTE}` },
  { role: 'r3', group: 'other', does: 'No effect', off: 'No effect' },
];
const FUNC = Object.fromEntries(FUNCS.map((f) => [f.role, f]));
// The key to press the position on the picture → Backend name
const ROLE_BIND = { south: 'a', west: 'x', lb: 'lb', rb: 'rb', dd: 'dpad_down' };
const ROLE_HELD = { lt: 'lt', rt: 'rt', west: 'x' };
const MODE_CN = { drive: 'Walking', head: 'Head mode', body: 'Body Mode' };
const DRIVE_CN = { walk: 'Walking', roller: 'Roller Skating' };
const SKILL_CN = { ground_pick: 'Lower your head and pick it up', roulade: 'Forward roll', kick_left: 'Left kick', kick_right: 'Right kick', sit_toggle: 'Sit down ↔ stand up', roller_stand: 'Roller skating up' };
// Official default key bindings(fork robotd-params lib.rs:175-215, Backend pad_drive.DEFAULT_BIND Same copy); robotd of pad.bindings The modified version shall prevail.
const DEFAULT_BIND = { a: 'ground_pick', x: 'roulade', lb: 'kick_left', rb: 'kick_right', dpad_down: 'sit_toggle' };
const BIND_ROLE = { a: 'south', x: 'west', lb: 'lb', rb: 'rb', dpad_down: 'dd' };

const STEP_ICON = { ok: '✓', fail: '×', bad: '×', doing: '', todo: '', skip: '–', unk: '?' };
const fmtMs = (ms) => (ms == null ? '—' : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} seconds`);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const cx = (...xs) => xs.filter(Boolean).join(' ');

// ---------------- Schematic diagram of the handle (drawn by myself) ----------------

// Start / Select Spread out a bit on the graph (Review 3 V3: Click if they are next to each other Start Easy to click to release force), the click area is larger than the drawn one(pd-hit)
const LAYOUT = {
  xbox: { ls: [120, 100], dpad: [158, 152], face: [282, 100], rs: [243, 152], select: [172, 98], start: [228, 98], home: [200, 70] },
  switch: { ls: [120, 100], dpad: [158, 152], face: [282, 100], rs: [243, 152], select: [170, 82], start: [230, 82], home: [214, 112] },
  ps: { ls: [158, 156], dpad: [118, 100], face: [282, 100], rs: [242, 156], select: [150, 64], start: [250, 64], home: [200, 118], touch: true },
};
// Small text on the outside of each key in the picture: [x, y, text-anchor].The three shapes are arranged separately to prevent the words from pressing on the keys or other words (”press and hold” on the cross 3 seconds·”Roller skating” is not written: it can only be used with wheels, and it is crowded. There is a button in the table.);
// Leave only the width of the mobile phone Start / Select(CSS Hide the rest), these two are also positioned here.
const NOTES = {
  xbox: { select: [170, 119], start: [236, 119], x: [253, 85], dr: [185, 137, 'start'], dd: [158, 190] },
  switch: { select: [170, 64], start: [230, 64], x: [256, 85], dr: [185, 137, 'start'], dd: [158, 190] },
  ps: { select: [135, 68, 'end'], start: [250, 52], x: [250, 85], dr: [147, 104, 'start'], dd: [104, 134] },
};
const HIT_W = 34, HIT_H = 28;      // Start / Select The click area (coordinates of the image)
const BODY = 'M128 44C96 44 70 52 56 74C40 100 26 150 22 190C19 222 38 240 60 240C80 240 92 226 104 206C114 190 124 180 144 180L256 180C276 180 286 190 296 206C308 226 320 240 340 240C362 240 381 222 378 190C374 150 360 100 344 74C330 52 304 44 272 44C240 44 226 52 200 52C174 52 160 44 128 44Z';
// Two buttons on each side of the top of the handle: the front row is the shoulder buttons(LB / RB, attached to the upper edge of the housing), the row behind is the trigger(LT / RT, higher, further outside), leaving a gap in the middle
const SHOULDER = { l: { x: 80, w: 72 }, r: { x: 248, w: 72 } };            // y 26–50, The lower half is covered by the shell
const TRIGGER = { l: { x: 62, w: 62 }, r: { x: 276, w: 62 } };             // y -10–18
const SH_Y = 26, SH_H = 24, TR_Y = -10, TR_H = 28;

// ctl: Web page handle controller(useVpad given). With it, you can press the keys in the picture (doing the same job as the physical handle); without it, it’s just a schematic diagram..
// When mirroring (the physical handle is connected) live It is the button of the physical handle, and the image is only displayed along with it; when it is not mirrored live It is pressed on the web page.
function GamepadSvg({ kind, live, seen, ctl, keys }) {
  const k = kindOf(kind);
  const L = LAYOUT[k.layout] || LAYOUT.xbox;
  const b = live?.buttons || {};
  const ax = live?.axes || {};
  const on = (r) => !!b[r];
  const was = (r) => !!(seen && seen.includes(r));
  const N = NOTES[k.layout] || NOTES.xbox;
  // Keys that can be changed: backend motion.keys Pushed does subject to(A / X / LB / RB / Cross down); if not, follow the official default
  const does = (role) => {
    const row = keys?.[ROLE_BIND[role]];
    if (row && typeof row.does === 'string' && row.does) return row.does;
    const skill = DEFAULT_BIND[ROLE_BIND[role]];
    return SKILL_CN[skill] || skill || '';
  };
  const noteAt = (text, [x, y, anchor = 'middle'], extra) => html`<text class=${cx('pd-key-note', extra)} x=${x} y=${y} text-anchor=${anchor} aria-hidden="true">${text}</text>`;
  // Keys that can be pressed: role=button + aria-label(Key name + function), press / Release and hand over ctl; Cannot press add pd-key-off, <title> Write the reason (you can see it by placing the mouse over it))
  const act = (r) => {
    if (!ctl) return { info: null, props: {} };
    const info = ctl.info(r);
    const f = FUNC[r];
    const name = f?.name ? f.name() : k.names[r] || r;
    const say = `${name}: ${info.ok ? info.does : info.why}`;
    return { info, say, props: {
      role: 'button', 'aria-label': say, 'aria-disabled': info.ok ? 'false' : 'true', 'data-role': r,
      onPointerDown: (e) => ctl.down(r, e), onPointerUp: (e) => ctl.up(r, e), onPointerCancel: (e) => ctl.up(r, e),
      onLostPointerCapture: (e) => ctl.up(r, e), onContextMenu: (e) => e.preventDefault(),
    } };
  };
  const tip = (a) => (a.info ? html`<title>${a.say}</title>` : null);
  // When mirroring, the image is displaying the physical handle: it is not grayed out (it is just that the click on the web page does not close it), title It says)
  const offc = (a) => a.info && !a.info.ok && !ctl.mirror && 'pd-key-off';
  const cls = (r, a, extra) => cx('pd-key', on(r) && 'pd-on', was(r) && 'pd-seen', r === 'select' && 'pd-estop',
    a.info && 'pd-press', offc(a), extra);
  const scale = (e) => (e.currentTarget.ownerSVGElement || e.currentTarget).getBoundingClientRect().width / 400;
  const stick = (r, [x0, y0], x, y, press) => {
    const t = 12;
    const a = act(r);
    const side = r === 'ls' ? 'l' : 'r';
    // The joystick base in the picture: you can press the mouse from anywhere; the touch screen only recognizes the transparent one on the middle round cap HTML(pd-ov, below), the one on the base is scrolling the page (review O2)
    const sp = ctl ? { role: 'button', 'aria-label': a.say, 'data-role': r, onContextMenu: (e) => e.preventDefault(),
      onPointerDown: (e) => ctl.stickDown(side, e, scale(e) * STICK_TRAVEL, false), onPointerMove: (e) => ctl.stickMove(side, e),
      onPointerUp: (e) => ctl.stickUp(side, e), onPointerCancel: (e) => ctl.stickUp(side, e),
      onLostPointerCapture: (e) => ctl.stickUp(side, e) } : {};
    return html`<g class=${cx('pd-stick', on(press) && 'pd-on', was(r) && 'pd-seen', a.info && 'pd-press', offc(a))} ...${sp}>
      <circle class="pd-stick-base" cx=${x0} cy=${y0} r="27"></circle>
      <circle class="pd-stick-cap" cx=${x0 + clamp(x || 0, -1, 1) * t} cy=${y0 + clamp(y || 0, -1, 1) * t} r="17"></circle>
      <text x=${x0} y=${y0 + 44} class="pd-cap">${r === 'ls' ? 'L' : 'R'}</text>
      ${ctl ? html`<circle class="pd-hit" cx=${x0} cy=${y0} r="34"></circle>` : null}${tip(a)}
    </g>`;
  };
  const face = ([x0, y0]) => [['north', 0, -23], ['south', 0, 23], ['west', -23, 0], ['east', 23, 0]].map(([r, dx, dy]) => {
    const a = act(r);
    return html`<g class=${cls(r, a)} ...${a.props}>
      <circle cx=${x0 + dx} cy=${y0 + dy} r="11.5"></circle>
      <text x=${x0 + dx} y=${y0 + dy + 4}>${k.names[r]}</text>${tip(a)}</g>`;
  });
  const dkey = (r, x, y, w, h) => {
    const a = act(r);
    return html`<g class=${cls(r, a)} ...${a.props}><rect x=${x} y=${y} width=${w} height=${h} rx="3"></rect>${tip(a)}</g>`;
  };
  const dpad = ([x0, y0]) => html`<g>
    ${dkey('du', x0 - 7, y0 - 25, 14, 18)}${dkey('dd', x0 - 7, y0 + 7, 14, 18)}
    ${dkey('dl', x0 - 25, y0 - 7, 18, 14)}${dkey('dr', x0 + 7, y0 - 7, 18, 14)}
    <rect class="pd-dpad-mid" x=${x0 - 7} y=${y0 - 7} width="14" height="14"></rect></g>`;
  // Trigger: Press as deep as you want to fill in from bottom to top; digital trigger(Switch of ZL / ZR)Press it and it will be full.
  const trig = (r, side) => {
    const { x, w } = TRIGGER[side];
    const v = clamp(ax[r] ?? (on(r) ? 1 : 0), 0, 1);
    const pressed = on(r) || v > 0.5;
    const a = act(r);
    // Words: When the full button is not pressed, the words are black with white borders (you can see them clearly on a half black and half white background). When the full button is pressed, the letters are white.
    return html`<g class=${cx('pd-key', 'pd-trig', pressed && 'pd-on', was(r) && 'pd-seen', v > 0.95 && 'pd-trig-hi', a.info && 'pd-press', offc(a))} ...${a.props}>
      <rect x=${x} y=${TR_Y} width=${w} height=${TR_H} rx="9"></rect>
      ${v > 0.02 ? html`<rect class="pd-fill" x=${x} y=${TR_Y + TR_H * (1 - v)} width=${w} height=${TR_H * v} rx=${v > 0.3 ? 9 : 3}></rect>` : null}
      <text x=${x + w / 2} y=${TR_Y + 18}>${k.names[r]}</text>${tip(a)}</g>`;
  };
  const shoulder = (r, side) => {
    const { x, w } = SHOULDER[side];
    const a = act(r);
    return html`<g class=${cls(r, a, 'pd-shoulder')} ...${a.props}>
      <rect x=${x} y=${SH_Y} width=${w} height=${SH_H} rx="10"></rect>
      <text x=${x + w / 2} y=${SH_Y + 12.5}>${k.names[r]}</text>${tip(a)}</g>`;
  };
  const small = (r, [x0, y0], text) => {
    const a = act(r);
    return html`<g class=${cls(r, a)} ...${a.props}><rect x=${x0 - 13} y=${y0 - 7} width="26" height="14" rx="7"></rect>
      <text x=${x0} y=${y0 + 3.5} class="pd-small">${text}</text>
      ${ctl ? html`<rect class="pd-hit" x=${x0 - HIT_W / 2} y=${y0 - HIT_H / 2} width=${HIT_W} height=${HIT_H} rx="8"></rect>` : null}${tip(a)}</g>`;
  };
  const home = () => {
    const a = act('home');
    return html`<g class=${cls('home', a)} ...${a.props}><circle cx=${L.home[0]} cy=${L.home[1]} r="10"></circle>${tip(a)}</g>`;
  };
  const mode = ctl?.mode && ctl.mode !== 'drive' ? MODE_CN[ctl.mode] : null;
  // Transparency overlaid on the image HTML Block (censored O2): The entire picture can be used to scroll the page on the mobile phone(touch-action: pan-y), Round cap with only two rockers and Select
  // The click area does not allow scrolling(touch-action: none).SVG on child elements touch-action It has not been verified whether each browser recognizes it, so use HTML Block touch.
  // Position according to the coordinates of the picture(viewBox 0 -16 400 266)Change to percentage; it will work just as well if you click here with the mouse.
  const pct = (x, y, w, h) => ({ left: `${(x / 400) * 100}%`, top: `${((y + 16) / 266) * 100}%`, width: `${(w / 400) * 100}%`, height: `${(h / 266) * 100}%` });
  const travel = (e) => (e.currentTarget.parentElement.getBoundingClientRect().width / 400) * STICK_TRAVEL;
  const ovStick = (r, [x0, y0]) => {
    const side = r === 'ls' ? 'l' : 'r';
    return html`<span class="pd-ov pd-ov-stick" data-ov=${r} aria-hidden="true" style=${pct(x0 - STICK_GRAB, y0 - STICK_GRAB, STICK_GRAB * 2, STICK_GRAB * 2)}
      onContextMenu=${(e) => e.preventDefault()}
      onPointerDown=${(e) => ctl.stickDown(side, e, travel(e), true)} onPointerMove=${(e) => ctl.stickMove(side, e)}
      onPointerUp=${(e) => ctl.stickUp(side, e)} onPointerCancel=${(e) => ctl.stickUp(side, e)}
      onLostPointerCapture=${(e) => ctl.stickUp(side, e)}></span>`;
  };
  const [sx, sy] = L.select;
  return html`<div class="pd-svgbox">
    <svg class=${cx('pd-svg', ctl && 'pd-svg-live')} viewBox="0 -16 400 266" role=${ctl ? 'group' : 'img'}
    aria-label=${ctl ? `${k.label}: The keys in the picture can be pressed, just like the physical controller` : `${k.label}Schematic diagram, the pressed key will turn black`} onContextMenu=${ctl ? (e) => e.preventDefault() : undefined}>
    ${trig('lt', 'l')}${trig('rt', 'r')}
    ${shoulder('lb', 'l')}${shoulder('rb', 'r')}
    <path class="pd-body" d=${BODY}></path>
    ${L.touch ? html`<rect class="pd-touch" x="168" y="54" width="64" height="40" rx="8"></rect>` : null}
    ${mode ? html`<g class="pd-modetag"><rect x="164" y="22" width="72" height="20" rx="10"></rect><text x="200" y="36">${mode}</text></g>` : null}
    ${stick('ls', L.ls, ax.lx, ax.ly, 'l3')}
    ${stick('rs', L.rs, ax.rx, ax.ry, 'r3')}
    ${dpad(L.dpad)}
    ${face(L.face)}
    ${small('select', L.select, k.names.select.length > 2 ? '' : k.names.select)}
    ${small('start', L.start, k.names.start.length > 2 ? '' : k.names.start)}
    ${home()}
    ${noteAt('Open your mouth', [56, 7, 'end'])}
    ${noteAt('Open your mouth·Ga', [344, 7, 'start'])}
    ${noteAt(does('lb'), [74, 41, 'end'])}
    ${noteAt(does('rb'), [326, 41, 'start'])}
    ${noteAt('Head mode', [282, 60])}
    ${noteAt('Body Mode', [321, 104, 'start'])}
    ${noteAt(does('south'), [321, 129, 'start'])}
    ${noteAt(does('west'), N.x)}
    ${noteAt(`Stand / Model takeover`, N.start, 'pd-key-note-main')}
    ${noteAt('Relieve force (emergency stop))', N.select, 'pd-key-note-main pd-note-danger')}
    ${noteAt('Restart the servo', N.dr)}
    ${noteAt(does('dd'), N.dd)}
    </svg>
    ${ctl ? html`${ovStick('ls', L.ls)}${ovStick('rs', L.rs)}
      <span class="pd-ov pd-ov-select" data-ov="select" aria-hidden="true" style=${pct(sx - HIT_W / 2, sy - HIT_H / 2, HIT_W, HIT_H)}
        onContextMenu=${(e) => e.preventDefault()} onPointerDown=${(e) => ctl.down('select', e)}
        onPointerUp=${(e) => ctl.up('select', e)} onPointerCancel=${(e) => ctl.up('select', e)}></span>` : null}
  </div>`;
}

// ---------------- Button table (press the words printed on this controller) ----------------

function KeyName({ f, k }) {
  const n = f.name ? f.name() : k.names[f.role];
  return html`<span class="pd-chip">${n}</span>`;
}

function Legend({ kind, live, bindings, imuHead }) {
  const k = kindOf(kind);
  const b = live?.buttons || {};
  const ax = live?.axes || {};
  const moved = (r) => (r === 'ls' ? Math.hypot(ax.lx || 0, ax.ly || 0) > 0.25 : r === 'rs' ? Math.hypot(ax.rx || 0, ax.ry || 0) > 0.25
    : r === 'lt' || r === 'rt' ? (ax[r] || 0) > 0.3 : false);
  const bound = (f) => {
    const x = f.bind && (bindings || []).find((y) => y.button === f.bind);
    if (!x || !x.overridden) return null;
    return x.skill ? `changed to: ${SKILL_CN[x.skill] || x.skill}${x.error ? `(${x.error})` : ''}` : 'This key is turned off';
  };
  // Y: Duck up robotd.toml Open [pad_imu_head_control], When the controller has a gyroscope, the physical controller Y ”The head follows the posture of the controller”’(fork padd:1044-1093).
  // Browser has no handle gesture: on web page Y Always a ”rocker tube head” (Review 3 V18)
  const does = (f) => {
    if (f.imu && imuHead) return 'Physical controller: The head follows the posture of the controller (the controller must have a gyroscope), and the joystick walks as usual; press the head again and stop there.';
    return bound(f) || f.does;
  };
  const web = (f) => (f.imu ? (imuHead ? 'On the web page: Joystick tube head (the browser cannot get the handle))' : imuHead == null ? 'On the web page: The joystick tube head (the physical handle is turned on or not, the ”gyro tube head” is not read))' : null)
    : f.off ? `On the web page: gray(${f.off})` : f.web);
  const row = (f) => html`<div class=${cx('pd-row', (b[f.role] || moved(f.role)) && 'pd-on')}>
    <${KeyName} f=${f} k=${k} />
    <span class="pd-does">${does(f)}${f.danger ? html`<br /><b class="pd-danger">${f.danger}</b>` : null}
      ${web(f) ? html`<small class="pd-web">${web(f)}</small>` : null}</span>
  </div>`;
  const group = (g) => FUNCS.filter((f) => f.group === g).map(row);
  return html`<div class="pd-legend">
    <div class="pd-legend-h">Commonly used</div>${group('main')}
    <div class="pd-legend-h">Skill</div>${group('skill')}
    <div class="pd-legend-h">Switch the joystick to control what</div>${group('mode')}
    <details class="pd-other"><summary>Other buttons</summary>${group('other')}</details>
    ${k.layout === 'switch' ? html`<p class="pd-note">Switch Class handle A and B The position of Xbox It’s the other way around. Calculated by position inside and outside the table: the four keys on the right ”the bottom one”‘A’Work, printed on the handle is ${k.names.south}.The duck needs to be checked again..</p>` : null}
    ${live?.device?.keys_unverified ? html`<p class="pd-note">Xbox gamepad X, Y The position of the two keys is inferred and has not been checked on the duck: press X If the light on the hour chart is Y, tell us.</p>` : null}
    ${live?.other?.length ? html`<p class="pd-note">Still pressing a key that is not in the table: ${live.other.join(', ')}(padd I don’t necessarily recognize it; it’s probably an extra button for this controller.)</p>` : null}
  </div>`;
}

// ---------------- Header: Model · Connected · Emergency stop is valid ----------------

function Summary({ pad }) {
  const s = pad?.status || {};
  const live = pad?.live || {};
  const act = s.active;
  const es = pad?.estop || {};
  const name = act ? act.name || 'gamepad' : live.state === 'attached' ? live.device?.name || 'gamepad' : null;
  const mark = es.state === 'ok' ? html`<span class="pd-ok">Valid ✓</span>`
    : es.state === 'unknown' ? html`<span class="pd-unk">Not checked yet ?</span>` : html`<span class="pd-bad">Invalid ×</span>`;
  // Write ”handle emergency stop” and separate it from ”unloading” in the top column (review O7); Handle grid with instrument strap, Getting Started List No. 3, 4 Use the same step status / estop
  if (!s.known && live.state !== 'attached') return html`<span class="pd-sum">${s.error ? 'Unable to read handle status' : 'Reading controller status…'}${' · Emergency stop of handle'}${mark}</span>`;
  const tail = name ? ' · Connected' : (s.pads || []).length ? ` · Matched ${(s.pads || []).length} none, none connected` : '';
  return html`<span class="pd-sum"><b>${name || 'No handle attached'}</b>${tail}${' · Emergency stop of handle'}${mark}</span>`;
}

function EStopChecks({ pad }) {
  const checks = pad?.estop?.checks || [];
  return html`<ul class="pd-checks">${checks.map((c) => {
    const s = c.ok === true ? 'ok' : c.ok === false ? 'bad' : 'unk';
    return html`<li class=${'pd-s-' + s}>
      <span class="pd-mark">${STEP_ICON[s]}</span>
      <span>${c.label}${c.why ? html`<small>${c.why}</small>` : null}</span></li>`;
  })}</ul>`;
}

// ---------------- Test emergency stop: the torque is on when pressed + After releasing, the readback torque is turned off. It only counts if you have both. ✓ ----------------

const TEST_STEPS = [
  ['torque', 'Hold the duck (or place it on a shelf) and press the handle Start Make it stand up'],
  ['press', 'Short press Select(Don’t hold: Press and hold 2 Seconds will sit down and shut down)'],
  ['readback', 'Waiting for the main program to read back: Torque is off'],
];
const TEST_AT = { need_torque: 0, armed: 1, pressed: 1, released: 2 };              // Which step are you at now?
const FAIL_AT = { torque: 0, press: 1, early_off: 1, long: 1, pressed_off: 1, pressed_unknown: 1, readback: 2, relax: 2, studio: 2 };
function testStepState(t, i) {
  if (t.state === 'passed') return 'ok';
  if (t.state === 'failed') {
    const f = FAIL_AT[t.failed_at] ?? 2;
    return i < f ? 'ok' : i === f ? 'fail' : 'todo';
  }
  const at = TEST_AT[t.state];
  if (at === undefined) return 'todo';
  return i < at ? 'ok' : i === at ? 'doing' : 'todo';            // Select Still pressing the time number 2 The step is still ”in progress” (review 18b)
}

function EStopTest({ pad, op }) {
  const t = pad?.estop_test || { state: 'idle' };
  const ok = pad?.estop?.ok;
  const running = !['idle', 'passed', 'failed'].includes(t.state);
  return html`<section class="board pd-card" id="pd-estop" tabIndex="-1">
    <h3>Is the emergency stop of the handle effective?</h3>
    <${EStopChecks} pad=${pad} />
    <div class="pd-test">
      ${t.state === 'idle' ? html`<p class="pd-small-p">All of the above ✓ It only means ”the road is open”. Really click once Select, Only when you see that the servo is really losing its force can you consider it a test..</p>` : null}
      ${t.state !== 'idle' ? html`<ol class="pd-steps">${TEST_STEPS.map(([key, text], i) => {
        const s = testStepState(t, i);
        return html`<li class=${'pd-s-' + s}><span class="pd-mark">${STEP_ICON[s] || ''}</span><span>${text}
          ${key === 'press' && t.state === 'pressed' ? html`<small>Press ${t.held_s ?? 0} seconds...release</small>` : null}</span></li>`;
      })}</ol>` : null}
      ${t.why && running ? html`<p class="pd-small-p">${t.why}</p>` : null}
      ${t.held_long && running ? html`<div class="banner warn" role="status"><b>Select You have held it down for too long. Release it quickly.</b><span class="more">Press full 2 The second duck will sit down and shut down, this time does not count..</span></div>` : null}
      ${t.state === 'passed' ? html`<div class="pd-result pd-good">✓ Emergency stop tested: Release Select Readback unloading force ${fmtMs(t.ms)}.<br />Press again Start Let it stand back.</div>` : null}
      ${t.state === 'failed' ? html`<div class="pd-result pd-fail"><b>× Failed: ${t.why || 'Unknown reason'}</b>${t.fix ? html`<br />${t.fix}` : null}</div>` : null}
      <div class="pd-btns">
        ${running
          ? html`<button class="btn-light" onClick=${() => op({ op: 'estop_test', action: 'cancel' })}>Something unexpected happened</button>`
          : html`<button class="btn-dark" id="pd-estop-btn" disabled=${!ok} title=${ok ? '' : 'All of the above ✓ Talent test'} onClick=${() => op({ op: 'estop_test', action: 'start' })}>${t.state === 'idle' ? 'Test an emergency stop' : 'Test again'}</button>`}
      </div>
    </div>
  </section>`;
}

// ---------------- Pairing Wizard ----------------

function bars(rssi) {
  if (typeof rssi !== 'number') return html`<span class="pd-bars" title="Its signal was not seen in this search (previously matched, recorded on the duck)">—</span>`;
  const n = rssi >= -60 ? 3 : rssi >= -75 ? 2 : 1;
  return html`<span class="pd-bars" title=${`Signal ${rssi} dBm`}>${[1, 2, 3].map((i) => html`<i class=${i <= n ? 'pd-on' : ''} style=${{ height: `${4 + i * 3}px` }}></i>`)}</span>`;
}

function DeviceList({ devices, picked, busy, op }) {
  const [showAll, setShowAll] = useState(false);
  const pads = devices.filter((d) => d.pad);
  const others = devices.filter((d) => !d.pad);
  const row = (d) => html`<div class=${cx('pd-dev', picked === d.mac && 'pd-sel')} key=${d.mac}>
    ${bars(d.rssi)}
    <span class="pd-dev-name"><b>${d.name || '(Haven’t got a name yet)'}</b><small class="num">${d.mac}${d.kind_label ? ` · ${d.kind_label}` : ''}</small></span>
    <span class="pd-tags">
      ${d.pad ? html`<span class="pd-tag">gamepad</span>` : html`<span class="pd-tag pd-gray">${d.why_not || 'Not like a handle'}</span>`}
      ${d.paired ? html`<span class="pd-tag pd-gray">Matched</span>` : null}
      ${d.connected ? html`<span class="pd-tag pd-gray">connected</span>` : null}
    </span>
    <button class=${d.pad ? 'btn-dark' : 'btn-light'} disabled=${busy} title=${busy ? 'Still searching: wait until it finishes searching before clicking' : ''} onClick=${() => op({ op: 'pair', mac: d.mac }, 180000)}>Match this</button>
  </div>`;
  return html`<div class="pd-devs">
    ${pads.length ? pads.map(row) : html`<div class="pd-empty">The handle has not been found yet. Is the light on the handle flashing quickly??</div>`}
    ${others.length ? html`<button class="pd-link" onClick=${() => setShowAll(!showAll)}>${showAll ? 'Close' : `And more ${others.length} A Bluetooth device that doesn’t look like a controller`}</button>` : null}
    ${showAll ? others.map(row) : null}
  </div>`;
}

function Wizard({ w, op, kind, setKind, onClose }) {
  const st = w?.state || 'idle';
  const busy = st === 'running';
  const k = kindOf(kind);
  const steps = w?.steps || [];
  const err = w?.error;
  const cfgBusy = w?.configd_busy_s;
  return html`<section class="board pd-card pd-wizard" id="pd-wizard" tabIndex="-1">
    <div class="pd-card-h"><h3>Pair a new controller</h3>
      ${!busy ? html`<button class="pd-link" onClick=${onClose}>Turn off</button>` : null}</div>
    ${cfgBusy ? html`<div class="banner warn" role="status"><b>configd The last pairing has not been completed yet</b><span class="more">It won’t stop, it will last about ${cfgBusy} seconds, no more allocation can be done before completion.</span></div>` : null}
    ${st === 'idle' ? html`
      <div class="pd-kinds" role="radiogroup" aria-label="Handle type">
        ${Object.entries(KINDS).map(([key, x]) => html`<button role="radio" aria-checked=${kind === key} class=${kind === key ? 'pd-on' : ''} onClick=${() => setKind(key)}>${x.label}</button>`)}
      </div>
      <ol class="pd-how">${k.how.map((s) => html`<li>${s}</li>`)}</ol>
      <div class="pd-btns">
        <button class="btn-dark" disabled=${!!cfgBusy} onClick=${() => op({ op: 'scan', seconds: 12 }, 30000)}>The light is flashing, start searching</button>
        <button class="btn-light" disabled=${!!cfgBusy} title="According to the official robotctl pad pair: Do not make a list, automatically select the one in the matching state" onClick=${() => op({ op: 'pair' }, 180000)}>Direct matching (automatic selection)</button>
      </div>
      <p class="pd-small-p">Search approx. 12 seconds. duck when searching WiFi It may be stuck (Bluetooth and WiFi It’s the same chip). Ducks cannot be searched while they are walking.</p>
      ${w.helper_available === false ? html`<p class="pd-small-p"><b>There is no new version of the assistant</b>: This board needs to be stopped before it is equipped with a new handle. btd, Studio Can’t do it, maybe not worthy. Reinstall the assistant, or run it on Duck <code>sudo robotctl pad pair</code>.</p>`
        : w.helper_available === true ? html`<p class="pd-small-p">New version of matching assistant: official <code>robotctl pad pair</code>, Will stop first btd, Restart Bluetooth.</p>`
        : html`<p class="pd-small-p">The new version of the assistant will use the official <code>robotctl pad pair</code>(Stop first btd, Restart Bluetooth). The board may not be worthy without it: reinstall the assistant, or run it on duck <code>sudo robotctl pad pair</code>.</p>`}
      ` : html`
      <ol class="pd-steps">${steps.map((s) => html`<li class=${'pd-s-' + s.state}>
        <span class="pd-mark">${STEP_ICON[s.state] || ''}</span>
        <span>${s.label}${s.note ? html`<small>${s.note}</small>` : null}</span></li>`)}</ol>
      ${w.phase === 'scan' || w.phase === 'pick' ? html`<${DeviceList} devices=${w.devices || []} picked=${w.picked} busy=${busy} op=${op} />` : null}
      ${err ? html`<div class="pd-err" role="alert">
        <b>${err.msg}</b>
        ${err.fix ? html`<div>What to do: ${err.fix}</div>` : null}
        ${err.raw ? html`<details><summary>Original text</summary><code>${err.raw}</code></details>` : null}
      </div>` : null}
      ${w.phase === 'keys' && st !== 'done' ? html`<p class="pd-small-p">Press each button once and push both joysticks once. The pressed keys on the handle picture above will turn into light strokes.</p>` : null}
      ${st === 'done' ? html`<div class="pd-result pd-good">✓ Ready: ${w.result_name || 'gamepad'}.After restarting the duck, it will connect back on its own (just turn on the controller)).</div>` : null}
      <div class="pd-btns">
        ${busy ? html`<button class="btn-light" onClick=${() => op({ op: 'cancel' })}>Stop</button>` : null}
        ${w.phase === 'pick' && !busy ? html`<button class="btn-light" disabled=${!!cfgBusy} onClick=${() => op({ op: 'scan', seconds: 12 }, 30000)}>Search again</button>` : null}
        ${w.phase === 'keys' && st !== 'done' ? html`<button class="btn-dark" onClick=${() => op({ op: 'keys_done' })}>All the keys are pressed correctly, completed.</button>` : null}
        ${st === 'failed' ? html`<button class="btn-dark" disabled=${!!cfgBusy} onClick=${() => op(w.retry || { op: 'scan', seconds: 12 }, 180000)}>Try again</button>` : null}
        ${!busy ? html`<button class="btn-light" onClick=${() => op({ op: 'wizard_reset' })}>${st === 'done' ? 'OK' : 'Start from scratch'}</button>` : null}
      </div>
      ${w.via ? html`<p class="pd-small-p">The matching method is: ${w.via}${w.elapsed_s != null ? ` · Used ${w.elapsed_s.toFixed(0)} seconds` : ''}</p>` : null}`}
  </section>`;
}

// ---------------- Matched handle ----------------

function KnownPads({ pad, op }) {
  const pads = pad?.status?.pads || [];
  if (!pads.length) return null;
  const forget = (p) => {
    const lines = [`Forget ${p.name || p.mac}?`, ''];
    if (p.connected) lines.push('It is connected now: after forgetting it, it will disconnect immediately and the duck will stop immediately (we changed it padd Will also make it sit). Help the duck first.', '');
    lines.push('Delete only the duck side. The controller itself still remembers the duck. If you want to pair it again in the future, you must first put the controller into the pairing state again..');
    if (window.confirm(lines.join('\n'))) op({ op: 'forget', mac: p.mac });
  };
  return html`<section class="board pd-card" id="pd-known" tabIndex="-1">
    <h3>Duck remembers the handle</h3>
    ${pads.map((p) => html`<div class="pd-dev" key=${p.mac}>
      <span class=${cx('pd-dot', p.connected && 'pd-on')}></span>
      <span class="pd-dev-name"><b>${p.name || '(No name)'}</b><small class="num">${p.mac}</small></span>
      <span class="pd-tags">
        <span class="pd-tag pd-gray">${p.connected ? 'connected' : 'Not connected'}</span>
        ${p.trusted ? null : html`<span class="pd-tag pd-warn" title="It works now, but it will not connect itself after restarting the duck.">No trust</span>`}
      </span>
      ${p.trusted ? null : html`<button class="btn-light" onClick=${() => op({ op: 'pair', mac: p.mac }, 180000)}>Repair</button>`}
      <button class="btn-light" onClick=${() => forget(p)}>Forget</button>
    </div>`)}
    <p class="pd-small-p">‘Not connected: Open the handle and it will connect by itself (no need to configure it again)).</p>
  </section>`;
}

// ---------------- Web page controller: a controller shared by the keys in the picture, two joysticks, and the keyboard ----------------

const TEXT_TYPES = ['text', 'password', 'search', 'email', 'number', 'tel', 'url'];
const typing = (el) => !!el && (el.isContentEditable || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT'
  || (el.tagName === 'INPUT' && TEXT_TYPES.includes((el.type || 'text').toLowerCase())));
// The keyboard just walks (head / Body mode does not respond: head full rod default 2.5 rad, Click W Hit the head to the end, review three V2).No more arrow keys:
// After the switch is turned off, if people press the direction keys to scroll the page, the duck will move away.
const KEYMAP = { KeyW: ['ly', -1], KeyS: ['ly', 1], KeyA: ['lx', -1], KeyD: ['lx', 1], KeyQ: ['rx', -1], KeyE: ['rx', 1] };
const ZERO = { lx: 0, ly: 0, rx: 0, ry: 0 };
const dz = (v) => (Math.abs(v) < DZ ? 0 : v);
const MIRROR_WHY = 'The physical handle is connected: the picture is only displayed with it, and the page is not closed when pressed.(Select Still capable of offloading force)';

// Reading: with backend pad_drive.sticks_to_intent The same set of formulas (the backend shall prevail, this is just to let people see what is being posted now))
function readout(mode, f, lim, head) {
  const LX = dz(f.lx), LY = -dz(f.ly), RX = dz(f.rx), RY = -dz(f.ry);
  if (mode === 'head') return [['Neck', RY * head, 'rad'], ['lower head', -LY * head, 'rad'], ['Turn around', -LX * head, 'rad'], ['tilt head', RX * head, 'rad']];
  if (mode === 'body') {
    return [['High and Low', LY * (LY >= 0 ? 1.0 : 2.5), 'cm'], ['Lean forward and backward', clamp(RY * 0.2618, -0.26, 0.26), 'rad'],
      ['Lean left or right', clamp(RX * 0.2618, -0.26, 0.26), 'rad']];
  }
  return [['before and after', LY * lim.v, 'm/s'], ['Pan', -LX * lim.v, 'm/s'], ['Turn', -RX * lim.w, 'rad/s']];
}

// The status of the web handle is here: joystick (press pointerId separate notes, two can be dragged at the same time), keyboard, key pressed(LT / RT / X), Mode (walking / Head / body).
// Keys on the diagram(GamepadSvg), The two joysticks and keyboards in the picture all move the same, no matter who moves them. Rules (Review 3)):
// - Joystick relative: centered on the pressed point(V2), 0.1 Dead zone; press and hold to fire(10 Hz), Return to the middle and send once stop.
// - The keyboard only works when there is focus in the remote control area (handle picture), and it is released when it loses focus.(V2).
// - Cut pages, window is out of focus, the page goes to the background, rolls out of the handle, the physical handle is connected, someone else takes over: release all (the joystick returns 0, Release the key and exit the header / Body Mode).
//   Leaving the controller area(padActivity.active from true to false) returned drive {on:false}, Send it back drive {open}(Overview rearrangement review O1).
// - Touch screen to prevent accidental touch (review O2): The joystick only recognizes pressing from the starting area near the round cap in the picture; the page has just scrolled 0.5 Pressing within seconds will not be recognized; pressing the key in the picture 0.12 It is not pressed until there is no movement for a few seconds..
//   Select Exception: Press to release force, you can press at any time (three V3).
// - The mode is subject to the backend(V6): The backend exits the mode for this page (unloading, policy stopped, timeout...), and the page returns to walking. The joystick you are holding needs to be released and pressed again..
function useVpad({ pad, st, link }) {
  const v = pad?.virtual || {};
  const m = pad?.motion || {};
  const mirror = !!v.mirror;
  const d = v.driver;
  const locked = !!(d && !d.mine);
  const usable = !!pad?.motion && !mirror && !locked;
  const [axes, setAxes] = useState(ZERO);
  const [pressedView, setPressedView] = useState(() => new Set());
  const [heldView, setHeldView] = useState(() => new Set());
  const [mode, setModeView] = useState('drive');
  const [msg, setMsg] = useState(null);
  const [kbOn, setKbOn] = useState(false);
  const R = useRef(null);
  if (!R.current) {
    R.current = { sticks: { l: { pid: null, x: 0, y: 0 }, r: { pid: null, x: 0, y: 0 } }, kb: new Map(), held: new Set(),
      pressed: new Set(), mode: 'drive', modeAt: 0, lastNonZero: false, timer: null, keysTimer: null, alive: true };
  }
  const S = R.current;
  Object.assign(S, { usable, pad, st, mirror, locked, d });

  const say = (text, bad = true) => setMsg(text ? { text, bad, at: performance.now() } : null);
  const cmd = (args, t = 2000) => link.cmd('pad.op', args, t);
  const whyNot = () => (S.mirror ? MIRROR_WHY : S.locked ? `${S.d?.by || 'Another page'}Controlling: wait for it to let go, or click ”Take over” below’`
    : 'The status of the duck has not been received yet');
  const press = (role) => { S.pressed.add(role); setPressedView(new Set(S.pressed)); };
  const unpress = (role) => { if (S.pressed.delete(role)) setPressedView(new Set(S.pressed)); };

  // ---- Joystick ----
  const frame = () => {
    const f = { lx: S.sticks.l.x, ly: S.sticks.l.y, rx: S.sticks.r.x, ry: S.sticks.r.y };
    if (S.mode === 'drive') for (const code of S.kb.keys()) { const [axis, val] = KEYMAP[code]; f[axis] = val; }
    return f;
  };
  const isZero = (f) => Math.max(Math.abs(f.lx), Math.abs(f.ly), Math.abs(f.rx), Math.abs(f.ry)) < DZ;
  const r3 = (x) => Math.round(x * 1000) / 1000 || 0;
  const send = async () => {
    const f = frame();
    if (isZero(f) || !S.usable) { kick(); return; }
    S.lastNonZero = true;
    const sentMode = S.mode;
    const r = await cmd({ op: 'sticks', mode: sentMode, lx: r3(f.lx), ly: r3(f.ly), rx: r3(f.rx), ry: r3(f.ry), seq: nextSeq() });
    if (!S.alive) return;
    if (!r.ok) { say(r.reason || r.error || 'Not sent out'); return; }
    const dd = r.data || {};
    if (dd.dropped && dd.mode && dd.mode !== S.mode && sentMode === S.mode && performance.now() - S.modeAt > MODE_GRACE_MS) adopt(dd.mode, dd.dropped);
    else if (dd.dropped && S.mode !== 'drive') say(dd.dropped, false);
  };
  // There is input: send one frame immediately, and then every 100 ms One frame (drag without pressing pointermove frequency); return to the middle and send once stop
  function kick() {
    const f = frame();
    setAxes(f);
    if (isZero(f) || !S.usable) {
      if (S.timer) { clearInterval(S.timer); S.timer = null; }
      if (S.lastNonZero) { S.lastNonZero = false; cmd({ op: 'stop', seq: nextSeq() }); }
      return;
    }
    if (!S.timer) { S.timer = setInterval(send, SEND_MS); send(); }
  }
  const voidSticks = () => {
    for (const side of ['l', 'r']) { const s = S.sticks[side]; if (s.pid != null) s.void = true; s.x = 0; s.y = 0; }
    S.kb.clear();
    kick();
  };
  const focusZone = (e) => {
    const z = e.currentTarget?.closest && e.currentTarget.closest('.pd-zone');
    if (z && document.activeElement !== z) z.focus({ preventScroll: true });
  };
  const stickDown = (side, e, k, center = true) => {
    if (e.button > 0) return;
    // Touch screen: Only those who start from the round cap in the middle will be recognized (those who start from the base are mostly scrolling the page), and those who have just scrolled the page will not be recognized (review O2).No preventDefault: Let it go
    if (isTouch(e) && (!center || scrolledRecently())) return;
    if (!ACT.active) return;                      // The handle is not on the screen (cut away, rolled away): do not close
    e.preventDefault(); focusZone(e);
    if (!S.usable) { say(whyNot(), false); return; }
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch { /* Some browsers do not have it */ }
    S.sticks[side] = { pid: e.pointerId, ox: e.clientX, oy: e.clientY, k: Math.max(8, k), x: 0, y: 0, void: false };
  };
  const stickMove = (side, e) => {
    const s = S.sticks[side];
    if (s.pid !== e.pointerId || s.void) return;
    let x = (e.clientX - s.ox) / s.k, y = (e.clientY - s.oy) / s.k;
    const n = Math.hypot(x, y);
    if (n > 1) { x /= n; y /= n; }
    s.x = x; s.y = y;
    kick();
  };
  const stickUp = (side, e) => {
    if (S.sticks[side].pid !== e.pointerId) return;
    S.sticks[side] = { pid: null, x: 0, y: 0 };
    kick();
  };

  // ---- Key pressed: LT / RT / X(keys Passage, review three V4) ----
  const sendKeys = async (down = []) => {
    const r = await cmd({ op: 'keys', held: [...S.held], down, seq: nextSeq() });
    if (!S.alive) return;
    const drop = (k) => { S.held.delete(k); unpress(k === 'x' ? 'west' : k); };
    if (!r.ok) { down.forEach(drop); say(r.reason || r.error || 'Not pressed'); }
    else if (r.data?.ended?.length) { r.data.ended.forEach(drop); say('The back end stopped the pressed key (relieved force, was taken over or broken): release it and press it again', false); }
    setHeldView(new Set(S.held));
    if (!S.held.size && S.keysTimer) { clearInterval(S.keysTimer); S.keysTimer = null; }
  };
  const holdKey = (k) => {
    if (!ACT.active) return;
    S.held.add(k); setHeldView(new Set(S.held));
    sendKeys([k]);
    if (!S.keysTimer) S.keysTimer = setInterval(() => { if (S.held.size) sendKeys(); }, HOLD_MS);
  };
  const releaseKey = (k) => { if (!S.held.delete(k)) return; setHeldView(new Set(S.held)); sendKeys(); };

  // ---- Mode: Y / B ----
  function adopt(serverMode, why) {
    S.mode = serverMode; S.modeAt = performance.now(); setModeView(serverMode);
    voidSticks();
    if (why) say(why, false);
    // Follow the backend to return to walking: reply ”walk”, the backend will know that the page has been seen, and then click Y / B Just get in (censorship R3: Didn’t go back to the previous “Enter Mode”’
    // The backend assumes that it did not see the exit heartbeat and does not accept it.)
    if (serverMode === 'drive') cmd({ op: 'mode', mode: 'drive', seq: nextSeq() });
  }
  const setMode = async (next, why) => {
    if (next === S.mode) return;
    S.mode = next; S.modeAt = performance.now(); setModeView(next);
    voidSticks();                                   // Change mode: The rocker you are pressing is invalid. You need to release it and press it again (otherwise, the hand pushing your head will change to walking when changing modes.)
    const r = await cmd({ op: 'mode', mode: next, seq: nextSeq() });
    if (!S.alive) return;
    if (!r.ok) { say(r.reason || r.error || 'Did not cut through'); if (S.mode === next && next !== 'drive') adopt('drive'); return; }
    if (r.data?.dropped && r.data.mode && r.data.mode !== S.mode) { adopt(r.data.mode, r.data.dropped); return; }
    if (r.data?.note) say(r.data.note, false);
    else if (why) say(`Back to walking(${why})`, false);
  };
  // Heartbeat belt hb:true: The backend only continues ”Still”, and will not reopen the mode it has exited for the page (unloading, policy stopped, timeout...); if it is different, it will follow the backend and return to walking (review) R3)
  const beatMode = async () => {
    const r = await cmd({ op: 'mode', mode: S.mode, hb: true });
    if (S.alive && r.ok && r.data?.mode && r.data.mode !== S.mode && performance.now() - S.modeAt > MODE_GRACE_MS) adopt(r.data.mode, r.data.dropped);
  };

  // ---- Release all ----
  function releaseAll(why, keep) {
    if (S.touchOff) { const f = S.touchOff; S.touchOff = null; f(); }     // The click on the touch screen that has not yet been pressed: invalid.
    if (S.driveTimer) { clearTimeout(S.driveTimer); S.driveTimer = null; }  // Not enough pressure on the cross 3 Seconds: No cutting
    S.kb.clear();
    for (const side of ['l', 'r']) { const s = S.sticks[side]; if (s.pid != null) s.void = true; s.x = 0; s.y = 0; }
    if (S.held.size) { S.held.clear(); setHeldView(new Set()); sendKeys(); }
    S.pressed.clear(); if (keep) S.pressed.add(keep); setPressedView(new Set(S.pressed));
    if (S.mode !== 'drive') setMode('drive', why);   // Backend clear U-turn / body (three V1 No. 2 Article)
    kick();
  }

  // ---- The key on the picture is pressed / Release ----
  const estop = (fromCard) => {
    // Pictured Select = Emergency stop: press and send (without waiting to let go: the browser sends when you move your finger on the touch screen) pointercancel), Same path as the top ”relief” (Review 3 V3).
    // The ”Unload” button on the top of the remote control card (review O3)Go here too
    const p = link.cmd('relax', {}, 7000);
    if (fromCard === true) releaseAll('Press the ”Relief” button on the remote control card.’');
    else releaseAll('Click on the picture Select(Relieve force)', 'select');
    p.then((r) => { if (S.alive) say(r.ok ? '✓ The unloading force is sent out: the duck will soften, hold on' : (r.reason || r.error || 'The unloading force is not released: use the handle − Or turn off the power'), !r.ok); });
  };
  const startKey = async () => {
    const s = S.pad?.motion?.start;
    if (!s) return;
    const tilt = S.st?.tilt_deg;
    if (s.op === 'stand' && typeof tilt === 'number' && tilt > 30
      && !window.confirm(`It is now lying down (tilted ${Math.round(tilt)}°).When you stand up, your legs will suddenly exert force: are you sure you have supported them properly??`)) { unpress('start'); return; }
    const r = await cmd({ op: 'start', expect: s.op, src: 'svg' }, 10000);
    if (S.alive) say(r.ok ? `✓ Start → ${s.label}${r.data?.reason ? `: ${r.data.reason}` : ''}` : (r.reason || r.error || 'Unsuccessful'), !r.ok);
  };
  // Cross right: According to the official press, it will be sent (the main program first unloads the whole body), follow here Select Loosen them all first
  const rebootKey = async () => {
    releaseAll('Press the cross right (restart the servo: the main program will unload the force first)', 'dr');
    const r = await cmd({ op: 'reboot', src: 'svg' }, 7000);
    if (S.alive) say(r.ok ? '✓ Restart the servo and send out: the duck will soften first, hold it; press OK Start Stand back' : (r.reason || r.error || 'Unsuccessful'), !r.ok);
  };
  // On the cross: press and hold 3 Send in seconds; not yet 3 Let go in seconds(up), Or loosen them all(releaseAll)Don’t cut it
  const driveHold = () => {
    const target = S.pad?.motion?.drive_mode?.target;
    clearTimeout(S.driveTimer);
    say(`Press and hold 3 Cut to seconds${DRIVE_CN[target] || 'Another mode'}…`, false);
    S.driveTimer = setTimeout(async () => {
      S.driveTimer = null;
      if (!S.pressed.has('du')) return;
      const r = await cmd({ op: 'drive_mode', expect: target, src: 'svg' }, 10000);
      if (!S.alive) return;
      if (!r.ok) { say(r.reason || r.error || 'Unsuccessful'); return; }
      say(r.data?.reason ? `✓ ${r.data.reason}` : `✓ Cut to${DRIVE_CN[target]}: It barks${target === 'roller' ? 'Two' : 'one'}Sound, return to standing position and then change`, false);
    }, DRIVE_HOLD_MS);
  };
  const oneShot = async (role) => {
    const key = ROLE_BIND[role];
    const row = S.pad?.motion?.keys?.[key];
    const r = await cmd({ op: 'key', key, src: 'svg' }, 10000);
    if (!S.alive) return;
    if (!r.ok) { say(r.reason || r.error || 'Unsuccessful'); if (key === 'x') { releaseKey('x'); unpress('west'); } } else say(`✓ ${row ? row.does : key}`, false);
  };
  const info = (role) => {
    if (role === 'select') return { ok: true, does: 'Unloading force (emergency stop): Press to unload, the duck will soften, hold on' };
    const f = FUNC[role];
    if (f?.off) return { ok: false, why: f.off };
    const mm = S.pad?.motion || {};
    if (role === 'dr') {                          // Follow Select Others can also press the button when using the remote control (emergency: the rear end does not look at the steering wheel)
      const x = mm.reboot;
      if (!x || S.mirror) return { ok: false, why: whyNot() };
      return x.ok ? { ok: true, does: x.does } : { ok: false, why: x.why };
    }
    if (role === 'start') {
      const s = mm.start;
      if (!s || S.mirror) return { ok: false, why: whyNot() };
      if (S.locked && s.op !== 'walk_stop') return { ok: false, why: whyNot() };   // ‘Stop (Stand)” Anyone can press
      return s.ok ? { ok: true, does: `Press now: ${s.label}` } : { ok: false, why: s.why };
    }
    if (!S.usable) return { ok: false, why: whyNot() };
    if (role === 'du') {
      const x = mm.drive_mode;
      if (!x) return { ok: false, why: 'I haven’t heard yet whether I’m walking or roller skating now.' };
      return x.ok ? { ok: true, does: x.does } : { ok: false, why: x.why };
    }
    if (role === 'north') return { ok: true, does: S.mode === 'head' ? 'Back to walking' : 'Head mode: joystick tube head (there is no handle posture on the web page)' };
    if (role === 'east') return { ok: true, does: S.mode === 'body' ? 'Back to walking' : 'Body mode: rocker to tilt and squat' };
    if (role === 'ls' || role === 'rs') {
      const t = { drive: ['Walking: forward and backward, panning', 'Turn'], head: ['Turn head, lower head', 'Neck tilted, head tilted'], body: ['ups and downs, squats', 'Lean forward, backward, left and right'] }[S.mode];
      return { ok: true, does: `Drag: ${t[role === 'ls' ? 0 : 1]}` };
    }
    if (role === 'lt' || role === 'rt') {
      const t = mm.triggers || {};
      if (!t.ok) return { ok: false, why: t.why || 'Cannot press now' };
      return { ok: true, does: (role === 'lt' ? 'Press and hold: open mouth, keep wheee' : 'Press and hold: open your mouth; press and make a clicking sound') + (t.note ? `(${t.note})` : '') };
    }
    const bk = ROLE_BIND[role];
    if (bk) {
      const row = mm.keys?.[bk];
      if (!row) return { ok: false, why: 'I haven’t received what is tied to this key yet.' };
      return row.ok ? { ok: true, does: row.does + (role === 'west' ? '(Press and hold to roll)' : '') } : { ok: false, why: row.why };
    }
    return { ok: false, why: 'No effect' };
  };
  const fire = (role) => {
    if (!ACT.active) return;                      // The handle is not on the screen: do not close(Select Don’t go here)
    const x = info(role);
    if (!x.ok) { say(x.why, false); return; }
    press(role);
    if (role === 'start') { startKey(); return; }
    if (role === 'dr') { rebootKey(); return; }
    if (role === 'du') { driveHold(); return; }
    if (role === 'north' || role === 'east') { const want = role === 'north' ? 'head' : 'body'; setMode(S.mode === want ? 'drive' : want); return; }
    if (ROLE_HELD[role]) holdKey(ROLE_HELD[role]);
    if (ROLE_BIND[role]) oneShot(role);
  };
  const down = (role, e) => {
    if (e.button > 0) return;
    if (role === 'select') {
      // Pictured Select = Emergency stop: Press to release force, you can press at any time (three V3); Its click area is separate touch-action:none(Review O2)
      e.preventDefault();
      try { e.currentTarget.setPointerCapture(e.pointerId); } catch { /* Some browsers do not have it */ }
      estop(); return;
    }
    if (isTouch(e)) {
      // Touch screen: press 0.12 Pressed only if it has not been moved for seconds and has not been canceled by the browser.; 0.12 Let go within seconds = Click (press and release). I just scrolled past the page and didn’t recognize it (censorship O2)
      if (scrolledRecently() || !ACT.active) return;
      if (S.touchOff) S.touchOff();
      S.touchOff = touchHold(e, { press: () => fire(role), release: () => up(role), tap: () => { fire(role); up(role); } });
      return;
    }
    e.preventDefault(); focusZone(e);
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch { /* Some browsers do not have it */ }
    fire(role);
  };
  const up = (role) => {
    if (!S.pressed.has(role)) return;
    unpress(role);
    if (ROLE_HELD[role]) releaseKey(ROLE_HELD[role]);
    if (role === 'du' && S.driveTimer) { clearTimeout(S.driveTimer); S.driveTimer = null; say('Not pressed enough 3 Seconds: No cutting (officially, press and hold 3 seconds to prevent accidental presses)', false); }
  };

  // ---- Keyboard: Only when remote area has focus (Review 3 V2) ----
  const zoneProps = {
    tabIndex: 0,
    onKeyDown: (e) => {
      const km = KEYMAP[e.code];
      if (!km || typing(e.target) || e.ctrlKey || e.altKey || e.metaKey) return;
      // After using the scroll wheel to roll out of the remote control area, the focus still remains in it: the button that was pressed has long been released (leaved the handle area), and repeated presses will not be released (review) O1)
      if (!ACT.active) return;
      e.preventDefault();
      // The browser’s automatic repeat only continues ”already pressed”: any ”all released” (rolling out of the handle area, losing focus, releasing force...) must be pressed once.,
      // When scrolling back and switching back to the window, the hand is still pressed W, Repeated pressing cannot make the duck continue to move (code review C3; The joystick is also released and pressed again)
      if (e.repeat && !S.kb.has(e.code)) return;
      if (S.mode !== 'drive') { say('Head / The keyboard does not work in body mode, use the joystick (click W Hit the head to the end)', false); return; }
      if (!S.usable) { say(whyNot(), false); return; }
      const had = S.kb.has(e.code);
      S.kb.set(e.code, performance.now());
      if (!had) kick();
    },
    onKeyUp: (e) => { if (S.kb.delete(e.code)) kick(); },
    onFocus: () => setKbOn(true),
    onBlur: (e) => {
      const to = e.relatedTarget;
      if (to && to.closest && to.closest('.pd-zone')) return;        // Changing between two remote control areas: does not count as out of focus
      setKbOn(false);
      if (S.kb.size) { S.kb.clear(); kick(); }
    },
  };

  useEffect(() => {
    S.alive = true;
    // Enter the controller area (this area is on the screen): only unlock ”Leave”, do not take the steering wheel (Review 3 V5).Wait until the connection is established before sending; check to see if it is still there before sending.
    const open = () => link.whenOpen().then(() => { if (S.alive && ACT.active) cmd({ op: 'drive', open: true, seq: nextSeq() }, 3000); });
    // Leaving the handle area (cutting pages, rolling away, going to the background): release all, the backend will record ”left”, and the late frames will be lost (review O1)
    const leave = (why) => {
      releaseAll(why);
      link.cmd('pad.op', { op: 'drive', on: false, seq: nextSeq(), why }, 3000);
    };
    const offAct = padActivity.subscribe(({ active, changed, routeChanged }, why) => {
      // A remote subpage keeps the recording lease, but never a held stick or key.
      if (routeChanged && !changed) releaseAll(why);
      if (!changed) return;
      if (active) open(); else leave(why);
    });
    if (ACT.active) open();
    // After disconnection and reconnection, it is a new connection, and the backend defaults that it is ”not in the controller area” (review O1): As long as you are still there open once
    const offLink = link.on((m) => { if (m.t === '_status' && m.status === 'open' && ACT.active) open(); });
    const blur = () => releaseAll('Window out of focus');
    const vis = () => { if (document.visibilityState !== 'visible') releaseAll('The page goes to the background'); };
    // The space is the top unloading force(app.js Intercepted during capture phase), Esc: Release them all easily
    const keyCap = (e) => { if (e.code === 'Space' || e.code === 'Escape') releaseAll(e.code === 'Space' ? 'Press space (relieve force)' : 'Pressed Esc'); };
    // stuck key: Mac Press and hold Cmd loosen first W Unable to receive and release; it may also be lost during the pop-up period. When you press and hold, the browser will keep sending the press repeatedly., 1 If you don’t receive it within seconds, just let go.
    const stale = setInterval(() => {
      const now = performance.now();
      let changed = false;
      for (const [c, at] of S.kb) if (now - at > KEY_STALE_MS) { S.kb.delete(c); changed = true; }
      if (changed) kick();
    }, 200);
    const beat = setInterval(() => { if (S.mode !== 'drive' && document.visibilityState === 'visible') beatMode(); }, MODE_HB_MS);
    window.addEventListener('blur', blur);
    document.addEventListener('visibilitychange', vis);
    window.addEventListener('keydown', keyCap, true);
    return () => {
      releaseAll('The handle is removed');
      S.alive = false;
      offAct(); offLink();
      clearInterval(stale); clearInterval(beat); clearInterval(S.timer); clearInterval(S.keysTimer);
      S.timer = S.keysTimer = null;
      window.removeEventListener('blur', blur);
      document.removeEventListener('visibilitychange', vis);
      window.removeEventListener('keydown', keyCap, true);
      link.cmd('pad.op', { op: 'drive', on: false, seq: nextSeq() }, 3000);   // Leaving: The backend records ”Leaved” and late frames are lost.
    };
  }, []);
  // The physical handle is connected, someone else has taken away the steering wheel, and the status cannot be read: release all
  useEffect(() => { if (!usable) releaseAll(mirror ? 'The physical handle is connected' : locked ? 'Other pages are in remote control' : 'Unable to read status'); }, [usable]);
  // The mode is based on the back-end: the back-end exits for this page (unloading, policy stopped, heartbeat timeout...), and the page will return to walking.
  useEffect(() => {
    const sm = v.mode;
    if (!sm || sm === S.mode || performance.now() - S.modeAt < MODE_GRACE_MS) return;
    adopt(sm, v.mode_exit ? `Exited${MODE_CN[S.mode]}: ${v.mode_exit.why}` : null);
  });
  useEffect(() => {
    if (!msg) return undefined;
    const t = setTimeout(() => setMsg(null), msg.bad ? 8000 : 4000);
    return () => clearTimeout(t);
  }, [msg]);

  const liveWeb = { buttons: Object.fromEntries([...pressedView].map((r) => [r, true])),
    axes: { ...axes, lt: heldView.has('lt') ? 1 : 0, rt: heldView.has('rt') ? 1 : 0 } };
  return { mode, axes, msg, kbOn, mirror, locked, usable, liveWeb, zoneProps, info, down, up, stickDown, stickMove, stickUp, say,
    chooseMode: next => { if (ACT.active && S.usable && ['drive','head','body'].includes(next)) setMode(next); },
    release: () => releaseAll('Click the joystick to return to the center'),
    estop: () => estop(true) };
}

// Press and hold the button to do it: press to send action_start, Press each 0.15 seconds action_hold, Let go / Move away / Out of focus / The page goes to the background / Get out of the handle
// Dufa action_stop.Press on the touch screen 0.12 It is considered pressed only if it has not been moved for seconds and has not been canceled by the browser (starting to scroll the page). The page has just been scrolled and is not recognized (censorship). O2:
// ‘Kick on each side.” The first step is robot.do, Use your finger to swipe down the page from here. In the past, it kicked as soon as you touched it.); 0.12 Release within seconds and do nothing (press and hold to do anything))
function HoldButton({ item, link, onErr, lit, locked, quiet }) {
  const [held, setHeld] = useState(false);
  const timer = useRef(null);
  const alive = useRef(false);
  const pend = useRef(null);
  const seq = useRef(0);
  const stop = useCallback(() => {
    if (pend.current) { const f = pend.current; pend.current = null; f(); }
    if (!alive.current) return;
    alive.current = false; setHeld(false);
    clearInterval(timer.current); timer.current = null;
    link.cmd('pad.op', { op: 'action_stop' }, 3000);
  }, []);
  const down = (e) => {
    if (e.button > 0) return;
    if (isTouch(e)) {
      if (scrolledRecently() || !ACT.active || !item.ok || locked) return;
      if (pend.current) pend.current();
      pend.current = touchHold(e, { press: () => { pend.current = null; start(); }, release: stop });
      return;
    }
    start(e);
  };
  // Press a serial number each time(press): If you release and press again before the receipt comes back, the first receipt will be invalidated - otherwise, an additional timer will be set and the message will be sent continuously.
  // action_hold Go to page to close, backend‘0.45 The insurance of ”stop if seconds are not renewed” is invalid for this page (code review C7).The backend also accepts the life extension according to this serial number.
  const start = async (e) => {
    if (e) { e.preventDefault(); try { e.currentTarget.setPointerCapture(e.pointerId); } catch { /* Some browsers do not have it */ } }
    if (alive.current || !item.ok || locked || !ACT.active) return;
    const my = ++seq.current;
    alive.current = true; setHeld(true);
    const r = await link.cmd('pad.op', { op: 'action_start', id: item.id, press: my }, 4000);
    if (my !== seq.current) return;                       // While waiting for the receipt, I pressed it again: the time I handed it over to the new one, nothing was done here.
    if (!r.ok) { onErr(r.reason || r.error || 'Not done'); alive.current = false; setHeld(false); return; }
    if (!alive.current) { link.cmd('pad.op', { op: 'action_stop' }, 3000); return; }      // Let go before the receipt arrives
    clearInterval(timer.current);
    const iv = setInterval(async () => {
      if (my !== seq.current || !alive.current) { clearInterval(iv); return; }
      const h = await link.cmd('pad.op', { op: 'action_hold', press: my }, 2000);
      if (my === seq.current && alive.current && h.ok && h.data && h.data.running === null) {
        alive.current = false; setHeld(false); clearInterval(iv);
      }
    }, HOLD_MS);
    timer.current = iv;
  };
  useEffect(() => {
    const vis = () => { if (document.visibilityState !== 'visible') stop(); };
    // Roll out of the handle and switch to another page: stop immediately (the overview is always hanging and will not be unloaded; hiding it will not release the pointer capture: review O1)
    const offAct = padActivity.subscribe(({ active, changed, routeChanged }) => { if (routeChanged || changed && !active) stop(); });
    window.addEventListener('blur', stop);
    document.addEventListener('visibilitychange', vis);
    return () => { offAct(); window.removeEventListener('blur', stop); document.removeEventListener('visibilitychange', vis); stop(); };
  }, []);
  return html`<button class=${cx('pd-act', 'pd-hold', held && 'pd-held', lit && 'pd-lit')} disabled=${!item.ok || locked}
    title=${item.ok ? `Press and hold to do it, release to stop: ${item.text}` : item.why}
    onPointerDown=${down} onPointerUp=${stop} onPointerCancel=${stop} onLostPointerCapture=${stop}
    onKeyDown=${(e) => { if (e.key === 'Enter' && !e.repeat) start(); }} onKeyUp=${(e) => { if (e.key === 'Enter') stop(); }}
    onContextMenu=${(e) => e.preventDefault()}>
    <b>${item.name}</b><small>${quiet ? '' : item.ok ? item.text : item.why}</small></button>`;
}

// The line below the picture: Start What will be done now, what the joystick controls, and the result of just pressing; add a line of complete description
function VpadBar({ vp, pad }) {
  const m = pad?.motion || {};
  const v = pad?.virtual || {};
  const lim = v.limits || {};
  const s = m.start;
  if (vp.mirror) return html`<p class="pd-small-p pd-vbar">${MIRROR_WHY}.</p>`;
  return html`<div class="pd-vbar">
    <span>Start Will now: <b>${s ? (s.ok ? s.label : 'Cannot press') : '—'}</b>${s && !s.ok ? html`<small>(${s.why})</small>` : null}</span>
    <span>Rocker tube: <b>${MODE_CN[vp.mode]}</b>${vp.mode !== 'drive' && pad?.motion && !m.driving ? html`<small>(The policy is not running and the joystick will not move.)</small>` : null}</span>
    <span class="pd-kbhint">${vp.kbOn ? 'Keyboard connected' : 'Click on the picture to connect to the keyboard'}</span>
    ${vp.msg ? html`<span class=${cx('pd-vmsg', vp.msg.bad && 'pd-bad-t')} role=${vp.msg.bad ? 'alert' : 'status'}>${vp.msg.text}</span>` : null}
  </div>
  <p class="pd-small-p pd-vbar-hint">Keyboard: Click on the controller image, W / S before and after, A / D Pan, Q / E Turn (head / Keyboard does not work in body mode); space = Unload force (emergency stop, applicable to the entire page))· Esc = Release everything (stop but do not release force). Full stroke ${(lim.v ?? 0.3).toFixed(2)} meters/seconds, ${(lim.w ?? 1.5).toFixed(1)} radians/seconds(${lim.src || 'Official default'}), Full head ${(v.inputs?.head ?? 2.5).toFixed(1)} rad(${v.inputs?.src || 'Official default'}).The joystick does not move when the duck is not ”ready to walk”: first click ”Stand up”, then click ”Start walking” (or press the Start).</p>`;
}

function Remote({ st, pad, link, vp, section }) {
  const [err, setErr] = useState(null);
  const [busyUntil, setBusyUntil] = useState(0);
  const [busyPose, setBusyPose] = useState(null);
  const v = pad?.virtual || {};
  const m = pad?.motion || {};
  const live = pad?.live || {};
  const d = v.driver;
  const locked = !!(d && !d.mine);
  const mirror = !!v.mirror;
  const lb = live.buttons || {};
  const lax = live.axes || {};
  const binds = Object.fromEntries((pad?.bindings || []).map((b) => [b.button, b.skill]));
  const bindOf = (btn) => (btn in binds ? binds[btn] : DEFAULT_BIND[btn]);
  const physSkill = (name) => mirror && Object.entries(BIND_ROLE).some(([btn, role]) => bindOf(btn) === name && lb[role]);
  const now = performance.now();
  const busy = now < busyUntil && m.posture === busyPose;
  useEffect(() => { if (busyUntil) { const t = setTimeout(() => setBusyUntil(0), Math.max(0, busyUntil - performance.now())); return () => clearTimeout(t); } return undefined; }, [busyUntil]);

  const op = async (args, timeout = 8000) => {
    setErr(null);
    const r = await link.cmd('pad.op', args, timeout);
    if (!r.ok) setErr(r.reason || r.error || 'Unsuccessful');
    return r;
  };
  const takeOver = async () => {
    if (!window.confirm(`Now is ${d?.by || 'Another page'} On remote control. After taking over, the joysticks and actions there immediately stopped working. Take over??`)) return;
    await op({ op: 'drive', on: true, force: true, seq: nextSeq() });
  };

  const press = async (b) => {
    if (b.op === 'stand' && typeof st?.tilt_deg === 'number' && st.tilt_deg > 30
      && !window.confirm(`It is now lying down (tilted ${Math.round(st.tilt_deg)}°).When you stand up, your legs will suddenly exert force: are you sure you have supported them properly??`)) return;
    setBusyUntil(performance.now() + BUSY_MS); setBusyPose(m.posture);
    const r = await op({ op: b.op }, 10000);
    if (!r.ok) setBusyUntil(0);
  };
  const B = m.buttons || {};
  const mainBtn = (b, extra) => {
    if (!b) return null;
    const lit = mirror && ((b.op === 'stand' || b.op === 'walk' || b.op === 'walk_stop') ? lb.start : b.op === 'sit' ? (bindOf('dpad_down') === 'sit_toggle' && lb.dd) : false);
    // ‘Stop (Stand)” Anyone can order without queuing (Review 2 I1); Other buttons will be grayed out when someone else pushes the joystick or when the previous one has not responded.
    const off = !b.ok || (b.op !== 'walk_stop' && (locked || busy));
    return html`<button class=${cx('pd-big', extra, lit && 'pd-lit')} disabled=${off} onClick=${() => press(b)}
      title=${b.ok ? (b.call ? `Send to main program: ${b.call}` : '') : b.why}>
      <b>${b.label}</b><small>${busy ? 'Wait for it to reply…' : b.ok ? (b.note || '') : section ? '' : b.why}</small></button>`;
  };
  const last = m.last;
  const la = m.last_action;
  // A group of buttons cannot be pressed for the same reason: write the reason only once and do not repeat it on each button
  const common = (items) => {
    const xs = items || [];
    return xs.length && xs.every((x) => !x.ok && x.why === xs[0].why) ? xs[0].why : null;
  };
  const skWhy = common(m.skills), actWhy = common(m.actions), comboWhy = common(m.combos);
  const why = (text) => (text ? html`<p class="pd-small-p pd-why">${text}</p>` : null);
  return html`<section class="board pd-card pd-remote" id="pd-remote" tabIndex="-1" hidden=${section === 'gamepad'}>
    <div class="pd-card-h">
      <h3>Remote control</h3>
      <span class="pd-pose">now: <b>${m.posture_cn || '—'}</b></span>
      <span class="sv-spacer"></span>
      ${d ? html`<span class=${cx('pd-tag', !d.mine && 'pd-warn')}>${d.mine ? 'This page is in remote control' : `${d.by || 'Another page'}Remote control in progress`}</span>` : null}
      ${locked ? html`<button class="btn-light" onClick=${takeOver}>Takeover</button>` : null}
      ${!section ? html`<button class="estop pd-relax" title="Take off all the force, please hold on." onClick=${(e) => { e.currentTarget.blur(); vp.estop(); }}>Relieve force</button>` : null}
    </div>
    ${!section ? html`<p class="pd-small-p pd-leave-note">If you scroll out of this area and switch to another page, the rocker and movement you press will be released immediately..</p>` : null}
    ${err ? html`<div class="banner bad" role="alert"><b>${err}</b><a href="#" onClick=${(e) => { e.preventDefault(); setErr(null); }}>Got it</a></div>` : null}
    ${locked ? html`<div class="banner warn" role="status"><b>${d.by || 'Another page'}Pushing the joystick / Make an action</b><span class="more">Only one page is open at the same time to avoid competition from both sides. it lets go 6 It will be available here in a few seconds; if you are in a hurry, click ”Take Over”. ”Stop (stand still)”, in the picture Select(Relieve force) can be clicked at any time.</span></div>` : null}
    ${v.pad_unknown ? html`<div class="banner warn" role="status"><b>Can’t recognize whether there is a physical handle</b><span class="more">${v.pad_unknown}.If the controller is actually connected, the joystick in the picture will be covered by it..</span></div>` : null}
    ${mirror ? html`<div class="banner warn" role="status"><b>The physical controller is connected, and the web rocker only displays.</b><span class="more">Standing, walking, sitting, skills and shouts can still be used.</span></div>` : null}

    <div class="pd-sec">
      <div class="pd-sec-h">Stand, walk, sit</div>
      ${m.posture === 'servo_session' || st?.posture === 'servo_session' ? html`<p class="pd-small-p pd-why">Steering the servo: The main program is parked and cannot be used while standing or walking (click ”Return Main Program” on the top to return.).</p>` : null}
      <div class="pd-bigs">${mainBtn(B.stand)}${mainBtn(B.walk, B.walk?.op === 'walk_stop' ? 'pd-stopbtn' : '')}${mainBtn(B.sit)}</div>
      ${last ? html`<p class=${cx('pd-small-p', !last.ok && 'pd-bad-t')}>${last.ok ? '✓' : '×'} ${last.what}${last.by ? `(${last.by})` : ''}: ${last.ok ? (last.reason || 'Main program received') : last.reason}</p>` : null}
    </div>

    ${section ? html`<a class="pd-audio-link" href="#/sensing/audio">Monitoring and Music ›</a>` : html`<${AudioInteraction} pad=${pad} link=${link} activity=${padActivity} />`}
    <${MotionStudio} pad=${pad} link=${link} activity=${padActivity} view=${section === 'control' ? 'compact' : 'full'} />

    <div class="pd-sec" hidden=${section === 'recording'}>
      <div class="pd-sec-h">Skill<small>Click to do it once (official action)</small></div>
      ${why(skWhy || actWhy || comboWhy)}
      <div class="pd-acts">
        ${(m.skills || []).map((s) => html`<button class=${cx('pd-act', physSkill(s.name) && 'pd-lit')} disabled=${!s.ok || locked}
          title=${s.ok ? `robot.do ${s.name}` : s.why} onClick=${() => op({ op: 'skill', name: s.name })}>
          <b>${s.label}</b><small>${section || s.ok || skWhy ? '' : s.why}</small></button>`)}
        ${!(m.skills || []).length ? html`<p class="pd-small-p">${m.skills_why || 'This duck has no skills'}</p>` : null}
      </div>
      <div class="pd-sec-h">Call out</div>
      <div class="pd-acts pd-sounds">
        ${(section ? (m.sounds || []).slice(0,1) : m.sounds || []).map((s) => html`<button class=${cx('pd-act', 'pd-chipbtn', mirror && s.tag === 'chirp' && (lax.rt || 0) > 0.3 && 'pd-lit')} disabled=${!s.ok}
          title=${s.ok ? `robot.sound ${s.tag}` : s.why} onClick=${() => op({ op: 'sound', tag: s.tag })}>${s.label}</button>`)}
      </div>
      <div class="pd-sec-h">Action<small>Press and hold to do it, release to stop</small></div>
      ${section ? null : why(actWhy)}
      <div class="pd-acts">
        ${(m.actions || []).map((a) => html`<${HoldButton} key=${a.id} item=${a} link=${link} onErr=${setErr} locked=${locked} quiet=${!!section || !!actWhy}
          lit=${mirror && a.id === 'mouth' && Math.max(lax.lt || 0, lax.rt || 0) > 0.1} />`)}
      </div>
      <details class="pd-other-actions"><summary>Combining actions with other sounds</summary>
      <div class="pd-sec-h">Combination actions<small>Press and hold to do it, release to stop</small></div>
      ${!section && comboWhy && comboWhy !== actWhy ? why(comboWhy) : null}
      <div class="pd-acts">
        ${(m.combos || []).map((a) => html`<${HoldButton} key=${a.id} item=${a} link=${link} onErr=${setErr} locked=${locked} quiet=${!!section || !!comboWhy} />`)}
      </div>
      ${section ? html`<div class="pd-acts pd-sounds">${(m.sounds || []).slice(1).map(s => html`<button class="pd-act pd-chipbtn" disabled=${!s.ok} title=${s.why || s.label} onClick=${() => op({op:'sound',tag:s.tag})}>${s.label}</button>`)}</div>` : null}
      </details>
      ${m.running ? html`<p class="pd-small-p">Doing‘${m.running.name}’: No. ${m.running.step + 1} / ${m.running.steps} step${m.running.by ? `(${m.running.by})` : ''}</p>`
        : la ? html`<p class=${cx('pd-small-p', !la.ok && 'pd-bad-t')}>‘${la.name}’${la.result}</p>` : null}
    </div>
    <details class="pd-control-help"><summary>Operation and stopping modes</summary><p class="pd-small-p">Let go and it will return to center; ”Stop (Stand)” turns off the walking policy; ”Relief” turns off the servo torque. If you leave the remote control area, lose focus, or go to the background, the input will be released, and the head and body will return to alignment. After disconnection, the backend will timeout and stop and will not automatically continue..</p><p class="pd-small-p">Swipe from the blank space on the touch screen to scroll; press and hold and release to stop. Space discharging force, Esc Release all.</p></details>
  </section>`;
}

// ---------------- In the handle area 3D duck (user 10-18: ‘The left side of the joystick should be 3D View, the right side is the joystick control, so that you can also see the status of the duck.’) ----------------
// The left side of widescreen is 3D There are two cards above and below the camera. When there is enough space, the whole thing is sucked under the instrument belt; the narrow screen is placed on the remote control in order..
// Same as the overview stage: real-time joints, no scaling, one-finger scrolling and two-finger rotation(duck3d of pageScroll, touch-action also written in CSS inside), if it is not in the viewport, it will not be drawn.(duck3d of IO);
// The model geometry is duck3d The cache shared among modules will not be loaded twice. The data is old and discolored(class, No need style string: code review C6).
// The following line of small words: Posture · Power · before and after now / Pan / Turn (the same set of formulas and the same rocker status as the remote control card reading))
function PadDuck({ st, pad, vp, live }) {
  const canvasRef = useRef(null);
  const duckRef = useRef(null);
  const [err, setErr] = useState(null);
  useEffect(() => {
    const d = new Duck3D(canvasRef.current, { view: 'front34', centerX: 0.5, centerY: 0.5, fill: 0.86, pageScroll: true });
    duckRef.current = d;
    d.load('model/').catch((e) => setErr(`3D Model not loaded: ${e.message}`));
    return () => d.dispose();
  }, []);
  useEffect(() => {
    if (!duckRef.current || !st) return;
    duckRef.current.setJoints(st.joints);
    duckRef.current.setGravity(st.gravity);
  }, [st]);
  const v = pad?.virtual || {};
  const ax = pad?.live?.axes || {};
  const mirror = vp.mirror;
  const f = mirror ? { lx: ax.lx || 0, ly: ax.ly || 0, rx: ax.rx || 0, ry: ax.ry || 0 } : vp.axes;
  const rows = readout(mirror ? 'drive' : vp.mode, f, v.limits || { v: 0.3, w: 1.5 }, v.inputs?.head ?? 2.5);
  const pct = st?.battery?.pct;
  const old = !live || st?.joints_age_ms == null || st.joints_age_ms > 1000;
  return html`<section class="board pd-card pd-3d" aria-label="The current posture of the duck">
    <div class="pd-3d-stage"><canvas ref=${canvasRef} class=${old ? 'stage-stale' : ''}></canvas>
      ${err ? html`<span class="sv-loading">${err}</span>` : null}</div>
    <p class="pd-small-p pd-3d-line num">${pad?.motion?.posture_cn || '—'} · Power ${typeof pct === 'number' ? `${Math.round(pct)}%` : '—'}
      ${rows.map(([n, val, u]) => ` · ${n} ${(Math.round(val * 100) / 100 || 0).toFixed(2)} ${u}`).join('')}${old ? ' · Data is old' : ''}</p>
  </section>`;
}

// ---------------- Controller block (in the overview, swipe down to) ----------------

const TOPBAR_PX = 56;       // Ceiling top bar(styles.css .topbar): Deduct it when watching ”On or Off Screen” (censored O1, O3)
const TABBAR_PX = 83;       // Mobile phone bottom bar(styles.css .tabbar)

function ConsoleSticks({ vp, pad, shown, kind }) {
  const axes = shown?.axes || vp.axes;
  const labels = {drive:[['Pan left and right','Move forward and backward'],['Turn left and right','—']],head:[['Turn around','lower head'],['tilt head','Neck pitch']],body:[['—','Ups and downs'],['Lean left or right','Lean forward and backward']]}[vp.mode];
  const lim = {v:.3,w:1.5,...pad?.virtual?.limits};
  const output = readout(vp.mode, axes, lim, pad?.virtual?.inputs?.head ?? 2.5);
  return html`<div class=${cx('pd-zone','console-drive-zone',vp.kbOn && 'pd-kb')} ...${vp.zoneProps} aria-label="Web remote control area, W S A D Q E Controlled walking">
    <div class="console-mode-tabs">${[['drive','Walking'],['head','Head'],['body','body']].map(([mode,label]) => html`<button type="button" class=${vp.mode === mode ? 'active' : ''} aria-pressed=${vp.mode === mode} disabled=${!vp.usable} onClick=${() => vp.chooseMode(mode)}>${label}</button>`)}</div>
    <div class="console-sticks">${['l','r'].map((side,index) => html`<div class="console-stick-unit"><strong>${index ? 'Right joystick' : 'Left joystick'}</strong><span>${labels[index].filter(v=>v!=='—').join(' · ')}</span><div class="console-stick-well"><i class="console-stick-cross"></i><button type="button" class="console-stick-thumb" aria-label=${`${index ? 'Right':'Left'}Joystick, hold and drag`} disabled=${!vp.usable}
      style=${{transform:`translate(${(axes[side+'x'] || 0)*32}px,${(axes[side+'y'] || 0)*32}px)`}}
      onPointerDown=${e=>vp.stickDown(side,e,40,true)} onPointerMove=${e=>vp.stickMove(side,e)} onPointerUp=${e=>vp.stickUp(side,e)} onPointerCancel=${e=>vp.stickUp(side,e)} onLostPointerCapture=${e=>vp.stickUp(side,e)} onContextMenu=${e=>e.preventDefault()}>${index ? '↻' : '✥'}</button></div></div>`)}</div>
    <p class="console-stick-hint">Press and hold the center of the circle and drag, then release to return to the center.</p><div class="console-stick-output">${output.map(([name,value,unit])=>html`<span>${name} <b>${value.toFixed(2)}</b> ${unit}</span>`)}</div>
    <div class="console-stick-footer"><button type="button" class="btn-light" onClick=${()=>vp.release()}>Return the joystick to the center</button>${vp.msg ? html`<span class=${vp.msg.bad ? 'pd-bad-t' : ''} role="status">${vp.msg.text}</span>` : null}</div>
    <details class="pd-control-help"><summary>Keyboard, all keys and control range</summary><${VpadBar} vp=${vp} pad=${pad} /><${GamepadSvg} kind=${kind} live=${shown} ctl=${vp} keys=${pad?.motion?.keys} /></details>
  </div>`;
}

// Overview rearrangement (scheme §1.2, Review O11): The order is Header → Controller diagram (button table is folded by default)+ Remote control → Pairing Wizard / Test emergency stop / Matched handle.
// No more separate controller page: #/pad is the anchor point on the overview(app.js Open it and scroll here, id="pad-block").
// This piece has been hanging up all the time, check whether it is there or not. padActivity(Routing + The page is visible + This piece is in the viewport): watch, drive open / off, All loosened and hung on it
export function PadPage({ st, pad, link, api, previewActive = false, live: duckLive = true, section = null }) {
  const [msg, setMsg] = useState(null);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [kind, setKind] = useState('xbox');
  const [visualFits, setVisualFits] = useState(true);
  const rootRef = useRef(null);
  const s = pad?.status || {};
  const live = pad?.live || {};
  const w = pad?.wizard || { state: 'idle' };
  const showWizard = wizardOpen || w.state !== 'idle';
  // Priority will be given to the recognized model; when the controller is not connected, press the model selected in the wizard to draw (default Xbox)
  const activeKind = live.device?.kind || s.active?.kind || kind;
  const vp = useVpad({ pad, st, link });
  // What is shown in the picture: physical controller attached (mirror image) or in paired button test → entity handle; otherwise → Pressed on the web page
  const shown = vp.mirror || live.state === 'attached' ? live : vp.liveWeb;

  // When the top prompts for line break, it is also judged according to the actual height; if it cannot be placed, it will scroll with the page, and the camera cannot be fixed outside the screen..
  useEffect(() => {
    const left = rootRef.current?.querySelector('.pd-left');
    if (!left) return;
    let frame = null;
    const measure = () => {
      frame = null;
      const height = left.getBoundingClientRect().height;
      const top = parseFloat(getComputedStyle(left).top);
      if (height > 0 && Number.isFinite(top)) setVisualFits(height + top + 16 <= innerHeight);
    };
    const schedule = () => { if (frame == null) frame = requestAnimationFrame(measure); };
    const observer = new ResizeObserver(schedule);
    for (const el of [left, document.querySelector('.band'), document.querySelector('.sticky-bar')]) {
      if (el) observer.observe(el);
    }
    window.addEventListener('resize', schedule);
    schedule();
    return () => { observer.disconnect(); cancelAnimationFrame(frame); window.removeEventListener('resize', schedule); };
  }, []);

  const op = useCallback(async (args, timeout = 15000) => {
    const r = await link.cmd('pad.op', args, timeout);
    if (!r.ok) setMsg(r.reason || r.error || 'Unsuccessful'); else setMsg(null);
    return r;
  }, []);

  // Is this area in the viewport (excluding the top bar of the ceiling and the bottom bar of the mobile phone). When hiding (cut to another page) IO Also reports ”disjoint”, but one frame later.:
  // Routing side app.js in hashchange The synchronization has been calculated first.(padActivity.setRoute)
  // What we are looking at are the original parts: page header, controller picture, remote control, and pairing below. / Test emergency stop card——3D Cards are not counted (just looking at ducks are not counted in the controller area: User 10-18 Article 3)
  useEffect(() => {
    let io = null;
    const mq = window.matchMedia('(max-width: 700px)');
    const seen = new Map();
    const build = () => {
      if (io) io.disconnect();
      seen.clear();
      io = new IntersectionObserver((es) => {
        for (const e of es) seen.set(e.target, e.isIntersecting);
        padActivity.setInView([...seen.values()].some(Boolean));
      }, { rootMargin: `-${TOPBAR_PX}px 0px -${mq.matches ? TABBAR_PX : 0}px 0px`, threshold: 0 });
      const root = rootRef.current;
      if (root) for (const el of root.querySelectorAll(':scope > .pd-head, .pd-live, #pd-remote, :scope > .pd-more')) io.observe(el);
    };
    build();
    if (mq.addEventListener) mq.addEventListener('change', build);
    return () => {
      if (io) io.disconnect();
      if (mq.removeEventListener) mq.removeEventListener('change', build);
      padActivity.setInView(false);
    };
  }, []);

  // Tell the backend ”Someone is looking at the handle”: the backend only subscribes at this time padd Bypass (subscribed to padd Just turn on the handle device, usually don’t spend money).
  // To be continuous on the screen 0.3 Open in seconds (swipe past and don’t bypass: review O1); Make up for it immediately after disconnection and reconnection.
  useEffect(() => {
    let since = ACT.active ? performance.now() : null;
    let t0 = null;
    const tick = () => {
      if (ACT.active && since != null && performance.now() - since >= WATCH_SETTLE_MS) link.cmd('pad.op', { op: 'watch' }, 3000);
    };
    const arm = () => { clearTimeout(t0); t0 = setTimeout(tick, WATCH_SETTLE_MS + 20); };
    const offAct = padActivity.subscribe(({ active, changed }) => {
      if (!changed) return;
      if (active) { since = performance.now(); arm(); } else { since = null; clearTimeout(t0); }
    });
    if (since != null) arm();
    const iv = setInterval(tick, WATCH_MS);
    const offLink = link.on((m) => { if (m.t === '_status' && m.status === 'open') arm(); });
    return () => { offAct(); offLink(); clearInterval(iv); clearTimeout(t0); };
  }, []);

  // Get Started List’s “Do It” (Review O17): Open the pairing wizard, scroll to Test Emergency Stop and let ”Test Emergency Stop Once” get focus, scroll to the matched controller / Remote control
  useEffect(() => {
    const fn = (what) => {
      if (what === 'wizard') setWizardOpen(true);
      // Wait for the guide to be drawn (two frames) before rolling
      requestAnimationFrame(() => requestAnimationFrame(() => {
        const el = document.getElementById({ wizard: 'pd-wizard', estop: 'pd-estop', known: 'pd-known', remote: 'pd-remote' }[what]);
        if (!el) return;
        el.scrollIntoView({ block: 'center' });
        const btn = what === 'estop' ? document.getElementById('pd-estop-btn') : null;
        try { (btn && !btn.disabled ? btn : el).focus({ preventScroll: true }); } catch { /* Old browser */ }
      }));
    };
    GO.add(fn);
    return () => GO.delete(fn);
  }, []);
  useEffect(() => { if (w.state === 'idle' && !wizardOpen) setMsg(null); }, [w.state]);

  const connected = !!s.active || live.state === 'attached';
  const tapTag = { attached: 'real time', waiting: 'Waiting for the handle', absent: 'No buttons visible', denied: 'No permission to read keys', error: 'Unable to read keys', connecting: 'Connecting', off: '' }[live.state] || '';
  return html`<section class=${cx('pd-page', section && 'pd-console')} data-section=${section} id="pad-block" ref=${rootRef} aria-label="gamepad">
    ${!section || section === 'gamepad' ? html`<header class="pd-head">
      <h2>${section ? {control:'Web remote control',recording:'Recording and Action Library',gamepad:'Solid handle'}[section] : 'gamepad'}</h2>
      ${!section || section === 'gamepad' ? html`<${Summary} pad=${pad} />` : null}
      <span class="sv-spacer"></span>
      ${!showWizard && (!section || section === 'gamepad') ? html`<button class="btn-dark" onClick=${() => setWizardOpen(true)}>${connected ? 'Equipped with another handle' : 'Pairing handle'}</button>` : null}
    </header>` : null}
    ${msg ? html`<div class="banner bad" role="alert"><b>${msg}</b><a href="#" onClick=${(e) => { e.preventDefault(); setMsg(null); }}>Got it</a></div>` : null}
    ${s.error && live.state !== 'attached' ? html`<div class="banner warn" role="status"><b>Cannot read configd The handle status of</b><span class="more">${s.error}</span></div>` : null}
    ${s.netpad ? html`<div class="banner warn" role="status"><b>open UDP gamepad(netpad)</b><span class="more">At this time padd Sent from a read-only computer UDP The handle, the Bluetooth handle does not work, and the Bluetooth handle does not move when stopped in an emergency. To use a Bluetooth controller, first turn it off in the configuration [netpad].</span></div>` : null}
    ${s.known && s.driver && s.driver !== 'active' ? html`<div class="banner bad" role="alert"><b>padd Not running(${s.driver})</b><span class="more">The handle does not work even if it is connected.padd Only in the main program robotd Get up while running.</span></div>` : null}
    ${st?.posture === 'servo_session' ? html`<div class="banner warn" role="status"><b>Adjusting the servo</b><span class="more">The main program is parked, and the handle, remote control, and standing and walking cannot be used. The servo remains unchanged after leaving the servo page. Click ”Return to Main Program” on the top to return it..</span></div>` : null}
    <div class="pd-main">
      <section class="board pd-card pd-live">
        <div class="pd-card-h"><h3>${section && section !== 'gamepad' ? 'Web joystick' : live.device?.name || s.active?.name || `${kindOf(activeKind).label}${vp.mirror ? '' : '(Web page handle)'}`}</h3>
          ${!section || section === 'gamepad' ? html`<span class="pd-livetag">${tapTag}${live.last_ms != null && live.state === 'attached' ? ` · ${fmtMs(live.last_ms)}There is input before` : ''}</span>` : null}</div>
        ${section && section !== 'gamepad' ? html`<${ConsoleSticks} vp=${vp} pad=${pad} shown=${shown} kind=${activeKind} />` : html`<div class=${cx('pd-zone', 'pd-svgzone', vp.kbOn && 'pd-kb')} ...${section === 'gamepad' ? {} : vp.zoneProps} aria-label=${section === 'gamepad' ? 'Physical handle button read back, Select Removable force' : 'Web page handle'}>
          <${GamepadSvg} kind=${activeKind} live=${section === 'gamepad' ? live : shown} seen=${w.phase === 'keys' ? w.seen : null} ctl=${section === 'gamepad' ? {...vp,info:role=>role === 'select' ? vp.info(role) : {ok:false,why:'Entity input read back'},down:(role,event)=>{if(role === 'select')vp.down(role,event);},up:role=>{if(role === 'select')vp.up(role);},stickDown:()=>{},stickMove:()=>{},stickUp:()=>{}} : vp} keys=${pad?.motion?.keys} />
        </div>
        ${!section ? html`<${VpadBar} vp=${vp} pad=${pad} />` : null}`}
        ${(!section || section === 'gamepad') && ['error', 'absent', 'denied'].includes(live.state) ? html`<p class="pd-small-p">${live.why || 'Unable to read keys'}</p>` : null}
        ${section === 'gamepad' && !connected && live.state !== 'attached' ? html`<p class="pd-small-p">Once connected, button and joystick inputs will light up in the image.</p>` : null}
        <details class="pd-legend-box" hidden=${!!section && section !== 'gamepad'}>
          <summary>Key table: what each key does</summary>
          <${Legend} kind=${activeKind} live=${shown} bindings=${pad?.bindings} imuHead=${pad?.virtual?.pad_imu_head} />
        </details>
      </section>
      <div class=${cx('pd-left', !visualFits && 'pd-left-overflow')} hidden=${!!section}>${!section ? html`<${PadDuck} st=${st} pad=${pad} vp=${vp} live=${duckLive} />
        <${InlineCamera} api=${api} active=${previewActive} />` : null}</div>
      <${Remote} st=${st} pad=${pad} link=${link} vp=${vp} section=${section} />
    </div>
    <div class="pd-more" hidden=${!!section && section !== 'gamepad'}>
      ${showWizard ? html`<${Wizard} w=${w} op=${op} kind=${kind} setKind=${setKind} onClose=${() => { setWizardOpen(false); op({ op: 'wizard_reset' }); }} />` : null}
      <${EStopTest} pad=${pad} op=${op} />
      <${KnownPads} pad=${pad} op=${op} />
    </div>
  </section>`;
}
