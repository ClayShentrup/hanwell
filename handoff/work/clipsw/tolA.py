"""What real parts do to the shares: deck A's contacts 1 %, string and Ra .1 %, each to its worst end together.  tolA.py "contacts" "string" [RA]   (deck A only)"""
import sys,os; a=sys.argv[1:]; sys.argv=["x"]; exec(open(os.path.expanduser("~/hanwell-work/clipsw/strA.py")).read().split('if __name__')[0])
rc=np.array(list(map(float,a[0].split()))); L=np.array(list(map(float,a[1].split()))); RA=float(a[2]) if len(a)>2 else 2100.
def parts(L,rc,RA):   # (larger part, smaller part) in dB
    t=tp_(L); g=np.array([gain(t,rc,[p],RA) for p in range(11)]); b=np.array([gain(t,rc,[p,p+1],RA) for p in range(10)]); return 20*np.log10(np.array([b/g[:-1],g[1:]/b]))
P=parts(L,rc,RA); D_=np.zeros_like(P)
for w,n in ((L,12),(rc,11)):
    for i in range(n):
        e=.001 if w is L else .01; q=w.copy(); q[i]*=1+e; D_+=abs((parts(q,rc,RA) if w is L else parts(L,q,RA))-P)
D_+=abs(parts(L,rc,RA*1.001)-P)
for n in range(10): print(f"{n+1}-{n+2}: larger {P[0,n]:.3f} dB +-{D_[0,n]:.4f} ({100*D_[0,n]/P[0,n]:.2f} %), smaller {P[1,n]:.3f} +-{D_[1,n]:.4f} ({100*D_[1,n]/P[1,n]:.2f} %)")
