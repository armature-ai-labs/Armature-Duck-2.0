"""Criterion script for computer use (read-only, standard library only): one paragraph duck_rec Video(50 Hz RobotState jsonl)Count according to stop rule.
Usage: python judge_block.py Video.jsonl [Starting second End seconds](seconds = Relative to the first frame of the file wall seconds)

10-15 Second Edition: Step rules modified based on real machine shadow data and independent review, see the ins and outs docs/HD1910-20261015-IMU-jitter-root-cause-and-gyro-fusion-hardware-test.md §5.5.
Stairs = Use a gyroscope to extrapolate the gravity of the previous frame 20 ms, Difference from this frame >5°, Count only upright walking frames(policy == walk, Not releasing force, safety.fallen False).
  Release that way = safety.gravity(gyro mode is the fusion posture seen by the policy), equipped with the gyroscope of this frame (both have passed the three-point median, delayed alignment).
  Shadow Road = imu.fusion.fused(chip The original value of the fusion in mode is less than the median value), and the next frame of gyroscope is matched (the video gyroscope is one frame later than the median value)).
Press it before and after each step ±2 Frame fusion decision classification:
  Hard: There is in the judgment realign_long / realign_gap / fallback / follow(There are only four types of fusion that can jump in one step.)→ 1 Come back as soon as possible chip, Not subject to any exemption;
  Soft: Judge only accepted / rejected / slew(These types of fusion only do integrals or each frame ≤0.1° Correction, it is impossible to jump in one step):
      Fall before rising edge 1.0 s Publish tilt angle within or on the previous frame ≥30°(Already falling or falling to the ground but not yet caught up.)→ Exempt, just note;
      Each remaining block ≥3 times → Return chip; 1–2 times → Write it down and read it one by one after the block..
Another column: frames with hard decisions in upright walking frames (coordinated with block counting before and after: realign/fallback I want to be able to face him after falling to the ground in the video. / HOME When, it cannot be processed as a true jump.).
Stand still: policy == held, Not releasing force, |ω| < 20°/s Continuous frames of 10 s Split windows, each window θ Median ≤0.5°, P90 ≤1°(Tilt and push frames are naturally |ω| Remove).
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
    sys.exit('There is no status frame in the video')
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
    """Hard / Exemption / Soft, and illustrative."""
    vs = verdicts_near(i)
    if HARD & set(vs):
        return 'Hard', vs
    t = rows[i]['wall']
    nf = min((f - t for f in falls if f >= t), default=None)
    if nf is not None and nf <= PRE_FALL:
        return 'Exemption(Before falling%.2fs)' % nf, vs
    if tilt(rows[i - 1]['safety']['gravity']) >= TILT_EXEMPT:
        return 'Exemption(Previous frame tilt angle%.0f°)' % tilt(rows[i - 1]['safety']['gravity']), vs
    return 'Soft', vs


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

print(f'Frame {len(rows)}; Mode {sorted(modes)}; Walk upright {up_frames} Frame / {up_time:.0f} s; Fall rising edge {len(falls)} times: {[round(f - T0, 1) for f in falls]}')


def report(name, steps, judge):
    counts = {'Hard': 0, 'Soft': 0, 'Exemption': 0}
    lines = []
    for i, e in steps:
        cls, vs = classify(i)
        counts['Exemption' if cls.startswith('Exemption') else cls] += 1
        nxt = wdeg(rows[i + 1]) if i + 1 < len(rows) else float('nan')
        lines.append('   t=%.2f  %.1f°  %s  |ω| %.0f→%.0f°/s  Judgment±2 Frame %s' % (rows[i]['wall'] - T0, e, cls, wdeg(rows[i]), nxt, vs))
    print(f'{name}: >5° Stairs {len(steps)} times → Hard {counts["Hard"]}, Soft {counts["Soft"]}, Exemption {counts["Exemption"]}')
    for l in lines[:30]: print(l)
    if len(lines) > 30: print('   …(Total %d Article)' % len(lines))
    if judge:
        if counts['Hard']:
            print('   → Return chip: There are hard steps (fusion of whole steps to align nearby jumps)')
        elif counts['Soft'] >= SOFT_MAX:
            print(f'   → Return chip: Soft steps {counts["Soft"]} times ≥{SOFT_MAX}(There is a systemic problem with the criterion or axis.)')
        elif counts['Soft']:
            print(f'   → Continue, but look at this one by one after the block {counts["Soft"]} times')
        else:
            print('   → Not triggered')


report('Release that way(safety.gravity, What the policy sees)', pub, judge='gyro' in modes)
if 'chip' in modes:
    print('   (chip What is released in the mode is the chip posture. It is only a baseline and does not trigger the stop rule.)')
    report('Shadow Road(imu.fusion.fused, Match the next frame of gyroscope)', shadow, judge=False)

hard_frames = [(r['wall'] - T0, fus(r).get('verdict'), up(r)) for r in rows if fus(r).get('verdict') in HARD]
if hard_frames:
    up_hard = [h for h in hard_frames if h[2]]
    print(f'Hard decision frame (each frame of the video only contains the last reported decision): Total {len(hard_frames)} Frame, where upright walking frame {len(up_hard)}')
    for t, v, u in hard_frames[:15]:
        after = [round(t - (f - T0), 2) for f in falls if 0 <= t - (f - T0) <= 10]
        print('   t=%.2f  %s  %s%s' % (t, v, 'Walk upright' if u else 'Not walking upright', ('  After falling to the ground %ss' % after[-1]) if after else ''))
    if up_hard:
        print('   → There is a hard decision in the upright walking frame: compare the count and video, not after falling to the ground/HOME timely → Return chip')

vs_all, vs_up = {}, {}
for r in rows:
    v = fus(r).get('verdict')
    if v:
        vs_all[v] = vs_all.get(v, 0) + 1
        if up(r): vs_up[v] = vs_up.get(v, 0) + 1
if vs_all:
    print('Judgment (all frames):', vs_all); print('Determination (upright walking frame):', vs_up)

# Stand still: held, Not releasing force, |ω|<20°/s Continuous frames of 10 s Split window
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
    print(f'HOME Stand still: {len(wins)} windows (total {tot:.0f} s), Worst window θ Median {worst[0]:.3f}°, P90 {worst[1]:.3f}°'
          + (f'; Exceeding standard window {bad} → Return chip' if bad else '; All in the middle ≤0.5°, P90 ≤1° Within'))
else:
    print('No HOME Stand still window(held, Not releasing force, |ω|<20°/s, ≥5 s)')
