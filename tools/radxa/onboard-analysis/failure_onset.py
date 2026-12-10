"""Find the inflection point from stable to runaway after policy takeover: prints tilt, gravity, gyro, and most-deviated joint around the first leg target >15 deg from HOME.
Usage: python3 failure_onset.py run-xxxx.jsonl (uses first policy=walk segment)"""
import json, sys, math
def _load(f):
    out=[]
    for l in open(f, errors='replace'):
        try: out.append(json.loads(l))
        except ValueError: pass
    return out
R=_load(sys.argv[1]); print('Loaded', len(R), 'frames (corrupt lines skipped)')
i0=next(i for i,r in enumerate(R) if r.get('policy')=='walk'); i1=max(i for i,r in enumerate(R) if r.get('policy')=='walk')
home=R[i0-1]['targets']; LEG=[0,1,2,3,4,10,11,12,13,14]
N=['L_hip_yaw','L_hip_roll','L_hip_pitch','L_knee','L_ankle','neck','head_pitch','head_yaw','head_roll','mouth','R_hip_yaw','R_hip_roll','R_hip_pitch','R_knee','R_ankle']
def tilt(g): n=math.sqrt(sum(x*x for x in g)); return math.degrees(math.acos(max(-1,min(1,-g[2]/n))))
dev=lambda r: max(abs(r['targets'][j]-home[j]) for j in LEG)
ib=next((i for i in range(i0,i1) if math.degrees(dev(R[i]))>15), i0)
print('Takeover at 0s, total span', round(R[i1]['t']-R[i0]['t'],1),'s; leg target first exceeded 15 deg from HOME at', round(R[ib]['t']-R[i0]['t'],2),'s')
print(' Time   Dev   Tilt  g(x,y,z)                 gyro(x,y,z)            Max-dev joint')
for i in range(max(i0-10,ib-60), min(i1+5,ib+40), 2):
    r=R[i]; d=[abs(r['targets'][j]-home[j]) for j in range(15)]; jm=max(LEG,key=lambda j:d[j])
    g=r['safety']['gravity']; w=r['imu']['gyro']
    print(f"{r['t']-R[i0]['t']:5.2f}s {math.degrees(dev(r)):5.1f}deg {tilt(g):5.1f}deg ({g[0]:+.2f},{g[1]:+.2f},{g[2]:+.2f})  ({w[0]:+.2f},{w[1]:+.2f},{w[2]:+.2f})  {N[jm]} tgt{math.degrees(r['targets'][jm]-home[jm]):+.0f}deg act{math.degrees(r['joints'][jm]-home[jm]):+.0f}deg")
