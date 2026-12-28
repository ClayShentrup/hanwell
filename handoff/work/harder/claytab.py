import json,re
R=json.load(open("harder/phm4a.json")); s=open("harder/phm_order2.sh").read(); g=re.findall(r'GROUP (\d)"; \$P (.*?) \|\| exit',s); F=lambda r,k:(min((o[k]["worst"][0],o["out"],o[k]["worst"][2],o[k]["worst"][3],o[k]["worst"][1]) for o in r["out"]),sum(len(o[k]["over"]) for o in r["out"]))
for n,l in g:
    names=re.sub(r"HIS\\ ","HIS_",l).split(); q=[]
    for m in names:
        m=m.replace("HIS_","HIS "); r=R[m]; a,na=F(r,"v14"); b,nb=F(r,"v132"); q.append((a[0]-b[0],m,a,na,b,nb,[round(o["match"][0],2) for o in r["out"]]))
    print(f"GROUP {n}: {len(q)} settings; over .7: 1.4 at {sum(x[3]>0 for x in q)} ({sum(x[3] for x in q)} rows), 1.3.2 at {sum(x[5]>0 for x in q)} ({sum(x[5] for x in q)} rows); 1.4 worse at {sum(x[0]<-.005 for x in q)}, better at {sum(x[0]>.005 for x in q)}")
    for d,m,a,na,b,nb,mt in (sorted(q,key=lambda x:x[2][0]) if n=="1" else q): print(f"{m:42} {a[0]:+.2f} ({na:2}) {b[0]:+.2f} ({nb:2}) {d:+.2f}  {a[1]}, {a[2]}, {a[3]} | 1.4 less 1.3.2 at the same knobs, LU {mt}")
