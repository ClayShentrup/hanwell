"""Every single-deck map of one pair and tag: highest per contact, expected = x 1.07 + .007, limit .943 (27 Dec).  tabT.py TAG PAIR.."""
import sys,glob,re,numpy as np,os
T=sys.argv[1]; os.chdir(os.path.expanduser("~/hanwell-work/clipsw"))
for n in sys.argv[2:]:
    for g in ("0","1","2","3","6","9.6151","10"):
        r=[]
        for f in glob.glob(f"eturn_{n}_*{T}{g}.npy"):
            m=re.match(rf"eturn_{n}_([A-F](?:last|first))_([01]){T}{g}\.npy",f)
            if m: r+=[(v,m[1],"up" if m[2]=="1" else "down",c+1) for c,v in enumerate(np.load(f).max(0))]
        if r:
            r.sort(reverse=True); print(f"{n}-{int(n)+1} gain {g} {T}: decks {''.join(sorted({q[1][0] for q in r}))} "+("OVER " if r[0][0]*1.07+.007>.943 else "ok   ")+"  ".join(f"{q[0]*1.07+.007:.3f} {q[1]} {q[2]} c{q[3]}" for q in r[:4]))
