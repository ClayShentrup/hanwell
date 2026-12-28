"""Loudness of each pick by ISO 532-1 (MoSQITo's time-varying Zwicker method, free field), phon.   v/bin/python phon.py OUT.json WAV..
The whole stream is read as played: the loudest 20-100 ms of any pick in it is set to SPL dB (80 and 100, both kept). In each window (first 20 ms / 20-100 ms / held) the mean of the loudness over time in sone, as phon."""
import sys,json,os,numpy as np,soundfile as sf
from mosqito.sq_metrics import loudness_zwtv
H=os.path.dirname(os.path.abspath(__file__)); pos=json.load(open(os.environ.get("POS",H+"/rr/pos.json"))); FS=48000; ph=lambda n:40+10*np.log2(n) if n>=1 else max(3.,40*n**.35); OUT=sys.argv[1]; D=json.load(open(OUT)) if os.path.exists(OUT) else {}
for w in sys.argv[2:]:
    nm=os.path.basename(w)[:-4]
    if nm in D: continue
    y=sf.read(w)[0]; y=y[:,0] if y.ndim>1 else y; ref=max(np.std(y[q+960:q+4800]) for P in pos.values() for q,L in P); D[nm]={}
    for spl in (80,100):
        for k,P in pos.items():
            a=P[0][0]-9600; b=min(len(y),P[-1][0]+P[-1][1]+4800); N,_,_,t=loudness_zwtv(y[a:b]*2e-5*10**(spl/20)/ref,FS); t=np.arange(len(N))*.002
            D[nm][f"{spl}|{k}"]=[[ph(float(N[(t>=(q-a)/FS+u)&(t<(q-a)/FS+min(L/FS,v))].mean())) for q,L in P] for u,v in ((0,.02),(.02,.1),(.1,9))]
    json.dump(D,open(OUT,"w")); print(nm,flush=True)
print("phon done")
