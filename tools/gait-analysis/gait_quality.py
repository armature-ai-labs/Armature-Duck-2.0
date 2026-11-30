"""Walk quality analysis (read only): from duck_rec of 50 Hz Find out where the ”trembling, shaking” comes from in the video.
Usage: python gait_quality.py run-xxx.jsonl [Report.txt]
Segmentation: policy=walk and command speed hypot(vx, vy)>0.02 Record as ”Go’, policy=walk and the command is 0 Record as ”original place”’.
In the video robotd Restarted(t Rollback or possible rec_error When line), cut into segments there and do not cross segments..
indicator:
  1. Target jitter: the beat-to-beat variation of the joint target(deg/shot) RMS, and >4 Hz High frequency energy proportion —— Is the model output itself shaking?
  2. Tracking: Target − Actual of RMS, Lag of sum cross-correlation estimate(ms)—— The servo cannot keep up.
  3. Torso: Gyro RMS, Main frequency; forward and backward direction of gravity/left and right swing —— Does the fuselage shake? How fast does it shake?
  4. Cadence: the main frequency of the difference between the left and right knees
  5. Timing: jitter and lost shots between adjacent frames
"""
import json, math, sys
import numpy as np

NAMES = ['L_hip_yaw', 'L_hip_roll', 'L_hip_pitch', 'L_knee', 'L_ankle', 'neck_pitch', 'head_pitch',
         'head_yaw', 'head_roll', 'mouth', 'R_hip_yaw', 'R_hip_roll', 'R_hip_pitch', 'R_knee', 'R_ankle']
LEGS = [0, 1, 2, 3, 4, 10, 11, 12, 13, 14]
out = open(sys.argv[2], 'w', encoding='utf-8') if len(sys.argv) > 2 else None
def p(*a):
    s = ' '.join(str(x) for x in a); print(s)
    if out: out.write(s + '\n')

R = []
BREAK = {'_break': True}            # robotd Restart: t Rewind or recorded in video rec_error, Segment disconnected here
for l in open(sys.argv[1], encoding='utf-8', errors='replace'):
    try: d = json.loads(l)
    except ValueError: continue
    if 'rec_error' in d or (R and R[-1] is not BREAK and 't' in d and d['t'] < R[-1]['t']):
        if R and R[-1] is not BREAK: R.append(BREAK)
        if 'rec_error' in d: continue
    if 't' in d and d.get('joints') and d.get('targets'): R.append(d)
p(f'File {sys.argv[1]}: {sum(r is not BREAK for r in R)} Frame, robotd Restart {sum(r is BREAK for r in R)} times')

def segments(pred, min_len=50):
    segs, cur = [], []
    for r in R:
        if r is not BREAK and pred(r): cur.append(r)
        else:
            if len(cur) >= min_len: segs.append(cur)
            cur = []
    if len(cur) >= min_len: segs.append(cur)
    return segs
vx = lambda r: (r.get('move') or {}).get('requested', [0, 0, 0])
walking = segments(lambda r: r.get('policy') == 'walk' and math.hypot(vx(r)[0], vx(r)[1]) > 0.02, 50)
standing = segments(lambda r: r.get('policy') == 'walk' and math.hypot(vx(r)[0], vx(r)[1]) <= 0.02, 100)
held = segments(lambda r: r.get('policy') == 'held', 100)

def spectrum(x, fs=50.0):
    x = np.asarray(x) - np.mean(x)
    if len(x) < 32: return None, None
    w = np.hanning(len(x)); F = np.abs(np.fft.rfft(x * w)) ** 2; f = np.fft.rfftfreq(len(x), 1 / fs)
    return f, F

def analyse(name, segs):
    if not segs:
        p(f'\n## {name}: There is no such fragment'); return
    T = np.concatenate([np.array([r['targets'] for r in s]) for s in segs])
    J = np.concatenate([np.array([r['joints'] for r in s]) for s in segs])
    G = np.concatenate([np.array([r['imu']['gyro'] for r in s]) for s in segs])
    g = np.concatenate([np.array([r['safety']['gravity'] for r in s]) for s in segs])
    t = np.concatenate([np.array([r['t'] for r in s]) for s in segs])
    dur = sum(s[-1]['t'] - s[0]['t'] for s in segs)
    cmd = np.concatenate([np.array([vx(r) for r in s]) for s in segs])
    p(f'\n## {name}: {len(segs)} segment, total {dur:.1f} s, Command vx average {cmd[:, 0].mean():.2f} m/s, vy {cmd[:, 1].mean():.2f}, yaw {cmd[:, 2].mean():.2f}')
    # 5. timing
    dts = np.concatenate([np.diff([r['t'] for r in s]) for s in segs]) * 1000
    p(f'  Timing: frame interval {dts.mean():.1f} ms, standard deviation {dts.std():.2f} ms, Max {dts.max():.1f} ms, >30 ms of {int((dts > 30).sum())} times')
    # 1. target jitter
    p('  Joint          Target changes beat by beat RMS  Target>4Hz Energy%  Tracking error RMS  Lag ms  Actual>4Hz Energy%')
    for j in LEGS:
        dT = np.concatenate([np.diff(np.array([r['targets'][j] for r in s])) for s in segs])
        rms_step = math.degrees(np.sqrt(np.mean(dT ** 2)))
        hf = []; hfj = []; lags = []
        for s in segs:
            x = np.array([r['targets'][j] for r in s]); y = np.array([r['joints'][j] for r in s])
            f, F = spectrum(x)
            if f is not None and F[f > 0.3].sum() > 0: hf.append(F[f > 4].sum() / F[f > 0.3].sum())
            f2, F2 = spectrum(y)
            if f2 is not None and F2[f2 > 0.3].sum() > 0: hfj.append(F2[f2 > 4].sum() / F2[f2 > 0.3].sum())
            if len(x) > 60:
                xc = x - x.mean(); yc = y - y.mean()
                cc = [np.dot(xc[:len(xc) - k], yc[k:]) for k in range(0, 15)]
                lags.append(int(np.argmax(cc)) * 20)
        err = math.degrees(np.sqrt(np.mean((T[:, j] - J[:, j]) ** 2)))
        p(f'  {NAMES[j]:<13} {rms_step:8.2f}°        {100*np.mean(hf) if hf else float("nan"):6.1f}        {err:6.2f}°     {np.median(lags) if lags else float("nan"):5.0f}    {100*np.mean(hfj) if hfj else float("nan"):6.1f}')
    # 3. trunk
    pitch = np.degrees(np.arcsin(np.clip(g[:, 0] / np.linalg.norm(g, axis=1), -1, 1)))
    roll = np.degrees(np.arcsin(np.clip(-g[:, 1] / np.linalg.norm(g, axis=1), -1, 1)))
    p(f'  Torso: forward and backward mean {pitch.mean():+.1f}° swing(5–95%) {np.percentile(pitch,95)-np.percentile(pitch,5):.1f}°; Lean left or right mean {roll.mean():+.1f}° swing {np.percentile(roll,95)-np.percentile(roll,5):.1f}°')
    for k, ax in enumerate('xyz'):
        peaks = []
        for s in segs:
            f, F = spectrum([r['imu']['gyro'][k] for r in s])
            if f is not None:
                m = f > 0.3; peaks.append((f[m][np.argmax(F[m])], F[m & (f > 4)].sum() / F[m].sum()))
        if peaks:
            p(f'  Top {ax}: RMS {np.degrees(np.sqrt(np.mean(G[:, k] ** 2))):6.1f}°/s, Main frequency {np.median([a for a, _ in peaks]):.2f} Hz, >4Hz Energy {100*np.mean([b for _, b in peaks]):.0f}%')
    # 4. step frequency from knee difference
    fr = []
    for s in segs:
        d = np.array([r['joints'][3] - r['joints'][13] for r in s])
        f, F = spectrum(d)
        if f is not None:
            m = (f > 0.5) & (f < 5); fr.append(f[m][np.argmax(F[m])])
    if fr: p(f'  Cadence (main frequency difference between left and right knees)): {np.median(fr):.2f} Hz; Knee difference swing {math.degrees(np.ptp(np.concatenate([[r["joints"][3]-r["joints"][13] for r in s] for s in segs]))):.0f}°')

analyse('Station HOME(held)', held)
analyse('Model takeover, in situ (command 0)', standing)
analyse('Model takes over and is running (command > 0)', walking)
