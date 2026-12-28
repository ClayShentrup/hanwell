"""Played distortion in percent at a low Gain, 1.4 (final values, all twelve positions, four recordings (main, 27 Dec).  g2pct.py GAIN"""
import os,sys; W_=os.path.expanduser("~/hanwell-work/"); G=float(sys.argv[1]); sys.argv=sys.argv[:1]; sys.path[:0]=[W_+"clipsw",W_+"split",os.path.expanduser("~/hanwell-lm/tools")]
from base import *; import numpy as np, perceptual as PM; PM._calibrate(); s_=open(W_+"clipsw/lawrows.py").read(); exec(s_[s_.index("import os,sys,numpy"):s_.index("for C in ARG:")].replace("ARG=sys.argv[1:]; ",""))
C=dict(bright=1,echo=0,reverb=0,master=4.3); N4=dict(C,bass=8.3066,middle=6.4728,treble=7.6646,presence=7.1855,feedback=6.7852,sag=3.8737,gain=G); O=dict(C,bass=8.5,middle=6.8,treble=7.5,presence=6,feedback=6.6,sag=2.8,gain=G)
for nm,cli,k,cl in (("1.4","evn/cli_D_land21",N4,tuple(range(12))),):
    for c in cl:
        y=[np.asarray(q,float) for q in ren(f"hp_{os.getpid()}",W_+cli,dict(k,clip=c),env={},keep=False)]; p=[played(np.asarray(D[i],float),q) for i,q in enumerate(y)]; l=[PM.loudness(q)[0] for q in y]
        print(f"PCT {nm} gain {G:g} clip {c:g}: "+" ".join(f"{v:5.1f}" for v in p)+f" %, mean {np.mean(p):.1f}; loudness {np.mean(l):.2f}",flush=True)
