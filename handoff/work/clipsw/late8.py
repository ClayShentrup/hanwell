"""The Clip switch with one deck late, against ONE plain 3.0 dB step of a single deck at the same place in the circuit (ruled 25 Dec), whole amp in ngspice, the recordings at their own level.   python late.py GAIN REC[,REC..] n [n..]
The playing: 0.12 s from the recording's loudest chord, looped (10 ms crossfade), so every case hears the same notes at the same moment. Up in one loop, down in the next: no turn; all decks together; each deck 5 and 10 ms late; and the plain steps: the drive deck A,
the hold deck B and the post deck E alone changed by a factor that makes 3.0 dB, at each of the moments a late deck's edges fall on (0, 5, 10, 15 ms after the turn). D is judged against B's step (both set the hold's level), F against E's (both set the post's).
Read, the same way for all: the largest 48 kHz step within 25 ms of the turn over the largest step of the same notes with no turn."""
import sys,os,re,time; GA,RECS,PZ=float(sys.argv[1]),list(map(int,sys.argv[2].split(","))),list(map(int,sys.argv[3:])); sys.path.insert(0,os.path.expanduser("~/hanwell-work/"+os.environ.get("TR","snap1")+"/hw")); import netlist   # the tree with the new capacitor, input and loop; sw.py then finds it loaded
sys.argv=["cross.py","string","mbb","1",str(GA)]; exec(open(os.path.expanduser("~/hanwell-work/clipsw/cross.py")).read().split("R_ = []; ST = []")[0])
if os.environ.get("P2"):   # a trial position 2 this many dB of drive above position 1, its hold and post on the law between positions 1 and 2 (deck D has only position 1's value and the shared one of 2-10)
    n_=max(PZ[0],1); assert len(PZ)==1 and n_<10; dA_=20*np.log10(np.array(RA[1:],float)/RA[1]); tg_=dA_[n_-1]+float(os.environ["P2"]); ix_=float(np.interp(tg_,dA_,np.arange(1,11))); assert tg_<=dA_[-1]+1e-9,"past position 10"; at_=lambda R:float(np.exp(np.interp(ix_,np.arange(1,11),np.log(np.array(R[1:],float)))))   # any place n: the trial next position lies this many dB of drive above position n, everything else on the law between the positions
    v_=[at_(R) for R in (RA,RB,RE)]; hp_=float(np.interp(ix_,np.arange(1,11),np.array(HP[1:],float))); RA[n_+1],RB[n_+1],RE[n_+1]=v_; HP[n_+1]=hp_; assert N.sweep if hasattr(N,"sweep") else True
G=os.path.expanduser("~/hanwell-work/expand14/gapr/"); X=np.load(G+"x.npy").astype(float); S0=np.load(G+"starts.npy"); FS=48000; PL=.08; PH=.02; T0=.24
DIS=["the-puzzle-remains-lead.flac","red-rocks-riff.flac","shape-of-the-almost-rhythm.flac","shape-of-the-almost-chorus-lead.flac"]; PASSAGES={4:(0,2.64),5:(2,.24),6:(3,1.92),7:(2,5.76),8:(0,3.12),9:(0,2.88),10:(0,4.16),11:(1,3.20)}
def loop(r):
    if r>=4:   # a passage picked by hardrec.py: a place in one of the four public recordings
        import soundfile as sf_; i_,at_s=PASSAGES[r]; q=sf_.read(os.path.expanduser("~/hanwell-lm/tests/reference/signals/")+DIS[i_])[0].astype(float); q=q if q.ndim==1 else q[:,0]; i=int(round(at_s*FS)); n=int(PL*FS); f=int(.01*FS); s=q[i-f:i+n].copy(); w=np.linspace(0,1,f); o=s[f:].copy(); o[-f:]=o[-f:]*(1-w)+s[:f]*w; return o*1.6
    q=X[S0[r]:S0[r+1]-FS]; e=np.convolve(q**2,np.ones(2400),"same"); i=int(np.argmax(e[FS//2:len(q)-FS]))+FS//2; n=int(PL*FS); f=int(.01*FS); s=q[i-f:i+n].copy(); w=np.linspace(0,1,f); o=s[f:].copy(); o[-f:]=o[-f:]*(1-w)+s[:f]*w; return o*1.6
CASES=[("no turn","",0),("together","",0)]+[(f"{d} {l} ms late",d,l*1e-3) for d in DK for l in (5,10)]+[(f"step {d} at {m} ms",d,m*1e-3) for d in "ABE" for m in (0,5,10)]
SH={}
if os.environ.get("MOM8"):   # LEFT OVER at eight contact moments each way, spread over one period (ms) of the passage's lowest note; the turn moves back in the loop
    pd_=float(os.environ["MOM8"]); CASES=[("no turn","",0)]; 
    for q_ in os.environ.get("CASES8","together,A5,B5").split(","):
        for j_ in range(8): nm_=("together" if q_=="together" else f"{q_[0]} {q_[1:]} ms late")+f" @{j_}"; CASES.append((nm_,"" if q_=="together" else q_[0],0 if q_=="together" else int(q_[1:])*1e-3)); SH[nm_]=j_*pd_/8e3
if os.environ.get("STEPS"): CASES=[q for q in CASES if not q[1] or q[0].startswith("step "+os.environ["STEPS"])]   # the plain steps alone, of SD dB
FROM={d:0 for d in DK}
if os.environ.get("FROM"): FROM.update({a:int(b) for a,b in re.findall(r"([A-F])(\d)",os.environ["FROM"])}); CASES=[q for q in CASES if q[0]!="together"]
SDV=float(os.environ.get("SD","3")); STEADY=bool(os.environ.get("STEADY"))   # STEADY=1: no turns, every state a turn passes through or rests in, one loop each, at the same phase of the notes (steady renders for lateread.py)
def sv(d,s,n): return tuple(round(float(v),6) for v in np.atleast_1d(val(d,s,n)))
def skey(v,n): return repr(tuple(sv(d,v[d],n) for d in DK))   # a state by what its contacts are worth, so two ways of standing that give the same resistances are one
def path(nm,d0,L,up,n):   # the moves of one turn: [(ms after the turn, state before, state after)]
    a=0 if up else 2; m=[]; S={d:a for d in DK}; ts=sorted({0.,TB}|({L,L+TB} if L else set()))
    for q in ts:
        B=dict(S)
        for d in DK:
            l=L if d==d0 else 0.
            if abs(q-l)<1e-9: S[d]=1
            elif abs(q-l-TB)<1e-9: S[d]=2 if up else 0
        if skey(B,n)!=skey(S,n): m.append((q,skey(B,n),skey(S,n)))
    return m
def states(n):   # every state any turn of this pair passes through, once
    o={}
    for v in ({d:0 for d in DK},{d:2 for d in DK}): o[skey(v,n)]=dict(v)
    for d0 in ("",)+tuple(DK):
        for L in (.005,.010) if d0 else (0.,):
            for up in (1,0):
                S={d:0 if up else 2 for d in DK}
                for q in sorted({0.,TB,L,L+TB}):
                    for d in DK:
                        l=L if d==d0 else 0.
                        if abs(q-l)<1e-9: S[d]=1
                        elif abs(q-l-TB)<1e-9: S[d]=2 if up else 0
                    o.setdefault(skey(S,n),dict(S))
    return o
REFD=dict(A="A",B="B",D="BE",E="E",F="BE")
def louder(n):   # for every late turn's every move: (late deck, delay, direction, moment, before, after, the louder of the two)
    f=f"steady_{os.environ.get('STAG','')}{'tr'+os.environ['P2']+'_' if os.environ.get('P2') else ''}late_{GA:g}_{RECS[0]}_{n}.npz"; z=np.load(os.path.expanduser("~/hanwell-work/clipsw/"+f)); y=z["y"].astype(float); at={a:int(i) for (a,b),i in zip(z["ev"],z["at"])}; lv={k:np.std(y[i-2800:i+960]) for k,i in at.items()}; o=[]
    for d in DK:
        for l in (.005,.010):
            for up in (True,False): o+=[(d,l,up,q,a,b,a if lv[a]>=lv[b] else b) for q,a,b in path("x",d,l,up,n)]
    return o
def yards(n):   # each louder state once with 3.0 dB taken off each deck it is judged by; for the pair's loudest state also 2.75 and 3.25 dB on A and B (the controls), and that state itself
    st=states(n); o={}
    for d,l,up,q,a,b,x in louder(n):
        for r_ in REFD[d]: o[(x,r_,3.)]=1
    f=f"steady_{os.environ.get('STAG','')}{'tr'+os.environ['P2']+'_' if os.environ.get('P2') else ''}late_{GA:g}_{RECS[0]}_{n}.npz"; z=np.load(os.path.expanduser("~/hanwell-work/clipsw/"+f)); y=z["y"].astype(float); top=max((np.std(y[int(i)-2800:int(i)+960]),a) for (a,b),i in zip(z["ev"],z["at"]) if a in st)[1]
    for r_ in "AB":
        for s in (2.75,3.,3.25): o[(top,r_,s)]=1
    print("LOUDEST "+"".join(f"{d}{st[top][d]}" for d in DK),flush=True); return [(f"{x}|{r_} {s:g}",st[x],(r_,-s,st[x][r_])) for x,r_,s in o]
def deck3(n,xl):
    NL=int(np.ceil(T0/PL)); T0_=NL*PL; END=T0_+2*len(CASES)*PL+.02; pts={d:[(0.,("s",FROM[d]))] for d in DK}; T=[]
    if STEADY:
        SS=[(kk_,v,None) for kk_,v in states(n).items()]+[(f"plain {d} {sd:g}",{q:0 for q in DK},(d,sd)) for d,sds in (("A",(2.,2.5,3.)),("B",(3.,)),("E",(3.,))) for sd in sds]
        if os.environ.get("PLONLY"): SS=[s for s in SS[:1]]+[(f"plain {d} {sd:g}",{q:0 for q in DK},(d,sd)) for d in "AB" for sd in (2.75,3.,3.25)]   # the resting state and plain steps on both sides of the yardstick
        if os.environ.get("YARDS"): SS=yards(n)
        END=T0_+(len(SS)+1)*PL+PH+.022
        for i,(nm,v,pl) in enumerate(SS):
            t=T0_+i*PL+PH+.0205; T.append((nm,1,T0_+(i+1)*PL+PH))   # set 20.5 ms after one reading window opens, 59 ms before the next
            for d in DK: pts[d].append((t,(("x",)+tuple(pl[1:])) if pl and pl[0]==d else ("s",v[d])))
    for i,(nm,d0,L) in enumerate([] if STEADY else CASES):
        for up in (1,0):
            t=T0_+(2*i+1-up)*PL+PH-SH.get(nm,0); T.append((nm,up,t)); fin=2 if up else 0
            for d in DK:
                if nm=="no turn": continue
                if nm.startswith("step"):
                    if d==d0: pts[d].append((t+L,(("x",-SDV,FROM[d]) if os.environ.get("FROM") else ("x",SDV)) if up else ("s",FROM[d])))
                else: q=t+(L if d==d0 else 0); pts[d]+=[(q,("s",1)),(q+TB,("s",fin))]
    full=np.r_[xl,xl[0]]; tt=np.arange(len(full))/FS;   # one loop, repeated by the source (r=0): a PWL of the whole run is searched from its start at every step
    k=dict(N.DEFAULTS,**HIS,jubilee=max(n,1)); pv=" ".join(f"{a:.7g} {b:.6g}" for a,b in zip(tt,full)).split(" ")
    c=N.cir(k,"PWL(\n+ "+"\n+ ".join(" ".join(pv[i:i+12]) for i in range(0,len(pv),12))+") r=0",f".tran 20u {END:.6f} {T0_-PL:.6f} {os.environ.get('MX','20u')}",P,save=P)
    def rep(rx,name,a,b,f,d,st):
        nonlocal c; g=lambda z:st(z[1],z[2] if len(z)>2 else 0) if z[0]=="x" else f(z[1]); last=g(pts[d][0][1]); s=f"0 {1/last!r}"; 
        for q,z in pts[d][1:]:
            v=g(z)
            if v!=last: s+=f" {q:.9f} {1/last!r} {q+2e-5:.9f} {1/v!r}"; last=v
        c,m=re.subn(rx,f"V{name}C {name}c 0 "+(f"PWL({s})" if s.count(" ")>1 else s.split()[1])+f"\nB{name} {a} {b} I=V({a},{b})*V({name}c)",c); assert m==1,(name,m)
    val0=lambda d:(lambda s:val(d,s,n)); e0=val("E",0,n); kk=lambda s:10**(s/20); e3=lambda s,q=0:(lambda e:1e6*kk(s)*e/(1e6+e-kk(s)*e))(val("E",q,n))   # the post deck's leg under R_B3T (1M) for +3.0 dB
    rep(r"(?m)^RCF (\S+) (\S+) .*$","SWA","cfi","vd",val0("A"),"A",lambda s,q=0:val("A",q,n)*kk(s)); rep(r"(?m)^RCF2 .*$","SWB","kb","chn",val0("B"),"B",lambda s,q=0:val("B",q,n)/kk(s)); rep(r"(?m)^RHJ .*$","SWD","clj","0",val0("D"),"D",None)
    c,m=re.subn(r"(?m)^RB3P .*\nRTRC .*$","RB3P b3d 0 1",c); assert m==1; rep(r"(?m)^RB3P .*$","SWE","b3d","0",val0("E"),"E",e3); F=lambda i:lambda s:val("F",s,n)[i]; rep(r"(?m)^RPT .*$","SWFU","b3p","cpt",F(0),"F",None); rep(r"(?m)^RPB .*$","SWFL","cpt","xptq",F(1),"F",None); return c,T,T0_
REF=dict(A="A",B="B",D="B",E="E",F="E"); bad=0; tot=0; W=int(.025*FS)
for r in RECS:
    xl=loop(r)*float(os.environ.get('LV','1'))   # LV=0.1: quiet playing
    for n in PZ:
        z0=time.time(); c,T,t0=deck3(n,xl); z=N.run(c,settle=False,timeout=7200); g0=t0-PL+.001; g=np.arange(g0,z[-1,0]-1e-4,1/384e3); y=resample_poly(np.interp(g,z[:,0],z[:,5]),1,8); at=lambda t:int(round((t-g0)*FS)); st=lambda t,a=0,b=W:np.abs(np.diff(y[at(t)-2+a:at(t)+b])).max(); own={} if SH else {up:st(t) for nm,up,t in T if nm=="no turn"}; R={(nm,up):st(t)/own[up] for nm,up,t in T} if not STEADY and not SH else {}
        np.savez(os.path.expanduser(f"~/hanwell-work/clipsw/{'steady_' if STEADY else 'm8_' if SH else ''}{os.environ.get('TAG','')}{'tr'+os.environ['P2']+'_' if os.environ.get('P2') else ''}late_{GA:g}_{r}_{n}.npz"),y=y.astype(np.float32),ev=np.array([(a,str(b)) for a,b,_ in T]),at=np.array([at(q[2]) for q in T])); o=[]
        if SH: print(f"late8 gain {GA:g} rec {r} n {n} {os.environ.get('TAG','')}: {len(CASES)-1} turns each way; {time.time()-z0:.0f} s",flush=True); continue
        if STEADY: print(f"steady gain {GA:g} rec {r} n {n} {os.environ.get('TAG','')}{os.environ.get('P2','')}: {len(T)} states; {time.time()-z0:.0f} s",flush=True); continue
        if os.environ.get("STEPS"): print(f"gain {GA:g} rec {r} n {n}: plain step of {os.environ['SD']} dB: "+", ".join(f"{a} {'up' if b else 'down'} {v:.3f}" for (a,b),v in R.items() if a!="no turn")+f"; {time.time()-z0:.0f} s",flush=True); continue
        for d in DK:
            for l in (5,10):
                L=max(R[(f"{d} {l} ms late",u)] for u in (1,0)); rf=max(R[(f"step {REF[d]} at {m} ms",u)] for u in (1,0) for m in (0,5,10)); tot+=1; f=L>max(rf,1.02); bad+=f; o.append(f"{d}{l} {L:.2f}/{rf:.2f}{' FAIL' if f else ''}")
        print(f"gain {GA:g} rec {r} n {n}: together {max(R[('together',u)] for u in (1,0)):.2f}; late / plain 3 dB: "+", ".join(o)+f"; {time.time()-z0:.0f} s",flush=True)
if not STEADY: print(f"SUMMARY late gain {GA:g} rec {RECS}: {'PASS' if not bad else str(bad)+' FAIL'} of {tot} late cases over one plain 3.0 dB step; {N.run.last['stamp'][:100]}")
