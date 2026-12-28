"""Every map of a pair by DECK and by part of the step (engine figures): the make of an 'X first' turn is contact 1, its break 3; of 'X last' 2 and 4.  f = the larger share the string gives (make up, break down), g = 1-f (break up, make down).  bydeck.py PAIR.. (27 Dec)"""
import sys,glob,re,os,numpy as np; os.chdir(os.path.expanduser("~/hanwell-work/clipsw"))
for n in sys.argv[1:]:
    out={}
    for p in glob.glob(f"eturn_{n}_*.npy"):
        m=re.match(rf"eturn_{n}_([A-F])(last|first)_([01])([MSQPRZ])([\d.]+)\.npy",p)
        if not m: continue
        X,w,u,t,g=m.groups(); v=np.load(p).max(0); mk,bk=(0,2) if w=="first" else (1,3); omk,obk=(1,3) if w=="first" else (0,2)
        key=("M10 " if t in "MZ" else "    ")+f"G{float(g):g}"
        for who,a,b in ((X,mk,bk),(f"all but {X}",omk,obk)):
            f_,g_=(v[a],v[b]) if u=="1" else (v[b],v[a]); d=out.setdefault((who,key),[0,0]); d[0]=max(d[0],f_); d[1]=max(d[1],g_)
    ks=sorted({k for _,k in out},key=lambda k:(k[:3],float(k.split("G")[1]))); print(f"pair {n}-{int(n)+1}   (f part / 1-f part)"); 
    for who in sorted({w for w,_ in out},key=lambda w:(w[-1],w)): print(f"  {who:9s} "+"  ".join(f"{k}:{out[who,k][0]:.2f}/{out[who,k][1]:.2f}" for k in ks if (who,k) in out))
