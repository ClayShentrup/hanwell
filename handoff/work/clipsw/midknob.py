"""Middle's new law (27 Dec): the same resistance on the new pot network. midknob.py K.. prints; `convert FILE..` rewrites middle values once per file (a file already done is refused by clipsw/midknob.done)"""
import sys,os,re; from scipy.optimize import brentq
par=lambda a,b:a*b/(a+b); pl=lambda x:(81**x-1)/80
def old(k): x=min(max(k/10,.0005),.999); return par(1e3*x+2.2e3*pl(x),11.5e3)
def new(k): x=min(max(k/10,.0005),.999); return par(par(1e3*x,3.01e3)+2.2e3*pl(x),16.2e3)
def cv(k): return 0. if k<=.005 else 10. if old(k)>=new(10) else brentq(lambda z:new(z)-old(k),.001,10)
if __name__=="__main__":
    if sys.argv[1]!="convert":
        for k in map(float,sys.argv[1:]): print(f"{k:g} -> {cv(k):.4f}")
        sys.exit()
    done=os.path.expanduser("~/hanwell-work/clipsw/midknob.done"); D=set(open(done).read().split("\n")) if os.path.exists(done) else set()
    for p in map(os.path.abspath,sys.argv[2:]):
        if p in D: print("already done",p); continue
        s=open(p).read(); n=[0]
        def f(m): n[0]+=1; k=float(m[2]); d=len(m[2].split(".")[1]) if "." in m[2] else 0; v=cv(k); print(f"  {os.path.basename(p)} {m[2]} -> {v:.{max(d,2)}f}"); return m[1]+f"{v:.{max(d,2)}f}"
        s2=re.sub(r'(\{?"middle", |\bmiddle = |"middle": |\bmiddle=)(\d+(?:\.\d+)?)(?![\d.])',f,s); open(p,"w").write(s2); open(done,"a").write(p+"\n"); print(p,n[0],"values")
