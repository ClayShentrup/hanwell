"""Deck A's string for given contacts: rest gains exact, share of every step while two contacts are joined.  strA.py "rc1 .. rc11" [RA] [T]   or: strA.py solve f1,..,f10 [RA] [T]: the contacts (E24) for these shares.  LAD = ladder"""
import sys,os,json; sys.path.insert(0,os.path.expanduser("~/hanwell-work/land21/hw")); import design as d,numpy as np
from scipy.optimize import brentq
LA=json.load(open(os.environ.get("LAD","clipsw/f12Z5.json"))); DR=10**(np.array(LA["dr"])/20); D=d.D; RC,RB,RF=D["CLIP_TRSER"]+d.ntc_r(25.0),D["CLIP_TRB"],D["CLIP_RFD"]
E192=np.array([round(10**(i/192),2) for i in range(192)]); E192[185]=9.20; E24=np.array([1,1.1,1.2,1.3,1.5,1.6,1.8,2,2.2,2.4,2.7,3,3.3,3.6,3.9,4.3,4.7,5.1,5.6,6.2,6.8,7.5,8.2,9.1])
def near(v,S): c=np.concatenate([S*10**np.floor(np.log10(v))*k for k in (.1,1,10)]); return float(c[np.argmin(abs(np.log(c/v)))])
KG=None
def gain(taps,rc,on,RA):   # taps: resistance from each tap to ground, position 1..11, T = string's sum; on = joined positions
    T=taps[-1]; r=taps[:-1]; o=sorted(on,key=lambda p:-r[p]); n=len(o)   # nodes: taps (from the top), wiper
    A=np.zeros((n+1,n+1)); b=np.zeros(n+1); up=T
    for i,p in enumerate(o):
        g=1/(up-r[p]); A[i,i]+=g
        if i: A[i-1,i-1]+=g; A[i,i-1]-=g; A[i-1,i]-=g
        else: b[0]+=g
        up=r[p]; c=1/rc[p]; A[i,i]+=c; A[n,n]+=c; A[i,n]-=c; A[n,i]-=c
    A[n-1,n-1]+=1/up; m=1/(1/RC+1/RB); A[n,n]+=1/(RA+m); w=np.linalg.solve(A,b)[n]; return w/(RA+m)*m/RB*RF
def taps(rc,RA,T): return np.r_[[brentq(lambda x:gain(np.array([x]*11+[T]),rc,[p],RA)/G0-DR[p],1,T-.01) for p in range(11)],T]
def grade(tp,rc,RA):
    g=np.array([gain(tp,rc,[p],RA) for p in range(11)])/G0; b=np.array([gain(tp,rc,[p,p+1],RA) for p in range(10)])/G0; return np.log(b/g[:-1])/np.log(g[1:]/g[:-1]),20*np.log10(g/DR)
def tp_(L): L=np.asarray(L,float); s=np.cumsum(L[::-1])[::-1]; return np.r_[s[1:][::-1],s[0]]   # string from the top down -> taps of positions 1..11, total
G0=1.; L0=np.array(d.CLIP_STR_A,float); rc0=np.array(d.CLIP_RCA,float); t0=tp_(L0); G0=float(np.exp(np.mean(np.log([gain(t0,rc0,[p],d.CLIP_TRA1)/DR[p] for p in range(11)]))))
def string(rc,RA,T,fine=True):
    t=taps(rc,RA,T); x=np.r_[T-t[10],-np.diff(t[:11])[::-1] if False else np.diff(t[:11])[::-1],t[0]]
    if not (x>0).all(): return None
    L=np.array([near(v,E192) for v in x]); e=lambda L:abs(grade(tp_(L),rc,RA)[1]).max(); v=e(L); go=fine
    while go:
        go=False
        for i in range(12):
            for k in (10**(1/192),10**(-1/192)):
                q=L.copy(); q[i]=near(q[i]*k,E192); z=e(q)
                if z<v-1e-6: L,v,go=q,z,True
    return v,L
if __name__=="__main__":
    a=sys.argv[1:]; print("now: shares",grade(t0,rc0,2100.)[0].round(3),"dB",grade(t0,rc0,2100.)[1].round(3),"T",L0.sum())
    if a and a[0]=="solve":
        F=np.array(list(map(float,a[1].split(",")))); RA=float(a[2]) if len(a)>2 else 2100.; T=float(a[3]) if len(a)>3 else L0.sum(); from scipy.optimize import least_squares
        def res(x): rc=np.exp(x); t=taps(rc,RA,T); return np.r_[(grade(t,rc,RA)[0]-F)*10,.01*(x-np.log(rc0))]
        s=least_squares(res,np.log(rc0),bounds=(np.log(float(os.environ.get("CMIN","20"))),np.log(3000))); rc=np.array([near(v,E24) for v in np.exp(s.x)]); print("raw",np.exp(s.x).round(0))
    else: rc=np.array(list(map(float,a[0].split()))); RA=float(a[1]) if len(a)>1 else 2100.; T=float(a[2]) if len(a)>2 else L0.sum()
    z=string(rc,RA,T); print("contacts "+" ".join(f"{v:g}" for v in rc)+f" RA {RA:g}: "+("no string" if z is None else f"worst {z[0]:.4f} dB; string "+" ".join(f"{v:g}" for v in z[1])+f" = {z[1].sum():.0f}; shares "+" ".join(f"{v:.3f}" for v in grade(tp_(z[1]),rc,RA)[0])))
