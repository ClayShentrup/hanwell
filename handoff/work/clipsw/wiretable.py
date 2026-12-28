"""The build text's resistance table for the Clip switch's board, from the tree's design.py: wiretable.py TREE [write]  (replaces the table after its caption line in hw/README.md, or adds it after the Wires paragraph)"""
import sys,os; T=os.path.expanduser("~/hanwell-work/")+sys.argv[1]; sys.path.insert(0,T+"/hw"); import design as DS; D=DS.D; sA,sB=D["CLIP_STR_A"],D["CLIP_STR_B"]; N=len(sA)
def f(r):
    if r<.5: return "0"
    if r<1e3: return f"{r:.0f} Ω"
    return f"{r/1e3:.{2 if r<1e5 else 1}f}k"
cap="       **Check the switch's board before its leads go to the main board**, with an ohmmeter, one position after the other: from the deck's common lug to the end named. All readings within 1 %, 1 Ω more or less on the smallest. A reading that is off names the tap; no reading at all is an open tap wire or contact."
L=[cap,"","       | Position | A to the string's ground end | A to its signal end | B to its ground end | B to its signal end | D to node J | E to the follower divider | F to the straight path's end |","       | --- | --- | --- | --- | --- | --- | --- | --- |"]
for s in range(1,N):
    a,b=D["CLIP_RCA"][s-1],D["CLIP_RCB"][s-1]; L.append(f"       | {s} | {f(a+sum(sA[N-s:]))} | {f(a+sum(sA[:N-s]))} | {f(b+sum(sB[s:]))} | {f(b+sum(sB[:s]))} | {f(D['HOLD_RB'][s-1])} | {f(D['CLIP_RPD'][s-1])} | {f(1e4*D['CLIP_HPT'][s-1])} |")
print("\n".join(L))
if "write" in sys.argv:
    p=T+"/hw/README.md"; R=open(p).read().split("\n"); i=next(i for i,l in enumerate(R) if l.startswith("       **Wires.**"))
    if cap in R:
        k=R.index(cap); e=k+1
        while e<len(R) and (not R[e].strip() or R[e].strip().startswith("|")): e+=1
        R[k:e]=L+[""]
    else: R[i+1:i+1]=[""]+L
    open(p,"w").write("\n".join(R))
