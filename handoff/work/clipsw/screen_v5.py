"""EVERY PAIR, EVERY DECK FIRST AND LAST, BOTH DIRECTIONS, EIGHT MOMENTS, in ngspice on the smallest netlist that still holds the charges: the whole preamp from the jack to the Master's wiper (every coupling, cathode and post capacitor as built), its supplies held at their rest values; the power section left out.
python screen.py TREE GAIN PASSAGE n [n..]     env PD (ms, the passage's lowest note's period), LAG=5,10
Each turn alone: the pair's rest, settled over whole loops of an 80 ms passage, then the turn (bridging TB on every deck), then 80 ms on. JUMP: steady after against steady before each move, rms of the loop, over a plain 3.0 dB step down of the louder. LEFT OVER: the 5 ms after each move (or up to the next one), the output less the steady sound after it, worst 1 ms, over the 3.0 dB step's own worst 1 ms there. SLOW: the same from 5 ms after the last move to the loop's end (what a charge would leave).
THE FORM THAT COUNTS: WHOLE=1 OUT=spk, the whole amp at the speaker, the preamp's op-amps in the light form (OPLITE). Checked 26 Dec on t_P 9-10 against the full op-amps: .646 / .639 both; at the wiper, without the power section, the same pair reads .41 / .47: too low.
The wave is the recording's own 80 ms, into the amp's input jack; with WHOLE=1 nothing is cut, so no node is fed a made-up wave. ZS=2 or more also prints GONE (COMMON.md 12-26, reading 3).
Every contact, in every pair alike, sits 7 us (after a stopped run 9, 5 or 12) after one of the recording's own corners (1/48000 s apart). A run that ngspice stops is NOT READ, never passed: no SCREEN line is printed for it.
"""
import sys,os,re,time; TRE,GA_,PS_=sys.argv[1:4]; PRS=list(map(int,sys.argv[4:])); os.environ["TR"]=TRE; PD=float(os.environ.get("PD","12.17"))/1e3; LAGS=[float(q)*1e-3 for q in os.environ.get("LAG","5,10").split(",")]
s=open(os.path.expanduser("~/hanwell-work/clipsw/late8.py")).read().split("CASES=[")[0]; sys.argv=["late8.py",GA_,PS_,str(PRS[0])]; s=s.replace("PASSAGES={","PASSAGES={12:(2,2.95),13:(3,1.81),14:(3,1.34),15:(0,4.20),16:(0,3.16),"); exec(s); NP=len(RA)-1
FLIP=os.environ.get('FLIP','')   # STUDY: these decks' ladders bridge to the UPPER position's value (gain set by a resistance that falls with the position) instead of the lower one's
if FLIP: val=(lambda v0:(lambda d,s,n:v0(d,2 if d in FLIP and s==1 else s,n)))(val)
BR=dict((q.split("=")[0],float(q.split("=")[1])) for q in os.environ.get("BR","").split(",") if q)   # STUDY, BR=B=.74: while bridging, this deck stands so far (in dB) from the lower position's value to the upper one's (a divider)
for d_ in "AB": BR.setdefault(d_,.45)   # only a name for the bridged state (the values come from the string itself)
if BR: val=(lambda v0:(lambda d,s,n:float(v0(d,0,n))**(1-BR[d])*float(v0(d,2,n))**BR[d] if d in BR and s==1 else v0(d,s,n)))(val)
val=(lambda v0:(lambda d,s,n:(26.7 if d=='A' else 1e9) if s==3 else v0(d,s,n)))(val)   # state 3: this deck's wiper open for a moment: drive or hold silent (both decks in the fourth form)
mir=lambda s:3 if s==3 else 2-s
def evs(d,L):   # deck d's contact events going up: (time, state); BOUNCE: kind 'in' = the new contact opens again .3 ms after it closed, the old one still closed; 'out' = the wiper hangs open .3 ms after the old one let go
    e=[(L[d],1),(L[d]+TB,2)]; b=L.get('bn')
    if b and d in b[0]: e+=[(L[d]+3e-4,0),(L[d]+3e-4+b[2],1)] if b[1]=='in' else [(L[d]+TB+3e-4,3),(L[d]+TB+3e-4+b[2],2)]
    return sorted(e)
if os.environ.get("MS"): HIS["master"]=float(os.environ["MS"])
if os.environ.get("ENDS"):   # every resistor of the step .1 % at its worst end: the two positions' values pushed apart
    n_=PRS[0]; assert len(PRS)==1 and n_>0
    for R_ in (RA,RB,RE,HP):
        if np.ndim(R_[n_])==0 and R_[n_]!=R_[n_+1]: s_=1 if R_[n_+1]>R_[n_] else -1; R_[n_+1]*=1+1e-3*s_; R_[n_]*=1-1e-3*s_
K=1-10**(-3/20); xl=loop(int(PS_))*float(os.environ.get("LV","1")); full=np.r_[xl,xl[0]]; pv=" ".join(f"{i/FS:.7g} {b:.6g}" for i,b in enumerate(full)).split(" "); SRC="PWL(\n+ "+"\n+ ".join(" ".join(pv[i:i+12]) for i in range(0,len(pv),12))+") r=0"
# the op-amps on held supplies: same gain-bandwidth, slew, gain, swing and output resistance as each part's card, without the supply bookkeeping (15 behavioral sources down to one); checked against the full macros (screen.py cmp)
LITE=""".subckt OPLITE inp inn out params: gbw=8e6 sr=20e6 a0=1e6 ro=40 p2=30e6 renn=1k vh=13.5 vl=-13.5
Ren inp in1 {renn}
.param c1=1n
.param gm={2*3.14159265*gbw*c1}
.param imax={sr*c1}
B1 0 x I={imax}*tanh({gm}*(V(in1)-V(inn))/{imax})
C1 x 0 {c1}
R1 x 0 {a0/gm}
DH x xh DCLAMP
VH xh 0 {vh}
DL xl x DCLAMP
VL xl 0 {vl}
G2 0 y x 0 1
R2 y 0 1
C2 y 0 {1/(2*3.14159265*p2)}
Eo o1 0 y 0 1
Ro o1 out {ro}
.ends
"""
def lite(c,rest):
    n=0; o=[]
    for l in c.split("\n"):
        w=l.split()
        if w and w[0][0]=="X" and len(w)>6 and w[6] in ("OPAMP","OPAMPX"):
            p=dict(q.split("=") for q in w[7:] if "=" in q); vp,vn=rest.get(w[4]),rest.get(w[5])
            if vp is None or vn is None: 
                if w[5]=="0": vn=0.
                if vp is None or vn is None: o.append(l); continue
            f=lambda k,d:float(p.get(k,d)); o.append(f"{w[0]} {w[1]} {w[2]} {w[3]} OPLITE gbw={f('gbw',8e6)!r} sr={f('sr',2e7)!r} a0={f('a0',1e6)!r} ro={f('ro',40)!r} p2={f('p2',3e7)!r} renn={f('renn',3860)!r} vh={vp-f('dhi',1.2)!r} vl={vn+f('dlo',.5)!r}"); n+=1
        else: o.append(l)
    return "\n".join(o).replace("\n.control","\n"+LITE+".control",1),n
def prune(c,rest):
    """the elements joined to the jack without passing ground, a supply or the Master's wiper"""
    head,rest_=c.split(".control",1); L=head.split("\n"); J=[]; sub=False
    for l in L:
        if l.startswith("+") and J: J[-1]+="\n"+l
        else: J.append(l)
    stop={"0","mw"}|set(rest); el=[]; keep=[]
    for l in J:
        w=l.split(); low=l.lower()
        if low.startswith(".subckt"): sub=True
        if not w or sub or l[0] in ".*" or not l[0].isalpha(): keep.append((l,None))
        else:
            k=w[0][0].upper(); nd=set(w[1:3]) if k in "RCLVI" else set(w[1:5]) if k in "EG" else set(w[1:4]) if k in "QJ" else (set(w[1:-1]) if k=="X" else set(w[1:3])|set(re.findall(r"V\(([^)]+)\)",l,re.I)) for _ in [0]).__next__() if k in "XB" else set(w[1:3])
            if k=="B": nd=set(w[1:3])|{q.strip() for m in re.findall(r"[Vv]\(([^)]+)\)",l) for q in m.split(",")}
            if k=="X": nd=set([q for q in w[1:] if "=" not in q][:-1])   # not the subcircuit's name, which every op-amp shares
            el.append([l,nd]); keep.append((l,len(el)-1))
        if low.startswith(".ends"): sub=False
    seen={"in"}; use=set(); go=True
    while go:
        go=False
        for i,(l,nd) in enumerate(el):
            if i not in use and nd&(seen-stop): use.add(i); seen|=nd; go=True
    o=[l for l,i in keep if i is None or i in use]; c="\n".join(o)+"\n"+"\n".join(f"VZ{k} {k} 0 {v!r}" for k,v in rest.items() if k in seen)+"\nRZMW mw 0 137k\n.control"+rest_; return (c if os.environ.get("FULLOP") else lite(c,rest)[0]),len(use),len(el)
# COMMON.md 318: a playing-driven capacitor is put right by its MEAN over the looped chord (whole loop, so a shift by a period changes nothing); WHOLEQ=1 is the old form, void for a verdict
WHOLE=bool(os.environ.get("WHOLE")); FIX=[q for q in os.environ.get("FIX","").split(",") if q]; FIXV=[q for q in os.environ.get("FIXV","").split(",") if q]; VW={}; STL=[]; CAPS={"CB3":("s4","b3c",470e-9),"C2":("b2s","a2",100e-9),"C1":("b1s","a1",470e-9),"CPB":("xptq","pk",47e-6),"CREF":("0","b2r",47e-6),"CTB":("x","tb",220e-9),"CTM":("x","mt",220e-9),"CINT":("j","y",2.2e-9),"CJJ":("j","0",1e-9),"CYA":("y","0",1.2e-10),"CGIN":("g1","0",2e-9),"CS2":("sx2","0",1e-6),"CS1":("s1","0",1.5e-6)}; FN=sorted({q for k in FIX+FIXV for q in CAPS[k][:2] if q!="0"}); CTRL=bool(os.environ.get("CTRL")); WHOLEQ=bool(os.environ.get('WHOLEQ')); NOTURN=int(os.environ.get('NOTURN','0')); PREV=float(os.environ.get('PREV','0')); PRL=[]; CV={}; INJ=[]; CTG=[]; XT=None; OF=2 if WHOLE else 1
PRB=(["v(mw)","v(spk)"] if WHOLE else ["v(mw)"])+[f"v({q})" for q in FN]+[f"v({q})" for q in os.environ.get("PRBX","").split()]; OC=3 if os.environ.get("OUT")=="spk" else 1   # WHOLE=1: the complete amp, nothing left out or lightened, its supplies live; OUT=spk reads the speaker
TSM=os.environ.get('TSM','20u')   # the solver's longest step
def base(n,end):
    k=dict(N.DEFAULTS,**HIS,jubilee=n); c=N.cir(k,SRC,f".tran {TSM} {end:.6f} {PL*2:.6f} {TSM}",PRB,save=PRB)
    for q in filter(None,os.environ.get("SETC","").split(",")):   # a trial value: SETC=C2=220e-9
        nm,v=q.split("="); c,m=re.subn(rf"(?mi)^({nm} \S+ \S+) \S+",rf"\g<1> {float(v)!r}",c); assert m==1,q; CAPS[nm]=CAPS[nm][:2]+(float(v),)
    if os.environ.get("NGOPT"): c=c.replace(".options ",".options "+os.environ["NGOPT"]+" ",1)
    return c
def restv():
    k=dict(N.DEFAULTS,**HIS,jubilee=1); q=["v(vpre)","v(vop)","v(von)","v(vb)"]; z=N.run(N.cir(k,"DC 0",".tran 1m 3m",q+["v(in)"]).replace("VIN in 0 DC 0","VIN in 0 PWL(0 0 1 1u)"),settle=False,timeout=200); return {a[2:-1]:float(z[-1,2*i+1]) for i,a in enumerate(q)}
REST=restv(); print("supplies held at",{k:round(v,3) for k,v in REST.items()},flush=True)
def deck(n,pts,end):
    """pts: deck -> [(time, state 0/1/2)]"""
    c=base(n,end)
    def rep(rx,nm,a,b,f,d):
        nonlocal c; last=f(pts[d][0][1]); s_=f"0 {1/last!r}"
        for q,z in pts[d][1:]:
            q=np.floor(q*FS+1e-4)/FS+OFF   # a contact never on one of the recording's own corners, 1/48000 s apart: two corners closer than a rounding error stop ngspice's clock (pair 9-10, 26 Dec)
            v=f(z)
            if v!=last: s_+=f" {q:.9f} {1/last!r} {q+2e-5:.9f} {1/v!r}"; last=v
        w=s_.split(" "); src=("PWL(\n+ "+"\n+ ".join(" ".join(w[i:i+10]) for i in range(0,len(w),10))+")") if len(w)>2 else w[1]
        c,m=re.subn(rx,f"V{nm}C {nm}c 0 {src}\nB{nm} {a} {b} I=V({a},{b})*V({nm}c)",c); assert m==1,(nm,m)
    def STR(d,kl,ku,nm,top,wip):   # THE REAL STRING: two taps, each with its own resistor and its own contact to the wiper (1 ohm closed, 1e12 open), as the switch stands: 0 lower, 1 both, 2 upper, 3 none
        nonlocal c; st=N.D["CLIP_STR_"+d]; rc_=N.D["CLIP_RC"+d][n-1:n+1]; i,j=min(kl,ku),max(kl,ku)
        for q in "TLC": c,m=re.subn(rf"(?m)^{nm}{q} .*\n","",c); assert m==1,(nm+q,m)
        o=f"R{nm}T {top} {nm}t1 {sum(st[:i+1])!r}\nR{nm}S {nm}t1 {nm}t2 {sum(st[i+1:j+1])!r}\nR{nm}L {nm}t2 0 {sum(st[j+1:])!r}\nR{nm}1 {nm}t1 {nm}c1 {rc_[0 if i==kl else 1]!r}\nR{nm}2 {nm}t2 {nm}c2 {rc_[0 if j==kl else 1]!r}\n"
        for h,k in ((1,i),(2,j)):
            on={0,1} if k==kl else {1,2}; g=lambda z:1. if z in on else 1e-12; last=g(pts[d][0][1]); w=["0",repr(last)]
            for q,z in pts[d][1:]:
                q=np.floor(q*FS+1e-4)/FS+OFF; v=g(z)
                if v!=last: w+=[f"{q:.9f}",repr(last),f"{q+2e-5:.9f}",repr(v)]; last=v
            src=("PWL(\n+ "+"\n+ ".join(" ".join(w[y:y+10]) for y in range(0,len(w),10))+")") if len(w)>2 else w[1]
            o+=f"V{nm}G{h} {nm}g{h} 0 {src}\nB{nm}G{h} {nm}c{h} {wip} I=V({nm}c{h},{wip})*V({nm}g{h})\n"
        c=c.replace("\n.control","\n"+o+".control",1)
    f=lambda d:(lambda z:val(d,z,n)); STR("A",11-n,10-n,"RCF","wb","caw"); STR("B",n-1,n,"RCF2","kb","chw"); rep(r"(?m)^RHJ .*$","SWD","clj","0",f("D"),"D")
    c,m=re.subn(r"(?m)^RB3P .*\nRTRC .*$","RB3P b3d 0 1",c); assert m==1; rep(r"(?m)^RB3P .*$","SWE","b3d","0",f("E"),"E"); rep(r"(?m)^RPT .*$","SWFU","b3p","cpt",lambda z:val("F",z,n)[0],"F"); rep(r"(?m)^RPB .*$","SWFL","cpt","xptq",lambda z:val("F",z,n)[1],"F"); c,a,b=(c if os.environ.get('FULLOP') else lite(c,REST)[0],0,0) if WHOLE else prune(c,REST)
    fq=lambda q:np.floor(q*FS+1e-4)/FS+OFF
    if PREV:
        assert not os.environ.get('PLANT')
        for k in FIX:
            a_,b_,C_=CAPS[k]; g_="0 0"; v_="0 0"; nb=int(round(PREV*FS))
            for q,ka,kb in PRL:
                nf=int(np.floor(q*FS+1e-4)); g_+=f"\n+ {(nf-nb)/FS:.9f} 0 {(nf-nb)/FS+1e-6:.9f} 1 {nf/FS+OFF-1e-6:.9f} 1 {nf/FS+OFF:.9f} 0"
                v_+="\n+ "+"\n+ ".join(f"{m_/FS:.9f} {float((1-b_l)*CV[ka][k][m_%w]+b_l*CV[kb][k][m_%w] if WHOLEQ else CV[ka][k][m_%w]+b_l*(CV[kb][k].mean()-CV[ka][k].mean()))!r}" for m_ in range(nf-nb,nf+2) for b_l in (min(max((m_-nf+nb)/nb,0),1),))
            c=c.replace("\n.control",f"\nVPG{k} pg{k} 0 PWL({g_})\nVPV{k} pv{k} 0 PWL({v_})\nBPR{k} {b_} {a_} I=V(pg{k})*1e-2*(V(pv{k})-V({a_},{b_}))\n.control",1)
    for k in ([] if PREV else FIX)+([os.environ['PLANT'].split('=')[0]] if os.environ.get('PLANT') else []):   # the charge that brings the capacitor to its settled value in the new state, given while the contacts bridge
        a_,b_,C_=CAPS[k]; assert re.search(rf"(?mi)^{k} {a_} {b_} ",c) or re.search(rf"(?mi)^{k} {b_} {a_} ",c),k; v="0 0"
        for q,kk,dv in sorted(INJ):
            if kk==k: v+=f"\n+ {fq(q):.9f} 0 {fq(q)+1e-5:.9f} {C_*dv/1e-5!r} {fq(q)+2e-5:.9f} 0"
        c=c.replace("\n.control",f"\nIFIX{k} {b_} {a_} PWL({v})\n.control",1)
    if VW:   # FIXV: right from the contact on, by its voltage: the settled wave of the present state, looped, instead of the capacitor (no pulse of current)
        ks_=sorted({z for _,z in STL}); add="" 
        for m_,z in enumerate(ks_):
            g_=f"0 {1 if STL[0][1]==z else 0}"; la_=STL[0][1]
            for q,z2 in STL[1:]:
                if z2!=la_ and z in (z2,la_): g_+=f"\n+ {fq(q):.9f} {int(la_==z)} {fq(q)+2e-5:.9f} {int(z2==z)}"
                la_=z2
            add+=f"\nVSL{m_} fvs{m_} 0 PWL({g_})"
        for k in FIXV:
            a_,b_,C_=CAPS[k]; c,m=re.subn(rf"(?mi)^{k} (\S+ \S+) \S+.*$","",c); assert m==1,k
            for m_,z in enumerate(ks_): vv=VW[z][k]; vv=np.r_[vv,vv[0]]; pw=[f"{i_/FS:.8g} {x_:.9g}" for i_,x_ in enumerate(vv)]; add+=f"\nVFW{k}{m_} fw{k}{m_} 0 PWL(\n+ "+"\n+ ".join(" ".join(pw[i_:i_+6]) for i_ in range(0,len(pw),6))+") r=0"
            add+=f"\nBFX{k} {a_} {b_} V="+"+".join(f"V(fw{k}{m_})*V(fvs{m_})" for m_ in range(len(ks_)))
        c=c.replace("\n.control",add+"\n.control",1)
    if CTRL:
        g="0 1"; la=1.
        for q,z in CTG:
            if z!=la: g+=f"\n+ {fq(q):.9f} {la!r} {fq(q)+2e-5:.9f} {z!r}"; la=z
        c,m=re.subn(r"(?m)^VIN in 0 ",f"VCTG ctg 0 PWL({g})\nBCTG in 0 V=V(insrc)*V(ctg)\nVIN insrc 0 ",c); assert m==1
    return c,a,b
def moves(L):   # L: deck -> lag (s); up. [(t, state)] merged
    E={d:evs(d,L) for d in DK}; ts=sorted({round(t,9) for v in E.values() for t,_ in v}); S={d:0 for d in DK}; o=[]
    for t in ts:
        for d in DK:
            for q,z in E[d]:
                if abs(t-q)<2e-9: S[d]=z
        o.append((t,dict(S)))
    return o
key=lambda S,n:repr([np.round(np.atleast_1d(val(d,S[d],n)),5).tolist() for d in DK]); r1=lambda v:np.sqrt(np.lib.stride_tricks.sliding_window_view(v**2,48).mean(1)); w=int(PL*FS)
OFF=7e-6
def play1(n,segs):   # segs: [(settle loops, rest state of the segment's start, {deck: lag} or None, dir, shift)] played one after the other in one run
    t=PL*3; P0=segs[0][1]; pts={d:[(0.,P0[d])] for d in DK}; at=[]
    INJ.clear(); PRL.clear(); CTG.clear(); STL.clear(); STL.append((0.,key(P0,n)))
    for z,S0,L,up,sh,*ex in segs:
        for d in DK: pts[d].append((t+PH+.0005,S0[d]))
        STL.append((t+PH+.0005,key(S0,n)))
        t+=z*PL
        if ex and 'g' in ex[0]: CTG.append((t-z*PL+PH+.0005,ex[0]['g'][0]))
        if L is None: at.append(t); t+=PL; continue
        c0=t+PL-sh; at.append(c0)
        for d in (DK if L and not NOTURN else ()): pts[d]+=[(c0+q,z if up else mir(z)) for q,z in evs(d,L)]
        STL.extend((c0+q,k) for q,k in (ex[0].get('st',[]) if ex else []))
        PRL.extend((c0+q,a_,b_) for q,a_,b_ in (ex[0].get('pre',[]) if ex else []))
        for q,k,dv in (ex[0].get('inj',[]) if ex else []): INJ.append((c0+q,k,dv))
        if ex and 'g' in ex[0]: CTG.append((c0,ex[0]['g'][1]))
        t=c0+sh+PL
    t+=(ZS+1)*PL if ZS else 0   # the last turn is followed as long as the others
    for d in DK: pts[d].sort(key=lambda q:q[0])
    global OFF; import hashlib
    for OFF in (7e-6,9e-6,5e-6,12e-6):
        try: return play0(n,pts,t,at)
        except RuntimeError as e: print(f"pair {n}: the run stopped with the contacts {OFF*1e6:g} us off the corners ({str(e)[:60]}): not read, again with another offset",flush=True)
    raise RuntimeError(f"pair {n} NOT READ")
def play0(n,pts,t,at):
    c,a,b=deck(n,pts,t+.01); import hashlib; KP_=os.path.expanduser("~/hanwell-work/clipsw/scrkeep/"); os.makedirs(KP_,exist_ok=True); fz=KP_+hashlib.sha256(c.encode()).hexdigest()[:20]+".npy"
    g0=2*PL+.0005
    if not os.path.exists(fz): z=N.run(c,settle=False,timeout=36000); g=np.arange(g0,z[-1,0]-1e-4,1/384e3); np.save(fz,np.array([resample_poly(np.interp(g,z[:,0],z[:,i]),1,8) for i in range(1,2*len(PRB),2)]).astype("f4"))
    global XT; XT=np.load(fz).astype(float); y=XT[1 if OC==3 else 0]; return y,[int(round((q-g0)*FS)) for q in at],(a,b)
def play(n,segs):
    """in runs of at most 32 turns, each settled over 12 loops first, so no run is longer than 8 s and one that stops costs little"""
    if segs[0][2] is None: return play1(n,segs)
    Y=[]; AT=[]; o=0
    for i in range(0,len(segs),32):
        q=list(segs[i:i+32]); q[0]=(q[0][0]+12,)+tuple(q[0][1:]); y,at,sz=play1(n,q); Y.append(y); AT+=[o+a for a in at]; o+=len(y)
    return np.concatenate(Y),AT,sz
THC=1000*2.**(np.arange(-15,13)/3)
ZS=int(os.environ.get("ZS","0"))   # further whole loops of rest between turns: 160 ms contact to contact at 0, 240 at 1
fixs=(' <the netlist\'s own strings and contacts>')+(f' <STUDY: deck {FLIP} bridges to the upper value>' if FLIP else '')+((' [NO TURN: the source '+('holds the old wave' if NOTURN==1 else 'moves to the new wave')+' and lets go]') if NOTURN else '')+(f' [{1e3*PREV:g} ms before the contact]' if PREV else '')+(' [resistors at the ends]' if os.environ.get('ENDS') else '')+(f' [Master {os.environ[chr(77)+chr(83)]}]' if os.environ.get('MS') else '')+(' (by its settled wave: '+' '.join(FIXV)+')' if FIXV else '')+(' <planted '+os.environ['PLANT']+' V>' if os.environ.get('PLANT') else '')+(' ['+os.environ['SETC']+']' if os.environ.get('SETC') else '')+((' (put right at the contact: ' if WHOLEQ else ' (MEAN put right: ')+' '.join(FIX)+')' if FIX else '')
for n in PRS:
    z0=time.time(); al=[d for d in DK if n and np.any(np.atleast_1d(val(d,0,n))!=np.atleast_1d(val(d,2,n)))]; CS=[("together",{d:0. for d in DK})]
    for d in al:
        for l in LAGS: CS+=[(f"{d} last {l*1e3:g}",{q:l if q==d else 0. for q in DK}),(f"{d} first {l*1e3:g}",{q:0. if q==d else l for q in DK})]
    for d in [q for q in os.environ.get('BOUNCE','').split(',') if q]: CS+=[(f'{d} bounces {k} {1e3*u:g}',dict({q:0. for q in DK},bn=(d,k,u))) for k in ('in','out') for u in (3e-4,1e-3)]
    if os.environ.get("CASES"): CS=[q for q in CS if q[0].replace(" ","") in os.environ["CASES"].split(",")]   # e.g. together,Blast5
    SKF=int(os.environ.get('SKF','0')); EDG=5; CLK=float(os.environ.get('CLICK','0'))   # .1 ms at 48 kHz
    sd=set(); C2_=[]
    for q in CS:   # with two decks 'A last' and 'B first' are one case
        u=repr([(round(t,6),key(S,n)) for t,S in moves(q[1])]); C2_+=[q] if u not in sd or os.environ.get('NODEDUP') else []; sd.add(u)
    CS=C2_; st={}
    lo,hi={d:0 for d in DK},{d:2 for d in DK}; st[key(lo,n)]=lo; st[key(hi,n)]=hi
    def seq(L,up): m=moves(L); return m if up else [(t,{d:mir(S[d]) for d in DK}) for t,S in m]
    for _,L in CS:
        for up in (1,0):
            for t,S in seq(L,up): st.setdefault(key(S,n),S)
    if CTRL and FIX:   # what moves the capacitor's charge more, the turn or the same chord 3.0 dB louder: the same-instant difference of the settled voltages, at the eight moments of the contact and anywhere
        G_=10**(3/20); V={}
        for nm,R0 in (("below",lo),("above",hi)):
            for g_ in (1/G_,1.):
                y,at,sz=play(n,[(5,R0,None,1,0,{'g':(g_,g_)})]); i=at[0]
                for q in FIX: a_,b_=CAPS[q][:2]; V[q,nm,g_]=((XT[OF+FN.index(a_)] if a_!='0' else 0*y)-(XT[OF+FN.index(b_)] if b_!='0' else 0*y))[i:i+w]
        ph8=[-int(round(j*PD/8*FS))%w for j in range(8)]
        for q in FIX:
            T_=V[q,"above",1.]-V[q,"below",1.]; L_={b:V[q,b,1.]-V[q,b,1/G_] for b in ("below","above")}; f=lambda d:f"{1e3*np.abs(d[ph8]).max():.0f} mV at the eight moments, {1e3*np.abs(d).max():.0f} at any, {1e3*np.sqrt((d**2).mean()):.0f} rms"
            print(f"CHARGE{fixs} {TRE} gain {GA_} passage {PS_} pair {n}-{n+1} {q}: the whole turn {f(T_)}; from the chord 3.0 dB softer to the test chord: position below {f(L_['below'])}; above {f(L_['above'])}",flush=True)
        continue
    if CTRL:   # the control: Clip at rest at n and at n+1, the chord 3.0 dB louder at the same eight moments; the wave after the change is the louder reference's own
        G_=10**(3/20); CT=[]
        for nm,R0 in (("below",lo),("above",hi)):
            y,at,sz=play(n,[(5,R0,None,1,0,{'g':(1.,1.)})]); LS=y[at[0]:at[0]+w]; y,at,sz=play(n,[(5,R0,None,1,0,{'g':(1/G_,1/G_)})]); LQ=y[at[0]:at[0]+w]; O_=[]; sg=[]; mm=[]
            for j in range(8):
                for g0_,g1_ in ((1/G_,1.),(1.,1/G_)): sg.append((1,R0,{},1,j*PD/8,{'g':(g0_,g1_)})); mm.append((j,g1_))
            y,at,_=play(n,sg); L_=[]
            for (j,g1_),i in zip(mm,at):
                if g1_!=1.: continue
                off=-int(round(j*PD/8*FS)); va,vb=np.take(LQ,np.arange(off,off+240)%w),np.take(LS,np.arange(off,off+240)%w); yy=y[i:i+240]; r_=yy-vb; O_.append(r1(r_[2:]).max()/r1(K*np.take(LS,np.arange(off+2,off+240)%w)).max()); r_[:EDG]=np.maximum(yy[:EDG]-np.maximum(va,vb)[:EDG],0)+np.minimum(yy[:EDG]-np.minimum(va,vb)[:EDG],0); L_.append(r1(r_).max()/r1(K*np.take(LS,np.arange(off+2,off+240)%w)).max())
            CT.append((max(L_),nm,int(np.argmax(L_)),max(O_)))
        print(f"CONTROL{fixs} {TRE} gain {GA_} passage {PS_} pair {n}-{n+1}: from the chord 3.0 dB softer to the test chord, Clip at rest, leaves "+", ".join(f"{a:.3f} at the position {b} (moment {c}; from .04 ms {o_:.3f})" for a,b,c,o_ in CT)+f"; the smaller: {min(CT)[0]:.3f}; {time.time()-z0:.0f} s",flush=True); continue
    ks=list(st); y,at,sz=play(n,[(5,st[k],None,1,0) for k in ks]); SS={k:y[i:i+w] for k,i in zip(ks,at)}; CV={k:{q:((XT[OF+FN.index(CAPS[q][0])] if CAPS[q][0]!='0' else 0*y)-(XT[OF+FN.index(CAPS[q][1])] if CAPS[q][1]!='0' else 0*y))[i:i+w] for q in FIX} for k,i in zip(ks,at)}; VW.clear(); VW.update({k:{q:((XT[OF+FN.index(CAPS[q][0])] if CAPS[q][0]!='0' else 0*y)-(XT[OF+FN.index(CAPS[q][1])] if CAPS[q][1]!='0' else 0*y))[i:i+w] for q in FIXV} for k,i in zip(ks,at)} if FIXV else {}); per=max(np.std(y[i:i+w]-y[i-w:i])/np.std(y[i:i+w]) for i in at)
    if os.environ.get("EDGES"):   # the settled waves of every state, at the speaker and at the cold clipper's drain, kept for edges.py
        nd=PRB.index("v(d2)"); np.savez(os.environ["EDGES"],S=np.array([[st[k][d] for d in DK] for k in ks]),spk=np.array([SS[k] for k in ks]),d2=np.array([XT[nd][i:i+w] for i in at]),mv=np.array([[(lambda q:[ks.index(q[0]),ks.index(q[1])])(r_) for r_ in zip([key(lo if up else hi,n)]+[key(S,n) for t,S in seq(CS[c][1],up)],[key(S,n) for t,S in seq(CS[c][1],up)]) if r_[0]!=r_[1]] for c in range(1,3) for up in (1,0)])); continue
    MVV={}; ALLM=[]; BN={}; segs=[]; meta=[]
    for nm,L in CS:
        for j in map((lambda q:float(q) if "." in q else int(q)),os.environ.get("MOM","0,1,2,3,4,5,6,7").split(",")):
            for up in map(int,os.environ.get('UPS','1,0').split(',')):
                ij=[]; pr_=[]; la_=key(lo if up else hi,n)
                for t_,S_ in seq(L,up) if FIX else []:
                    k_=key(S_,n); ix=(int(round(t_*FS))-int(round(j*PD/8*FS)))%w
                    if k_!=la_: pr_+=[(t_,la_,la_ if NOTURN==1 else k_)]; ij+=[(t_,q,float(CV[k_][q][ix]-CV[la_][q][ix] if WHOLEQ else CV[k_][q].mean()-CV[la_][q].mean())) for q in FIX]; la_=k_
                if os.environ.get("PLANT"): q_,v_=os.environ["PLANT"].split("="); ij+=[(0.,q_,float(v_))]   # a control: a charge of so many volts put on a capacitor at the first contact
                segs.append((ZS,lo if up else hi,L,up,j*PD/8,{'inj':ij,'pre':pr_,'st':[(t_,key(S_,n)) for t_,S_ in seq(L,up)]})); meta.append((nm,L,up,j))
    y,at,_=play(n,segs); VW.clear(); gone={50:[0,0,''],200:[0,0,'']}; o={}; ph=lambda k,i0,i1:np.take(SS[k],np.arange(i0,i1)%w)
    for (nm,L,up,j),i in zip(meta,at):
        off=-int(round(j*PD/8*FS)); m=[]; last=key(lo if up else hi,n)
        for t,S in seq(L,up):
            k=key(S,n)
            if k!=last: m.append((t,last,k)); last=k
        J=LO=LOo=0.
        if L.get('bn'):   # over the whole bounce, from its first opening, against the sound after it
            b=L['bn']; q=int(round((L[b[0][0]]+(3e-4 if b[1]=='in' else TB+3e-4))*FS)); tb_=L[b[0][0]]+(3e-4 if b[1]=='in' else TB+3e-4)+b[2]; ka=[key(S_,n) for t_,S_ in seq(L,up) if t_<=tb_+1e-9][-1]; e=min(240,int(round((min([t_ for t_,S_ in seq(L,up) if t_>tb_+1e-6] or [9.])*FS)))-q); rr=y[i+q:i+q+e]-ph(ka,off+q,off+q+e); BN.setdefault(nm+(' up' if up else ' down'),[]).append((r1(rr).max()/r1(K*ph(ka,off+q,off+q+e)).max(),j))
        if NOTURN: m=[(m[0][0],m[0][1],m[0][1])]; last=m[0][1]
        for h,(t,a,b) in enumerate(m):
            A,B=SS[a],SS[b]; hi_=a if np.std(A)>=np.std(B) else b; q=int(round(t*FS)); e=min(240,int(round((m[h+1][0]-t)*FS)) if h+1<len(m) else 240); J=max(J,np.std(A-B)/(K*np.std(SS[hi_])))
            if e>52 and os.environ.get("DUMP")==f"{nm.replace(' ','')}:{up}:{j}":
                for q_,nd in enumerate(PRB):
                    if q_>1+len(FN) or q_==0: print(f"NODE {nd} from 2 samples before: "+" ".join(f"{x:+.4f}" for x in XT[q_][i+q-2:i+q+10]))
                print(f"EDGE pair {n} {nm} up {up} moment {j} move {h+1}: every 20.8 us from the contact, output less the OLD sound "+" ".join(f"{x:+.2f}" for x in (y[i+q:i+q+10]-ph(a,off+q,off+q+10)))+"; less the NEW sound "+" ".join(f"{x:+.2f}" for x in (y[i+q:i+q+10]-ph(b,off+q,off+q+10)))+"; the output "+" ".join(f"{x:+.2f}" for x in y[i+q:i+q+10]),flush=True)
                nw=48; rr_=y[i+q+2:i+q+w-10]-ph(b,off+q+2,off+q+w-10); kk=K*ph(hi_,off+q+2,off+q+w-10); print(f"DUMP pair {n} {nm} up {up} moment {j} move {h+1} at {t*1e3:.0f} ms, to the next {e/48:.1f} ms: denominator {r1(K*ph(hi_,off+q+2,off+q+e)).max():.4g} V; residue rms by ms "+" ".join(f"{np.sqrt((rr_[v*48:(v+1)*48]**2).mean()):.3f}" for v in range(min(e//48,12)))+"; the 3 dB step by ms "+" ".join(f"{np.sqrt((kk[v*48:(v+1)*48]**2).mean()):.3f}" for v in range(min(e//48,12)))+"; plain difference a-b by ms "+" ".join(f"{np.sqrt(((ph(a,off+q+2,off+q+e)-ph(b,off+q+2,off+q+e))[v*48:(v+1)*48]**2).mean()):.3f}" for v in range(min(e//48,12)))+"; first 1 ms of residue every 0.1 ms "+" ".join(f"{x:+.2f}" for x in rr_[:240:5]),flush=True)
            if e>52:   # main's rule of 26 Dec: in the first .1 ms after the contact only what lies OUTSIDE the span between the old settled sound and the new one, sample by sample; from there on the distance from the new sound. OLD_: the reading from .04 ms, beside, no verdict
                yy=y[i+q:i+q+e].copy(); 
                if CLK: yy[:3]+=np.array([.4,1,1])*CLK   # a planted click of .05 ms at the contact
                va,vb=ph(a,off+q,off+q+e),ph(b,off+q,off+q+e); r=yy-vb; hi1,lo1=np.maximum(va,vb)[:EDG],np.minimum(va,vb)[:EDG]; r[:EDG]=np.maximum(yy[:EDG]-hi1,0)+np.minimum(yy[:EDG]-lo1,0); r[:SKF]=0; LOo=max(LOo,r1((yy-vb)[2:]).max()/r1(K*ph(hi_,off+q+2,off+q+e)).max()); LO=max(LO,r1(r).max()/r1(K*ph(hi_,off+q+2,off+q+e)).max()); lv_=r1(r).max()/r1(K*ph(hi_,off+q+2,off+q+e)).max(); mk_=(nm,'up' if up else 'down',h+1); MVV[mk_]=max(MVV.get(mk_,(0,0)),(round(float(lv_),3),j)); ALLM.append((nm,int(up),h+1,float(j),round(float(lv_),4),round(t*1e3,3)))
        q=int(round(m[-1][0]*FS))+240; r=y[i+q:i+w-10]-ph(last,off+q,off+w-10); SL=r1(r).max()/r1(K*SS[last]).max(); v=o.setdefault(nm,[0,0,0,"",0]); v[4]=max(v[4],LOo); 
        if ZS>=2:   # GONE IN TIME: whole loops from 50 and from 200 ms after the last contact against the settled sound, level and every third within 40 dB of the loudest
            for T in gone:
                a0=int(round((m[-1][0]+T*1e-3)*FS)); p1,p0=(np.abs(np.fft.rfft(q_))**2 for q_ in (y[i+a0:i+a0+w],ph(last,off+a0,off+a0+w))); fr=np.fft.rfftfreq(w,1/FS); tq=lambda p:np.array([p[(fr>=c*2**(-1/6))&(fr<c*2**(1/6))].sum() for c in THC]); t1,t0=tq(p1),tq(p0); ok=t0>t0.max()*1e-4; lv=abs(10*np.log10(p1[2:].sum()/p0[2:].sum())); dt=np.abs(10*np.log10((t1[ok]+1e-30)/t0[ok])).max()
                if max(lv,dt)>max(gone[T][:2]): gone[T]=[lv,dt,f"{nm} {'up' if up else 'down'} moment {j}"]
        if LO>v[1]: v[3]=f"{'up' if up else 'down'}, moment {j}"
        v[0]=max(v[0],J); v[1]=max(v[1],LO); v[2]=max(v[2],SL)
    if ZS>=2: print(f"GONE{fixs} {TRE} gain {GA_} passage {PS_} pair {n}-{n+1}: "+"; ".join(f"from {T} ms level {a:.2f}, worst third {b:.2f} dB (limit {1 if T==50 else .5}) {chr(70)+chr(65)+chr(73)+chr(76) if max(a,b)>(1 if T==50 else .5) else chr(112)+chr(97)+chr(115)+chr(115)}, {c}" for T,(a,b,c) in gone.items()),flush=True)
    if BN: print(f"BOUNCE{fixs} {TRE} pair {n}-{n+1}, over the whole bounce against the sound after it, worst 1 ms over the 3.0 dB step's: "+"; ".join(f"{a}: {max(v)[0]:.2f} (@{max(v)[1]:g})" for a,v in BN.items()),flush=True)
    if os.environ.get("ALLM"): import json; print("ALLM "+json.dumps(dict(pair=n,rows=ALLM)),flush=True)
    if os.environ.get("MV"): print(f"MOVES pair {n}-{n+1}: "+"; ".join(f"{q_[0]} {q_[1]} move {q_[2]}: {v_[0]:.2f} (@{v_[1]:g})" for q_,v_ in MVV.items()),flush=True)
    bw=max(o.items(),key=lambda q:max(q[1][:3])); mx=[max(v[i] for v in o.values()) for i in range(3)]
    print(f"SCREEN{fixs} {TRE} gain {GA_} passage {PS_} pair {n}-{n+1}: jump {mx[0]:.3f}, left over {mx[1]:.3f} (from .04 ms, no verdict: {max(v[4] for v in o.values()):.3f}), slow {mx[2]:.3f} {'FAIL' if max(mx)>.95 else 'pass'}; worst {bw[0]} ({bw[1][3]}); "+"; ".join(f"{k} {v[0]:.2f}/{v[1]:.2f}/{v[2]:.2f}" for k,v in o.items())+f"; {len(st)} states, loop to loop {20*np.log10(per+1e-9):.0f} dB; {sz[0]} of {sz[1]} parts; {time.time()-z0:.0f} s",flush=True)
print("screen done; "+N.run.last["stamp"][:120])
