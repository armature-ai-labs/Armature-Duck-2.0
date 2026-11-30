"""Check with video IMU Self-consistent: machine system gravity g The change rate of should satisfy dg/dt = -ω × g(ω The angular velocity of the body).
Compare several possible errors(ω negation, negation of each axis, axis interchange), whichever one is most consistent with the actual measurement will indicate IMU What is the actual situation?."""
import json, sys, math, itertools
R=[]
for _l in open(sys.argv[1], errors='replace'):
    try: R.append(json.loads(_l))
    except ValueError: pass
R=[r for r in R if r.get('policy') in ('walk','homing') or True]
g=[r['safety']['gravity'] for r in R]; w=[r['imu']['gyro'] for r in R]; t=[r['t'] for r in R]
def cross(a,b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
pairs=[]
for i in range(1,len(R)-1):
    dt=t[i+1]-t[i-1]
    if not 0.03<dt<0.06: continue
    dg=[(g[i+1][k]-g[i-1][k])/dt for k in range(3)]
    if math.sqrt(sum(x*x for x in dg))<0.3: continue          # Only look at the obvious moment of rotation
    pairs.append((dg,w[i],g[i]))
print('Valid sample', len(pairs), '(|dg/dt|>0.3/s)')
def score(T):
    num=0; den1=0; den2=0
    for dg,wi,gi in pairs:
        pred=[-x for x in cross(T(wi),gi)]
        num+=sum(a*b for a,b in zip(dg,pred)); den1+=sum(a*a for a in dg); den2+=sum(b*b for b in pred)
    return num/math.sqrt(den1*den2) if den1 and den2 else float('nan')
cands={'As is ω':lambda v:v,'ω Negate the whole':lambda v:[-v[0],-v[1],-v[2]]}
for perm in itertools.permutations(range(3)):
    for signs in itertools.product((1,-1),repeat=3):
        name=f"ω'=({','.join(('-' if s<0 else '+')+'xyz'[p] for p,s in zip(perm,signs))})"
        cands[name]=(lambda perm,signs:lambda v:[signs[k]*v[perm[k]] for k in range(3)])(perm,signs)
res=sorted(((score(T),n) for n,T in cands.items()),reverse=True)
print('As is ω degree of agreement(1=completely consistent, -1=Completely opposite): ', round(score(cands['As is ω']),3))
print('Most consistent 5 species: '); [print('  ',round(s,3),n) for s,n in res[:5]]
# Gravity in standing position
held=[r['safety']['gravity'] for r in R if r.get('policy')=='held'][-200:]
if held: print('Average gravity while standing', [round(sum(x[k] for x in held)/len(held),3) for k in range(3)])
