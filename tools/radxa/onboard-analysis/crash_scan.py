"""Each video: status switching timeline, joystick instructions, safety status of the last few frames; combined with the same segment health CSV Check the voltage/Temperature. read only.
The time is in the video wall(Wall Clock): duck_rec in robotd Will reconnect after restarting, robotd own t Will return to zero.
Usage: python3 crash_scan.py run-xxx.jsonl [health-xxx.csv]"""
import csv, json, math, sys

R = []
for l in open(sys.argv[1], errors="replace"):
    try:
        d = json.loads(l)
    except ValueError:
        continue
    if 'rec_error' in d:
        print('  rec_error', d)
        continue
    if 'wall' in d and 't' in d:
        R.append(d)
if not R:
    sys.exit('empty')
w0 = R[0]['wall']
print(f"{sys.argv[1]}: {len(R)} Frame, {R[-1]['wall'] - w0:.1f} s, wall {w0:.0f}->{R[-1]['wall']:.0f}")


def req(r):
    return (r.get('move') or {}).get('requested', [0, 0, 0])


prev = None
for r in R:
    s = r.get('safety', {})
    key = (r.get('policy'), s.get('limp'), s.get('fallen'))
    if key != prev:
        print(f"  {r['wall'] - w0:7.2f}s policy={r.get('policy')} limp={s.get('limp')} fallen={s.get('fallen')} Joystick={req(r)}")
        prev = key
moving = [r for r in R if any(abs(v) > 0.01 for v in req(r))]
if moving:
    print(f"  Frame with joystick instructions: {len(moving)}, first time {moving[0]['wall'] - w0:.2f}s Last time {moving[-1]['wall'] - w0:.2f}s Sample {req(moving[-1])}")
print('Finally 3 Frame:')
for r in R[-3:]:
    s = dict(r.get('safety', {}))
    g = s.pop('gravity', None) or [0, 0, -1]
    n = math.sqrt(sum(x * x for x in g)) or 1
    tilt = math.degrees(math.acos(max(-1, min(1, -g[2] / n))))     # Gravity points downward when standing upright(g_z<0), Inclination 0°
    print(f"  {r['wall'] - w0:7.2f}s policy={r.get('policy')} loop={r.get('loop')} Inclination={tilt:.1f}° Joystick={req(r)} safety={s}")
if len(sys.argv) > 2:
    rows = list(csv.reader(open(sys.argv[2])))
    print('health:', rows[0])
    print(f"  {len(rows) - 1} OK; finally 6 OK:")
    for row in rows[-6:]:
        print('  ', row)
    try:
        vi = rows[0].index(next(h for h in rows[0] if 'volt' in h.lower()))
        vs = [float(x[vi]) for x in rows[1:] if x[vi] not in ('', 'None')]
        print(f"  Voltage lowest {min(vs):.2f} highest {max(vs):.2f}")
    except Exception as e:
        print('  Voltage column parsing failed', e)
