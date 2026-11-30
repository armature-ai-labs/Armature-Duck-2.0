"""Tonight A/B Use: count falls per video, count falls per minute, and finally chip and gyro Add up each and determine whether the difference counts (read-only).

Usage:
  python ab_blocks.py chip1=Video 1.jsonl gyro1=Video 2.jsonl chip2=... gyro2=...
  python ab_blocks.py chip1=Video.jsonl@120-300     # Just watch the beginning of this video 120～300 seconds (press wall Wall clock calculation)
Label must end with chip or gyro Comparison only at the beginning; used for old videos old At the beginning, only the single block number is output. Otherwise, an error is reported at the beginning and no comparison is performed..
What is the actual pattern of each block? Identify it from the video.: imu.fusion belt fused → chip mode; with chip → gyro mode; none imu.fusion → Old version.
If the label and the mode in the video do not match, it will be reported. [Error], Not included in this comparison.

Caliber:
  Upright walking frame = policy == walk, Not releasing force(safety.limp False), not fallen to the ground(safety.fallen False).
  The timing only counts the inclination angle in the upright walking frame. ≤30° (those lying down, leaning, or being supported after a fall are not counted); the time is wall differential calculation, >0.1 s The gap is not timed.
  A fall = After upright walking frame safety.fallen rising edge; less than the end of the last fall to the ground 3 s The rising edge of is counted as the same time (the fall judgment will jump back and forth).
            Not walking state(held / homing etc.) or the rising edge when unloading force is listed separately and is not included. In the log, write down how long it has been since the last time you fell to the ground. 3 s Reviewability of boundaries.
  Dropped putter = Before rising edge 2 s Fall after pushing through the rocker.
  Main indicator = Falls per putting minute = Dropped putter / Minutes of pushing the rocker (the pushing time in the two modes is controlled by the operator the same; the length of time standing without pushing the stick has nothing to do with the mode)).
  Reference   = Falls per minute of upright walking = All fell down / Minutes of upright walking. If the conclusions of the two denominators are inconsistent, you must speak up on the spot..
  Walking section = Continuous upright walking frames (gap in the middle <0.2 s considered continuous); end of paragraph 1 s If a person falls next, it ends with a fall.’.
  Chip steps = Use the gyroscope of this frame to extrapolate the gravity of the previous frame, and the difference with this frame >5°(judge_block / glitch_rate Same caliber), only counting upright walking frames.
            Chip all the way: chip For mode and legacy versions safety.gravity; gyro For mode imu.fusion.chip, Supplement the sum safety.gravity Same
            Normalization + The median of three points component-by-component, the two modes can be compared..verdict == disabled The frame released is already the chip posture, press chip Calculate.
  Release steps = The same criteria are used in safety.gravity(What the policy actually sees), gyro mode should be close to 0.
  There are steps before falling = Before falling 1.5 s There are steps along the way of the inner chip (no baseline: any putter moves forward at any time 1.5 s The proportion of steps has its own 12–47%, For reference only).
  Body shaking (guardrail)= Push the rocker, tilt angle ≤30° upright walking segments (each segment ≥1.5 s), End of paragraph 2 s No fall inside, fuselage roll and pitch angular speed RMS(°/s);
            gyro no higher than chip 10%. The original caliber including the stagger before falling is listed separately for reference (that one will count the fall rate again.).
  A few patterns of upright walking frames in a block >1 s → This piece will not be compared (if the key is changed midway, you need to press the change key to cut into pieces)).
Comparison: The two modes are summed separately, and the rate ratio = gyro / chip; p The value uses the exact condition binomial test (when the total number of falls is fixed, it falls gyro Whether the share deviates from the time share),
      95% For interval use Clopper-Pearson.The number and order of blocks should be decided before boarding the machine.(chip, gyro, gyro, chip…), Don’t look away p The value edge determines whether to add blocks or not..
Log: Classification and grading are written to the same directory as the first video ab_blocks.log; The report is also appended to ab_report.txt.
10-15 The first version has been independently reviewed and revised accordingly.: old/Unknown tags will not be compared., gyro Chip path supplementary median value,
  Inclination ≤30° Remove the front part of timing, putter denominator and guardrail., disabled Press chip, Mixed mode blocks are not entered, parameters are written incorrectly, and the same file is reused..
"""
import json
import math
import os
import sys
import time

GAP = 0.1            # The frame interval exceeds this and does not count.
SEG_GAP = 0.2        # Allowed gaps in the walking section
MERGE = 3.0          # Merge window that jumps back and forth when falling down
PRE_FALL = 1.5       # How long to look before falling
STEP_DEG = 5.0
SHAKE_MIN = 1.5
TILT_MAX = 30.0      # Timing/Body vibration only counts as tilt angle ≤30° Frames of walking upright (those lying down or being supported after falling are not counted))
STICK_RECENT = 2.0   # The joystick was pushed so long before the rising edge → Count as ”putt fall”’
SHAKE_SKIP = 2.0     # The fuselage trembles only for paragraphs that haven’t been dropped for so long after the end of the paragraph.
MIX_MAX = 50         # More than this many frames of upright walking in non-majority mode(1 s)→ Error reported in this area

LOG = None


def log(cat, level, msg):
    line = '%s [%s][%s] %s' % (time.strftime('%H:%M:%S'), level, cat, msg)
    if LOG:
        LOG.write(line + '\n')
        LOG.flush()
    if level != 'INFO':
        print(line, file=sys.stderr)


def grav(q):
    w, x, y, z = q
    return (-2 * (x * z - w * y), -2 * (y * z + w * x), -(1 - 2 * (x * x + y * y)))


def ang(a, b):
    c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    return math.degrees(math.atan2(math.sqrt(sum(v * v for v in c)), sum(x * y for x, y in zip(a, b))))


def step(g0, g1, w, dt):
    pr = (g0[0] - (w[1] * g0[2] - w[2] * g0[1]) * dt, g0[1] - (w[2] * g0[0] - w[0] * g0[2]) * dt,
          g0[2] - (w[0] * g0[1] - w[1] * g0[0]) * dt)
    return ang(pr, g1)


def fusion(r):
    return (r.get('imu') or {}).get('fusion')


def frame_mode(r):
    f = fusion(r)
    if not f:
        return 'old'
    if f.get('fused') is not None:
        return 'chip'
    if f.get('chip') is not None:
        # disabled The chip was released at the time(bno08x.rs sample()/HostImuSample.quat), Press chip Calculate
        return 'chip' if f.get('verdict') == 'disabled' else 'gyro'
    return '?'


def _norm(v):
    n = math.sqrt(sum(x * x for x in v))
    return tuple(x / n for x in v) if n > 0 else None


def chip_gravs(rows, mode):
    """The gravity of each frame along the way of the chip.gyro mode imu.fusion.chip If it does not exceed the median value, add the sum here.
    safety.gravity Same processing (first normalize, then calculate the three-point median value component by component, and restart after a break), the two modes can be compared.."""
    if mode != 'gyro':
        return [r['safety']['gravity'] for r in rows]
    raw = []
    for r in rows:
        f = fusion(r)
        raw.append(_norm(grav(f['chip'])) if f and f.get('chip') else None)
    out, hist = [], []
    for i, g in enumerate(raw):
        if g is None or (i and rows[i]['wall'] - rows[i - 1]['wall'] > GAP):
            hist = []
        if g is None:
            out.append(None)
            continue
        hist = (hist + [g])[-3:]
        h = hist if len(hist) == 3 else [hist[0]] * (3 - len(hist)) + hist
        out.append(tuple(sorted(c)[1] for c in zip(*h)))
    return out


def tilt(r):
    g = r['safety']['gravity']
    n = math.sqrt(sum(v * v for v in g))
    return math.degrees(math.acos(max(-1.0, min(1.0, -g[2] / n)))) if n > 0 else 0.0


def upright(r):
    return r['policy'] == 'walk' and not r['safety']['limp'] and not r['safety'].get('fallen')


def upright_t(r):
    """For timing: walking upright and tilting ≤ TILT_MAX.The steps are still pressed upright() Count to avoid jumping the chip 30° Other frames are missed."""
    return upright(r) and tilt(r) <= TILT_MAX


def stick(r):
    req = (r.get('move') or {}).get('requested') or [0, 0, 0]
    return max(abs(v) for v in req) > 1e-6


def load(path, window):
    rows, bad = [], 0
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except ValueError:
                bad += 1
                continue
            if 'imu' in r and 'safety' in r and 'wall' in r:
                rows.append(r)
    rows.sort(key=lambda r: r['wall'])
    if bad:
        log('Read', 'WARN', '%s: %d OK or not JSON, skipped' % (path, bad))
    if not rows:
        return rows
    if window:
        w0 = rows[0]['wall']
        rows = [r for r in rows if window[0] <= r['wall'] - w0 <= window[1]]
    return rows


def analyze(label, path, window):
    rows = load(path, window)
    out = {'label': label, 'path': path, 'frames': len(rows)}
    if len(rows) < 2:
        log('Read', 'ERROR', '%s: Too few frames(%d)' % (label, len(rows)))
        out['error'] = 'Too few frames'
        return out
    modes = {}
    for r in rows:
        m = frame_mode(r)
        modes[m] = modes.get(m, 0) + 1
    mode = max(modes, key=modes.get)
    out['modes'] = modes
    out['mode'] = mode
    # Tag recognition only chip/gyro/old Beginning; only chip/gyro Cai Jin contrast at the beginning (see main)
    want = next((m for m in ('chip', 'gyro', 'old') if label.startswith(m)), None)
    out['want'] = want
    if want is None:
        log('Parameters', 'ERROR', '%s: The label should start with chip / gyro / old At the beginning, no comparison will be made here.' % label)
        out['error'] = 'Unknown tag'
    if len(modes) > 1:
        log('Segmentation', 'WARN', '%s: Multiple patterns in one piece %s(Changed the key midway? ), by majority %s Calculate' % (label, modes, mode))
        # Few modes exceed in upright walking 1 s → No comparison to avoid confusion.
        minority_up = sum(1 for r in rows if upright(r) and frame_mode(r) != mode)
        if minority_up > MIX_MAX:
            log('Segmentation', 'ERROR', '%s: Not %s Mode of upright walking frame %d Frame(>%d), This piece will not be compared; please press the change button to cut into pieces.' % (
                label, mode, minority_up, MIX_MAX))
            out['error'] = 'Mixed with other modes(%d Frame walking upright)' % minority_up
    if want in ('chip', 'gyro') and mode != want:
        log('Segmentation', 'ERROR', '%s: Tag is %s, In the video is %s, Not included in this comparison' % (label, want, mode))
        out['error'] = 'The mode does not match (in the video it is %s)' % mode
    verdicts = {}
    for r in rows:
        f = fusion(r)
        if f and upright(r):
            verdicts[f.get('verdict')] = verdicts.get(f.get('verdict'), 0) + 1
    out['verdicts_up'] = verdicts

    t_up = t_stick = t_tilted = 0.0
    gaps = 0
    chip_steps, pub_steps = [], []
    cg = chip_gravs(rows, mode)
    for i in range(1, len(rows)):
        p, c = rows[i - 1], rows[i]
        dt = c['wall'] - p['wall']
        if dt > GAP:
            gaps += 1
            continue
        if not (upright(c) and upright(p)):
            continue
        if upright_t(c) and upright_t(p):
            t_up += dt
            if stick(c):
                t_stick += dt
        else:
            t_tilted += dt
        if not 0.005 < dt < 0.05:
            continue
        w = c['imu']['gyro']
        if step(p['safety']['gravity'], c['safety']['gravity'], w, dt) > STEP_DEG:
            pub_steps.append(c['wall'])
        g0, g1 = cg[i - 1], cg[i]
        if g0 and g1 and step(g0, g1, w, dt) > STEP_DEG:
            chip_steps.append(c['wall'])
    if gaps:
        log('Read', 'WARN', '%s: %d frame interval >%.1f s(Video cut off), these gaps are not timed' % (label, gaps, GAP))
    if t_tilted:
        log('Statistics', 'INFO', '%s: Walking upright but at an angle >%.0f° of %.1f s No time (lying after falling)/Being supported)' % (label, TILT_MAX, t_tilted))
    out.update(t_up=t_up, t_stick=t_stick, t_tilted=t_tilted, chip_steps=len(chip_steps), pub_steps=len(pub_steps))

    # Falling down incident: look for it first fallen The continuous segments are merged and jumped back and forth.
    runs, cur = [], None
    for i, r in enumerate(rows):
        f = bool(r['safety'].get('fallen'))
        if f and cur is None:
            cur = i
        elif not f and cur is not None:
            runs.append((cur, i))
            cur = None
    if cur is not None:
        runs.append((cur, len(rows) - 1))
    falls, other = [], []
    since = {}
    falls_stick = []
    last_end = None
    for a, b in runs:
        merged = last_end is not None and rows[a]['wall'] - last_end < MERGE
        gap_prev = None if last_end is None else rows[a]['wall'] - last_end
        last_end = rows[b]['wall']
        if merged:
            continue
        prev = rows[a - 1] if a > 0 else None
        if prev is not None and prev['policy'] == 'walk' and not prev['safety']['limp']:
            ft = rows[a]['wall']
            falls.append(ft)
            since[ft] = gap_prev
            # Before rising edge STICK_RECENT Push the joystick within seconds → The push rod fell (the denominator is the time of pushing the rocker)
            j = a - 1
            while j >= 0 and ft - rows[j]['wall'] <= STICK_RECENT:
                if stick(rows[j]):
                    falls_stick.append(ft)
                    break
                j -= 1
        else:
            other.append((rows[a]['wall'], rows[a]['policy'], rows[a]['safety']['limp']))
    w0 = rows[0]['wall']
    for wt, pol, limp in other:
        log('Fall', 'INFO', '%s: %.1f s Down judgment, status %s Relieve force %s, Not counted' % (label, wt - w0, pol, limp))
    out['falls'] = len(falls)
    out['falls_stick'] = len(falls_stick)
    out['other_falls'] = len(other)

    # Walking section
    segs, cur = [], None
    for p, c in zip(rows, rows[1:]):
        if upright(c) and c['wall'] - p['wall'] <= SEG_GAP and (upright(p) or cur is None):
            if cur is None:
                cur = [c['wall'], c['wall']]
            cur[1] = c['wall']
        elif cur is not None:
            segs.append(cur)
            cur = None
    if cur is not None:
        segs.append(cur)
    segs = [s for s in segs if s[1] - s[0] >= 0.5]
    ended = []
    for s in segs:
        hit = any(0 <= ft - s[1] <= 1.0 for ft in falls)
        ended.append((s[1] - s[0], hit))
    out['segs'] = len(segs)
    out['segs_fall'] = sum(1 for _, h in ended if h)
    fall_durs = sorted(d for d, h in ended if h)
    out['median_to_fall'] = fall_durs[len(fall_durs) // 2] if fall_durs else None
    # How long did Block Li walk upright before he fell for the first time?
    acc, first = 0.0, None
    if falls:
        for p, c in zip(rows, rows[1:]):
            if c['wall'] >= falls[0]:
                break
            dt = c['wall'] - p['wall']
            if dt <= GAP and upright_t(c) and upright_t(p):
                acc += dt
        first = acc
    out['first_fall'] = first
    out['pre_step'] = sum(1 for ft in falls if any(ft - PRE_FALL <= st < ft for st in chip_steps))
    for ft in falls:
        pre = [st for st in chip_steps if ft - PRE_FALL <= st < ft]
        log('Fall', 'INFO', '%s: %.1f s Fall(%s; The end since the last time he fell to the ground %s), Before falling %.1f s Internal chip step %d times' % (
            label, ft - w0, 'Putter' if ft in falls_stick else 'No putter',
            '—' if since[ft] is None else '%.1f s' % since[ft], PRE_FALL, len(pre)))

    # Body shaking
    # Guardrails only use ”after the end of the paragraph” SHAKE_SKIP The putter section (loft angle ≤ TILT_MAX): The original version includes staggering before falling.,
    # The guardrail actually measures the fall itself. The original caliber is saved as *_all For reference.
    def shake_segs(ok):
        ss, cur = [], []
        for r in rows:
            if ok(r):
                if cur and r['wall'] - cur[-1]['wall'] > SEG_GAP:
                    ss.append(cur)
                    cur = []
                cur.append(r)
            elif cur:
                ss.append(cur)
                cur = []
        if cur:
            ss.append(cur)
        return [s for s in ss if s[-1]['wall'] - s[0]['wall'] >= SHAKE_MIN]
    for key, fr in (
            ('', [r for s in shake_segs(lambda r: upright_t(r) and stick(r))
                  if not any(0 <= ft - s[-1]['wall'] <= SHAKE_SKIP for ft in falls) for r in s]),
            ('_all', [r for s in shake_segs(lambda r: upright(r) and stick(r)) for r in s])):
        if fr:
            out['roll_rms' + key] = math.degrees(math.sqrt(sum(r['imu']['gyro'][0] ** 2 for r in fr) / len(fr)))
            out['pitch_rms' + key] = math.degrees(math.sqrt(sum(r['imu']['gyro'][1] ** 2 for r in fr) / len(fr)))
            out['shake_s' + key] = len(fr) / 50
    log('Statistics', 'INFO', '%s: %s' % (label, {k: v for k, v in out.items() if k not in ('path',)}))
    return out


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def binom_p_two_sided(k, n, p):
    pk = math.comb(n, k) * p ** k * (1 - p) ** (n - k)
    return min(1.0, sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i)
                        for i in range(n + 1)
                        if math.comb(n, i) * p ** i * (1 - p) ** (n - i) <= pk * (1 + 1e-9)))


def clopper_pearson(k, n, alpha=0.05):
    def solve(f, target):
        lo, hi = 0.0, 1.0
        for _ in range(100):
            mid = (lo + hi) / 2
            if f(mid) > target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    lower = 0.0 if k == 0 else solve(lambda p: binom_cdf(k - 1, n, p), 1 - alpha / 2)
    upper = 1.0 if k == n else solve(lambda p: binom_cdf(k, n, p), alpha / 2)
    return lower, upper


def fmt(v, f='%.1f', none='—'):
    return none if v is None else f % v


def main():
    global LOG
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(2)
    specs = []
    for a in args:
        if '=' not in a:
            print('Parameters should be written as Label=File[@Starting-Stop]: %s' % a, file=sys.stderr)
            sys.exit(2)
        label, rest = a.split('=', 1)
        window = None
        if '@' in rest:
            rest, w = rest.rsplit('@', 1)
            try:
                lo, hi = (float(v) for v in w.split('-'))
            except ValueError:
                print('%s: The time window should be written as @Starting-Stop (seconds, for example @120-300): @%s' % (label, w), file=sys.stderr)
                sys.exit(2)
            if hi <= lo:
                print('%s: The end of the time window is greater than the start: @%s' % (label, w), file=sys.stderr)
                sys.exit(2)
            window = (lo, hi)
        specs.append((label, rest, window))
    missing = [(label, rest) for label, rest, _ in specs if not os.path.isfile(rest)]
    if missing:
        for label, rest in missing:
            print('%s: File does not exist %s' % (label, rest), file=sys.stderr)
        sys.exit(1)
    outdir = os.path.dirname(os.path.abspath(specs[0][1]))
    LOG = open(os.path.join(outdir, 'ab_blocks.log'), 'a', encoding='utf-8')
    log('Start', 'INFO', ' '.join(args))
    blocks = [analyze(label, rest, window) for label, rest, window in specs]
    # The overlapping time periods of the same video were compared twice. → If you fall down, you will be counted twice; only enter the comparison time in both areas and write it into the report.
    overlap = []
    compared = lambda b: 'error' not in b and b.get('want') in ('chip', 'gyro') and b['mode'] in ('chip', 'gyro')
    for i in range(len(specs)):
        for j in range(i):
            if not (compared(blocks[i]) and compared(blocks[j])):
                continue
            if os.path.normcase(os.path.abspath(specs[i][1])) != os.path.normcase(os.path.abspath(specs[j][1])):
                continue
            a0, a1 = specs[i][2] or (0, float('inf'))
            b0, b1 = specs[j][2] or (0, float('inf'))
            if a0 < b1 and b0 < a1:
                msg = '%s and %s If the overlapping time period of the same video is used, a fall will be counted twice.' % (specs[j][0], specs[i][0])
                log('Parameters', 'WARN', msg)
                overlap.append(msg)

    lines = []
    lines.append('== A/B Report %s ==' % time.strftime('%Y-%m-%d %H:%M:%S'))
    for msg in overlap:
        lines.append('[Warning] ' + msg)
    hdr = ('%-8s %-5s %7s %7s %4s %7s %5s %9s %9s %8s %8s %11s %11s' %
           ('Block', 'Mode', 'Walk upright', 'Push the joystick', 'fall', 'points per line', 'segment', 'End with a fall', 'Center before fall', 'Before the first fall', 'Chip steps', 'There are steps before falling', 'Trembling Roll/Pitch'))
    lines.append(hdr)
    for b in blocks:
        if 'error' in b and b.get('frames', 0) < 2:
            lines.append('%-8s Error: %s' % (b['label'], b['error']))
            continue
        rate = b['falls'] / (b['t_up'] / 60) if b['t_up'] > 0 else None
        lines.append('%-8s %-5s %6.0fs %6.0fs %4d %7s %5d %9s %8ss %7ss %8d %11s %11s%s' % (
            b['label'], b['mode'], b['t_up'], b['t_stick'], b['falls'], fmt(rate, '%.2f'), b['segs'],
            '%d/%d' % (b['segs_fall'], b['segs']), fmt(b['median_to_fall']), fmt(b['first_fall']),
            b['chip_steps'], '%d/%d' % (b['pre_step'], b['falls']),
            ('%.0f/%.0f' % (b['roll_rms'], b['pitch_rms'])) if 'roll_rms' in b else '—',
            ('  ← ' + b['error']) if 'error' in b else ''))
        rate_s = b['falls_stick'] / (b['t_stick'] / 60) if b['t_stick'] > 0 else None
        lines.append('%-8s       Dropped putter %d times / Push the joystick %.0f s → Minutes per putt %s; Inclination>%.0f° No time %.0f s' % (
            '', b['falls_stick'], b['t_stick'], fmt(rate_s, '%.2f'), TILT_MAX, b['t_tilted']))
        if b['mode'] == 'gyro':
            lines.append('%-8s       Release step (as seen by the policy)%d times; judgment of walking upright %s' % ('', b['pub_steps'], b['verdicts_up']))
        if b['other_falls']:
            lines.append('%-8s       Others %d If you fall to the ground for the first time and it is determined that you are not walking, it will not be counted (see details) ab_blocks.log)' % ('', b['other_falls']))

    tot = {}
    for b in blocks:
        # old Do not compare the beginning (or unknown tag), even if it is in the video chip/gyro
        if 'error' in b or b.get('want') not in ('chip', 'gyro') or b['mode'] not in ('chip', 'gyro'):
            continue
        t = tot.setdefault(b['mode'], {'falls': 0, 't': 0.0, 'falls_s': 0, 't_s': 0.0, 'n': 0,
                                       'roll2': 0.0, 'pitch2': 0.0, 'shake_s': 0.0,
                                       'roll2_all': 0.0, 'pitch2_all': 0.0, 'shake_s_all': 0.0})
        t['falls'] += b['falls']
        t['t'] += b['t_up']
        t['falls_s'] += b['falls_stick']
        t['t_s'] += b['t_stick']
        t['n'] += 1
        for key in ('', '_all'):
            if 'roll_rms' + key in b:
                t['roll2' + key] += b['roll_rms' + key] ** 2 * b['shake_s' + key]
                t['pitch2' + key] += b['pitch_rms' + key] ** 2 * b['shake_s' + key]
                t['shake_s' + key] += b['shake_s' + key]
    lines.append('')
    if 'chip' in tot and 'gyro' in tot and tot['chip']['t'] > 0 and tot['gyro']['t'] > 0:
        c, g = tot['chip'], tot['gyro']
        # Give each of the two denominators once: walking upright (including standing without pushing) and pushing the rocker; if the two conclusions are inconsistent, you must speak up on the spot.
        for name, kf, kt in (('Main indicator·Push the joystick', 'falls_s', 't_s'), ('Reference·Walk upright', 'falls', 't')):
            if c[kt] <= 0 or g[kt] <= 0:
                lines.append('[%s] There is a time of 0, No comparison.' % name)
                continue
            rc, rg = c[kf] / (c[kt] / 60), g[kf] / (g[kt] / 60)
            lines.append('[%s] chip %d Block %.0f s fall %d times every minute %.2f; gyro %d Block %.0f s fall %d times every minute %.2f' % (
                name, c['n'], c[kt], c[kf], rc, g['n'], g[kt], g[kf], rg))
            n = c[kf] + g[kf]
            share = g[kt] / (g[kt] + c[kt])
            if n == 0:
                lines.append('[%s] Neither side fell, so the fall rate cannot be compared..' % name)
                continue
            p = binom_p_two_sided(g[kf], n, share)
            lo, hi = clopper_pearson(g[kf], n)
            odds = (1 - share) / share
            rr_lo = lo / (1 - lo) * odds if lo < 1 else float('inf')
            rr_hi = hi / (1 - hi) * odds if hi < 1 else float('inf')
            rr = (rg / rc) if rc > 0 else float('inf')
            verdict = ('gyro Significantly less falls' if rr < 1 else 'gyro It fell obviously a lot: stop gyro, Check the reason') if p < 0.05 else 'The difference is not large enough to draw conclusions.'
            lines.append('[%s] Ratio gyro/chip = %s, 95%% interval %.2f～%s, p = %.3f → %s' % (
                name, fmt(rr, '%.2f', '∞'), rr_lo, '∞' if math.isinf(rr_hi) else '%.2f' % rr_hi, p, verdict))
        if c['shake_s'] > 0 and g['shake_s'] > 0:
            cr, cp = math.sqrt(c['roll2'] / c['shake_s']), math.sqrt(c['pitch2'] / c['shake_s'])
            gr, gp = math.sqrt(g['roll2'] / g['shake_s']), math.sqrt(g['pitch2'] / g['shake_s'])
            ok = gr <= cr * 1.1 and gp <= cp * 1.1
            lines.append('Body shaking(°/s RMS, The putter section that did not fall)chip %.0f/%.0f(%.0f s), gyro %.0f/%.0f(%.0f s)→ Guardrail%s%s' % (
                cr, cp, c['shake_s'], gr, gp, g['shake_s'], 'Not exceeded' if ok else 'Exceeded(gyro Than chip More than 10% higher)',
                '; One side is not available 20 s, For reference only' if min(c['shake_s'], g['shake_s']) < 20 else ''))
        else:
            lines.append('Body tremor: There is no ”unbroken putter section” on one side.’(≥%.1f s), The guardrail cannot be judged.' % SHAKE_MIN)
        if c['shake_s_all'] > 0 and g['shake_s_all'] > 0:
            lines.append('    Reference (original caliber, including staggering before falling))chip %.0f/%.0f, gyro %.0f/%.0f' % (
                math.sqrt(c['roll2_all'] / c['shake_s_all']), math.sqrt(c['pitch2_all'] / c['shake_s_all']),
                math.sqrt(g['roll2_all'] / g['shake_s_all']), math.sqrt(g['pitch2_all'] / g['shake_s_all'])))
    else:
        lines.append('Not yet chip and gyro Two types of blocks, no comparison.')
    report = '\n'.join(lines)
    print(report)
    with open(os.path.join(outdir, 'ab_report.txt'), 'a', encoding='utf-8') as fh:
        fh.write(report + '\n\n')
    log('End', 'INFO', 'Report appended to %s' % os.path.join(outdir, 'ab_report.txt'))


if __name__ == '__main__':
    main()
