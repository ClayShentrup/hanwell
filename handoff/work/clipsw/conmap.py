"""which of the four contacts the netlist's move numbers are (a contact at which no deck changes its value is no move).  conmap.py TREE GAIN PAIR"""
import sys,os; T,g,n=sys.argv[1:4]; W=os.path.expanduser("~/hanwell-work/"); os.chdir(W); s=open("clipsw/screen_v5.py").read().split("\n"); i=next(k for k,l in enumerate(s) if l.startswith("def restv")); j=next(k for k,l in enumerate(s) if l.startswith("def moves")); e=next(k for k,l in enumerate(s) if l.startswith("OFF=7e-6"))
sys.argv=["screen_v5.py",T,g,"12",n]; exec("\n".join(s[:i]+s[j:e])); n=int(n)
for d in DK:
    for nm,L in ((d+"last",{q:1.5e-3 if q==d else 0. for q in DK}),(d+"first",{q:0. if q==d else 1.5e-3 for q in DK})):
        for up in (1,0):
            m=moves(L); m=m if up else [(t,{q:mir(S[q]) for q in DK}) for t,S in m]; la=key({q:0 if up else 2 for q in DK},n); o=[]
            for t,S in m:
                k=key(S,n)
                if k!=la: o.append((round(t*1e3,1),[q for q in DK if key({**{x:0 for x in DK},q:S[q]},n)!=key({**{x:0 for x in DK},q:prev[q]},n)] if o or 1 and (prev:=globals().get('prev',S)) else 0)); la=k
                prev=S
            print(nm,"up" if up else "down",[a for a,_ in o])
