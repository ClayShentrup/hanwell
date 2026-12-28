"""Final values into a tree (design.py, parts.csv, hw/README.md): setW.py TREE VALS.json   (drive.. from the ladder's t_ tree; decks A and B from VALS)"""
import sys,re,json,importlib.util
T,V=sys.argv[1:3]; v=json.load(open(V)); L=json.load(open(v["ladder"])); S=open(v["study"]+"/hw/design.py").read(); p=f"{T}/hw/design.py"; s=open(p).read(); g=lambda t:"("+", ".join(f"{x:g}" for x in t)+")"
old={k:re.search(rf"(?m)^{k} = (\(.*?\))",s).group(1) for k in ("CLIP_STR_A","CLIP_STR_B","CLIP_RCB","CLIP_CHAIN_POST","CLIP_POST_0","_DRIVE_DB")}; oRho=re.search(r"CLIP_RFD, CLIP_RHO, CLIP_TRA1 = 130e3, ([\d.e]+), ([\d.]+)",s).groups()
def put(k,t):
    global s; s,n=re.subn(rf"(?m)^{k} = \(.*?\)( \+ \(220,\) \* 9)?",lambda m:f"{k} = {t}",s); assert n==1,k
for k in ("_DRIVE_DB","_HB","_PB","_HPT","CLIP_CHAIN_POST","CLIP_POST_0","CLIP_POST_TAP"): put(k,re.search(rf"(?m)^{k} = (\(.*?\))",S).group(1))
put("CLIP_POST_0","("+", ".join(f"{x:g}" for x in v["post0"])+("," if len(v["post0"])==1 else "")+")") if "post0" in v else 0; put("CLIP_STR_A",g(v["strA"])); put("CLIP_STR_B",g(v["strB"])); put("CLIP_RCA",g(v["rcA"])); put("CLIP_RCB",g(v["rcB"]))
s,n=re.subn(r"CLIP_RFD, CLIP_RHO, CLIP_TRA1 = .*",f"CLIP_RFD, CLIP_RHO, CLIP_TRA1 = 130e3, {v['rho']/1e3:g}e3, {v['ra']:.1f}",s); assert n==1; open(p,"w").write(s)
q=f"{T}/hw/parts.csv"; c=open(q).read(); k=lambda r:f"{r/1e3:g}k"; c,n=re.subn(r"(?m)^RCF2;part;[^;]*;",f"RCF2;part;{k(v['rho'])};",c); assert n==1; c,n=re.subn(r"(?m)^RTA1;part;[^;]*;",f"RTA1;part;{k(v['ra'])};",c); assert n==1; open(q,"w").write(c)
r=f"{T}/hw/README.md"; d=open(r).read(); j=lambda t:", ".join(f"{x:g}" for x in t); un=lambda t:t.strip("()")
for a,b in ((un(old["CLIP_STR_A"]),j(v["strA"])),(un(old["CLIP_STR_B"]),j(v["strB"])),(un(old["CLIP_RCB"]),j(v["rcB"]))): assert d.count(a)==1,(a,d.count(a)); d=d.replace(a,b)
print("README deck A contacts, post texts and the drive list: by hand; old post",old["CLIP_CHAIN_POST"],old["CLIP_POST_0"]); open(r,"w").write(d)
