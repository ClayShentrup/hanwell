"""THE LADDER'S TOOL (25 Dec, replaces ladx, ladsolve, bands, jumpall, hold12's renders). Every position is played on the tree's own constants: decktest.py builds the engine and refuses a tree whose header isn't its design.py's; no Clip value stands here.
python lad.py make NAME LADDER.json [BASE=eng1]   tree t_NAME: the ladder with its chains (land12.py), the any-length engine (eng12.py), constants, test engine; prints the steps
python lad.py jump TREE GAIN [n..]      whole recordings, terminals: 80 ms windows every 10 ms (18 ms beside), together and with each deck late whose value changes, against a plain 3.0 dB step down of the louder sound
python lad.py law TREE GAIN             loudness, distortion as played, thirds, halves, one direction (R too with R=1)
python lad.py hold TREE GAIN MASTER his|flat [n..]   apparent distortion against Clip 0: .20 mean / .80 single nominal, .25 / .90 with tolerances (root-sum-square), at the positions given
python lad.py plant TREE GAIN           the control: the tree with position 2's Gain-following resistor swapped must read differently, a tree with a value missing must be refused"""
import os,sys,re,json,subprocess,numpy as np; M=sys.argv[1]; A=sys.argv[2:]; W_=os.path.expanduser("~/hanwell-work/"); PY=sys.executable; sys.path[:0]=[W_+"clipsw",W_+"split",os.path.expanduser("~/hanwell-lm/tools")]
def sh(*a,cwd=W_): r=subprocess.run(a,cwd=cwd,capture_output=True,text=True); assert r.returncode==0,(a[1:3],r.stdout[-300:],r.stderr[-700:]); return r.stdout
if M=="make":
    nm,f=A[:2]; b=A[2] if len(A)>2 else "eng1"; T="t_"+nm; assert not os.path.exists(W_+T); sh("cp","-R",W_+b,W_+T); print(sh(PY,"clipsw/land12.py",T,f)); sh(PY,"clipsw/eng12.py",T); sh(PY,"design.py",cwd=W_+T+"/hw"); r=subprocess.run([PY,"clipsw/quietgate.py",T],cwd=W_,capture_output=True,text=True); print(r.stdout,r.stderr[-300:]); assert r.returncode==0,"the quiet gate refuses this ladder"; print(sh(PY,"clipsw/decktest.py",T)); sys.exit()
import decktest as DT; from base import *; import perceptual as PM; PM._calibrate(); T=A[0]; GA=float(A[1]); CLI=DT.build(T); c_={k:DT.const(T,k) for k in ("CLIP_RF","CLIP_RHIN","HOLD_RB","CLIP_RPD","CLIP_HPT")}; N=len(c_["CLIP_RF"]); assert all(len(v)==N for v in c_.values()),{k:len(v) for k,v in c_.items()}
drv=[20*np.log10(r/1e4) for r in c_["CLIP_RF"]]; X=GA/10; HL=lambda rb,x=min(max(GA/10,1e-5),1-1e-5):(lambda a:20*np.log10(1-a/(a+47e3*(1-x)+rb)))((lambda a:a*1.87e3/(a+1.87e3))(47e3*x+1e-9)); hs=[-20*np.log10(r/1e4)+HL(b) for r,b in zip(c_["CLIP_RHIN"],c_["HOLD_RB"])]   # printed only
HIS=dict(bright=1,bass=8.3066,middle=6.4728,treble=7.6646,presence=7.1855,feedback=6.7852,sag=3.8737,echo=0,reverb=0); C={}
def rn(k,clip,p=None,add=None,x=None):
    key=(clip,p,add,repr(sorted(k.items())),x is None or len(x)); e={}
    if p: e["HWD"]=",".join(map(str,p))
    if add: e["HWD_ADD"]=f"{add[0]:g},{add[1]:g}"
    if key not in C: C[key]=[np.asarray(q,float) for q in ren(f"lad_{os.getpid()}",CLI,dict(k,clip=clip),x=x,env=e,keep=False)]
    return C[key]
print(f"LAD {M} {T} gain {GA:g}: {N} positions above 0; drive steps "+" ".join(f"{x:.2f}" for x in np.diff(drv))+"; hold steps at this Gain "+" ".join(f"{-x:.2f}" for x in np.diff(hs)),flush=True)
K=1-10**(-3/20)
def rms(v,w): c=np.r_[0,np.cumsum(v**2)]; i=np.arange(0,len(v)-w+1,480); return np.sqrt(np.maximum(c[i+w]-c[i],0)/w)
def jump(n):
    B=dict(HIS,gain=GA,master=4.3,cabmode=0); a,b=n,n+1; dk=[d for d,k in enumerate(("CLIP_RF","CLIP_RHIN","HOLD_RB","CLIP_RPD","CLIP_HPT")) if n and c_[k][a-1]!=c_[k][b-1]]
    st=lambda p:rn(B,p[0],p) if n else None
    if not n: mv={"together":(rn(B,0),rn(B,1))}
    else:
        P,Q=(a,)*5,(b,)*5; mv={"together":(P,Q)}
        for d in dk:
            u=tuple(a if i==d else b for i in range(5)); v=tuple(b if i==d else a for i in range(5)); L="ABDEF"[d]; mv.update({L+" late up 1":(P,u),L+" late up 2":(u,Q),L+" late down 1":(Q,v),L+" late down 2":(v,P)})
        mv={k:(rn(B,b,p),rn(B,b,q)) for k,(p,q) in mv.items()}
    o={}
    for ms in (.08,.018):
        w=int(ms*SR); z=[]
        for k,(p,q) in mv.items():
            for r,(x,y) in enumerate(zip(p,q)): l=np.maximum(rms(x,w),rms(y,w)); j=np.where(l>l.max()*.1,rms(x-y,w)/(K*l),0); i=int(j.argmax()); z.append((float(j[i]),r,i*.01,k,20*np.log10(l[i]/l.max())))
        o[ms]=z
    m=max(o[.08]); s=max(o[.018]); t=max(q for q in o[.08] if q[3]=="together"); print(f"JUMP {T} gain {GA:g} {a}-{b}, drive {(drv[b-1]-drv[a-1]) if n else 0:.2f} dB, hold {(hs[a-1]-hs[b-1]) if n else 0:.2f} dB: {m[0]:.3f} {'FAIL' if m[0]>.95 else 'pass'} ({m[3]}, recording {m[1]} at {m[2]:.2f} s, {m[4]:+.1f} dB re its loudest); together {t[0]:.3f}; 18 ms {s[0]:.3f}; by move "+" ".join(f"{k.replace(' late','').replace('together','all').replace(' ','')}:{max(q[0] for q in o[.08] if q[3]==k):.2f}" for k in mv)+"; by recording "+" ".join(f"{max(q for q in o[.08] if q[1]==r)[0]:.2f}@{max(q for q in o[.08] if q[1]==r)[2]:.2f}" for r in range(4)),flush=True); C.clear(); jump.mv={k:max(q[0] for q in o[.08] if q[3]==k) for k in mv}; return m[0]
if M=="ends":   # ticks with every resistor of a step at its worst end: each chain .1 % (both ends of a step opposed), the post pair and tap counted at the hold, the Gain module +-20 % through the hold's Gain following; every deck's step made LARGER, together and late, on the whole recordings
    def add(p,n):
        s1=.0174/2; sD=max(abs(abs(HLm(c_["HOLD_RB"][n],m)-HLm(c_["HOLD_RB"][n-1],m))-abs(HLm(c_["HOLD_RB"][n],1.)-HLm(c_["HOLD_RB"][n-1],1.))) for m in (.8,1.2))/2; up=lambda i:1 if p[i]==n+1 else -1
        same=c_["HOLD_RB"][n]==c_["HOLD_RB"][n-1]; return (round(up(0)*s1,5),round(-up(1)*s1-(0 if same else up(2)*(s1+sD))-(up(3)*s1+up(4)*2*s1 if c_["CLIP_HPT"][n]!=c_["CLIP_HPT"][n-1] or c_["CLIP_RPD"][n]!=c_["CLIP_RPD"][n-1] else 0),5))
    HLm=lambda rb,m,x=min(max(GA/10,1e-5),1-1e-5):(lambda a:20*np.log10(1-a/(a+47e3*m*(1-x)+rb)))((lambda a:a*1.87e3/(a+1.87e3))(47e3*m*x+1e-9)); rn0=rn; W=[]
    for n in list(map(int,A[2:])) or range(1,N):
        rn=lambda k,clip,p=None,add_=None,x=None,n=n:rn0(k,clip,p or (clip,)*5,add(p or (clip,)*5,n),x); print("ENDS",end=" "); W.append((jump(n),n))
    print(f"SUMMARY ends {T} gain {GA:g}: {sum(q>1 for q,_ in W)} of {len(W)} over 1.00; worst {max(W)[0]:.3f} at {max(W)[1]}-{max(W)[1]+1}")
if M=="jump": v=[(jump(n),n) for n in (list(map(int,A[2:])) or range(N))]; print(f"SUMMARY jump {T} gain {GA:g}: {sum(q>.95 for q,_ in v)} of {len(v)} over .95; worst {max(v)[0]:.3f} at {max(v)[1]}-{max(v)[1]+1}")
if M=="law":
    s_=open(W_+"clipsw/lawrows.py").read(); exec(s_[s_.index("import os,sys,numpy"):s_.index("for C in ARG:")].replace("ARG=sys.argv[1:]; ","")); f1=lambda v,n=2:" ".join(f"{x:.{n}f}" for x in v)
    def half(s): n=len(s); m=n/2; k=int(m); return 100*(s[:k].sum()+(m-k)*(s[k] if k<n else 0))/s.sum()
    Y=[rn(dict(HIS,gain=GA,master=4.3),n) for n in range(N+1)]; S_=N+1; L=np.array([[PM.loudness(y)[0] for y in r] for r in Y]); TH=np.array([[third(y) for y in r] for r in Y])-L[...,None]; up=TH.max(2,keepdims=True)-TH<30; P=np.array([[played(np.asarray(D[i],float),y) for i,y in enumerate(r)] for r in Y]).mean(1); t=np.array([np.abs((TH[s+1]-TH[s])*up[s]).max() for s in range(N)]); tz=np.array([np.sqrt((((TH[s]-TH[0])*up[0])**2).mean()) for s in range(S_)])
    print(f"  loudness against 0: "+" ".join(f"{x:+.2f}" for x in (L-L[0]).mean(1))+f"; largest single {abs(L-L[0]).max():.2f}\n  distortion as played: {f1(P,1)}\n  worst third of each step: {f1(t)} -> first half {half(t):.0f} %\n  thirds from 0 (rms): {f1(tz)} -> {'one direction' if (np.diff(tz)>-.005).all() else 'turns back at '+str([int(i)+1 for i in np.flatnonzero(np.diff(tz)<=-.005)])}",flush=True); np.savez(W_+f"clipsw/lad_{T}_{GA:g}.npz",TH=TH,L=L,P=P)
    if os.environ.get("R"):
        rr=lambda a,b:np.mean([Ref(Y[a][i]).R(Y[b][i]*10**((L[a,i]-L[b,i])/20)) for i in range(4)]); st=np.array([rr(s,s+1) for s in range(N)]); d=np.array([0.]+[np.sqrt(-np.log(rr(0,s))) for s in range(1,S_)]); print(f"  R of each step: {f1(st,4)} -> first half {half(np.sqrt(-np.log(st))):.0f} %; distance from 0: {f1(d,3)} -> {'one direction' if (np.diff(d)>0).all() else 'TURNS BACK'}",flush=True)
        md=N/2; hv=[(0,int(md)),(int(np.ceil(md)),N)]; qt=[int(round(q*N/4)) for q in range(5)]; hr=[rr(*q) for q in hv]; qr=[rr(a,b) for a,b in zip(qt,qt[1:])]; w=[t[int(q*N/4):int(np.ceil((q+1)*N/4))] for q in range(4)]
        ct=np.r_[0,np.cumsum(t)]; cq=lambda x:np.interp(x*N/4,np.arange(N+1),ct); sq=[100*(cq(q+1)-cq(q))/ct[-1] for q in range(4)]
        print(f"FLOOR {T} gain {GA:g}: Clip is judged by halves, difference R under .985: "+", ".join(f"{a}-{b} R {v:.4f}" for (a,b),v in zip(hv,hr))+f" {'pass' if max(hr)<.985 else 'FAIL'}; beside, by quarters: "+", ".join(f"{a}-{b} R {v:.4f}" for a,b,v in zip(qt,qt[1:],qr))+f"; share of the travel by quarters (worst thirds) {f1(sq,1)} % {'pass' if max(sq)<=60 else 'FAIL'} (limit 60)",flush=True)
if M=="hold":
    KN=A[3]; SL=list(map(int,A[4:])); B=dict(HIS if KN=="his" else dict(sag=2,echo=0,reverb=0,bright=0,bass=5,middle=5,treble=5,presence=5,feedback=5),gain=GA,master=float(A[2])); YL=[a/.01 for a in rn(B,0,x=[np.asarray(d)*.01 for d in D])]; C.clear(); pd=lambda y:np.array([PM.pdl_of(a,b) for a,b in zip(y,YL)]); y0=rn(B,0); P0=pd(y0); L0=np.array([PM.loudness(a)[0] for a in y0]); r_=json.loads(sh(PY,"-c","import design,json; D=design.D; print(json.dumps([D['JUB_DN_V']/(D['CLIP_VPK']*design._GA6)]))",cwd=W_+T+"/hw")); a0=20*np.log10(r_[0]); u=[(d-a0)/(drv[-1]-a0) for d in drv]; u1=[(d-drv[0])/(drv[-1]-drv[0]) for d in drv]   # the strings' travel as design.py counts it: 0 where Clip 0 stands (the strings out of reach), 1 at the last position; u1: counted from position 1 (the first form, stricter), printed beside
    x=min(max(GA/10,1e-5),1-1e-5); D1,one=1e-3,.01
    def parts(i,prec):   # (name, d of the drive op-amp's gain, d of the hold op-amp's gain) in dB
        T_=lambda n:D1 if n in prec else one; q=8.686; seg=lambda c:np.sqrt((np.diff(np.r_[0,c[:i+1]])**2).sum())/c[i]; Ra,Rb,Rc=2800.,6083.,15250.; tz=lambda a,b,c:a+b+a*b/c; Z=tz(Ra,Rb,Rc)
        zt=lambda s:[(s+" Ra 2.80k",T_("Ra"),tz(Ra*(1+T_("Ra")),Rb,Rc)),(s+" Rb",D1,tz(Ra,Rb*(1+D1),Rc)),(s+" shunt",D1,tz(Ra,Rb,Rc+5250*D1)),(s+" NTC 1 %",one,tz(Ra,Rb,Rc+1e4*one))]
        L=lambda m=1.,rl=1.,r=1.:(lambda a:20*np.log10(1-a/(a+47e3*m*(1-x)+c_["HOLD_RB"][i]*r)))((lambda a,b:a*b/(a+b))(47e3*m*x+1e-9,1870.*rl))
        return [("drive chain",q*D1*seg(np.array(c_["CLIP_RF"])),0.),("hold chain",0.,q*D1*seg(np.array(c_["CLIP_RHIN"])))]+[(n,-20*np.log10(z/Z),0.) for n,_,z in zt("drive")]+[(n,0.,20*np.log10(z/Z)) for n,_,z in zt("hold")]+[("RL 1.87k",0.,L(rl=1+T_("RL"))-L()),("deck D",0.,L(r=1+D1)-L()),("Gain module 20 %",0.,max(abs(L(m=1.2)-L()),abs(L(m=.8)-L()))),("Rs 4.70k",q*T_("Rs")/2,-q*T_("Rs")/2)]   # Rs: the strings take it as half a dB per dB of drive, the clean path not
    bad=0
    for i in range(N):
        y=rn(B,i+1); e=pd(y)-P0+.17*u[i]; m=e.mean(); w=e[np.argmax(abs(e))]; f=abs(m)>.20 or abs(w)>.80; s=""; l=np.array([PM.loudness(a)[0] for a in y])-L0
        if i+1 in SL:
            sl=lambda a,b:(pd(rn(B,i+1,(i+1,)*5,(a,b)))-pd(rn(B,i+1,(i+1,)*5,(-a,-b))))/.6; sd,sh=sl(.3,0),sl(0,.3); s=f"; pdl per dB of the drive's gain {sd.mean():+.3f} (largest {abs(sd).max():.3f}), of the hold's {sh.mean():+.3f} ({abs(sh).max():.3f})"
            for nm,pr in (("Ra RL Rs 1 %",()),("0.1 %",("Ra","RL","Rs"))):
                z=[(k,sd*a_+sh*b_) for k,a_,b_ in parts(i,pr)]; wm=abs(m)+np.sqrt(sum(v.mean()**2 for _,v in z)); ws=(abs(e)+np.sqrt(sum(v**2 for _,v in z))).max(); g=wm>.25 or ws>.90; s+=f"; with {nm}: mean {wm:.3f}, single {ws:.3f} {'FAIL' if g else 'pass'} ("+", ".join(f"{k} {abs(v.mean()):.3f}" for k,v in sorted(z,key=lambda v:-abs(v[1].mean()))[:4])+")"; f|=g and nm=="0.1 %"
        bad+=f; print(f"HOLD {T} gain {GA:g} master {A[2]} {KN}, {i+1}: distortion {m:+.3f} dB mean, {w:+.2f} single {'FAIL' if f else 'pass'} (travel counted from position 1: {m-.17*(u[i]-u1[i]):+.3f}); loudness {l.mean():+.2f} LU, largest {l[np.argmax(abs(l))]:+.2f}"+s,flush=True); C.clear()
    print(f"SUMMARY hold {T} gain {GA:g} master {A[2]} {KN}: {bad} of {N} positions FAIL; parts at {SL or 'no'} positions")
if M=="plant":
    base=jump(1); mb=dict(jump.mv); T2=T+"_pl"; subprocess.run(["rm","-rf",W_+T2]); sh("cp","-R",W_+T,W_+T2); p=f"{W_}{T2}/hw/design.py"; s=open(p).read(); i=s.index("\ndef header():"); v=list(c_["HOLD_RB"]); w=5620. if v[1]!=5620. else 7500.; open(p,"w").write(s[:i]+f"\nD['HOLD_RB'] = (D['HOLD_RB'][0], {w}) + D['HOLD_RB'][2:]\n"+s[i:]); sh(PY,"design.py",cwd=W_+T2+"/hw"); CLI=DT.build(T2); c_["HOLD_RB"][1]=w; hs[1]=-20*np.log10(c_["CLIP_RHIN"][1]/1e4)+HL(w); pl=jump(1); mp=dict(jump.mv); ch=max((abs(mp.get(k,0)-v),k) for k,v in mb.items())
    s2=open(p).read().replace("[2:]\n","[2:-1]\n",1); open(p,"w").write(s2); sh(PY,"-c","import design; open('../source/dsp/HanwellCircuit.h','w').write(design.header())",cwd=W_+T2+"/hw")
    r=subprocess.run([PY,__file__,"jump",T2,A[1],"1"],capture_output=True,text=True); print(f"PLANT position 2's resistor {v[1]:g} -> {w:g}: {base:.3f} -> {pl:.3f} ; the move that changes most: {ch[1]}, by {ch[0]:.3f} {'read differently: pass' if ch[0]>.05 else 'NOT SEEN: FAIL'}; last position's resistor missing: {'refused: pass' if r.returncode else 'RAN: FAIL'} ({r.stderr.strip().splitlines()[-1][:140] if r.stderr.strip() else ''})")
