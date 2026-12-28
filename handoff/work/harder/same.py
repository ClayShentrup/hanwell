"""Known-list condition (1) (main, 26 Dec 13:5x): the hardest pick's loudness fall of 1.4 against 1.3.2 AT THE SAME SOUND: 1.3.2 with its knobs carried over; 1.4's Master moved until the loudest softer pick (of the pick group that falls most) is as loud as there (K-weighted, .05 LU), per output. Limit .03 phon.
python same.py ENGINE [setting ..]"""
import sys,os; E=sys.argv[1]; ARG=sys.argv[2:]
S0=["middle=0,presence=0","middle=0,presence=10,feedback=0","middle=0,presence=10","middle=0,feedback=0","middle=0","middle=0,clip=4","middle=0,treble=9.5","middle=0,treble=9","middle=5,feedback=0","middle=5","middle=0,master=9","middle=0,gain=8"]
src=open("harder/step5.py").read(); sys.argv=["step5.py"]; exec(src.split("import rows;")[0]); import rows; rows.pos.clear(); rows.pos.update(pos)
from scipy.signal import lfilter
def kw(x):
    x=lfilter([1.53512485958697,-2.69169618940638,1.19839281085285],[1,-1.69065929318241,.73248077421585],x); return lfilter([1,-2,1],[1,-1.99004745483398,.99007225036621],x)
def soft(y,p): z=kw(y); l=[10*np.log10(np.mean(z[q:q+L]**2)) for q,L in pos[p]]; return max(l[:-1])
t=tempfile.mkdtemp(prefix="hw_sm_"); C={}; TRIM=1.43330   # 1.4's Line output carries a loudness trim of +3.13 dB that 1.3.2 hasn't (kSpkT[0]): taken off, both are the speaker's volts
def ren(n,k,cl=None):
    old="132" in n; key=(n,*sorted(k.items()))
    if key not in C:
        subprocess.run([f"evn/cli_H_{n}",Q+"i.wav",t+"/o.wav"]+[f"{a}={b}" for a,b in (k132(k,cl) if old else k).items()]+[("cab=0" if old else "cabmode=0"),"echo=0","reverb=0"],check=True,capture_output=True,env=dict(os.environ,HW_THREADS="1")); C[key]=sf.read(t+"/o.wav")[0][:,0].astype(float)/(1 if old else TRIM)
    return C[key]
PH_=lambda fs:(os.path.exists(t+"/ph.json") and os.remove(t+"/ph.json"),subprocess.run(["harder/iso/v/bin/python","-W","ignore","harder/phonfast.py",t+"/ph.json"]+fs,check=True,capture_output=True,env=dict(os.environ,POS=Q+"pos.json")),json.load(open(t+"/ph.json")))[2]
WN=[w[0] for w in W]
def worst(v): return min((v[f"{l}|{p}"][j][i]-max(v[f"{l}|{p}"][j][:i]),p,WN[j]) for l in (80,100) for p in pos for j in range(3) for i in range(1,11))
bad=n=0; NM=("terminals","Cab","Mic","SM57")
try:
    for s in ARG or S0:
        C.clear(); k=dict(D0,**{q.split("=")[0]:float(q.split("=")[1]) for q in s.split(",")}); cl=9. if k["clip"]==4 else 4.7; a=ren("rel132",k,cl); b=ren(E,k); fs=[]
        for m in range(4):
            for nm,y in (("a",a),("b",b)): f=f"{t}/{nm}{m}.wav"; sf.write(f,cab(y,m).astype("f4"),FS,subtype="FLOAT"); fs.append(f)
        P=PH_(fs); todo=[]
        for m in range(4):
            wa,wb=worst(P[f"a{m}"]),worst(P[f"b{m}"])
            if wb[0]>=-.7: continue
            p=wb[1]; hi=k["master"]; ga=lambda M:soft(cab(ren("rel132",dict(k,master=M),cl),m),p); gb=lambda M:soft(cab(ren(E,dict(k,master=M)),m),p); d0=gb(hi)-ga(hi); M=hi; d=d0; WHO="1.4"
            if abs(d0)>.03:
                if d0>0: g=lambda M:gb(M)-ga(hi)
                else: WHO="1.3.2"; g=lambda M:ga(M)-gb(hi)   # 1.4 is the quieter one: 1.3.2's Master comes down instead (the setting under test stays)
                lo_,up=hi-3,hi; assert g(lo_)<0
                for _ in range(14):
                    M=.5*(lo_+up); d=g(M)
                    if abs(d)<=.03: break
                    lo_,up=(M,up) if d<0 else (lo_,M)
            f=f"{t}/m{m}.wav"; sf.write(f,cab(ren(E,dict(k,master=M)) if WHO=="1.4" else ren("rel132",dict(k,master=M),cl),m).astype("f4"),FS,subtype="FLOAT"); todo.append((m,wa,wb,M,d0,d,f,WHO))
        if not todo: print(f"{s} | no output over .7",flush=True); continue
        P=PH_([q[6] for q in todo])
        for m,wa,wb,M,d0,d,_,WHO in todo:
            w=worst(P[f"m{m}"]); n4,n3=(w,wa) if WHO=="1.4" else (wb,w); q=n4[0]-n3[0]; F=q<-.03; n+=1; bad+=F
            print(f"{s} | {NM[m]:9} | same pots 1.4 {wb[0]:+.3f}, 1.3.2 {wa[0]:+.3f}, 1.4 {d0:+.2f} LU louder | same sound: {WHO}'s Master {k['master']:g} -> {M:.2f} ({abs(d):.3f} LU off): 1.4 {n4[0]:+.3f} ({n4[1]} {n4[2]}) against 1.3.2 {n3[0]:+.3f} ({n3[1]} {n3[2]}): {q:+.3f} {'FAIL' if F else 'pass'}",flush=True)
finally: shutil.rmtree(t)
print(f"SUMMARY same sound {E}: {bad} FAIL of {n} rows over .7 (limit .03 phon worse than 1.3.2)")
