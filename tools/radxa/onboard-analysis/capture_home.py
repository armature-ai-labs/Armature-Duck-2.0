"""Run on board: averages joint angles and IMU gravity while standing still at HOME from the latest recording, saving JSON for sim_home_tilt.py.
Usage: python3 capture_home.py [output_file]   (default home-capture.json; uses last 100 frames with policy=held)
Prerequisites: duck_rec.py is recording; duck stands at HOME on flat ground, hands off, stationary for >= 3 s."""
import json, glob, math, sys
out = sys.argv[1] if len(sys.argv) > 1 else 'home-capture.json'
R = []
for l in open(sorted(glob.glob('/home/duck/r17/rec/run-*.jsonl'))[-1], errors='replace'):
    try: R.append(json.loads(l))
    except ValueError: pass
H = [r for r in R if r.get('policy') == 'held'][-100:]
if len(H) < 50: sys.exit('Not enough HOME frames (need >=50); press Start to stand up and hold still for a few seconds first')
gy = max(math.sqrt(sum(x * x for x in r['imu']['gyro'])) for r in H)
if gy > 0.2: print('WARNING: body moved during window (max gyro %.2f rad/s); result unreliable' % gy)
d = {'joints15': [sum(r['joints'][j] for r in H) / len(H) for j in range(15)],
     'gravity': [sum(r['safety']['gravity'][k] for r in H) / len(H) for k in range(3)],
     'frames': len(H), 'span_s': H[-1]['t'] - H[0]['t'], 'gyro_max': gy}
json.dump(d, open(out, 'w'))
print('Saved', out, ': %d frames, %.1f s' % (len(H), d['span_s']))
