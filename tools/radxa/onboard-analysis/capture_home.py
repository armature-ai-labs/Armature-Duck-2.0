"""Mainboard operation: take the duck station from the latest video HOME The sum of joint angles at rest IMU Gravity (average), save JSON, handed over sim_home_tilt.py.
Usage: python3 capture_home.py [Output file]   (Default home-capture.json; Take the last 100 Frame policy=held)
Premise: duck_rec.py Recording; duck station HOME, Place it on a flat ground, remove your hands, and stay still for at least 3 seconds."""
import json, glob, math, sys
out = sys.argv[1] if len(sys.argv) > 1 else 'home-capture.json'
R = []
for l in open(sorted(glob.glob('/home/duck/r17/rec/run-*.jsonl'))[-1], errors='replace'):
    try: R.append(json.loads(l))
    except ValueError: pass
H = [r for r in R if r.get('policy') == 'held'][-100:]
if len(H) < 50: sys.exit('Station HOME Not enough frames (required ≥50 frame), press first Start Stand up and stay still for a few seconds')
gy = max(math.sqrt(sum(x * x for x in r['imu']['gyro'])) for r in H)
if gy > 0.2: print('Warning: The fuselage is moving during this period (the angular speed is maximum %.2f rad/s), Results are unreliable' % gy)
d = {'joints15': [sum(r['joints'][j] for r in H) / len(H) for j in range(15)],
     'gravity': [sum(r['safety']['gravity'][k] for r in H) / len(H) for k in range(3)],
     'frames': len(H), 'span_s': H[-1]['t'] - H[0]['t'], 'gyro_max': gy}
json.dump(d, open(out, 'w'))
print('Saved', out, ': %d Frame, %.1f s' % (len(H), d['span_s']))
