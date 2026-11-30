"""Each joint: difference in angle (actual speed) vs robotd reported speed. Ratio≈+1 normal, ≈-1 Number reversed, deviation 1 Many instructions have wrong proportions."""
import json, sys, math
R=[]
for _l in open(sys.argv[1], errors='replace'):
    try: R.append(json.loads(_l))
    except ValueError: pass
NAMES=['Left hip yaw','Left hip roll','Left hip pitch','Left knee','Left ankle','Neck pitch','Head pitch','Head yaw','Head roll','Mouth','Right hip yaw','Right hip roll','Right Hip Pitch','Right knee','Right ankle']
print(f"{'Joint':6s} Sample  Correlation coefficient  Proportion(Report/Real)")
for j,n in enumerate(NAMES):
    xs=[];ys=[]
    for i in range(1,len(R)-1):
        dt=R[i+1]['t']-R[i-1]['t']
        if not 0.03<dt<0.06: continue
        d=(R[i+1]['joints'][j]-R[i-1]['joints'][j])/dt; v=R[i]['velocities'][j]
        if abs(d)>0.3: xs.append(d); ys.append(v)
    if len(xs)<20: print(f"{n:6s} {len(xs):4d}  (Too little movement)"); continue
    mx=sum(xs)/len(xs); my=sum(ys)/len(ys)
    cov=sum((a-mx)*(b-my) for a,b in zip(xs,ys)); sx=math.sqrt(sum((a-mx)**2 for a in xs)); sy=math.sqrt(sum((b-my)**2 for b in ys))
    ratio=sum(a*b for a,b in zip(xs,ys))/sum(a*a for a in xs)
    print(f"{n:6s} {len(xs):4d}  {cov/(sx*sy):+.3f}    {ratio:+.2f}")
