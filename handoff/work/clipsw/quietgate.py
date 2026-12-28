"""THE GATE BEFORE ANY RENDER: quiet playing (strings open, every stage linear), each move of a turn is plain arithmetic. python quietgate.py TREE
Every pair above 0, every deck (A drive, B hold, D the hold's Gain following, E post, F post tap) last or first, both moves, the larger counts; Gain 0 to 10; resistor ends: every deck's own step 0.1 % resistors worst way, the Gain modules +-20 %.
Limit: a plain 3.0 dB step down from the louder (.95 nominal, 1.00 at the ends). Refuses the tree (exit 1) if any is over, or if a value is missing. Values from the tree's own design.py only."""
import sys,os,itertools,numpy as np; T=sys.argv[1]; sys.path.insert(0,os.path.expanduser(f"~/hanwell-work/{T}/hw")); import design,netlist; D=design.D; db=lambda x:20*np.log10(x)
Q={k:np.array(D[k],float) for k in ("CLIP_RF","CLIP_RHIN","HOLD_RB","CLIP_RPOST","CLIP_HPT")}; N=len(Q["CLIP_RF"]); assert N>1 and all(len(v)==N and np.isfinite(v).all() for v in Q.values()),{k:len(v) for k,v in Q.items()}; K=1-10**(-3/20)
def post(po,h,kp): return db(po/D["CLIP_RGP"]*(1+h*(kp-1)))
def hold(rb,x,m=1.): a=D["HOLD_RM"]*m*x+1e-9; a=a*D["HOLD_RL"]/(a+D["HOLD_RL"]); return db(1-a/(a+D["HOLD_RM"]*m*(1-x)+rb))
w=[(0.,)]; we=[(0.,)]
for g in np.arange(0,10.5,.5):
    x=float(netlist.gain_f(g)); 
    for m in (1.,.8,1.2):
        kp=10**(netlist.net_law_db(D["CLIP_NET_P"],x)/20)
        for n in range(N-1):
            st=dict(A=db(Q["CLIP_RF"][n+1]/Q["CLIP_RF"][n]),B=-db(Q["CLIP_RHIN"][n+1]/Q["CLIP_RHIN"][n]),D=hold(Q["HOLD_RB"][n+1],x,m)-hold(Q["HOLD_RB"][n],x,m))
            P=lambda e,f:post(Q["CLIP_RPOST"][n+e],Q["CLIP_HPT"][n+f],kp); e={k:.0174 for k in "ABDE"}; e["F"]=.035   # dB: 0.1 % either end of a step, opposed; the tap's 10k string twice that
            S=lambda s:sum(st[k] for k in "ABD" if s[k])+P(s["E"],s["F"]); mv=set(k for k in "ABD" if st[k])|({"E"} if Q["CLIP_RPOST"][n+1]!=Q["CLIP_RPOST"][n] else set())|({"F"} if Q["CLIP_HPT"][n+1]!=Q["CLIP_HPT"][n] else set())
            z={k:0 for k in "ABDEF"}; o={k:1 for k in "ABDEF"}
            for d in [None]+sorted(mv):
                for nm,seq in ((("together",(z,o)),) if d is None else ((d+" last",(z,dict(o,**{d:0}),o)),(d+" first",(z,dict(z,**{d:1}),o)))):
                    for i,(a,b) in enumerate(zip(seq,seq[1:])):
                        s=abs(S(b)-S(a)); t=s+sum(e[k] for k in "ABDEF" if k in mv and a[k]!=b[k]); r=lambda v:(1-10**(-v/20))/K
                        if m==1.: w.append((r(s),f"{n+1}-{n+2} {nm}, move {i+1}, Gain {g:g}, {s:.2f} dB"))
                        we.append((r(t),f"{n+1}-{n+2} {nm}, move {i+1}, Gain {g:g}, module x{m:g}, {t:.2f} dB"))
a,b=max(w),max(we); bad=a[0]>.95 or b[0]>1; print(f"QUIET GATE {T}: {N} positions, worst move {a[0]:.3f} of .95 ({a[1]}); at the resistor ends {b[0]:.3f} of 1.00 ({b[1]}): {'REFUSED' if bad else 'pass'}"); sys.exit(int(bad))
