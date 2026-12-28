"""THE TICK'S PEAK (27 Dec): the engine has read every instant of the period (eturn.py, clipsw/eturn_PAIR_FIRST_UP.npy); every one of its peaks within 15 % of the pair's highest, of every contact, is read in the netlist itself:
seven instants 20.8 us apart round it, further while the highest stands at an edge. The highest is the reading that counts.   peak2.py pair..  (env TREE, FULLOP=1, REL=.85; ONLY=caseUPmove e.g. Alast13)"""
import sys,os,json,subprocess,numpy as np; W=os.path.expanduser("~/hanwell-work/"); os.chdir(W); T=os.environ.get("TREE","land12"); ST=20.8333e-6/(12.17e-3/8); REL=float(os.environ.get("REL",".85")); OFS=2; LGT=' lag '+os.environ['LG']+' ms' if 'LG' in os.environ else ''
def run(n,case,up,ms):
    r=subprocess.run(["venv/bin/python","clipsw/screen_v5.py",T,os.environ.get("GAIN","9.6151"),"12",str(n)],env=dict(os.environ,WHOLE="1",OUT="spk",FIX="CINT,CJJ",PREV="5e-4",LAG=os.environ.get("LG","1.5"),MV="1",ALLM="1",CASES=case+os.environ.get("LG","1.5"),UPS=str(up),MOM=",".join(f"{m:.5f}" for m in ms)),capture_output=True,text=True); a=[l for l in r.stdout.splitlines() if l.startswith("ALLM ")]
    assert a,(r.stdout[-400:],r.stderr[-600:]); return [tuple(q) for q in json.loads(a[0][5:])["rows"]]
for n in map(int,sys.argv[1:]):
    import glob,re; TG=os.environ["MT"]; E={(m.group(1),int(m.group(2))):np.load(p) for p in sorted(glob.glob(f"clipsw/eturn_{n}_*{TG}.npy")) for m in [re.match(rf".*eturn_{n}_([A-F][a-z]+)_([01]){re.escape(TG)}.npy",p)] if m}; top=max(v.max() for v in E.values()); W_=(0,); cnt=0
    for (f,u),R in E.items():
        case=f; C=[]
        for h in range(R.shape[1]):
            v=R[:,h]; N=len(v); i=[k for k in range(N) if v[k]>=v[k-1] and v[k]>v[(k+1)%N] and v[k]>=REL*top]; keep=[]
            for k in sorted(i,key=lambda k:-v[k]):
                if all(min(abs(k-q),N-abs(k-q))>6 for q in keep): keep.append(k)
            C+=[(h+1,k,float(v[k])) for k in keep]
        if os.environ.get("ONLY"): C=[q for q in C if f"{case}{u}{q[0]}" in os.environ["ONLY"].split(",")]
        if not C: continue
        G={(h,k):{} for h,k,_ in C}; want=[(h,k,d) for h,k,_ in C for d in range(-3,4)]
        while want:
            ms=sorted({k+OFS+d for h,k,d in want}); rows=run(n,case,u,[m*ST for m in ms]); V={}
            LG_=float(os.environ.get('LG','1.5')); CT=(0.,LG_,5.,5.+LG_)   # (27 Dec) the contact by its TIME: a contact at which no deck changes its value is no move in the netlist, and its move numbers then ran one behind (E late, 10-11)
            for q in rows: V[min(range(4),key=lambda i:abs(CT[i]-q[5]))+1,round(q[3]/ST)]=q[4]
            seen_={a for a,_ in V}
            for h,k,d in want: G[h,k][d]=V.get((h,k+OFS+d),0.) if h in seen_ else -1.
            want=[]
            for (h,k),g in G.items():
                b=max(g,key=g.get)
                if b in (min(g),max(g)) and len(g)<16: want+=[(h,k,b+e) for e in (-2,-1,1,2) if b+e not in g]
        for h,k,ev in C:
            if max(G[h,k].values())<0: print(f"  {n}-{n+1} {case} {'up' if u else 'down'} contact {h}: no deck changes there, no contact in the circuit",flush=True); continue
            g=G[h,k]; b=max(g,key=g.get); assert ev<.4 or g[b]>=.6*ev,f"NO MATCH {n}-{n+1} {case} {'up' if u else 'down'} contact {h}: the engine has {ev:.2f} there, the netlist {g[b]:.2f}: not the same contact, no result"; cnt+=1; W_=max(W_,(g[b],case,"up" if u else "down",h,(k+OFS+b)*ST)); print(f"  {n}-{n+1} {case} {'up' if u else 'down'} contact {h} at {(k+OFS+b)*ST:.2f}: netlist {g[b]:.3f} (engine {ev:.2f}): "+" ".join(f"{d:+d}:{g[d]:.2f}" for d in sorted(g)),flush=True)
    if W_[0]: print(f"PEAK2 {T}{LGT} pair {n}-{n+1}{' FULL op-amps' if os.environ.get('FULLOP') else ''}: {W_[0]:.3f} {'FAIL' if W_[0]>.95 else 'pass, over .87' if W_[0]>=.87 else 'pass'} ({W_[1]}, {W_[2]}, contact {W_[3]}, at {W_[4]:.2f}); {cnt} peaks of the engine's 584 instants read",flush=True)
print("peak2 done")
