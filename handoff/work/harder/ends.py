"""HARDER IS NEVER QUIETER with the tone knobs at their ends (coordinator, 26 Dec): picks.py's real picks alone, every setting of Bass and Treble 0/5/10 x Gain 6/8/10 x Master 6/8/10, Sag 0, effects off; the rest of the knobs as given.
python ends.py CLI TAG OUTPUTS(0 or 0,1,2,3) key=value ..   env GRID=gain:8,10;bass:0;.. cuts the grid.   Judged exactly as picks.py judges (limit 0.3 dB, first 20 ms / 20-100 ms / held)."""
import sys,os,json,itertools,subprocess,tempfile,shutil,hashlib,numpy as np,soundfile as sf
H=os.path.dirname(os.path.abspath(__file__)); FS=48000; TOL=.3; RECS=("puzzle","red","shape"); CLI,TAG,OUTS=os.path.abspath(sys.argv[1]),sys.argv[2],[int(q) for q in sys.argv[3].split(",")]; KW=sys.argv[4:]; NM={0:"terminals",1:"Cab",2:"Mic classic",3:"Mic SM57"}
pos0=json.load(open(H+"/picks.json")); x,_=sf.read(H+"/picks.wav",dtype="float32"); pos={}; o=[np.zeros(FS//2,"f4")]; n=FS//2
for k,P in pos0.items():
    if k.split()[0] not in RECS: continue
    a,b=P[0][0]-240,P[-1][0]+P[-1][1]+int(.4*FS); pos[k]=[(q-a+n,L) for q,L in P]; o.append(x[a:b]); n+=b-a
x=np.concatenate(o); db=lambda v:20*np.log10(max(v,1e-12))
def judge(y):
    w=(0,"","",0); bad=0
    for k,P in pos.items():
        for nm,a,b in (("first 20 ms",0,.02),("20-100 ms",.02,.1),("held",.1,9)):
            v=[db(np.sqrt(np.mean(y[q+int(a*FS):q+min(L,int(b*FS))]**2))) for q,L in P]; d=[v[i]-max(v[:i]) for i in range(1,len(v))]; i=int(np.argmin(d)); bad+=d[i]<-TOL
            if d[i]<w[0]: w=(d[i],k,nm,-36+3*(i+1))
    return w,bad
G=dict(gain=[6,8,10],master=[6,8,10],bass=[0,5,10],treble=[0,5,10])
for q in filter(None,os.environ.get("GRID","").split(";")): a,b=q.split(":"); G[a]=[float(v) for v in b.split(",")]
t=tempfile.mkdtemp(prefix="hw_ends_"); W=[]; F=0; N=0
try:
    sf.write(t+"/i.wav",x,FS,subtype="FLOAT"); print(f"engine {hashlib.sha256(open(CLI,'rb').read()).hexdigest()[:12]}, {len(pos)} picks, {len(x)/FS:.0f} s; "+" ".join(KW),flush=True)
    for v in itertools.product(*G.values()):
        s=dict(zip(G,v))
        for m in OUTS:
            p=subprocess.run([CLI,t+"/i.wav",t+"/o.wav"]+KW+[f"{a}={b:g}" for a,b in s.items()]+([f"cab={m}"] if "132" in CLI else [f"cabmode={m}"])+["echo=0","reverb=0"],capture_output=True,text=True,env=dict(os.environ,HW_THREADS="1")); assert p.returncode==0,p.stderr[-300:]
            w,b=judge(sf.read(t+"/o.wav")[0][:,0]); N+=1; F+=b>0; W.append((w[0],s,NM[m])); print(f"  {'FAIL' if b else 'pass'} {TAG} {NM[m]} "+" ".join(f"{a} {q:g}" for a,q in s.items())+f": worst {w[0]:+.2f} dB ({w[1]}, {w[2]}, pick at {w[3]} dBFS), {b} of {3*len(pos)} rows over",flush=True)
finally: shutil.rmtree(t,ignore_errors=True)
w=min(W,key=lambda q:q[0]); print(f"SUMMARY ends {TAG}: {F} of {N} settings FAIL (limit -{TOL} dB); worst {w[0]:+.2f} dB at {w[1]} {w[2]}",flush=True)
