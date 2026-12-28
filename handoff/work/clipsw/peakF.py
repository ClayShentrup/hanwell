"""FULL OP-AMPS AT THE PEAK ONLY: seven instants 20.8 us apart round the highest reading of a peak4 log (light op-amps).  TREE=.. peakF.py LOG GAIN PAIR ..(threes)"""
import sys,os,re,json,subprocess; W=os.path.expanduser("~/hanwell-work/"); os.chdir(W); T=os.environ["TREE"]; ST=20.8333e-6/(12.17e-3/8); a=sys.argv[1:]
for log,g,n in zip(a[::3],a[1::3],a[2::3]):
    m=[l for l in open(log) if "PEAK2" in l and f"pair {n}-" in l][-1]; v,c,u,h,t=re.search(r": ([\d.]+) .*\((\w+), (\w+), contact (\d), at ([\d.]+)\)",m).groups(); h=int(h); k=round(float(t)/ST); ms=[(k+d)*ST for d in range(-3,4)]
    r=subprocess.run(["venv/bin/python","clipsw/screen_v5.py",T,g,"12",n],env=dict(os.environ,FULLOP="1",WHOLE="1",OUT="spk",FIX="CINT,CJJ",PREV="5e-4",LAG="1.5",MV="1",ALLM="1",CASES=c+"1.5",UPS="1" if u=="up" else "0",MOM=",".join(f"{q:.5f}" for q in ms)),capture_output=True,text=True); q=[l for l in r.stdout.splitlines() if l.startswith("ALLM ")]
    if not q: print(f"FULL {n} gain {g}: no result "+r.stderr[-300:].replace("\n"," "),flush=True); continue
    R={round(x[3]/ST)-k:x[4] for x in map(tuple,json.loads(q[0][5:])["rows"]) if min(range(4),key=lambda i:abs((0,1.5,5,6.5)[i]-x[5]))+1==h}; b=max(R,key=R.get)
    print(f"FULL op-amps {T} pair {n}-{int(n)+1} gain {g} {c} {u} contact {h}: {R[b]:.3f} (light {v}) "+" ".join(f"{d:+d}:{R[d]:.3f}" for d in sorted(R))+(" EDGE" if b in (-3,3) else "")+(" OVER .943" if R[b]>.943 else ""),flush=True)
print("peakF done")
