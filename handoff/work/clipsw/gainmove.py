"""THE HOLD'S MISS AS A MOVE OF THE GAIN KNOB (main, 27 Dec, named before the low-Gain figures were in): how far Gain has to be turned at Clip 0, everything else the same, to change the apparent distortion (perceptual pdl, mean of the four recordings) by the same amount as
Clip's position does. Raw = the change against Clip 0; miss = against the hold's own line (.17 dB less at the last position). Reads the HOLD rows of the logs.   gainmove.py TREE GAIN.. """
import os,sys,re,glob; W_=os.path.expanduser("~/hanwell-work/"); T=sys.argv[1]; GS=list(map(float,sys.argv[2:])); sys.argv=sys.argv[:1]; sys.path[:0]=[W_+"clipsw",W_+"split",os.path.expanduser("~/hanwell-lm/tools")]
from base import *; import numpy as np, perceptual as PM; PM._calibrate(); HIS=dict(bright=1,bass=8.3066,middle=6.4728,treble=7.6646,presence=7.1855,feedback=6.7852,sag=3.8737,echo=0,reverb=0,master=4.3,clip=0); C={}
def P(g):
    if g not in C:
        f=lambda x,s:[np.asarray(q,float)/s for q in ren(f"gm_{os.getpid()}",W_+"evn/cli_D_"+T,dict(HIS,gain=g),x=x,env={},keep=False)]; a=f(None,1.); b=f([np.asarray(d)*.01 for d in D],.01); C[g]=np.array([PM.pdl_of(p,q) for p,q in zip(a,b)])
    return C[g]
L="\n".join(open(p).read() for p in ("clipsw/p6.log","clipsw/p7.log","clipsw/p8.log") if os.path.exists(p))
for G in GS:
    e={}
    DV=[8.53,9.47,10.50,11.72,13.05,14.565,16.20,17.93,19.605,21.145,22.25]; U1=[(d-DV[0])/(DV[-1]-DV[0]) for d in DV]   # lad.py's travel
    for g,n,m,s,t_ in re.findall(rf"HOLD {T} gain (\S+) master 4.3 his, (\d+): distortion ([+-][\d.]+) dB mean, ([+-][\d.]+) single.*?counted from position 1: ([+-][\d.]+)\)",L):
        if abs(float(g)-G)<1e-6: e[int(n)]=(float(m),float(t_)-.17*U1[int(n)-1])
    ds=[d for d in (-2,-1.5,-1,-.75,-.5,-.35,-.2,-.1,0,.1,.2,.35,.5,.75,1,1.5,2) if 0<=G+d<=10]; v=[]
    for d in sorted(ds,key=abs):
        v.append((d,float((P(G+d)-P(G)).mean())))
        lo,hi=min(x for _,x in v),max(x for _,x in v); need=[m for m,_ in e.values()]+[r for _,r in e.values()]
        if len(v)>=5 and need and lo<=min(need) and hi>=max(need): break
    v.sort(); xs=[a for a,_ in v]; ys=[b for _,b in v]; print(f"GAINLINE {T} gain {G:g}, Clip 0: pdl {P(G).mean():.2f} dB; turned by "+" ".join(f"{a:+g}:{b:+.3f}" for a,b in v))
    def mv(q):   # the smallest turn that does it, linear between the points read
        c=[]
        for (a0,b0),(a1,b1) in zip(v,v[1:]):
            if b0!=b1 and min(b0,b1)<=q<=max(b0,b1): c.append(a0+(q-b0)/(b1-b0)*(a1-a0))
        return min(c,key=abs) if c else None
    fm=lambda z:"beyond the points read" if z is None else f"{z:+.3f}"
    for n in sorted(e): m,s=e[n]; print(f"GAINMOVE {T} gain {G:g} position {n}: miss {m:+.3f} dB = {fm(mv(m))} of the Gain knob; raw {s:+.3f} dB = {fm(mv(s))}",flush=True)
