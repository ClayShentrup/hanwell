"""Deck B with its own resistor per contact: string T, contacts r_1..r_11, one series Ro: rest gains exact, the bridged state at the wanted share F of every step."""
import sys; sys.path.insert(0,"land21/hw"); import design as d,numpy as np
from scipy.optimize import least_squares
L_=__import__('json').load(open(__import__('os').environ['LAD'])) if 'LAD' in __import__('os').environ else None; R=np.array(d.D["CLIP_RHIN"][-11:],float) if L_ is None else 1e4*10**((np.array(L_['dr'])-np.array(L_['hb']))/20); FT=np.array([float(x) for x in sys.argv[2].split(",")]) if len(sys.argv)>2 else np.full(10,.47); T=float(sys.argv[1]) if len(sys.argv)>1 else 2e3; RMAX=float(sys.argv[3]) if len(sys.argv)>3 else 470.
E192=np.array([round(10**(i/192),2) for i in range(192)]); E192[185]=9.20; E24=np.array([1,1.1,1.2,1.3,1.5,1.6,1.8,2,2.2,2.4,2.7,3,3.3,3.6,3.9,4.3,4.7,5.1,5.6,6.2,6.8,7.5,8.2,9.1])
def near(v,S): c=np.concatenate([S*10**np.floor(np.log10(v))*k for k in (.1,1,10)]); return float(c[np.argmin(abs(np.log(c/v)))])
def G(L,rc,Ro,on):
    n=11; Y=np.zeros((n+1,n+1)); b=np.zeros(n+1)
    for i,r in enumerate(L):
        for q in (i-1,i):
            if 0<=q<n: Y[q,q]+=1/r
        if i==0: b[0]+=1/r
        elif i<n: Y[i-1,i]-=1/r; Y[i,i-1]-=1/r
    for q in on: Y[q,q]+=1/rc[q]; Y[n,n]+=1/rc[q]; Y[q,n]-=1/rc[q]; Y[n,q]-=1/rc[q]
    Y[n,n]+=1/Ro; return np.linalg.solve(Y,b)[n]/Ro
def taps(rc,Ro,T):   # exact taps for these contacts
    o=[]
    for q,c in zip(R,rc): x=np.roots([T,(q-T),-(Ro+c)]).max(); o.append(x)
    r=np.array(o); return np.r_[1-r[0],-np.diff(r),r[-1]]*T
def frac(L,rc,Ro): g=np.array([G(L,rc,Ro,[i]) for i in range(11)]); b=np.array([G(L,rc,Ro,[i,i+1]) for i in range(10)]); return np.log(b/g[:-1])/np.log(g[1:]/g[:-1]),20*np.log10(g*R)
def Rof(rc): return .985*R[0]-rc[0]-.0147*T   # leaves a small top resistor
def res(x): rc=np.exp(x); L=taps(rc,Rof(rc),T); return np.r_[(frac(L,rc,Rof(rc))[0]-FT)*10,.02*(x-np.log(200))] if (L>0).all() else np.full(21,50.)
s=least_squares(res,np.log(np.geomspace(300,150,11)),bounds=(np.log(40),np.log(RMAX))); rc=np.array([near(v,E24) for v in np.exp(s.x)]); Ro=near(Rof(rc),E192); L=np.array([near(v,E192) for v in taps(rc,Ro,T)]); e=lambda L:abs(frac(L,rc,Ro)[1]).max(); b=e(L); go=True
while go:
    go=False
    for i in range(12):
        for k in (10**(1/192),10**(-1/192)):
            q=L.copy(); q[i]=near(q[i]*k,E192); v=e(q)
            if v<b-1e-6: L,b,go=q,v,True
f,_=frac(L,rc,Ro); print(f"T {T:g}: worst {b:.4f} dB; Ro {Ro:g}; contacts "+" ".join(f"{v:g}" for v in rc)+"; string "+" ".join(f"{v:g}" for v in L)+f" = {L.sum():.0f}; bridge at "+" ".join(f"{v:.3f}" for v in f))
