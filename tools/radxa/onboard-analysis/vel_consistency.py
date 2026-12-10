"""Per joint: finite-difference angle rate (actual speed) vs robotd reported velocity. Ratio ~+1 is normal, ~-1 means inverted sign, far from 1 means wrong scale."""
import json, sys, math
R=[]
for _l in open(sys.argv[1], errors='replace'):
    try: R.append(json.loads(_l))
    except ValueError: pass
NAMES=['L_hip_yaw','L_hip_roll','L_hip_pitch','L_knee','L_ankle','neck_pitch','head_pitch','head_yaw','head_roll','mouth','R_hip_yaw','R_hip_roll','R_hip_pitch','R_knee','R_ankle']
print(f"{'Joint':12s} Samples  Corr   Ratio(rep/act)")
for j,n in enumerate(NAMES):
    xs=[];ys=[]
    for i in range(1,len(R)-1):
        dt=R[i+1]['t']-R[i-1]['t']
        if not 0.03<dt<0.06: continue
        d=(R[i+1]['joints'][j]-R[i-1]['joints'][j])/dt; v=R[i]['velocities'][j]
        if abs(d)>0.3: xs.append(d); ys.append(v)
    if len(xs)<20: print(f"{n:12s} {len(xs):4d}  (too little motion)"); continue
    mx=sum(xs)/len(xs); my=sum(ys)/len(ys)
    cov=sum((a-mx)*(b-my) for a,b in zip(xs,ys)); sx=math.sqrt(sum((a-mx)**2 for a in xs)); sy=math.sqrt(sum((b-my)**2 for b in ys))
    ratio=sum(a*b for a,b in zip(xs,ys))/sum(a*a for a in xs)
    print(f"{n:12s} {len(xs):4d}  {cov/(sx*sy):+.3f}    {ratio:+.2f}")
