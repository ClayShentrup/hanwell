"""FOR THE OWNER'S TABLE: hard picks, .7 phon for every row (however small the fall in dB), 1.4 against 1.3.2 AT THE SAME SOUND: 1.3.2 with its knobs carried over by the knob table, then per output the louder one's Master down until the loudest softer pick (of 1.4's worst pick group) is equally loud (.05 LU).
Stage 1: the four worst picks (step5.py) x 11 levels x 3 windows, 80 and 100 dB, four outputs. ALL=1: all twelve picks (stage 2, settings by name).
python phm.py ENGINE OUT.json [setting names ..]   SHARD=i/n"""
import fcntl,sys,os; E,OUT=sys.argv[1:3]; ONLY=sys.argv[3:]; ALL=os.environ.get("ALL"); sys.argv=["same.py",E]
src=open("harder/same.py").read(); exec(src.split("PH_=lambda")[0])
if ALL: Q="harder/rr/"; pos=json.load(open(Q+"pos.json")); rows.pos.clear(); rows.pos.update(pos)
WN=[w[0] for w in W]; NM=("terminals","Cab","Mic","SM57"); D1=dict(D0); HIS=dict(gain=9.6151,clip=1,bass=8.3066,middle=6.4728,treble=7.6646,presence=7.1855,feedback=6.7852,sag=3.8737,master=4.3,bright=1); S={}
MP=json.loads(subprocess.run([f"evn/cli_H_{E}","--map131"],capture_output=True,text=True,check=True).stdout); sg_=MP["sag"]; SGN=lambda v:float(np.interp(v,sg_,np.arange(len(sg_))*10/(len(sg_)-1)))
assert abs(SGN(3.8737)-2.8)<.02,SGN(3.8737)
def k132_(k): q=k132({a:b for a,b in k.items() if a!="_s"},{0:4.7,1:4.7,4:9.,5:10.,10:10.}[k["clip"]]); q["sag"]=k.get("_s",SGN(k["sag"])); return q   # Clip 0 is judged against his own 1.3.2 Clip (main, 26 Dec)
def add(n,**k): S[n]=k
for T in (10,):
    for b in (0,5,10):
        for m in (0,5,10): add(f"bass={b},middle={m}",**dict(D0,treble=T,bass=b,middle=m))
    for m in (0,5):
        for q,vs in dict(master=(5,6,7,8,9),gain=(6,8),presence=(0,10),feedback=(0,10),clip=(0,4,10),sag=(5,10),bright=(1,)).items():
            for v in vs: add(f"middle={m},{q}={v}",**dict(D0,treble=T,middle=m,**{q:v}))
        for p in (0,10):
            for f in (0,10): add(f"middle={m},presence={p},feedback={f}",**dict(D0,treble=T,middle=m,presence=p,feedback=f))
for M in (4.3,7,8,9,10): add(f"HIS master={M:g}",**dict(HIS,master=M))
for M in (8,9,10): add(f"HIS master={M:g},sag=3.1",**dict(HIS,master=M,sag=3.1,_s=2.8))
for c in (0,4,10): add(f"HIS clip={c}",**dict(HIS,clip=c))
for p in json.loads(subprocess.run([f"evn/cli_H_{E}","--presets"],capture_output=True,text=True,check=True).stdout): add("PRESET "+p["name"],**{k:v for k,v in p["knobs"].items() if k in D0})
for T in (9.5,9,8.5,8,7):
    for nm,x in {"":{},",presence=10":dict(presence=10),",feedback=0":dict(feedback=0),",presence=10,feedback=0":dict(presence=10,feedback=0),",master=9":dict(master=9),",gain=8":dict(gain=8)}.items(): add(f"treble={T:g},middle=0{nm}",**dict(D0,treble=T,middle=0,**x))
for T in (0,5):
    for b in (0,5,10):
        for m in (0,5,10): add(f"treble={T},bass={b},middle={m}",**dict(D0,treble=T,bass=b,middle=m))
def rn(n,k,inp,cut=None):
    old="132" in n; kk={a:b for a,b in (k132_(k) if old else k).items() if a!="_s"}
    subprocess.run([f"evn/cli_H_{n}",inp,t+"/o.wav"]+[f"{a}={b}" for a,b in kk.items()]+[("cab=0" if old else "cabmode=0"),"echo=0","reverb=0"],check=True,capture_output=True,env=dict(os.environ,HW_THREADS="1")); return sf.read(t+"/o.wav")[0][:,0].astype(float)/(1 if old else TRIM)
def phon(fs,ps=None):
    j=t+"/ph.json"; os.path.exists(j) and os.remove(j); pf=t+"/pos.json"; json.dump(ps or pos,open(pf,"w")); subprocess.run(["harder/iso/v/bin/python","-W","ignore","harder/phonc.py",j]+fs,check=True,capture_output=True,env=dict(os.environ,POS=pf,BATCH="8")); return json.load(open(j))
def rowsof(v,z):   # (phon, dB, pick, window, level)
    fa={(kk,w,l):d for d,kk,w,l,_ in falls(z)}; return [(min(v[f"{s}|{kk}"][w][l]-max(v[f"{s}|{kk}"][w][:l]) for s in (80,100)),fa[kk,WN[w],-36+3*l],kk,WN[w],-36+3*l) for kk in pos for w in range(3) for l in range(1,11)]
X0=sf.read(Q+"i.wav")[0]; X0=X0[:,0] if X0.ndim>1 else X0
if os.environ.get("FLIP"): X0=-X0; assert "turn" in OUT,"a turned run writes its own file"   # every pick turned (main, 27 Dec)
if not ALL:   # only the picks in use, each group with .5 s of silence before it and .2 s after: a third of the rendering (FULLIN=1: the whole file as before)
    if not os.environ.get("FULLIN"):
        o_=[]; at_=0; np_={}
        for p_,g_ in pos.items(): a_=max(g_[0][0]-24000,0); b_=g_[-1][0]+g_[-1][1]+9600; np_[p_]=[(q_-a_+at_,L_) for q_,L_ in g_]; o_.append(X0[a_:b_]); at_+=b_-a_
        X0=np.concatenate(o_); pos.clear(); pos.update(np_); rows.pos.clear(); rows.pos.update(np_)
import atexit; IN=tempfile.NamedTemporaryFile(prefix="hw_pmi_",suffix=".wav",delete=False).name; atexit.register(lambda:os.path.exists(IN) and os.remove(IN)); sf.write(IN,np.c_[X0].astype("f4"),FS,subtype="FLOAT")
R_=json.load(open(OUT)) if os.path.exists(OUT) else {}; PR=lambda n:(0 if n.startswith('HIS master') and '=4' not in n and '=7' not in n else 1 if n in ('bass=0,middle=0','bass=0,middle=5') or n.startswith('middle=0') else 2 if n[:8] in ('treble=9','treble=8') else 3)
i_,n_=map(int,os.environ.get("SHARD","0/1").split("/")); todo=[n for n in (ONLY or sorted(S,key=PR))[i_::n_] if n not in R_]; print(f"{len(S)} settings in the grid, {len(todo)} here",flush=True)
def save(n,r):
    with open(OUT+".lock","w") as lk: fcntl.flock(lk,fcntl.LOCK_EX); now=json.load(open(OUT)) if os.path.exists(OUT) else {}; now[n]=r; json.dump(now,open(OUT+".new","w")); os.replace(OUT+".new",OUT)
import time
for n in todo:
    z0=time.time(); t=tempfile.mkdtemp(prefix="hw_pm_"); k=S[n]; hi=k["master"]
    try:
        y=rn(E,k,IN); ZA=[cab(y,m) for m in range(4)]; fs=[]
        for m in range(4): f=f"{t}/a{m}.wav"; sf.write(f,ZA[m].astype("f4"),FS,subtype="FLOAT"); fs.append(f)
        P=phon(fs); A=[rowsof(P[f"a{m}"],ZA[m]) for m in range(4)]
        grid=[max(hi-d,0) for d in (0,.25,.6,1.2)]; CUT={}; lv={}
        def level(e,M,m,p):   # the loudest softer pick of group p, LU, from that group's own stretch
            if p not in CUT: g=pos[p]; a=max(g[0][0]-24000,0); b=g[-1][0]+g[-1][1]+4800; CUT[p]=(a,[(q-a,L) for q,L in g]); sf.write(f"{t}/c{len(CUT)-1}.wav",np.c_[X0[a:b]].astype("f4"),FS,subtype="FLOAT"); CUT[p]+=(f"{t}/c{len(CUT)-1}.wav",)
            a,g,f=CUT[p]
            if (e,round(M,4),p) not in lv: lv[e,round(M,4),p]=rn(e,dict(k,master=M),f)
            z=kw(cab(lv[e,round(M,4),p],m)); return max(10*np.log10(np.mean(z[q:q+L]**2)) for q,L in g[:-1])
        MA,MB,off,fs,ZB,ZA2,re_=[hi]*4,[hi]*4,[0]*4,[],{},{},[]
        for m in range(4):
            p=min(A[m])[2]; la,lb=level(E,hi,m,p),level("rel132",hi,m,p); d0=la-lb; e,tg=(("rel132",la) if lb>la else (E,lb)); lo_,up=max(hi-5,0),hi; M=hi; d=abs(d0)
            if d>.05:
                Ms=grid; v=[level(e,q,m,p) for q in Ms]; M=float(np.interp(-tg,[-q for q in v],Ms)) if v[-1]<tg else grid[-1]
                for it_ in range(24):
                    d=level(e,M,m,p)-tg
                    if abs(d)<=.05: break
                    if d>0: up=M
                    else: lo_=M
                    M=M-d/8 if lo_<M-d/8<up and it_<5 else .5*(lo_+up)
                assert abs(d)<=.05,(n,m,d,M)
            off[m]=[d0,e if abs(d0)>.05 else "",M,d]
            if e==E and abs(d0)>.05: MA[m]=M; z=ZA2[m]=cab(rn(E,dict(k,master=M),IN),m); f=f"{t}/a2{m}.wav"; sf.write(f,z.astype("f4"),FS,subtype="FLOAT"); fs.append(f)
            else: MB[m]=M
        BY={}
        for m in range(4):
            if MB[m] not in BY: BY[MB[m]]=rn("rel132",dict(k,master=MB[m]),IN)
            z=ZB[m]=cab(BY[MB[m]],m); f=f"{t}/b{m}.wav"; sf.write(f,z.astype("f4"),FS,subtype="FLOAT"); fs.append(f)
        P=phon(fs); o=[]
        for m in range(4):
            r14=rowsof(P[f"a2{m}"],ZA2[m]) if m in ZA2 else A[m]; r13=rowsof(P[f"b{m}"],ZB[m]); o.append(dict(out=NM[m],match=off[m],asis=dict(worst=min(A[m]),over=[q for q in A[m] if q[0]<-.7]),v14=dict(worst=min(r14),over=[q for q in r14 if q[0]<-.7]),v132=dict(worst=min(r13),over=[q for q in r13 if q[0]<-.7]),rows=len(r14)))
        save(n,dict(knobs=k,out=o)); a,b=min((x["v14"]["worst"][0],x["out"]) for x in o),min((x["v132"]["worst"][0],x["out"]) for x in o)
        print(f"{n}: 1.4 worst {a[0]:+.3f} ({a[1]}), {sum(len(x['v14']['over']) for x in o)} over .7 | 1.3.2 at the same sound {b[0]:+.3f} ({b[1]}), {sum(len(x['v132']['over']) for x in o)} over; {time.time()-z0:.0f} s",flush=True)
    finally: shutil.rmtree(t)
print("phm done")
