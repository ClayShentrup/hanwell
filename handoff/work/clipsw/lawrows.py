"""The Clip law's rows (main, 25 Dec) at the owner's setting (released Gain 9.5) and at released Gain 5, his other knobs, the four published DIs (first 6 s): per step R, the worst third octave (50 Hz-12.5 kHz, loudness matched), and per position
the distortion AS PLAYED (what a linear fit per band, moving over half a second, cannot explain; the sample page's measure). Halves: the share of the way from Clip 0 to 10 covered by 0-5 and 5-10, by R's distance, by thirds and by distortion;
one direction: each position lies further from Clip 0 than the one before. R also counts phase going into heavy clipping (Rickhouse), so R is never read alone.   python lawrows.py CLI [CLI..]"""
import os,sys,numpy as np; ARG=sys.argv[1:]; sys.path.insert(0,os.path.expanduser("~/hanwell-work/split")); from fastr import *
from scipy.signal import stft,welch; from scipy.ndimage import uniform_filter1d
def played(x,y):
    n=min(len(x),len(y)); f,_,X=stft(x[:n],SR,nperseg=4096); Y=stft(y[:n],SR,nperseg=4096)[2]; m=lambda q:uniform_filter1d(q,25,axis=1,mode="constant"); c=Y*np.conj(X); S=m(abs(Y)**2); lin=(m(c.real)**2+m(c.imag)**2)/(m(abs(X)**2)+1e-13); g=np.maximum(f,1.)
    w=(12194**2*g**4/((g**2+20.6**2)*np.sqrt((g**2+107.7**2)*(g**2+737.9**2))*(g**2+12194**2)))**2; b=(f>60)&(f<12000); return 100*np.sqrt(((S-lin)*w[:,None])[b].sum()/(S*w[:,None])[b].sum())
FT=1000*2.**(np.arange(-13,12)/3)
def third(y): f,p=welch(y,SR,nperseg=16384); return np.array([10*np.log10(p[(f>=c*2**(-1/6))&(f<c*2**(1/6))].sum()+1e-20) for c in FT])
for C in ARG:
    C=os.path.abspath(C); T=os.path.basename(C)[6:]
    for G in map(float,os.environ.get("GS","9.5 5").split()):
        Y=[ren(f"law_{T}_{G:g}",C,dict(dict(H,gain=G,from131=1),clip=s),keep=False) for s in range(11)]; N_=range(len(Y[0])); L=np.array([[PM.loudness(y)[0] for y in r] for r in Y]); TH=np.array([[third(y) for y in r] for r in Y])-L[...,None]
        P=np.array([[played(np.asarray(D[i],float),y) for i,y in enumerate(r)] for r in Y]); rr=lambda a,b:np.mean([Ref(Y[a][i]).R(Y[b][i]*10**((L[a,i]-L[b,i])/20)) for i in N_]); up=TH.max(2,keepdims=True)-TH<30
        st=[rr(s,s+1) for s in range(10)]; fz=[1.]+[rr(0,s) for s in range(1,11)]; d=np.sqrt(-np.log(np.clip(fz,1e-9,1))); t=[np.abs((TH[s+1]-TH[s])*(up[s])).max() for s in range(10)]; tz=np.array([np.sqrt((((TH[s]-TH[0])*up[0])**2).mean()) for s in range(11)]); p=P.mean(1)
        ds=np.array([np.sqrt(-np.log(v)) for v in st]); h=lambda a:100*a[:5].sum()/a.sum(); print(f"LAW {T}, released Gain {G:g}\n  R of each step 0-1 .. 9-10: "+" ".join(f"{v:.4f}" for v in st)+f"\n  worst third octave of each step, dB: "+" ".join(f"{v:.2f}" for v in t)+"\n  distortion as played, %, at 0 .. 10: "+" ".join(f"{v:.1f}" for v in p)+f" (spread {p.max()-p.min():.1f}); by DI "+"; ".join(f"{P[:,i].min():.1f}-{P[:,i].max():.1f}" for i in N_)+"\n  loudness against Clip 0: "+" ".join(f"{v:+.2f}" for v in (L-L[0]).mean(1)[1:]))
        dt=np.diff(d); tt=np.diff(tz); print(f"  distance from Clip 0 by R: {' '.join(f'{v:.3f}' for v in d)} -> {'one direction' if (dt>0).all() else 'TURNS BACK at '+str([int(i)+1 for i in np.flatnonzero(dt<=0)])}; by thirds (rms dB): {' '.join(f'{v:.2f}' for v in tz)} -> {'one direction' if (tt>-.02).all() else 'TURNS BACK at '+str([int(i)+1 for i in np.flatnonzero(tt<=-.02)])}\n  first half 0-5 of the travel: by R's steps {h(ds):.0f} %, by thirds' steps {h(np.array(t)):.0f} %, direct distance 0-5 {d[5]:.3f} and 5-10 {np.sqrt(-np.log(rr(5,10))):.3f} -> {100*d[5]/(d[5]+np.sqrt(-np.log(rr(5,10)))):.0f} %",flush=True)
