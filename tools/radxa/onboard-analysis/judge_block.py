"""Onboard trial stop-rule evaluator (read-only, stdlib only): scores a duck_rec recording (50 Hz RobotState jsonl) against stop criteria.
Usage: python judge_block.py <recording.jsonl> [start_sec end_sec] (seconds relative to first frame's wall clock)

2026-10-15 v2: step criteria updated from real-robot shadow data and independent review; background in docs/HD1910-20261015-IMU-glitch-and-gyro-fusion (Section 5.5).
Step = extrapolate previous frame's gravity by 20 ms using gyro; delta > 5 deg vs current frame, counted on upright walking frames only (policy == walk, not limp, safety.fallen false).
  Published path = safety.gravity (fused attitude seen by policy in gyro mode), paired with current-frame gyro (both 3-point median filtered, latency-aligned).
  Shadow path = imu.fusion.fused (raw fusion value logged in chip mode, unfiltered), paired with next-frame gyro (recorded gyro is median-filtered, 1 frame delayed).
Each step is classified by fusion verdicts within +-2 frames:
  hard: verdict contains realign_long / realign_gap / fallback / follow (the only 4 verdicts that can jump by a whole step) -> revert to chip on 1 occurrence, no exemptions;
  soft: verdicts are only accepted / rejected / slew (only integrate or slew <= 0.1 deg/frame, cannot single-step jump):
      within 1.0 s before a fall rising edge, or previous published tilt >= 30 deg (already falling before fall detector trips) -> exempt, log only;
      remaining soft steps >= 3 per block -> revert to chip; 1-2 -> log and inspect after block.
Also lists: upright walking frames with a hard verdict (cross-check against block counts: realign/fallback increments must match post-fall / HOME events in recording; otherwise treat as genuine jump).
Static stand: contiguous frames with policy == held, not limp, |omega| < 20 deg/s split into 10 s windows; each window must have median theta <= 0.5 deg and P90 <= 1 deg (tilting/pushing excluded by |omega|).
"""
import json, math, sys

HARD = {'realign_long', 'realign_gap', 'fallback', 'follow'}
PRE_FALL, TILT_EXEMPT, STEP_DEG, SOFT_MAX = 1.0, 30.0, 5.0, 3


def grav(q):
    w, x, y, z = q
    return (-2 * (x * z - w * y), -2 * (y * z + w * x), -(1 - 2 * (x * x + y * y)))


def ang(a, b):
    c = (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
    return math.degrees(math.atan2(math.sqrt(sum(v*v for v in c)), sum(x*y for x, y in zip(a, b))))


def step(g0, g1, w, dt):
    pr = (g0[0] - (w[1]*g0[2] - w[2]*g0[1])*dt, g0[1] - (w[2]*g0[0] - w[0]*g0[2])*dt, g0[2] - (w[0]*g0[1] - w[1]*g0[0])*dt)
    return ang(pr, g1)


def tilt(g):
    n = math.sqrt(sum(v * v for v in g)) or 1.0
    return math.degrees(math.acos(max(-1.0, min(1.0, -g[2] / n))))


def wdeg(r):
    return math.degrees(math.sqrt(sum(v * v for v in r['imu']['gyro'])))


rows = []
for line in open(sys.argv[1], encoding='utf-8'):
    try: r = json.loads(line)
    except ValueError: continue
    if 'imu' in r and 'safety' in r and 'wall' in r: rows.append(r)
rows.sort(key=lambda r: r['wall'])
if not rows:
    sys.exit('No state frames in recording')
T0 = rows[0]['wall']
if len(sys.argv) >= 4:
    a, b = float(sys.argv[2]), float(sys.argv[3]); rows = [r for r in rows if a <= r['wall'] - T0 <= b]
fus = lambda r: (r['imu'] or {}).get('fusion') or {}
up = lambda r: r['policy'] == 'walk' and not r['safety']['limp'] and not r['safety'].get('fallen')
modes = {'chip' if fus(r).get('fused') else 'gyro' if fus(r).get('chip') else 'old' for r in rows}
falls = [rows[i]['wall'] for i in range(1, len(rows)) if rows[i]['safety'].get('fallen') and not rows[i-1]['safety'].get('fallen')]


def verdicts_near(i):
    return [fus(rows[j]).get('verdict') for j in range(max(0, i - 2), min(len(rows), i + 3))]


def classify(i):
    """hard / exempt / soft, with verdicts."""
    vs = verdicts_near(i)
    if HARD & set(vs):
        return 'hard', vs
    t = rows[i]['wall']
    nf = min((f - t for f in falls if f >= t), default=None)
    if nf is not None and nf <= PRE_FALL:
        return 'exempt(pre-fall %.2fs)' % nf, vs
    if tilt(rows[i - 1]['safety']['gravity']) >= TILT_EXEMPT:
        return 'exempt(prev tilt %.0f deg)' % tilt(rows[i - 1]['safety']['gravity']), vs
    return 'soft', vs


up_frames, up_time = 0, 0.0
pub, shadow = [], []
for i in range(1, len(rows)):
    p, c = rows[i - 1], rows[i]
    dt = c['wall'] - p['wall']
    if not 0.015 < dt < 0.03 or not (up(c) and up(p)):
        continue
    up_frames += 1; up_time += dt
    e = step(p['safety']['gravity'], c['safety']['gravity'], c['imu']['gyro'], dt)
    if e > STEP_DEG:
        pub.append((i, e))
    fp, fc = fus(p), fus(c)
    if fp.get('fused') and fc.get('fused') and i + 1 < len(rows):
        e2 = step(grav(fp['fused']), grav(fc['fused']), rows[i + 1]['imu']['gyro'], dt)
        if e2 > STEP_DEG:
            shadow.append((i, e2))

print(f'Frames {len(rows)}; modes {sorted(modes)}; upright walk {up_frames} frames / {up_time:.0f} s; fall rising edges {len(falls)}: {[round(f - T0, 1) for f in falls]}')


def report(name, steps, judge):
    counts = {'hard': 0, 'soft': 0, 'exempt': 0}
    lines = []
    for i, e in steps:
        cls, vs = classify(i)
        counts['exempt' if cls.startswith('exempt') else cls] += 1
        nxt = wdeg(rows[i + 1]) if i + 1 < len(rows) else float('nan')
        lines.append('   t=%.2f  %.1f deg  %s  |omega| %.0f->%.0f deg/s  verdict+-2 %s' % (rows[i]['wall'] - T0, e, cls, wdeg(rows[i]), nxt, vs))
    print(f'{name}: >5 deg steps {len(steps)} -> hard {counts["hard"]}, soft {counts["soft"]}, exempt {counts["exempt"]}')
    for l in lines[:30]: print(l)
    if len(lines) > 30: print('   ... (%d total)' % len(lines))
    if judge:
        if counts['hard']:
            print('   -> REVERT TO CHIP: hard step detected (jump near fusion realignment)')
        elif counts['soft'] >= SOFT_MAX:
            print(f'   -> REVERT TO CHIP: {counts["soft"]} soft steps >= {SOFT_MAX} (systematic criteria or axis issue)')
        elif counts['soft']:
            print(f'   -> CONTINUE, inspect these {counts["soft"]} soft step(s) after block')
        else:
            print('   -> OK (not triggered)')


report('Published path (safety.gravity, seen by policy)', pub, judge='gyro' in modes)
if 'chip' in modes:
    print('   (In chip mode, published path is chip attitude; above is baseline only, stop rule not triggered)')
    report('Shadow path (imu.fusion.fused, paired with next-frame gyro)', shadow, judge=False)

hard_frames = [(r['wall'] - T0, fus(r).get('verdict'), up(r)) for r in rows if fus(r).get('verdict') in HARD]
if hard_frames:
    up_hard = [h for h in hard_frames if h[2]]
    print(f'Hard verdict frames (each frame logs last verdict only): {len(hard_frames)} total, {len(up_hard)} upright walk')
    for t, v, u in hard_frames[:15]:
        after = [round(t - (f - T0), 2) for f in falls if 0 <= t - (f - T0) <= 10]
        print('   t=%.2f  %s  %s%s' % (t, v, 'upright_walk' if u else 'non_upright', ('  post-fall %ss' % after[-1]) if after else ''))
    if up_hard:
        print('   -> Hard verdict in upright walk: cross-check counts & recording; if not post-fall/HOME -> REVERT TO CHIP')

vs_all, vs_up = {}, {}
for r in rows:
    v = fus(r).get('verdict')
    if v:
        vs_all[v] = vs_all.get(v, 0) + 1
        if up(r): vs_up[v] = vs_up.get(v, 0) + 1
if vs_all:
    print('Verdicts (all frames):', vs_all); print('Verdicts (upright walk):', vs_up)

# Static stand: contiguous held, not limp, |omega| < 20 deg/s split into 10 s windows
wins, cur = [], []
for r in rows:
    ok = r['policy'] == 'held' and not r['safety']['limp'] and wdeg(r) < 20 and 'theta_deg' in fus(r)
    if ok and cur and r['wall'] - cur[0]['wall'] >= 10:
        wins.append(cur); cur = []
    if ok:
        if cur and r['wall'] - cur[-1]['wall'] > 0.1:
            if cur[-1]['wall'] - cur[0]['wall'] >= 5: wins.append(cur)
            cur = []
        cur.append(r)
    elif cur:
        if cur[-1]['wall'] - cur[0]['wall'] >= 5: wins.append(cur)
        cur = []
if cur and cur[-1]['wall'] - cur[0]['wall'] >= 5: wins.append(cur)
if wins:
    bad = []
    worst = (0, 0)
    for wv in wins:
        th = sorted(fus(r)['theta_deg'] for r in wv); n = len(th)
        med, p90 = th[n // 2], th[min(n - 1, int(n * .9))]
        worst = (max(worst[0], med), max(worst[1], p90))
        if med > 0.5 or p90 > 1.0: bad.append((round(wv[0]['wall'] - T0, 1), round(med, 3), round(p90, 3)))
    tot = sum(wv[-1]['wall'] - wv[0]['wall'] for wv in wins)
    print(f'HOME static stand: {len(wins)} window(s) ({tot:.0f} s total), worst window median theta {worst[0]:.3f} deg, P90 {worst[1]:.3f} deg'
          + (f'; out-of-spec windows {bad} -> REVERT TO CHIP' if bad else '; all within median <=0.5 deg, P90 <=1 deg'))
else:
    print('No HOME static stand windows (held, not limp, |omega|<20 deg/s, >=5 s)')
