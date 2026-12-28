"""THE FOUR DOUBLED LEADS FROM THE CLIP SWITCH'S BOARD, IN THE CIRCUIT: each lead a pair of 40 milliohm wires (20 together); one of the pair open (must change nothing), and both open (what a single lead would do). Whole amp, small signal 80 Hz to 8 kHz, every position.   openlead.py TREE GAIN.."""
import sys,os,re,json,subprocess,numpy as np
LEADS=dict(nodeJ=[("RHJ",1)],straight=[("RPT",1)],divider=[("RB3P",1)],ground=[("RCFL",2),("RCF2L",2),("RHJ",2),("RTRC",2)])
if sys.argv[1]=="one":
    T,g,n=sys.argv[2],float(sys.argv[3]),int(sys.argv[4]); sys.path.insert(0,os.path.expanduser(f"~/hanwell-work/{T}/hw")); import netlist as N; k=dict(N.DEFAULTS,gain=g,bass=8.3066,middle=6.4728,treble=7.6646,presence=7.1855,feedback=6.7852,sag=3.8737,master=4.3,bright=1,jubilee=n); o={}
    c0=N.cir(k,"DC 0 AC 1",".ac dec 3 80 8k",["vr(spk)","vi(spk)"],save=["v(spk)"]); c1=N.cir(k,"DC 0",".tran 50u 30m 0 50u",["v(spk)"],save=["v(spk)"])
    def put(c,w,r):
        for l,ps in LEADS.items():
            node=None
            for nm,i in ps:
                m=re.search(rf"(?m)^{nm} (\S+) (\S+) (\S+)$",c); assert m,nm; a=[m[1],m[2]]; assert node in (None,a[i-1]),(l,nm,a); node=a[i-1]; a[i-1]="ld"+l; c=c.replace(m[0],f"{nm} {a[0]} {a[1]} {m[3]}",1)
            c=c.replace("\n.control",f"\nRLD{l} {node} ld{l} {r if l==w else .02!r}\n.control",1)
        return c
    for w,r in [("",0)]+[(l,r) for l in LEADS for r in (.04,1e9)]:
        try:
            z=N.run(put(c0,w,r),settle=False,timeout=600); t=N.run(put(c1,w,r),settle=False,timeout=600); o[f"{w}:{r:g}"]=[(20*np.log10(abs(z[:,1]+1j*z[:,3]))).tolist(),float(t[-1,1])]
        except Exception as e: o[f"{w}:{r:g}"]=str(e)[:120]
    print("Z "+json.dumps(o)); sys.exit()
T=sys.argv[1]; W={}
for g in sys.argv[2:]:
    for n in range(1,12):
        r=subprocess.run([sys.executable,__file__,"one",T,g,str(n)],capture_output=True,text=True); l=[x for x in r.stdout.split("\n") if x.startswith("Z ")]; assert l,r.stderr[-900:]; o=json.loads(l[0][2:]); h=o[":0"]
        for k,v in o.items():
            if k==":0": continue
            d=(99.,0.) if isinstance(v,str) else (max(np.array(v[0])-np.array(h[0]),key=abs),v[1]-h[1]); x=W.setdefault(k,[0,"",0,""])
            if abs(d[0])>=abs(x[0]): x[:2]=[float(d[0]),f"position {n}, Gain {g}"]
            if abs(d[1])>=abs(x[2]): x[2:]=[float(d[1]),f"position {n}, Gain {g}"]
            if isinstance(v,str): print(n,g,k,v)
for k,v in W.items(): l,r=k.split(":"); print(f"LEAD {l} {'one of the pair open' if float(r)<1 else 'both open'}: {v[0]:+.4f} dB at most ({v[1]}), speaker's rest {1e3*v[2]:+.3f} mV ({v[3]})")
print(f"SUMMARY doubled leads {T}: {sum(abs(v[0])>.01 or abs(v[2])>1e-4 for k,v in W.items() if float(k.split(':')[1])<1)} of 4 FAIL (one of the pair open changes more than .01 dB or .1 mV)")
