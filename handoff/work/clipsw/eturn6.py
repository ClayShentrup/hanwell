"""EVERY INSTANT of the period in the engine: a turn of Clip in the fourth form (the four contacts, B first or A first, 1.5 ms apart), each contact at once, moved in steps of one recording sample (20.8 us) through the whole
12.17 ms period of the test passage, up and down. The reading is reading 1's: the first .1 ms only what lies outside the two settled sounds, then the distance from the new one, worst 1 ms within 5 ms or up to the next
contact, over the 3.0 dB step's. A guide to where the netlist has to be read, no verdict.    eturn.py LADDER.json FA FB pair..   [LAG=1.5]"""
import sys,os,json,subprocess,numpy as np,soundfile as sf; W=os.path.expanduser("~/hanwell-work/"); os.chdir(W); sys.path[:0]=[W+"clipsw"]; import mkcli
L=json.load(open(sys.argv[1])); FA,FB=[list(map(float,q.split(","))) for q in sys.argv[2:4]]; LAG=float(os.environ.get("LAG","1.5"))*1e-3; TB=float(os.environ.get("TBR","5e-3"))
s=open("clipsw/late8.py").read(); s=s[s.index("G=os.path"):s.index("if os.environ.get(\"MOM8\")")].split("CASES=[")[0].replace("PASSAGES={","PASSAGES={12:(2,2.95),"); exec(s); FS=48000; x=loop(12); w=len(x)
T="evn/src_eturn5"; exe="evn/cli_eturn5"
if not os.path.exists(exe):
    subprocess.run(["rm","-rf",T]); os.makedirs(T); [subprocess.run(["cp","-R",f"land10/{d}",T+"/"+d],check=True) for d in ("source","tools")]; p=T+"/source/dsp/Hanwell.h"; h=open(p).read()
    a="clipGz += kClipZ * (clipG - clipGz); clipGiz += kClipZ * (clipGi - clipGiz);"; assert h.count(a)==1
    h=h.replace(a,"""{ struct Row { double t, a, b, p; }; static const std::vector<Row> R = [] { std::vector<Row> r; if (const char* e = std::getenv("HWSEQ")) { FILE* f = std::fopen(e, "r"); Row q; while (f && std::fscanf(f, "%lf %lf %lf %lf", &q.t, &q.a, &q.b, &q.p) == 4) r.push_back(q); if (f) std::fclose(f); } if (r.empty()) { std::fprintf(stderr, "HWSEQ: nothing\\n"); std::exit(3); } return r; }();
          static size_t k = 0; static double n = 0; static double ga = 1, gb = 1, gp = 1; while (k < R.size() && n >= R[k].t * FSI) { ga = std::pow(10.0, R[k].a / 20); gb = std::pow(10.0, R[k].b / 20); gp = std::pow(10.0, R[k].p / 20); ++k; } n += 1; clipGz = clipG * ga; clipGiz = clipGi * gb; clipPostz = clipPost * gp; }"""); assert h.count("clipPostz += kClipZ * (clipPost - clipPostz);")==1; h=h.replace("clipPostz += kClipZ * (clipPost - clipPostz);",""); h=h.replace("#pragma once","#pragma once\n#include <cstdio>\n#include <cstdlib>\n#include <vector>",1); open(p,"w").write(h); mkcli.build(T,exe,inc="land9/extern/rootstock/include" if os.path.exists("land9/extern/rootstock/include") else None)
GN=float(os.environ.get("GAIN","9.6151")); TR_=os.environ.get("TREE","land13"); sys.path.insert(0,W+TR_+"/hw"); import design as DS,netlist as NL; DD=DS.D; HOLDK=os.environ.get("HOLD","").split(",")   # HOLD=D,E,F: these decks stay where they are (which deck makes the tick)
cs_=NL.clip_switch(1,GN); x_=cs_["x"]; HR=[None]+list(DD["HOLD_RB"]); RP=[None]+[r+DD["TR_CLIP"]/2 for r in DD["CLIP_RPD"]]; HP=[None]+list(DD["CLIP_HPT"])
if os.environ.get("POST"):   # a trial post and Gain following: {"pb":{pos:dB},"hpt":{pos:h},"rb":{pos:ohm}}
    J=json.loads(os.environ["POST"]); BGL=50.5e3/1050.5e3
    for q,v in J.get("pb",{}).items(): g_=BGL*10**(v/20); RP[int(q)]=1e6*g_/(1-g_)
    for q,v in J.get("hpt",{}).items(): HP[int(q)]=v
    for q,v in J.get("rb",{}).items(): HR[int(q)]=v
def hlw(rb): a=DD["HOLD_RM"]*x_+1e-9; a=a*DD["HOLD_RL"]/(a+DD["HOLD_RL"]); return 20*np.log10(1-a/(a+DD["HOLD_RM"]*(1-x_)+rb))
KPD=NL.net_law_db(DD["CLIP_NET_P"],x_)
def dekD(n,z): a,b=HR[n],HR[n+1]; return hlw((a,min(a,b),b)[z])            # sw.py's val: the bridged taps give the lower value
EF=os.environ.get("EMODE","min")   # how deck E stands with two taps joined: the shorted chain is the lower value
def dekE(n,z): a,b=RP[n],RP[n+1]; r=(a,min(a,b),b)[z]; return 20*np.log10(r/(1e6+r))
def dekF(n,z):
    a,b=HP[n],HP[n+1]; h=a if z==0 else b if z==2 else a/(a+1-b); return 20*np.log10(1+h*(10**(KPD/20)-1))
dr=np.array(L["dr"]); ho=-(dr-np.array(L["hb"])); K=1-10**(-3/20); r1=lambda v:np.sqrt(np.lib.stride_tricks.sliding_window_view(v**2,48).mean(1))
KN=f"gain={GN:g} clip=1 bass=8.3066 middle=6.4728 treble=7.6646 presence=7.1855 feedback=6.7852 sag=3.8737 master={float(os.environ.get('MASTER','4.3')):g} bright=1 cabmode=0 echo=0 reverb=0".split(); KX=dict(q.split("=") for q in os.environ.get("KNX","").split(",") if q); assert set(KX)<={q.split("=")[0] for q in KN},KX; KN=[f"{k}={KX.get(k,v)}" for k,v in (q.split("=") for q in KN)]; PDn=int(round(12.17e-3*FS)); ST=20.8333e-6/(12.17e-3/8)
D_=os.environ.get("TMPDIR","/tmp")+f"/eturn5_{os.getpid()}"; os.makedirs(D_,exist_ok=True)
def render(rows,nl):
    np.savetxt(D_+"/s.txt",rows,fmt="%.9f"); sf.write(D_+"/i.wav",(np.tile(x,nl)/1.6).astype("f4"),FS,subtype="FLOAT"); subprocess.run([W+exe,D_+"/i.wav",D_+"/o.wav",*KN],check=True,capture_output=True,env=dict(os.environ,HWSEQ=D_+"/s.txt",HW_THREADS="1")); y=sf.read(D_+"/o.wav")[0]; return y[:,0] if y.ndim>1 else y
STR_=int(os.environ.get("STR","1")); KS_=range(0,PDn,STR_)   # STR=2: every second instant only, for a first look; each value then stands for two
DECKS="ABDEF"; CASES=os.environ.get("CASES","Flast,Ffirst").split(",")   # eturn6: ANY one deck late or early against all the others (eturn5: A against B, D, E, F as one)
def turn(n,case,up):
    a,b=n-1,n; vA=[dr[a],dr[a]+FA[a]*(dr[b]-dr[a]),dr[b]]; vB=[ho[a],ho[a]+FB[a]*(ho[b]-ho[a]),ho[b]]; one=case[0]; late=set(one) if case.endswith("last") else set(DECKS)-set(one)
    s=[0,0]; S=[(0.,(0,0))]
    for t,g,z in ((0.,0,1),(LAG,1,1),(TB,0,2),(LAG+TB,1,2)): s[g]=z; S.append((t,tuple(s)))
    S=[q for i,q in enumerate(S) if i+1==len(S) or S[i+1][0]!=q[0] or i==0]
    if not up: S=[(t,tuple(2-q for q in z)) for t,z in S]
    D0=dekD(1,0); P0=dekE(1,0)+dekF(1,0)
    def row(z): g=lambda d:z[1] if d in late else z[0]; return (round(vA[g("A")]-dr[0],9),round(vB[g("B")]-ho[0]+dekD(n,g("D"))-D0,9),round(dekE(n,g("E"))+dekF(n,g("F"))-P0,9))
    return [(t,row(z)) for t,z in S]
MU=json.load(open("clipsw/eturn_lat.json"))["lat"] if os.path.exists("clipsw/eturn_lat.json") else 0
for n in map(int,sys.argv[4:]):
    for first in CASES:
        U,Dn=turn(n,first,1),turn(n,first,0); ks=list(dict.fromkeys(v for _,v in U+Dn)); rows=[]; t=0
        for v in ks: rows.append((t*w/FS,)+v); t+=12
        rows.append((t*w/FS,)+U[0][1]); t+=12; base=t*w/FS; AT=[]; t0=t   # (27 Dec) the first turn starts from its own position: until now it started from the last of the settled states, so instant 0 of every map 'up' was wrong
        for k in KS_:   # contact k samples before a loop's end; three loops a turn
            for S in (U,Dn):
                c=(t+3)*w-k; rows+=[(c/FS+7e-6+q,)+v for q,v in S[1:]]; AT.append(c); t+=6
        y=render(np.array(sorted(rows)),t+2); SS={v:y[(12*i+11)*w:(12*i+12)*w] for i,v in enumerate(ks)}
        for u,S in ((1,U),(0,Dn)):
            res=[]
            for j_,k in enumerate(KS_):
                c=AT[2*j_+(0 if u else 1)]; off=-k; o=[]
                for h in range(1,len(S)):
                    mv=[g_ for g_ in range(1,len(S)) if S[g_][1]!=S[g_-1][1]]   # (27 Dec) a contact at which no deck changes its value is none: it ends no window, and has no reading
                    if h not in mv: o.append(0.); continue
                    nx=[g_ for g_ in mv if g_>h]; q=int(round(S[h][0]*FS)); e=min(240,int(round((S[nx[0]][0]-S[h][0])*FS)) if nx else 240); A,B=SS[S[h-1][1]],SS[S[h][1]]; hi=A if np.std(A)>=np.std(B) else B; ph=lambda V,i0,i1:np.take(V,np.arange(off+q+i0,off+q+i1)%w)
                    if e<=52: o.append(0); continue
                    yy=y[c+q+MU:c+q+MU+e]; va,vb=ph(A,MU,MU+e),ph(B,MU,MU+e); r=yy-vb; r[:5]=np.maximum(yy[:5]-np.maximum(va,vb)[:5],0)+np.minimum(yy[:5]-np.minimum(va,vb)[:5],0); o.append(r1(r).max()/r1(K*ph(hi,MU+2,MU+e)).max())
                res.append(o)
            R=np.repeat(np.array(res),STR_,0)[:PDn]; m=R.max(1); i=[k for k in range(1,PDn-1) if m[k]>=m[k-1] and m[k]>m[k+1]]; keep=[]
            for k in sorted(i,key=lambda k:-m[k]):
                if all(abs(k-q)>4 for q in keep): keep.append(k)
            print(f"{n}-{n+1} {first} {'up' if u else 'down'}: "+" ".join(f"{k*ST:.2f}:{m[k]:.2f}/{int(R[k].argmax())+1}" for k in keep[:8])+f"   above .8 of the highest: {100*(m>.8*m.max()).mean():.1f} % of the period; round 4.5: "+" ".join(f"{m[int(round(4.5/ST))+k]:.2f}" for k in range(-6,7)),flush=True); np.save(f"clipsw/eturn_{n}_{first}_{u}{os.environ.get(chr(84)+chr(65)+chr(71),str())}.npy",R)
