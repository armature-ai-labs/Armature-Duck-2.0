"""A/B trial analyzer: counts falls and fall rates per block, aggregates chip vs gyro totals, and tests statistical significance (read-only).

Usage:
  python ab_blocks.py chip1=rec1.jsonl gyro1=rec2.jsonl chip2=... gyro2=...
  python ab_blocks.py chip1=rec.jsonl@120-300     # slice only 120-300 s from start of recording (wall-clock seconds)
Only labels starting with chip or gyro enter the A/B comparison; use old* for legacy recordings (single-block stats only). Any other prefix errors and is excluded.
Actual mode per block is detected from the recording: imu.fusion has fused -> chip mode; has chip -> gyro mode; no imu.fusion -> old.
A label vs recording mode mismatch logs [ERROR] and excludes that block from comparison.

Definitions:
  Upright walk frame = policy == walk, not limp (safety.limp false), not fallen (safety.fallen false).
  Time is counted only on upright walk frames with tilt <= 30 deg (excludes lying down after fall, leaning, or being held); gaps > 0.1 s are not counted.
  Fall event = rising edge of safety.fallen after an upright walk frame; rising edges within 3 s of the previous fall end are merged (fall verdict can bounce).
               Rising edges outside walk (held / homing / etc.) or while limp are listed separately and excluded. Logs print gap since previous fall for boundary review.
  Stick fall = fall whose rising edge was preceded within 2 s by non-zero stick input.
  Primary metric = falls per stick-active minute = stick_falls / stick_minutes (operator controls stick-active duration equally across modes; idle standing time is mode-independent).
  Reference = falls per upright walk minute = total_falls / upright_walk_minutes. Any discrepancy between denominators is flagged explicitly.
  Walk segment = contiguous upright walk frames (gaps < 0.2 s bridged); segments with a fall within 1 s after segment end count as "ended in fall".
  Chip step = extrapolating previous frame's gravity using current gyro gives > 5 deg error (same rule as judge_block / glitch_rate), counted on upright walk frames only.
              Chip path: safety.gravity in chip/old modes; imu.fusion.chip in gyro mode with the same normalization + 3-point per-component median filter applied for comparability. Frames with verdict == disabled already publish chip attitude and count as chip mode.
  Published step = same rule applied to safety.gravity (what policy actually sees); expected near 0 in gyro mode.
  Pre-fall step = chip-path step within 1.5 s before a fall (no baseline: arbitrary stick instants already have 12-47% chip steps in the prior 1.5 s, so reference only).
  Body shake (guardrail) = RMS of trunk roll/pitch angular rate (deg/s) over stick-active upright walk segments with tilt <= 30 deg (>= 1.5 s each) and no fall within 2 s after segment end;
             gyro must not exceed chip by >10%. Original definition including pre-fall stumbles is reported separately for reference.
  Minority-mode upright walk frames > 1 s in one block -> block excluded from comparison (mode toggled mid-recording; split by toggle time).
Comparison: aggregates both modes; rate ratio = gyro / chip; two-sided p-value uses exact conditional binomial test (given total falls, whether gyro share departs from time share),
            with 95% Clopper-Pearson CI. Fix block count and order (chip, gyro, gyro, chip...) before running -- do not peek at p-values to add blocks.
Logging: categorized, leveled logs written to ab_blocks.log in the first recording's directory; report appended to ab_report.txt.
2026-10-15 v1 updated after independent review: exclude old/unknown labels from comparison, median-filter gyro's chip path,
  tilt <= 30 deg timing, stick-active denominator, exclude pre-fall segments from shake guardrail, treat disabled as chip, reject mixed-mode blocks, validate args cleanly, warn on overlapping file slices.
"""
import json
import math
import os
import sys
import time

GAP = 0.1            # do not accumulate time across frame gaps larger than this
SEG_GAP = 0.2        # allowed gap inside a walk segment
MERGE = 3.0          # merge window for bouncing fall verdicts
PRE_FALL = 1.5       # lookback window before fall
STEP_DEG = 5.0
SHAKE_MIN = 1.5
TILT_MAX = 30.0      # timing/shake only counts upright walk frames with tilt <= 30 deg (excludes lying/supported)
STICK_RECENT = 2.0   # stick input within this window before rising edge -> stick fall
SHAKE_SKIP = 2.0     # shake guardrail excludes segments with a fall within this window after segment end
MIX_MAX = 50         # minority-mode upright walk frames > 1 s -> reject block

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
        # When verdict == disabled, published attitude is already chip (bno08x.rs sample()/HostImuSample.quat); count as chip
        return 'chip' if f.get('verdict') == 'disabled' else 'gyro'
    return '?'


def _norm(v):
    n = math.sqrt(sum(x * x for x in v))
    return tuple(x / n for x in v) if n > 0 else None


def chip_gravs(rows, mode):
    """Per-frame gravity on the chip path. In gyro mode, imu.fusion.chip is unfiltered, so apply the same
    normalization + 3-point per-component median filter (resetting across gaps) as safety.gravity for fair comparison."""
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
    """For timing: upright walk with tilt <= TILT_MAX. Steps still use upright() so >30 deg chip jumps are not missed."""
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
        log('LOAD', 'WARN', '%s: skipped %d non-JSON line(s)' % (path, bad))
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
        log('LOAD', 'ERROR', '%s: too few frames (%d)' % (label, len(rows)))
        out['error'] = 'too few frames'
        return out
    modes = {}
    for r in rows:
        m = frame_mode(r)
        modes[m] = modes.get(m, 0) + 1
    mode = max(modes, key=modes.get)
    out['modes'] = modes
    out['mode'] = mode
    # Only chip/gyro/old prefixes are recognized; only chip/gyro enter comparison (see main)
    want = next((m for m in ('chip', 'gyro', 'old') if label.startswith(m)), None)
    out['want'] = want
    if want is None:
        log('ARGS', 'ERROR', '%s: label must start with chip / gyro / old; excluded from comparison' % label)
        out['error'] = 'unknown label'
    if len(modes) > 1:
        log('BLOCK', 'WARN', '%s: mixed modes in block %s (toggled mid-run?), using majority %s' % (label, modes, mode))
        # Minority mode > 1 s in upright walk -> exclude to prevent mixed blocks
        minority_up = sum(1 for r in rows if upright(r) and frame_mode(r) != mode)
        if minority_up > MIX_MAX:
            log('BLOCK', 'ERROR', '%s: %d upright walk frames not in %s mode (>%d), excluded; split at mode toggle' % (
                label, minority_up, mode, MIX_MAX))
            out['error'] = 'mixed mode (%d upright walk frames)' % minority_up
    if want in ('chip', 'gyro') and mode != want:
        log('BLOCK', 'ERROR', '%s: label is %s but recording is %s; excluded from comparison' % (label, want, mode))
        out['error'] = 'mode mismatch (recording is %s)' % mode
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
        log('LOAD', 'WARN', '%s: %d frame gap(s) >%.1f s (recording drop); excluded from timing' % (label, gaps, GAP))
    if t_tilted:
        log('STATS', 'INFO', '%s: %.1f s in upright walk with tilt >%.0f deg excluded from timing (fallen/supported)' % (label, t_tilted, TILT_MAX))
    out.update(t_up=t_up, t_stick=t_stick, t_tilted=t_tilted, chip_steps=len(chip_steps), pub_steps=len(pub_steps))

    # Fall events: find contiguous fallen runs, then merge bounces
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
            # Stick active within STICK_RECENT s before rising edge -> stick fall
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
        log('FALL', 'INFO', '%s: fall verdict at %.1f s while policy=%s limp=%s; excluded' % (label, wt - w0, pol, limp))
    out['falls'] = len(falls)
    out['falls_stick'] = len(falls_stick)
    out['other_falls'] = len(other)

    # Walk segments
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
    # Cumulative upright walk time before first fall in block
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
        log('FALL', 'INFO', '%s: fall at %.1f s (%s; %s since prev fall end), %d chip steps in prior %.1f s' % (
            label, ft - w0, 'stick' if ft in falls_stick else 'no_stick',
            '--' if since[ft] is None else '%.1f s' % since[ft], len(pre), PRE_FALL))

    # Body shake
    # Guardrail uses only stick-active segments (tilt <= TILT_MAX) with no fall within SHAKE_SKIP s after segment end;
    # the original definition included pre-fall stumbles, effectively double-counting fall rate. Original metric kept in *_all.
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
    log('STATS', 'INFO', '%s: %s' % (label, {k: v for k, v in out.items() if k not in ('path',)}))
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


def fmt(v, f='%.1f', none='--'):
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
            print('Arg must be label=file[@start-end]: %s' % a, file=sys.stderr)
            sys.exit(2)
        label, rest = a.split('=', 1)
        window = None
        if '@' in rest:
            rest, w = rest.rsplit('@', 1)
            try:
                lo, hi = (float(v) for v in w.split('-'))
            except ValueError:
                print('%s: window must be @start-end (sec, e.g. @120-300): @%s' % (label, w), file=sys.stderr)
                sys.exit(2)
            if hi <= lo:
                print('%s: window end must exceed start: @%s' % (label, w), file=sys.stderr)
                sys.exit(2)
            window = (lo, hi)
        specs.append((label, rest, window))
    missing = [(label, rest) for label, rest, _ in specs if not os.path.isfile(rest)]
    if missing:
        for label, rest in missing:
            print('%s: file not found %s' % (label, rest), file=sys.stderr)
        sys.exit(1)
    outdir = os.path.dirname(os.path.abspath(specs[0][1]))
    LOG = open(os.path.join(outdir, 'ab_blocks.log'), 'a', encoding='utf-8')
    log('START', 'INFO', ' '.join(args))
    blocks = [analyze(label, rest, window) for label, rest, window in specs]
    # Overlapping slices of the same file entering comparison twice -> falls double-counted; warn only when both enter comparison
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
                msg = '%s and %s use overlapping ranges of the same recording; falls will be double-counted' % (specs[j][0], specs[i][0])
                log('ARGS', 'WARN', msg)
                overlap.append(msg)

    lines = []
    lines.append('== A/B Report %s ==' % time.strftime('%Y-%m-%d %H:%M:%S'))
    for msg in overlap:
        lines.append('[WARN] ' + msg)
    hdr = ('%-8s %-5s %7s %7s %4s %7s %5s %9s %9s %8s %8s %11s %11s' %
           ('Block', 'Mode', 'Upright', 'Stick', 'Fall', 'Fall/m', 'Segs', 'EndFall', 'Med2Fall', '1stFall', 'ChipStp', 'PreFallStp', 'Shake R/P'))
    lines.append(hdr)
    for b in blocks:
        if 'error' in b and b.get('frames', 0) < 2:
            lines.append('%-8s ERROR: %s' % (b['label'], b['error']))
            continue
        rate = b['falls'] / (b['t_up'] / 60) if b['t_up'] > 0 else None
        lines.append('%-8s %-5s %6.0fs %6.0fs %4d %7s %5d %9s %8ss %7ss %8d %11s %11s%s' % (
            b['label'], b['mode'], b['t_up'], b['t_stick'], b['falls'], fmt(rate, '%.2f'), b['segs'],
            '%d/%d' % (b['segs_fall'], b['segs']), fmt(b['median_to_fall']), fmt(b['first_fall']),
            b['chip_steps'], '%d/%d' % (b['pre_step'], b['falls']),
            ('%.0f/%.0f' % (b['roll_rms'], b['pitch_rms'])) if 'roll_rms' in b else '--',
            ('  <- ' + b['error']) if 'error' in b else ''))
        rate_s = b['falls_stick'] / (b['t_stick'] / 60) if b['t_stick'] > 0 else None
        lines.append('%-8s       stick falls %d / stick %.0f s -> %s/min; tilt>%.0f deg excluded %.0f s' % (
            '', b['falls_stick'], b['t_stick'], fmt(rate_s, '%.2f'), TILT_MAX, b['t_tilted']))
        if b['mode'] == 'gyro':
            lines.append('%-8s       published steps (policy-seen) %d; upright walk verdicts %s' % ('', b['pub_steps'], b['verdicts_up']))
        if b['other_falls']:
            lines.append('%-8s       %d non-walk fall verdict(s) excluded (details in ab_blocks.log)' % ('', b['other_falls']))

    tot = {}
    for b in blocks:
        # old* or unrecognized labels are excluded from comparison even if recording is chip/gyro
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
        # Report both denominators: stick-active and upright-walk (includes idle standing); discrepancies are visible immediately
        for name, kf, kt in (('Primary: stick-active', 'falls_s', 't_s'), ('Reference: upright-walk', 'falls', 't')):
            if c[kt] <= 0 or g[kt] <= 0:
                lines.append('[%s] zero duration on one side; skipping comparison.' % name)
                continue
            rc, rg = c[kf] / (c[kt] / 60), g[kf] / (g[kt] / 60)
            lines.append('[%s] chip %d blk %.0f s %d falls (%.2f/min); gyro %d blk %.0f s %d falls (%.2f/min)' % (
                name, c['n'], c[kt], c[kf], rc, g['n'], g[kt], g[kf], rg))
            n = c[kf] + g[kf]
            share = g[kt] / (g[kt] + c[kt])
            if n == 0:
                lines.append('[%s] zero falls on both sides; cannot compare fall rate.' % name)
                continue
            p = binom_p_two_sided(g[kf], n, share)
            lo, hi = clopper_pearson(g[kf], n)
            odds = (1 - share) / share
            rr_lo = lo / (1 - lo) * odds if lo < 1 else float('inf')
            rr_hi = hi / (1 - hi) * odds if hi < 1 else float('inf')
            rr = (rg / rc) if rc > 0 else float('inf')
            verdict = ('gyro fell significantly less' if rr < 1 else 'gyro fell significantly more: stop gyro and investigate') if p < 0.05 else 'difference not statistically significant'
            lines.append('[%s] rate ratio gyro/chip = %s, 95%% CI %.2f..%s, p = %.3f -> %s' % (
                name, fmt(rr, '%.2f', 'inf'), rr_lo, 'inf' if math.isinf(rr_hi) else '%.2f' % rr_hi, p, verdict))
        if c['shake_s'] > 0 and g['shake_s'] > 0:
            cr, cp = math.sqrt(c['roll2'] / c['shake_s']), math.sqrt(c['pitch2'] / c['shake_s'])
            gr, gp = math.sqrt(g['roll2'] / g['shake_s']), math.sqrt(g['pitch2'] / g['shake_s'])
            ok = gr <= cr * 1.1 and gp <= cp * 1.1
            lines.append('Body shake (deg/s RMS, non-fall stick segments): chip %.0f/%.0f (%.0f s), gyro %.0f/%.0f (%.0f s) -> guardrail %s%s' % (
                cr, cp, c['shake_s'], gr, gp, g['shake_s'], 'PASS' if ok else 'EXCEEDED (gyro >10% higher than chip)',
                '; <20 s on one side, reference only' if min(c['shake_s'], g['shake_s']) < 20 else ''))
        else:
            lines.append('Body shake: missing non-fall stick segments (>=%.1f s) on one side; cannot evaluate guardrail.' % SHAKE_MIN)
        if c['shake_s_all'] > 0 and g['shake_s_all'] > 0:
            lines.append('    Reference (original, incl. pre-fall stumbles): chip %.0f/%.0f, gyro %.0f/%.0f' % (
                math.sqrt(c['roll2_all'] / c['shake_s_all']), math.sqrt(c['pitch2_all'] / c['shake_s_all']),
                math.sqrt(g['roll2_all'] / g['shake_s_all']), math.sqrt(g['pitch2_all'] / g['shake_s_all'])))
    else:
        lines.append('Both chip and gyro blocks are required for comparison.')
    report = '\n'.join(lines)
    print(report)
    with open(os.path.join(outdir, 'ab_report.txt'), 'a', encoding='utf-8') as fh:
        fh.write(report + '\n\n')
    log('END', 'INFO', 'Report appended to %s' % os.path.join(outdir, 'ab_report.txt'))


if __name__ == '__main__':
    main()
