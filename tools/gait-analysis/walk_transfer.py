"""Estimate frequency response of "joint target -> actual angle" from walking logs (read-only).
Per-tick policy targets serve as the excitation signal; Welch cross-spectrum gives H(f) = S_ty / S_tt:
  gain |H|: actual amplitude / target amplitude (>1 means overshoot, <1 means attenuation)
  lag ms: phase converted to time delay
  coherence gamma^2: estimate reliability at this frequency (only trust >0.6)
Uses only continuous policy=walk segments (both standing hold and walking), >= 3 s per segment.
Usage: python walk_transfer.py label=recording.jsonl [label=recording.jsonl ...]
"""
import json
import math
import sys

import numpy as np
from scipy.signal import csd, welch

LEG = {'hip_roll': (1, 11), 'hip_pitch': (2, 12), 'knee': (3, 13), 'ankle': (4, 14)}
FREQS = (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0)
FS = 50.0
NPER = 64            # 1.28 s window, 0.78 Hz frequency resolution


def segments(path, min_len=150):
    segs, cur = [], []
    for line in open(path, encoding='utf-8', errors='replace'):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if 't' not in r or not r.get('targets') or not r.get('joints'):
            continue
        if r.get('policy') == 'walk' and not (cur and r['t'] < cur[-1]['t']):   # t moved backward = robotd restart; split segment
            cur.append(r)
        elif r.get('policy') == 'walk':
            if len(cur) >= min_len: segs.append(cur)
            cur = [r]
        else:
            if len(cur) >= min_len: segs.append(cur)
            cur = []
    if len(cur) >= min_len: segs.append(cur)
    return segs


def transfer(segs, idx):
    sxx = sxy = syy = None; n = 0
    for s in segs:
        x = np.array([r['targets'][idx] for r in s]); y = np.array([r['joints'][idx] for r in s])
        x = x - x.mean(); y = y - y.mean()
        f, pxx = welch(x, FS, nperseg=NPER); _, pyy = welch(y, FS, nperseg=NPER); _, pxy = csd(x, y, FS, nperseg=NPER)
        w = len(s)
        sxx = pxx * w if sxx is None else sxx + pxx * w
        syy = pyy * w if syy is None else syy + pyy * w
        sxy = pxy * w if sxy is None else sxy + pxy * w
        n += w
    H = sxy / sxx
    coh = np.abs(sxy) ** 2 / (sxx * syy)
    return f, H, coh, sxx / n


def main():
    runs = []
    for arg in sys.argv[1:]:
        name, path = arg.split('=', 1)
        segs = segments(path)
        dur = sum(len(s) for s in segs) / FS
        print(f'{name}: {len(segs)} policy=walk segments, total {dur:.0f} s')
        if not segs:
            print(f'  {name}: no continuous policy=walk segment >= {150 / FS:.0f} s, skipping')
            continue
        runs.append((name, segs, dur))
    if not runs:
        sys.exit('No analyzable recordings')
    for joint, (li, ri) in LEG.items():
        print(f'\n## {joint} (left/right averaged)  per cell: gain |H| / lag ms / coherence')
        print('   Hz   ' + ''.join(f'{n[:16]:>22}' for n, _, _ in runs))
        res = []
        for name, segs, _ in runs:
            out = []
            for idx in (li, ri):
                f, H, coh, pxx = transfer(segs, idx)
                out.append((f, H, coh))
            res.append(out)
        for fq in FREQS:
            cells = []
            for out in res:
                f = out[0][0]; k = int(np.argmin(np.abs(f - fq)))
                g = np.mean([abs(o[1][k]) for o in out])
                ph = np.mean([math.degrees(np.angle(o[1][k])) for o in out])
                c = np.mean([o[2][k] for o in out])
                lag = -ph / (360 * f[k]) * 1000
                cells.append(f'{g:4.2f} / {lag:4.0f} / {c:.2f}')
            print(f'   {fq:3.0f}  ' + ''.join(f'{c:>22}' for c in cells))


if __name__ == '__main__':
    main()
