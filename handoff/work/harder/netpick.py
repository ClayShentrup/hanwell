"""HARDER NEVER QUIETER, the cause: one real pick at rising levels through the whole amp in ngspice (screen.py's checked light op-amps, live supplies), with one coupling or bypass capacitor HELD at its rest voltage at a time (made 1e4 times larger, charged by the solver's own rest point), or one stage made LINEAR at a time.
python netpick.py TREE 'pick name' CASE [CASE..]   CASE: asis | hold:CPI | hold:CCa+CCb | lin:PI | lin:PW | (joined with ,)     env KN=gain=10,..  LEVS=-24,-15,-12,-9,-6
Prints at every node the hardest level against the highest softer one, 20-100 ms after the pick, and how far each capacitor's mean voltage moved there (hardest / the loudest softer one)."""
import sys,os,re,json,time,hashlib; A_=sys.argv[:]; TRE,PK=A_[1],A_[2]; CASES_=A_[3:]; os.environ.update(WHOLE="1",OUT="spk"); sys.argv=["screen_v3.py",TRE,"10","12","1"]
exec(open(os.path.expanduser("~/hanwell-work/clipsw/screen_v3.py")).read().split("def deck(")[0]); from scipy.signal import resample_poly; import soundfile as sf_
W_=os.path.expanduser("~/hanwell-work/harder/"); KP=W_+"netkeep/"; os.makedirs(KP,exist_ok=True); FS=48000; K_=dict(gain=10,master=10,bass=0,treble=10,middle=5,presence=5,feedback=5,sag=0,bright=0); CL=1
for q in filter(None,os.environ.get("KN","").split(",")): a,b=q.split("="); K_[a]=float(b)
CL=int(K_.pop("clip",1)); LEVS=[int(q) for q in os.environ.get("LEVS","-24,-15,-12,-9,-6").split(",")]
pos=json.load(open(W_+"picks.json")); k0=[k for k in pos if k.startswith(PK)][0]; wv,_=sf_.read(W_+"picks.wav",dtype="float32"); GP=int(.15*FS); LP=min(int(float(os.environ.get('LPS','.13'))*FS),pos[k0][0][1]); x=[np.zeros(int(.1*FS))]; at=[]
for l in LEVS: q,L=pos[k0][(l+36)//3]; s=wv[q-240:q+LP].astype(float)*1.6; s[-240:]*=np.linspace(1,0,240); s[:200]*=np.linspace(0,1,200)**2; at.append(sum(map(len,x))+240); x+=[s,np.zeros(GP)]
x=np.r_[np.concatenate(x),np.zeros(4800)]; END=(len(x)-4800)/FS; fin=KP+f"in2_{hashlib.sha256(x.tobytes()).hexdigest()[:12]}.txt"
if not os.path.exists(fin): np.savetxt(fin,np.c_[np.r_[0,np.arange(1,len(x))/FS+3.3e-6],x],fmt="%.12g")
ND=["b3","s4b","mw","g5","g6","st","pa","pb","ca","ga","ea","da","spk"]
STILL15="C2+CB3+CF2+CCA+CCB+CBIA+CBIB+CLI+CGB+CSA+CPB+CREF+CBU1+CKPG+CPI"   # "own": the amp's own chain without memory (accepted by main 26 Dec): fifteen held, CS1 and CS2 live as the filters they are
STILL="C2+CB3+CF2+CCA+CCB+CBIA+CBIB+CLI+CGB+CSA+CPB+CS1+CS2+CREF+CBU1+CKPG"   # "still": the amp without memory: every coupling, bypass and bias capacitor a battery. Live: CPI (it stops the direct voltage; its own movement is printed), the filters (tone stack, Bright, CINT/CJJ of the Clip stage, strays, presence, the speaker), the supplies (printed)
def bat(c,q,src):   # the battery comes across the live capacitor before the first pick, through a resistance that falls evenly in its logarithm from 1e12 to 1 ohm between 40 and 75 ms: the solver's resting point is the amp's as drawn (with batteries from the start it once began unpowered; a sudden switch stopped it)
    c,m=re.subn(rf"(?mi)^({q} (\S+) (\S+) (\S+).*)$",lambda z:f"{z[1]}\nVHOLD{q} hv{q} {z[3]} {src}\nAHOLD{q} hctl %gd({z[2]} hw{q}) SWHOLD\nRHOLD{q} hw{q} hv{q} {min(2000.,max(1e-3,2e-6/float(z[4]))):.4g}",c); assert m==1,(q,m)
    return c if "SWHOLD aswitch" in c else c.replace(f"\nVHOLD{q} ","\n.model SWHOLD aswitch(cntl_off=0 cntl_on=1 r_off=1e12 r_on=1 log=TRUE)\nVHCTL hctl 0 PWL(0 0 .04 0 .075 1)\nVHOLD"+q+" ",1)
def deck(case):
    c0=N.cir(dict(N.DEFAULTS,**K_,jubilee=CL),"DC 0",f".tran {TSM} {END:.6f} 0 {TSM}",["v(spk)"],save=["v(spk)"]); nd=set(re.findall(r"\bv\((\w+)\)",c0.lower())); els={}
    for l in c0.split("\n"):
        m=re.match(r"(C\w*) (\S+) (\S+) (\S+)",l,re.I)
        if m: els.setdefault(m[1].upper(),(m[2],m[3],m[4]))
    COUP=[q for q in "CPI CF2 CCA CCB CBIA CBIB CLI CGB CSA CB3 C2 CPB CS1 CS2 CREF CBU1 CKPG CINT CJJ CJ CVB CORPRE CORP15 CORN15 COPP COPN CDF1 CDF2 CDF3 CDF4 CEMU".split() if q in els]
    P=[f"v({q})" for q in ND]+[f"v({q})" for c_ in COUP for q in els[c_][:2] if q!="0"]; P=list(dict.fromkeys(P)); c=N.cir(dict(N.DEFAULTS,**K_,jubilee=CL),"DC 0",f".tran {TSM} {END:.6f} 0 {TSM}",P,save=P)
    c,m=re.subn(r"(?m)^VIN in 0 .*$",f'AIN %vd([in 0]) fsrcm\n.model fsrcm filesource (file="{fin}" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)',c); assert m==1
    for e in case.replace("own","hold:"+STILL15).replace("still","hold:"+STILL).replace("settled","set:"+STILL).replace("swapped","swp:"+STILL).split(","):
        if e.startswith("hold:"):
            for q in e[5:].split("+"): c=bat(c,q,f"DC {REST_C[q]!r}")   # a battery of the capacitor's own rest voltage (1e4 times the capacitance stopped the solver)
        elif e[:4] in ("set:","swp:"):   # batteries at each pick's OWN average over 20-100 ms (from the run as drawn), changed in the silence before it: the charge a pick settles at stays, its movement within the pick goes. swp: the hardest pick gets the averages of the loudest softer one
            for q in e[4:].split("+"):
                mv=list(MEAN_C[q]); mv[-1]=mv[SOFT[0]] if e[:4]=="swp:" else mv[-1]; pw=f"0 {REST_C[q]!r}"; last=REST_C[q]
                for i_,a_ in enumerate(at): t_=(a_-240-int(.14*FS))/FS if i_ else .02; pw+=f" {t_:.6f} {last!r} {t_+.03:.6f} {mv[i_]!r}"; last=mv[i_]
                c=bat(c,q,f"PWL({pw})")
        elif e=="v1linear":   # V1's drain driven with the exact small-signal answer to the same picks (CS1 as the filter it is there): no curve and no charge of V1 can take part
            f_=KP+f"v1_{hashlib.sha256((os.path.basename(fin)+str(K_)).encode()).hexdigest()[:12]}.txt"
            if not os.path.exists(f_):
                q_=N.run(N.cir(dict(N.DEFAULTS,**K_,jubilee=CL),"DC 0 AC 1",".ac dec 60 1 40000",["vr(d1)","vi(d1)"]),settle=False); H_=q_[:,1]+1j*q_[:,3 if q_.shape[1]==4 else 2]; n_=len(x); U_=np.fft.rfft(x,4*n_); ff_=np.fft.rfftfreq(4*n_,1/FS); v_=np.fft.irfft(U_*(np.interp(ff_,q_[:,0],H_.real)+1j*np.interp(ff_,q_[:,0],H_.imag)),4*n_)[:n_]
                np.savetxt(f_,np.c_[np.r_[0,np.arange(1,n_)/FS+3.3e-6],v_],fmt="%.12g")
            c,m=re.subn(r"(?mi)^XJ1 (\S+) (\S+) (\S+) .*$",lambda z:f"BV1L {z[1]} 0 V={RESTD1[0]!r}+V(v1l)\nAV1L %vd([v1l 0]) v1src\nRV1L v1l 0 1e6\n.model v1src filesource (file=\"{f_}\" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)",c); assert m==1
        elif e.startswith("lin:"):   # the stage's JFETs as straight lines through their own rest point: transconductance and output conductance there, no gate diode, no cutoff, no knee
            for xj in dict(PI=("XJ5","XJ6"),PW=("XJaE","XJbE"),V2A=("XJ3",),SF=("XJ4",),COLD=("XJ2",),V1=("XJ1",))[e[4:]]:
                m=re.search(rf"(?mi)^{xj} (\S+) (\S+) (\S+) J201MX.*$",c); assert m,xj; d,g,s_=m.groups(); D0,V0=RESTJ[xj.upper()]; t=xj.lower()
                # two copies of the part: one at the rest point, one moved by a thousandth of what the stage moves; the difference times a thousand is the straight line. No gate current
                c=c.replace(m[0],f"B{t}a {t}da 0 V={D0!r}\nB{t}b {t}ga 0 V={V0!r}\nV{t}a {t}da {t}db 0\nX{t}a {t}db {t}ga 0 J201MX\nB{t}c {t}dc 0 V={D0!r}+(V({d},{s_})-({D0!r}))/1000\nB{t}d {t}gc 0 V={V0!r}+(V({g},{s_})-({V0!r}))/1000\nV{t}c {t}dc {t}dd 0\nX{t}c {t}dd {t}gc 0 J201MX\nB{t}e {d} {s_} I=i(V{t}a)+1000*(i(V{t}c)-i(V{t}a))")
        else: assert e=="asis",e
    return lite(c,REST)[0],P,els,COUP
RESTJ={}; REST_C={}; MEAN_C={}; SOFT=[1]; RESTD1=[None]
def restj():
    b_=N.cir(dict(N.DEFAULTS,**K_,jubilee=CL),"DC 0",".tran 1m 3m",["v(spk)"]); J=re.findall(r"(?mi)^(XJ\w+) (\S+) (\S+) (\S+) J201MX",b_); q=[f"v({n_})" for n_ in dict.fromkeys(n_ for j in J for n_ in j[1:]) if n_!="0"]; z=N.run(N.cir(dict(N.DEFAULTS,**K_,jubilee=CL),"DC 0",".tran 1m 3m",q),settle=False); v={a[2:-1]:float(z[-1,2*i+1]) for i,a in enumerate(q)}; v["0"]=0.
    for nm,d,g,s_ in J: RESTJ[nm.upper()]=(v[d]-v[s_],v[g]-v[s_])
restj(); db=lambda v:20*np.log10(max(v,1e-12)); print(k0,"levels",LEVS,"; "+" ".join(f"{a} {b:g}" for a,b in K_.items()),f"clip {CL}",flush=True)
assert CASES_[0]=='asis'
for case in CASES_:
    c,P,els,COUP=deck(case); fz=KP+hashlib.sha256(c.encode()).hexdigest()[:20]+".npy"; t0=time.time()
    if not os.path.exists(fz):
        z=None
        for mx,op in (("20u",""),("13u",""),("20u","RON10 "),("17u","RON10 GMIN "),("9u","RON10 xmu=0.45 "),("20u","method=gear ")):   # a run whose step collapses is made again with another step or a damped rule, and says so
            try: c_=c.replace("r_on=1 ","r_on=10 ") if "RON10" in op else c; op=op.replace("RON10 ","").replace("GMIN ","gmin=1e-11 "); z=N.run(re.sub(r"(?m)^\.tran \S+ (\S+) (\S+) \S+",rf".tran {mx} \1 \2 {mx}",c_).replace(".options ",".options "+op,1),settle=False,timeout=20000); break
            except RuntimeError as e: print(f"   ({case}: step {mx} {op}stopped)",flush=True)
        assert z is not None,case; g=np.arange(0,z[-1,0]-1e-4,1/192e3); np.save(fz,np.array([np.interp(g,z[:,0],z[:,2*i+1]) for i in range(len(P))]).astype("f4"))
    Y=np.load(fz).astype(float); a,b=int(.02*192e3),int(.1*192e3); sg=[slice(q*4+a,q*4+b) for q in at]; V={q[2:-1]:Y[i] for i,q in enumerate(P)}; V["0"]=0*Y[0]; o=[]; lv={q:[db(np.std(V[q][s_])) for s_ in sg] for q in ND}; mx={q:int(np.argmax(lv[q][:-1])) for q in ND}
    if case=="asis": LV0=lv
    off=[(q,i) for q in ("b3","mw","g5","pa","spk") for i in range(len(at)) if abs(lv[q][i]-LV0[q][i])>(6 if "lin:" in case else 2)]
    if off or ("CREF" in els and np.abs((V[els["CREF"][0]]-V[els["CREF"][1]])-(V[els["CREF"][0]]-V[els["CREF"][1]])[int(.09*192e3)]).max()>.5): print(f"PICK {TRE} {case}: VOID, the amp was not playing as it should (levels off at {off[:4]})",flush=True); continue   # a held run once collapsed to -75 dB and still printed a figure
    if os.environ.get("DUMP"): w48=resample_poly(V["spk"]-V["spk"][int(.09*192e3)],1,4); np.savez(os.environ["DUMP"]+f"_{case}.npz",spk=w48.astype("f4"),x=(x/1.6).astype("f4"),at=np.array(at),L=LP-1,levs=np.array(LEVS),kn=json.dumps(dict(K_,clip=CL)))
    print(f"PICK {TRE} {case}: hardest against the loudest softer one, 20-100 ms, dB: "+" ".join(f"{q} {lv[q][-1]-max(lv[q][:-1]):+.2f}" for q in ND)+f"; {time.time()-t0:.0f} s",flush=True)
    r0=int(.09*192e3); REST_C.update({q:float((V[els[q][0]]-V[els[q][1]])[r0]) for q in COUP} if case=='asis' else {}); MEAN_C.update({q:[float((V[els[q][0]]-V[els[q][1]])[s_].mean()) for s_ in sg] for q in COUP} if case=='asis' else {}); RESTD1[0]=float(V["d1"][r0]) if case=='asis' else RESTD1[0]; SOFT[0]=mx["spk"] if case=='asis' else SOFT[0]; h=mx["spk"]; print("   rest points moved, mV (hardest / loudest softer, "+f"{LEVS[h]} dBFS): "+" ".join(f"{q} {1e3*((V[els[q][0]]-V[els[q][1]])[sg[-1]].mean()-(V[els[q][0]]-V[els[q][1]])[r0]):+.0f}/{1e3*((V[els[q][0]]-V[els[q][1]])[sg[h]].mean()-(V[els[q][0]]-V[els[q][1]])[r0]):+.0f}" for q in COUP),flush=True)
print("netpick done")
