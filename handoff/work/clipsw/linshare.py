"""LINEAR AMP, ONE DECK ALONE: level change at each contact (all decks late or early in turn, up and down) as a share of the 3.0 dB step.  linshare.py LADDER FA FB  (env TREE)"""
import sys,os; W=os.path.expanduser("~/hanwell-work/"); A=sys.argv[1:4]; src=open(W+"clipsw/eturn6.py").read(); cut=src.index("MU=json.load"); out={}
for G in (0,1,2,3.5,5,7.5,9.6151,10):
    os.environ["GAIN"]=str(G); sys.argv=["x",*A]; g={}; exec(src[:cut],g)
    for n in range(1,11):
        w=(0,)
        for d in "ABDEF":
            for c in ("last","first"):
                for u in (1,0):
                    S=g["turn"](n,d+c,u); v=[sum(q[1]) for q in S]
                    for h in range(1,len(v)): D=v[h]-v[h-1]; w=max(w,((1-10**(-abs(D)/20))/(1-10**(-3/20)),D,d+c,"up" if u else "down",round(S[h][0]*1e3,1)))
        out[n,G]=w
Gs=sorted({k[1] for k in out}); print("share of the 3 dB step, highest contact, by Gain "+" ".join(f"{G:g}" for G in Gs))
for n in range(1,11): w=max(out[n,G] for G in Gs); print(f"{n}-{n+1}: "+" ".join(f"{out[n,G][0]:.2f}" for G in Gs)+f"   highest {w[0]:.3f}: {w[1]:+.2f} dB, {w[2]} {w[3]} at {w[4]} ms")
