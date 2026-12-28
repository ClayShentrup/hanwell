"""The five settings one step in from the corner: hardest pick's worst fall, Cab, phon (80 / 100 dB, the larger) and dB, four picks. python step5.py ENGINE[:own1.3.2 clip] ..   (rel132 = 1.3.2 with its knobs carried over)
S=.. env: settings"""
import sys,os,subprocess,tempfile,shutil,json; A=sys.argv[1:]; sys.argv=["hardtab.py"]; sys.path.insert(0,"harder"); exec(open("harder/hardtab.py").read().split('if __name__=="__main__" and sys.argv[1:]!=["check"]')[0])
PK=["puzzle lead 2.63 s","puzzle lead 7.00 s","puzzle lead 8.66 s","shape rhythm 21.41 s"]; Q="harder/t5/"; D0=dict(gain=10,master=10,bass=0,middle=5,treble=10,presence=5,feedback=5,sag=0,bright=0,clip=1)
if not os.path.exists(Q+"pos.json"):
    X=sf.read(R+"i.wav")[0]; X=X[:,0] if X.ndim>1 else X; x=[]; n=0; pp={}
    for p in PK: P=pos[p]; a=P[0][0]-14400; b=P[-1][0]+P[-1][1]+9600; pp[p]=[(q-a+n,L) for q,L in P]; x.append(X[a:b]); n+=b-a
    sf.write(Q+"i.wav",np.concatenate(x).astype("f4"),FS,subtype="FLOAT"); json.dump(pp,open(Q+"pos.json","w"))
pos=json.load(open(Q+"pos.json")); SET=os.environ.get("S","middle=0,treble=9.5 middle=0,treble=9 middle=0,gain=8 middle=0,master=9 middle=5,feedback=0").split(); MD=[int(q) for q in os.environ.get("M","1").split(",")]
def k132(k,cl):
    p=[q for q in k if q not in ("clip","bright","sag")]; v=subprocess.run(["harder/inv131"]+[str(u) for q in p for u in (q,k[q])],capture_output=True,text=True,check=True).stdout.split(); return {**{a.split("=")[0]:float(a.split("=")[1]) for a in v},"sag":k["sag"],"bright":k["bright"],"clip":cl}
import rows; rows.pos.clear(); rows.pos.update(pos); F=[]
for e in A:
    n,_,cl=e.partition(":")
    for s in SET:
        k=dict(D0,**{q.split("=")[0]:float(q.split("=")[1]) for q in s.split(",")}); t=tempfile.mkdtemp(prefix="hw_s5_"); old="132" in n
        try: subprocess.run([f"evn/cli_H_{n}",Q+"i.wav",t+"/o.wav"]+[f"{a}={b}" for a,b in (k132(k,float(cl or 4.7)) if old else k).items()]+[("cab=0" if old else "cabmode=0"),"echo=0","reverb=0"],check=True,capture_output=True,env=dict(os.environ,HW_THREADS="1")); y=sf.read(t+"/o.wav")[0][:,0].astype(float)
        finally: shutil.rmtree(t)
        for m in MD: f=f"{Q}{n}{cl}@{s}@{m}.wav"; sf.write(f,cab(y,m).astype("f4"),FS,subtype="FLOAT"); F.append(f)
o=Q+f"ph_{os.getpid()}.json"; subprocess.run(["harder/iso/v/bin/python","-W","ignore","harder/phonfast.py",o]+F,check=True,capture_output=True,env=dict(os.environ,POS=Q+"pos.json")); PH=json.load(open(o)); os.remove(o); WN=[w[0] for w in W]
for e in A:
    n,_,cl=e.partition(":"); O=[]
    for s in SET:
        for m in MD:
            b=f"{n}{cl}@{s}@{m}"; y=sf.read(Q+b+".wav")[0]; w=min((v[j][i]-max(v[j][:i]),p,j) for l in (80,100) for p in pos for v in (PH[b][f"{l}|{p}"],) for j in range(3) for i in range(1,11)); f=min(q[0] for q in falls(y)); P=pos["puzzle lead 8.66 s"][-1]; O.append(f"{w[0]:+.3f} ({f:+.2f} dB{'' if w[1:]==('puzzle lead 8.66 s',2) else ', '+w[1]+' '+WN[w[2]]})"); os.remove(Q+b+".wav")
    print(f"{e:<22}"+" | ".join(O),flush=True)
