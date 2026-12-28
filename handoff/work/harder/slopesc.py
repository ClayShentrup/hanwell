"""_calc_slopes(nm)[0] through slopes.c; its tables are read out of the installed library's own function. python slopesc.py: value for value against the original"""
import ctypes,os,inspect,re,numpy as np
from mosqito.sq_metrics.loudness.loudness_zwst._calc_slopes import _calc_slopes as ORIG
_s=inspect.getsource(ORIG); _g=lambda n:eval(re.search(n+r" = array\((\s*\[.*?\n        \]\n)    \)",_s,re.S)[1].strip()); ZUP,RNS,USL=(np.array(_g(n),float) for n in ("zup","rns","usl")); assert ZUP.shape==(21,) and RNS.shape==(18,) and USL.shape==(18,8)
ZE=(ZUP*10).astype(np.int32); RR=np.round(RNS,8); US=np.ascontiguousarray(np.append(USL,np.tile(USL[:,7],13).reshape(13,18).T,axis=1)); L=ctypes.CDLL(os.path.dirname(os.path.abspath(__file__))+"/slopes.so"); D=ctypes.POINTER(ctypes.c_double); p=lambda a:a.ctypes.data_as(D)
def total(nm):
    nm=np.ascontiguousarray(nm,dtype=np.float64); assert nm.shape[0]==21; N=np.empty(nm.shape[1]); L.slopes(p(nm),ctypes.c_long(nm.shape[1]),p(ZUP),ZE.ctypes.data_as(ctypes.POINTER(ctypes.c_int)),p(RNS),p(RR),p(US),p(N)); return N
if __name__=="__main__":
    import time; g=np.random.default_rng(3); bad=n=0; w=0; a=b=0
    for k in range(60):
        T=int(g.integers(2,6000)); x=np.exp(g.normal(g.uniform(-4,2),g.uniform(.2,2.5),(21,T)))*(g.random((21,T))>g.uniform(0,.6))
        if k%3==0: x=np.cumsum(g.normal(0,.3,(21,T)),0).clip(0)
        if k%4==1: x=np.round(x,1)      # ties
        t=time.time(); o=ORIG(x)[0]; a+=time.time()-t; t=time.time(); c=total(x); b+=time.time()-t; bad+=int((o!=c).sum()); w=max(w,abs(o-c).max()); n+=T
    print(f"SLOPES: {n} instants, {bad} differ, largest {w:.2e} sone; {a:.1f} s against {b:.1f} s: {'pass' if bad==0 else 'FAIL'}")
