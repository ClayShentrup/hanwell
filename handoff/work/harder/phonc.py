"""phon.py with the same arithmetic, many streams through the slow loop at once (MoSQITo 1.2.1's _nl_loudness works band by band, so streams may be stacked; shorter ones are padded with silence, as its own last step assumes).
v/bin/python phonfast.py OUT.json WAV..   |   v/bin/python phonfast.py check OLD.json N WAV.. : the first N files of OLD.json again, largest difference in phon"""
import sys,json,os,time,ctypes,numpy as np,soundfile as sf
from math import sqrt,exp
from mosqito.sq_metrics.loudness.loudness_zwtv import loudness_zwtv as Z
import importlib; Z=importlib.import_module("mosqito.sq_metrics.loudness.loudness_zwtv.loudness_zwtv")
H=os.path.dirname(os.path.abspath(__file__)); pos=json.load(open(os.environ.get("POS",H+"/rr/pos.json"))); FS=48000; ph=lambda n:40+10*np.log2(n) if n>=1 else max(3.,40*n**.35)
sys.path.insert(0,H); import slopesc as SL   # exact port of the library's _calc_slopes (slopesc.py proves it)
LIB=ctypes.CDLL(H+"/nl.so")   # the slow loop in C (nl.c), the same arithmetic
def nl(cores,it=24):
    T=max(c.shape[1] for c in cores); X=np.concatenate([np.pad(c,((0,0),(0,T+1-c.shape[1]))) for c in cores]); ts,tl,tv=.005,.015,.075; dt=1/(2000*it); P=(tv+tl)/(tv*ts); Q=1/(ts*tv); r=sqrt(P*P/4-Q); a,b=-P/2+r,-P/2-r; den=tv*(a-b); e1,e2=exp(a*dt),exp(b*dt)
    B=[(e1-e2)/den,((tv*b+1)*e1-(tv*a+1)*e2)/den,((tv*a+1)*e1-(tv*b+1)*e2)/den,(tv*a+1)*(tv*b+1)*(e1-e2)/den,exp(-dt/tl),exp(-dt/tv)]
    X=np.ascontiguousarray(X,dtype=np.float64); out=np.empty((X.shape[0],T)); Bc=(ctypes.c_double*6)(*B); D_=ctypes.POINTER(ctypes.c_double)
    LIB.nl(X.ctypes.data_as(D_),out.ctypes.data_as(D_),ctypes.c_long(X.shape[0]),ctypes.c_long(T),ctypes.c_long(it),Bc)
    k=0; R=[]
    for c in cores: R.append(out[k:k+c.shape[0],:c.shape[1]]); k+=c.shape[0]
    return R
def run(ws):
    J=[]
    TO={}   # one analysis per signal: the second listening level is 20 dB more in every band (checked against phonfast.py)
    for w in ws:
        y=sf.read(w)[0]; y=y[:,0] if y.ndim>1 else y; ref=max(np.std(y[q+960:q+4800]) for P in pos.values() for q,L in P)
        for spl in (80,100):
            for k,P in pos.items():
                a=P[0][0]-9600; b=min(len(y),P[-1][0]+P[-1][1]+4800)
                if (w,k) not in TO: TO[w,k]=Z._third_octave_levels(y[a:b]*2e-5*10**(100/20)/ref,FS)[0]
                J.append((w,spl,k,a,Z._main_loudness(TO[w,k]+(spl-100),"free")))
    D={}
    for (w,spl,k,a,_),c in zip(J,nl([j[4] for j in J])):
        N=Z._temporal_weighting(SL.total(c))[::4]; t=np.arange(len(N))*.002
        D.setdefault(os.path.basename(w)[:-4],{})[f"{spl}|{k}"]=[[ph(float(N[(t>=(q-a)/FS+u)&(t<(q-a)/FS+min(L/FS,v))].mean())) for q,L in pos[k]] for u,v in ((0,.02),(.02,.1),(.1,9))]
    return D
if __name__=="__main__":
    if sys.argv[1]=="check":
        O=json.load(open(sys.argv[2])); n=int(sys.argv[3]); ws=[w for w in sys.argv[4:] if os.path.basename(w)[:-4] in O][:n]; t0=time.time(); D=run(ws); m=[abs(x-y) for f in D for k in D[f] for a,b in zip(D[f][k],O[f][k]) for x,y in zip(a,b)]
        print(f"PHONFAST check: {len(ws)} files, {len(m)} readings, largest difference {max(m):.2e} phon, {time.time()-t0:.0f} s: {'pass' if max(m)<.001 else 'FAIL'}"); sys.exit()
    OUT=sys.argv[1]; D=json.load(open(OUT)) if os.path.exists(OUT) else {}; W=[w for w in sys.argv[2:] if os.path.basename(w)[:-4] not in D]; n=int(os.environ.get("BATCH",6))
    for i in range(0,len(W),n): D.update(run(W[i:i+n])); json.dump(D,open(OUT+".new","w")); os.replace(OUT+".new",OUT); print(len(D),flush=True)
    print("phon done")
