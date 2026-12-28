import json,numpy as np; from scipy.optimize import least_squares; import itertools
R=json.load(open("clipsw/pot20.json")); par=lambda a,b:a*b/(a+b); K=81.; pl=lambda x,e=1.:(K**x-1)/(K-1)*(1+(e-1)*min(1,4*(1-x))); X=(0.,.25,.5,.75,1.)
def law(A=1e3,L=2.2e3,P=11.5e3,LP=1e12,e=1.,x=X): return np.array([par(par(A*min(max(v,.0005),.999)+1e-6,LP)+L*pl(v,e),P)+5 for v in x])
V={"":{}, "R_MIDA=1.2":dict(A=1.2e3),"R_MIDA=.8":dict(A=800.),"R_MIDL=1.2":dict(L=2640.),"R_MIDL=.8":dict(L=1760.),"LW_M=1.03":dict(e=1.03),"LW_M=.97":dict(e=.97)}
CX=list(R["middle|"]); M={}
for cn in CX:
    D=[(law(**v),np.array(R["middle|"+k][cn])) for k,v in V.items()]
    f=lambda p:np.concatenate([np.diff(p[0]*np.log1p(r/p[1])+p[2]*r/1e3)-q for r,q in D]); s=least_squares(f,[2,500,0.]); M[cn]=s.x; print(cn,s.x.round(3),"worst fit",abs(s.fun).max().round(3))
F=lambda p,r:p[0]*np.log1p(r/p[1])+p[2]*r/1e3
def judge(**k):
    w=[9,9,0,0]
    for cn in CX:
        p=M[cn]; q=np.diff(F(p,law(**k))); d=[]
        for a in ("A","L"): d.append([np.diff(F(p,law(**{**k,a:k.get(a,dict(A=1e3,L=2.2e3)[a])*g}))) for g in (1.2,.8)])
        d.append([np.diff(F(p,law(**{**k,"e":g}))) for g in (1.03,.97)]); cq=[np.array(R["middle|C_TM="+c][cn])-np.array(R["middle|"][cn]) for c in ("1.05",".95")]; d.append([q+z for z in cq])
        dn=np.sqrt(sum(np.maximum(0,np.maximum(*[q-z for z in v]))**2 for v in d)); h=lambda z:(z[0]+z[1])/z.sum(); hu=np.sqrt(sum(max(0,*[(h(z)-h(q))*np.sign(h(q)-.5) for z in v])**2 for v in d)); w=[min(w[0],q.min()),min(w[1],(q-dn).min()),max(w[2],max(h(q),1-h(q))),max(w[3],max(h(q),1-h(q))+hu)]
    return w
fm=lambda w:f"nominal least {w[0]:.2f} dB, ends least {w[1]:.2f}, half {100*w[2]:.1f} / {100*w[3]:.1f} %"
print("now",fm(judge())); 
def par_for(A,L,LP,tot=2503.): s=par(A,LP)+L; return 1/(1/(tot-5)-1/s) if s>tot-5 else 1e12
for A,L in itertools.product((470.,1e3,2.2e3),(1e3,2.2e3,4.7e3)):
    for LP in (1e12,2e3,3e3,4e3,5e3,6e3,1e4):
        P=par_for(A,L,LP); 
        if P==1e12 and par(A,LP)+L<2450: continue
        w=judge(A=A,L=L,P=P,LP=LP)
        if w[1]>.95 and w[3]<.70: print(f"lin {A:g} log {L:g} across lin {LP:g} across both {P:.0f}:",fm(w),"R at quarters",law(A,L,P,LP).round(0))
