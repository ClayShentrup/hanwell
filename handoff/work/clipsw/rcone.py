import sys; src=open("clipsw/rcgrade.py").read(); a=sys.argv[1:]; sys.argv=["x","1000","0,0,0,0,0,0,0,0,0,0","820"]; exec(src[:src.index("s=least_squares")]); T=1e3
for t in a:
    rc=np.array(list(map(float,t.split()))); best=None
    for Ro in sorted({near(Rof(rc)*k,E192) for k in (.98,.985,.99,.995,1,1.005,1.01)}):
        x=taps(rc,Ro,T)
        if not (x>0).all(): continue
        L=np.array([near(v,E192) for v in x]); e=lambda L:abs(frac(L,rc,Ro)[1]).max(); v=e(L); go=True
        while go:
            go=False
            for i in range(12):
                for k in (10**(1/192),10**(-1/192)):
                    q=L.copy(); q[i]=near(q[i]*k,E192); z=e(q)
                    if z<v-1e-6: L,v,go=q,z,True
        if best is None or v<best[0]: best=(v,Ro,L)
    v,Ro,L=best; print(f"{v:.4f} Ro {Ro:g} rc {t} string "+" ".join(f"{x:g}" for x in L)+" bridge "+" ".join(f"{x:.3f}" for x in frac(L,rc,Ro)[0]))
