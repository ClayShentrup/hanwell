"""The hard-pick rule's table: every row of 1.4 with a fall over 0.3 dB. a) as drawn against the amp's own chain without memory (both in the netlist, 48 kHz, through the output's linear response), limit 0.15 dB beyond; b) loudness (ISO 532-1) at 80 and 100 dB, the larger fall counts, limit 0.7 phon.  python hardtab.py"""
import sys,os,json; sys.path.insert(0,"harder"); from rows import *; from scipy.signal import csd,welch; import subprocess,tempfile,shutil
GF="harder/rr/G.npz"
if not os.path.exists(GF):
    t=tempfile.mkdtemp(prefix="hw_G_"); g=np.random.default_rng(1).standard_normal(FS*20)*.002; sf.write(t+"/i.wav",g.astype("f4"),FS,subtype="FLOAT"); O=[]
    for m in range(4): subprocess.run(["evn/cli_H_land6",t+"/i.wav",t+"/o.wav","gain=1","clip=1","master=3","sag=0","bass=5","treble=5",f"cabmode={m}","echo=0","reverb=0"],check=True,capture_output=True); O.append(sf.read(t+"/o.wav")[0][FS:,0].astype(float))
    f,P0=welch(O[0],FS,nperseg=16384); np.savez(GF,f=f,**{f"m{m}":csd(O[0],O[m],FS,nperseg=16384)[1]/P0 for m in (1,2,3)}); shutil.rmtree(t)
Z=np.load(GF)
def cab(y,m):
    if m==0: return y
    n=len(y)+FS; Y=np.fft.rfft(y,n); fr=np.fft.rfftfreq(n,1/FS); h=Z[f"m{m}"]; return np.fft.irfft(Y*(np.interp(fr,Z["f"],h.real)+1j*np.interp(fr,Z["f"],h.imag)),n)[:len(y)]
if __name__=="__main__" and sys.argv[1:]==["check"]:
    a=sf.read(R+"land6_0_g10_M10_b0_t10_c1.wav")[0][:,0].astype(float); A=falls(a)
    for m in (1,2,3):
        b=falls(sf.read(R+f"land6_{m}_g10_M10_b0_t10_c1.wav")[0][:,0].astype(float)); c=falls(cab(a,m)); d=[p[0]-q[0] for p,q in zip(b,c)]; print(f"output {m}: falls from the terminals through its response less the engine's own, all rows: worst {max(d,key=abs):+.3f} dB; on rows over .3 dB {max((e for e,p in zip(d,b) if p[0]<-.3),key=abs):+.3f}")
if __name__=="__main__" and sys.argv[1:]!=["check"]:
    import re,glob; PH=json.load(open(R+"phon.json")); WN=[w[0] for w in W]; tot=bad=wait=0; BY={}
    def phon(nm,k,wn,i):   # the larger fall of the two listening levels against the loudest softer pick
        return min(v[i]-max(v[:i]) for v in (PH[nm][f"{s}|{k}"][WN.index(wn)] for s in (80,100)))
    def lev(npz,m,wn):
        z=np.load(npz); y=cab(z["spk"].astype(float),m); a,b=dict((w[0],w[1:]) for w in W)[wn]; L=int(z["L"]); return {int(l):db(np.sqrt(np.mean(y[q+int(a*FS):q+min(L,int(b*FS))]**2))) for l,q in zip(z["levs"],z["at"])}
    for f in sorted(glob.glob(R+"land6_*.wav")+glob.glob(R+"rel132_*.wav")):
        nm=os.path.basename(f)[:-4]; m=re.match(r"(land6|rel132)_(\d)_g([\d.]+)_M([\d.]+)_b([\d.]+)_t([\d.]+)_c([\d.]+)",nm)
        for d,k,wn,l,j in falls(sf.read(f)[0][:,0].astype(float)):
            if d>=-.3: continue
            i=(l+36)//3; p=phon(nm,k,wn,i) if nm in PH else None; n=f"harder/mem/g{m[3]}_M{m[4]}_b{m[5]}_t{m[6]}_{k.replace(' ','-')}"; A=B=None
            if m[1]=="land6" and os.path.exists(n+"_own.npz"):
                a,b=lev(n+"_asis.npz",int(m[2]),wn),lev(n+"_own.npz",int(m[2]),wn); g=lambda v:v[l]-max(v[q] for q in v if q<l)
                if l in a and any(q<l for q in a): A,B=g(a),g(b)
            fa=None if A is None else B-A>.15; fb=None if p is None else p<-.7; v="FAIL" if fa or fb else ("wait" if fb is None or (m[1]=="land6" and fa is None) else "pass"); BY.setdefault((m[1],m[2],m[3],m[4],m[5],m[6],m[7]),[]).append((v,d,A,B,p,k,wn,l,j))
    fm=lambda v:"  -  " if v is None else f"{v:+.2f}"
    for q,r in sorted(BY.items()):
        s="FAIL" if any(x[0]=="FAIL" for x in r) else "wait" if any(x[0]=="wait" for x in r) else "pass"; print(f"{s} {q[0]} output {q[1]} G{q[2]} M{q[3]} B{q[4]} T{q[5]} Clip {q[6]}: {len(r)} rows")
        for x in sorted(r,key=lambda x:x[1]): print(f"     {x[0]} {x[5]} {x[6]} {x[7]} against {x[8]} dBFS: engine {x[1]:+.2f}; netlist {fm(x[2])}, own chain {fm(x[3])}, beyond {fm(None if x[2] is None else x[3]-x[2])}; loudness {fm(x[4])} phon")
    for t in ("land6","rel132"):
        r=[x for q,v in BY.items() if q[0]==t for x in v]; print(f"SUMMARY hard picks {t}: {sum(x[0]=='FAIL' for x in r)} FAIL, {sum(x[0]=='wait' for x in r)} wait, of {len(r)} rows over 0.3 dB")
