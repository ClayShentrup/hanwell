"""ONE ladder for the closed list (27 Dec): every map of land21 by deck and part of the step -> reading per dB; then drive positions 2..10, shares of A and B so that the highest expected reading of all pairs is as small as it can be.  The hold follows the drive on today's curve (hb over dr).  Position 1 and the last stand.
fitL.py [out.json]    RAT = what the netlist reads over the engine (A, B)"""
import sys,os,re,glob,json,numpy as np; from scipy.optimize import linprog; from scipy.interpolate import PchipInterpolator as PC; os.chdir(os.path.expanduser("~/hanwell-work"))
L=json.load(open("clipsw/f12Z5.json")); dr=np.array(L["dr"]); hb=np.array(L["hb"]); H=dr-hb; FA=np.array([.564,.607,.614,.598,.630,.648,.641,.645,.686,.974]); FB=np.array([.495,.488,.485,.479,.473,.493,.490,.495,.491,.328]); RA,RB=map(float,os.environ.get("RAT","1.02,1.03").split(","))
TAGS=os.environ.get("TAGS","MZSQPR"); R={}   # (deck, pair, part) -> list of (reading, where)
NET=json.load(open("clipsw/netrows.json")) if os.path.exists("clipsw/netrows.json") else {}   # pair+deck -> the netlist's own ratio at that pair's top
HELD=("3.5","5.5","8.5")
for p in glob.glob("clipsw/eturn_*.npy"):
    m=re.match(rf"clipsw/eturn_(\d+)_([AB])(last|first)_([01])([{TAGS}])([\d.]+)\.npy",p)
    if not m or m[6] in HELD: continue
    n,X,w,u,t,g=m.groups(); n=int(n); v=np.load(p).max(0); Y="B" if X=="A" else "A"
    for h in range(4):
        d=X if (h in (0,2))==(w=="first") else Y; make=h<2; part=0 if make==(u=="1") else 1
        R.setdefault((d,n,part),[]).append((float(v[h]),f"{'M10' if t in 'MZ' else 'M4.3'} G{float(g):g} {X}{w} {'up' if u=='1' else 'dn'} c{h+1}"))
K={k:max(v) for k,v in R.items()}; sA,sB=np.diff(dr),np.diff(H)
kd=lambda d,n,q:K[d,n,q][0]*(NET.get(f"{n}{d}",RA if d=="A" else RB))/((sA if d=="A" else sB)[n-1]*((FA if d=="A" else FB)[n-1] if q==0 else 1-(FA if d=="A" else FB)[n-1]))
kA=np.array([1/(1/kd("A",n,0)+1/kd("A",n,1)) for n in range(1,11)]); kB=np.array([1/(1/kd("B",n,0)+1/kd("B",n,1)) for n in range(1,11)]); fa=np.array([kd("A",n,1)/(kd("A",n,0)+kd("A",n,1)) for n in range(1,11)]); fb=np.array([kd("B",n,1)/(kd("B",n,0)+kd("B",n,1)) for n in range(1,11)])
print("pair: now A larger/smaller, B make-up/break-up part (expected netlist) | with the best split A, B | best shares A, B")
for i in range(10): n=i+1; q=lambda d,j:kd(d,n,j)*((sA if d=="A" else sB)[i]*((FA if d=="A" else FB)[i] if j==0 else 1-(FA if d=="A" else FB)[i])); print(f"{n}-{n+1}: A {q('A',0):.3f}/{q('A',1):.3f} B {q('B',0):.3f}/{q('B',1):.3f} | {kA[i]*sA[i]:.3f} {kB[i]*sB[i]:.3f} | {fa[i]:.3f} {fb[i]:.3f}   A top: {K['A',n,0][1]}; B top: {max(K['B',n,0],K['B',n,1])[1]}")
cv=PC(dr,hb); x=dr.copy()
for it in range(60):   # sB as a function of the drive steps, taken as straight around x
    sl=cv(x,1); A=[];b=[]
    for i in range(10):
        for d,k in (("A",kA[i]),("B",kB[i])):
            r=np.zeros(12); c0=0.
            if d=="A": r[i+1]+=k; r[i]-=k
            else: r[i+1]+=k*(1-sl[i+1]); r[i]-=k*(1-sl[i]); c0=k*((-cv(x[i+1])+sl[i+1]*x[i+1])-(-cv(x[i])+sl[i]*x[i]))
            r[11]=-1; A.append(r); b.append(-c0)
    c=np.zeros(12); c[11]=1; s=linprog(c,A_ub=A,b_ub=b,bounds=[(dr[0],)*2]+[(None,None)]*9+[(dr[10],)*2]+[(0,None)]); y=s.x[:11]
    if abs(y-x).max()<1e-4: break
    x=x+.5*(y-x)
HB=cv(x); print("even spread reaches",round(s.x[11],4)); print("drive",x.round(3),"was",dr); print("moves",(x-dr).round(3)); print("hb",HB.round(4)); nA,nB=np.diff(x),np.diff(x-HB); print("steps A",nA.round(3),"B",nB.round(3)); print("expected A",(kA*nA).round(3),"B",(kB*nB).round(3)); print("shares A",fa.round(3),"B",fb.round(3))
if len(sys.argv)>1: json.dump(dict(L,dr=[float(v) for v in x.round(3)],hb=[float(v) for v in HB.round(4)],fa=list(fa),fb=list(fb)),open(sys.argv[1],"w"))
