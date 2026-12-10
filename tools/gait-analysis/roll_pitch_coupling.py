"""Check whether roll and pitch are coupled during walking: regression slope of gyro x (roll rate)
vs y (pitch rate) per frequency band.
If the IMU is mounted with yaw misalignment theta around vertical, all bands show slope ~= tan(theta)
with consistent sign; genuine fore-aft body pitching only appears near the step frequency."""
import json, math, sys
import numpy as np
from scipy.signal import butter, sosfiltfilt
for spec in sys.argv[1:]:
    name, path = spec.split('=', 1)
    parts = path.split('@'); path = parts[0]; t0 = float(parts[1]) if len(parts) > 1 and parts[1] else -1e18; t1 = float(parts[2]) if len(parts) > 2 and parts[2] else 1e18
    W = []; G = []
    for l in open(path, encoding='utf-8', errors='replace'):
        try: r = json.loads(l)
        except ValueError: continue
        if r.get('policy') != 'walk' or not t0 <= r.get('wall', 0) < t1: continue
        req = (r.get('move') or {}).get('requested', [0, 0, 0])
        if math.hypot(req[0], req[1]) < 0.02: continue
        W.append(r['imu']['gyro']); G.append((r.get('safety') or {}).get('gravity') or [0, 0, -1])
    W = np.degrees(np.array(W)); G = np.array(G)
    roll = np.degrees(np.arcsin(-G[:, 1] / np.linalg.norm(G, axis=1))); pit = np.degrees(np.arcsin(G[:, 0] / np.linalg.norm(G, axis=1)))
    out = [f'{name:10s} {len(W)/50:5.1f}s']
    for lo, hi in ((0.5, 2.0), (2.0, 4.5), (6.0, 20.0)):
        sos = butter(2, [lo, hi], 'bandpass', fs=50, output='sos')
        x = sosfiltfilt(sos, W[:, 0]); y = sosfiltfilt(sos, W[:, 1])
        k = np.dot(x, y) / np.dot(x, x); r = np.corrcoef(x, y)[0, 1]
        out.append(f'{lo:g}-{hi:g}Hz slope {k:+.2f} (r={r:+.2f})')
    x = roll - roll.mean(); y = pit - pit.mean()
    out.append(f'angle pitch-vs-roll slope {np.dot(x, y)/np.dot(x, x):+.2f} (r={np.corrcoef(x, y)[0,1]:+.2f})')
    print('  '.join(out))
