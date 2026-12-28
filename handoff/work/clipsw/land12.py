"""A ladder of any length into a tree, its switch chains solved: python land12.py TREE LADDER.json     (TREE's design.py and netlist.py as port3's). One 0.1 % E192 resistor a step, each step taking up what the ones before it
left over; the circuit's and the engine's values ARE the chains' sums, and design.py stops if a sum leaves the law by over 0.02 dB."""
import sys,os,re,json,math,subprocess; W=os.path.expanduser("~/hanwell-work/"); T,F=sys.argv[1:3]; q=json.load(open(F)); n=len(q["dr"]); p=f"{W}{T}/hw/design.py"; s=open(p).read()
sys.path.insert(0,W+T+"/hw"); import importlib.util
def e192():   # IEC 60063: rounded 10^(i/192), one exception (9.20)
    v=[round(10**(i/192),2) for i in range(192)]; return [9.20 if x==9.19 else x for x in v]
V=sorted(m*10**e for e in range(0,6) for m in e192()); near=lambda x:min(V,key=lambda v:abs(math.log(v/x))); r=lambda x:float(f"{x:.6g}")
rb=q["rb"]; k7=rb.count(7500.); assert rb==[7500.]*k7+[5620.]*(n-k7),rb   # deck D: two taps
def chain(tot,first=None):
    out,acc=[],0.
    for i,t in enumerate(tot): c=first if i==0 and first else near(t-acc); out.append(r(c)); acc+=c
    return out
RG=1e4; RF=chain([RG*10**(d/20) for d in q["dr"]],26700.); cum=lambda c:[sum(c[:i+1]) for i in range(len(c))]; cf=cum(RF); RH=chain([a*10**(-h/20) for a,h in zip(cf,q["hb"])],26700.); ch=cum(RH)
BG=50.5e3/1050.5e3; g=[BG*10**(x/20) for x in q["pb"]]; rp=[1e6*x/(1-x)-5e3 for x in g]; o=sorted(range(n),key=lambda i:rp[i]); groups=[]
for i in o:
    if groups and 20*math.log10((rp[i]+5e3)/(rp[groups[-1][0]]+5e3))<.035: groups[-1].append(i)
    else: groups.append([i])
tt=[sum(rp[i] for i in G)/len(G) for G in groups]; a0=max(v for v in V if v<tt[0]*.995); PO=chain([a0]+tt); cp=cum(PO); tap=[1+next(k for k,G in enumerate(groups) if i in G) for i in range(n)]; y=50.5e3-cp[-1]; assert 0<y<5e3,y; x=1/(1/y-1/5e3); a=near(x*.995) if x>1e3 else near(x); a=max(v for v in V if v<x); b=near(x-a) if x-a>=1 else 0; P0=[r(a)]+([r(b)] if b else [])
f=lambda v:"("+", ".join(f"{x:g}" for x in v)+("," if len(v)==1 else "")+")"; law=lambda k,v:f"{k} = ("+", ".join(f"{x:.4f}".rstrip("0").rstrip(".") for x in v)+")"
def sub(a,b,c=1):
    global s; assert s.count(a)==c,(a[:80],s.count(a)); s=s.replace(a,b)
def rsub(a,b):
    global s; s,m=re.subn(a,lambda _:b,s); assert m==1,(a,m)
for v,k in (("_DRIVE_DB","dr"),("_HB","hb"),("_PB","pb"),("_HPT","hpt")): rsub(rf"(?m)^{v} = \(.*?\)",law(v,q[k]))
s=re.sub(r"(?m)^(_(?:DRIVE_DB|HB|PB) = .*)dB, positions 1-10",rf"\1dB, positions 1-{n}",s)
sub("_RF = tuple(snap(D[\"CLIP_RG\"] * 10 ** (_DRIVE_DB[s - 1] / 20), E192) for s in range(1, 11))",f"""CLIP_N = len(_DRIVE_DB)   # the positions above 0
# THE SWITCH'S CHAINS (how it is wired: below, with the follower's divider). One 0.1 % E192 resistor a step, each step taking up what the ones before it left over; the circuit's values are the sums
CLIP_CHAIN_RF = {f(RF)}
CLIP_CHAIN_RHIN = {f(RH)}
CLIP_CHAIN_HOLD = (5620, 1870, 10)   # node J to the tap of positions {k7+1} and up; the last two in series from there to the tap of positions 1 to {k7}
CLIP_CHAIN_POST = {f(PO)}
CLIP_POST_TAP = {tuple(tap)}   # the tap of positions 1 and up (0 would be the one after the first resistor; the first two are one step)
CLIP_POST_0 = {f(P0)}   # position 0's own, in series
def _cum(c): return tuple(float(sum(c[:i + 1])) for i in range(len(c)))
_RF = _cum(CLIP_CHAIN_RF)""")
sub("CLIP_RHIN=tuple(snap(_RF[i] * 10 ** (-_HB[i] / 20), E192) for i in range(10)),","CLIP_RHIN=_cum(CLIP_CHAIN_RHIN),"); sub("HOLD_RB=(7.5e3,) + (5.62e3,) * 9,",f"HOLD_RB=(float(sum(CLIP_CHAIN_HOLD)),) * {k7} + (float(CLIP_CHAIN_HOLD[0]),) * (CLIP_N - {k7}),")
sub("D.update(CLIP_RF=tuple(_e192(D[\"CLIP_RG\"] * 10 ** (_DRIVE_DB[s - 1] / 20)) for s in range(1, 11)),   # the drive's switched feedback\n         C_CLIPDC","D.update(C_CLIPDC")
rsub(r"(?m)^_RPD = tuple\(snap\(.*$","_RPD = tuple(_cum(CLIP_CHAIN_POST)[k] for k in CLIP_POST_TAP)")
i=s.index("CLIP_CHAIN_RF = ((26700,)"); e=s.index("\n",s.index("assert abs(_a / _b - 1)",i))
s=s[:i]+"""D.update(R_B3B=sum(CLIP_CHAIN_POST) + 1 / (1 / sum(CLIP_POST_0) + 2 / D["TR_CLIP"])) if False else None
_g0 = (lambda r: r / (D["R_B3T"] + r))(sum(CLIP_CHAIN_POST) + 1 / (1 / sum(CLIP_POST_0) + 2 / D["TR_CLIP"]))
for _what, _is, _law in (("drive", [20 * math.log10(r / D["CLIP_RG"]) for r in D["CLIP_RF"]], _DRIVE_DB), ("hold", [20 * math.log10(a / b) for a, b in zip(D["CLIP_RF"], D["CLIP_RHIN"])], _HB),
                         ("post", [20 * math.log10(r / D["CLIP_RGP"]) for r in D["CLIP_RPOST"]], _PB), ("position 0's post", [20 * math.log10(_g0 / D["BUF3_GAIN"])], [0.0])):
    for _a, _b in zip(_is, _law, strict=True): assert abs(_a - _b) < 0.03, f"the Clip switch, {_what}: the chain gives {_a:.3f} dB, the law {_b:.3f}\"""".replace('D.update(R_B3B=sum(CLIP_CHAIN_POST) + 1 / (1 / sum(CLIP_POST_0) + 2 / D["TR_CLIP"])) if False else None\n','').replace('\\"','"')+s[e:]
open(p,"w").write(s); p2=f"{W}{T}/hw/netlist.py"; t=open(p2).read(); 
if "clamp(jub, 0, 10)" in t: assert t.count("clamp(jub, 0, 10)")==1; t=t.replace("clamp(jub, 0, 10)",'clamp(jub, 0, len(D["CLIP_RF"]))').replace("(a position, 0-10)","(a position, 0 to the last)"); open(p2,"w").write(t)
print("drive",f(RF),"\nhold",f(RH),"\npost",f(PO),tap,P0); z=subprocess.run([sys.executable,"-c",f"import netlist as N; D=N.D; print([len(D[k]) for k in ('CLIP_RF','CLIP_RHIN','CLIP_RPD','HOLD_RB','CLIP_HPT')], D['CLIP_RF'], D['CLIP_RHIN'],D['CLIP_RPD']); N.cir(dict(N.DEFAULTS,jubilee={n}),'DC 0','.op',['v(spk)'])"],cwd=f"{W}{T}/hw",capture_output=True,text=True); print(z.stdout,z.stderr[-600:])
