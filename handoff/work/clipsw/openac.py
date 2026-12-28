"""LOST CONTACT OR WIRE AT THE CLIP SWITCH, IN THE CIRCUIT (COMMON: lost contact covers wires; openwire.py is the same on paper): each deck's tap wire or common open, one at a time, every position; whole amp, small signal, 80 Hz to 8 kHz against the healthy
amp, and the resting voltages (speaker, the drive's, the hold's and the post's outputs). Limits: at most .8 dB louder, no DC, no op-amp output off its rest.   openac.py TREE GAIN..   [POS=1,2,..]   resumable: clipsw/openac_TREE.json"""
import sys,os,re,json,subprocess,numpy as np
OPEN=dict(A=("RCFC","1e9"),B=("RCF2C","1e9"),D=("RHJ",None),E=("RB3P",None),F=("RVPB","1e10"))
if sys.argv[1]=="one":
    T,g,n=sys.argv[2],float(sys.argv[3]),int(sys.argv[4]); sys.path.insert(0,os.path.expanduser(f"~/hanwell-work/{T}/hw")); import netlist as N, design as DS; k=dict(N.DEFAULTS,gain=g,bass=8.3066,middle=6.4728,treble=7.6646,presence=7.1855,feedback=6.7852,sag=3.8737,master=4.3,bright=1,jubilee=n); o={}
    far=dict(D=float(sum(DS.CLIP_CHAIN_HOLD)),E=float(sum(DS.CLIP_CHAIN_POST))); dc=["v(spk)","v(vd)","v(clh)","v(cle)","v(b3)","v(pk)"]
    def dk(c,w):
        if not w: return c
        nm,v=OPEN[w]; v=v or repr(far[w]); c,m=re.subn(rf"(?m)^({nm} \S+ \S+) \S+$",rf"\1 {v}",c); assert m==1,(w,m); return c
    for w in ("",)+tuple(OPEN):
        z=N.run(dk(N.cir(k,"DC 0 AC 1",".ac dec 3 80 8k",["vr(spk)","vi(spk)"],save=["v(spk)"]),w),settle=False,timeout=600); a=20*np.log10(abs(z[:,1]+1j*z[:,3])); t=N.run(dk(N.cir(k,"DC 0",".tran 50u 30m 0 50u",dc,save=dc),w),settle=False,timeout=600); o[w]=[a.tolist(),[float(t[-1,2*i+1]) for i in range(len(dc))]]
    print("Z "+json.dumps(o)); sys.exit()
T=sys.argv[1]; F=os.path.expanduser(f"~/hanwell-work/clipsw/openac_{T}.json"); R=json.load(open(F)) if os.path.exists(F) else {}; W={}; bad=0
for g in sys.argv[2:]:
    for n in map(int,os.environ.get("POS","1,2,3,4,5,6,7,8,9,10,11").split(",")):
        key=f"{g}:{n}"
        if key not in R:
            r=subprocess.run([sys.executable,__file__,"one",T,g,str(n)],capture_output=True,text=True); l=[x for x in r.stdout.split("\n") if x.startswith("Z ")]; assert l,r.stderr[-900:]; R[key]=json.loads(l[0][2:]); json.dump(R,open(F,"w"))
        h=R[key][""]; s=[]
        for w in OPEN:
            d=np.array(R[key][w][0])-np.array(h[0]); v=np.array(R[key][w][1]); e=v-np.array(h[1]); up=d.max(); x=W.setdefault(w,[-99,"",0.,""])
            if up>x[0]: x[:2]=[up,key]
            if abs(e[0])>abs(x[2]): x[2:]=[e[0],key]
            f=up>.8 or abs(v[0])>.01 or abs(v[1:]).max()>5; bad+=f; s.append(f"{w} {d.min():+.2f} to {d.max():+.2f} dB, speaker {1e3*v[0]:+.2f} mV, op-amps {1e3*v[1:][np.argmax(abs(v[1:]))]:+.0f} mV{' FAIL' if f else ''}")
        print(f"OPENC {T} gain {g} position {n} (healthy speaker {1e3*h[1][0]:+.2f} mV): "+"; ".join(s),flush=True)
print(f"SUMMARY open contact or wire {T}: {bad} FAIL; loudest "+", ".join(f"{w} {x[0]:+.2f} dB at {x[1]}" for w,x in W.items())+"; largest change of the speaker's rest "+", ".join(f"{w} {1e3*x[2]:+.2f} mV" for w,x in W.items()))
