"""Find the turning point ”from stable to out of control” after the model takes over: the leg target deviates for the first time HOME Exceeded 15° At the moment, print the tilt, gravity, angular velocity and joint with the largest deviation frame by frame..
Usage: python3 failure_onset.py run-xxxx.jsonl(Get the first paragraph policy=walk)"""
import json, sys, math
def _load(f):
    out=[]
    for l in open(f, errors='replace'):
        try: out.append(json.loads(l))
        except ValueError: pass
    return out
R=_load(sys.argv[1]); print('read', len(R), 'Frame (bad lines skipped)')
i0=next(i for i,r in enumerate(R) if r.get('policy')=='walk'); i1=max(i for i,r in enumerate(R) if r.get('policy')=='walk')
home=R[i0-1]['targets']; LEG=[0,1,2,3,4,10,11,12,13,14]
N=['Left hip deviation','Left hip transverse','Left hip bend','Left knee','Left ankle','Neck','Head bent','Head tilt','Head horizontal','Mouth','Right hip deviation','Right hip transverse','Right hip bend','Right knee','Right ankle']
def tilt(g): n=math.sqrt(sum(x*x for x in g)); return math.degrees(math.acos(max(-1,min(1,-g[2]/n))))
dev=lambda r: max(abs(r['targets'][j]-home[j]) for j in LEG)
ib=next((i for i in range(i0,i1) if math.degrees(dev(R[i]))>15), i0)
print('Taken over 0s, Total duration', round(R[i1]['t']-R[i0]['t'],1),'s; Leg target deviated for the first time HOME Super 15° in', round(R[ib]['t']-R[i0]['t'],2),'s')
print(' Time   Deviation  Tilt  g(x,y,z)                 gyro(x,y,z)            The joint with the largest deviation')
for i in range(max(i0-10,ib-60), min(i1+5,ib+40), 2):
    r=R[i]; d=[abs(r['targets'][j]-home[j]) for j in range(15)]; jm=max(LEG,key=lambda j:d[j])
    g=r['safety']['gravity']; w=r['imu']['gyro']
    print(f"{r['t']-R[i0]['t']:5.2f}s {math.degrees(dev(r)):5.1f}° {tilt(g):5.1f}° ({g[0]:+.2f},{g[1]:+.2f},{g[2]:+.2f})  ({w[0]:+.2f},{w[1]:+.2f},{w[2]:+.2f})  {N[jm]} Target{math.degrees(r['targets'][jm]-home[jm]):+.0f}° Actual{math.degrees(r['joints'][jm]-home[jm]):+.0f}°")
