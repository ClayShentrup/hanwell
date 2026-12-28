"""WHY THE ENGINE READS ABOUT TWICE THE ARITHMETIC AT GAIN 0: one contact (pair, case, direction, number) read as in the turn; then ALONE from the settled sound before it; then alone with everything under HP Hz taken out of the test passage.
isoc.py LADDER FA FB PAIR CASE up|down CONTACT [HP]"""
import sys,os,numpy as np; A=sys.argv[1:]; W=os.path.expanduser("~/hanwell-work/"); src=open(W+"clipsw/eturn6.py").read(); n,case,u,h=int(A[3]),A[4],int(A[5]=="up"),int(A[6]); HP=float(A[7]) if len(A)>7 else 400
a="MU=json.load"; k=src.index(a); body=src[k:]; j=body.index("for n in map("); body=body[j:]
def go(name,iso,hp):
    os.environ["CASES"]=case; sys.argv=["x",*A[:3],str(n)]; g={"__name__":"m"}; exec(src[:k],g); g["MU"]=0
    if hp: X=np.fft.rfft(g["x"]); X[np.fft.rfftfreq(len(g["x"]),1/48000)<hp]=0; g["x"]=np.fft.irfft(X,len(g["x"]))
    T=g["turn"]; t_=T(n,case,u); H=h
    if iso: H=1; dt=(t_[h+1][0]-t_[h][0]) if h+1<len(t_) else 5e-3; pq=(t_[h-1][1],t_[h][1]); g["turn"]=lambda n_,c_,up_:(lambda P,Q:[(0.,P),(0.,Q)]+([(dt,Q)] if dt<5e-3 else []))(*(pq if up_==u else pq[::-1]))   # each turn starts where the one before it ended: the other direction is the way back
    keep={}; b=body.replace("res.append(o)","res.append(o); KEEP.setdefault(u,[]).append(o[HH])"); g["KEEP"]=keep; g["HH"]=H-1; import io,contextlib
    # nothing is saved over the maps
    b=b.split("res.append(o); KEEP")[0]+"res.append(o); KEEP.setdefault(u,[]).append(o[HH])\n"
    exec(b,g); v=np.array(keep[u]); D=sum(t_[h][1])-sum(t_[h-1][1]); s=(1-10**(-abs(D)/20))/(1-10**(-3/20)); print(f"{n}-{n+1} {case} {A[5]} c{h} gain {os.environ['GAIN']} {name}: {D:+.2f} dB = {s:.3f} of the step; read highest {v.max():.3f} (x {v.max()/s:.2f}), median {np.median(v):.3f} (x {np.median(v)/s:.2f}), lowest {v.min():.3f}",flush=True)
go("alone",1,0); go(f"alone, nothing under {HP:g} Hz",1,HP)
