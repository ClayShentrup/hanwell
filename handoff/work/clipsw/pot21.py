"""POTS AT THEIR ENDS (main, 27 Dec; COMMON 328, 331, 332): Vishay P11A, +-20 % a module; log laws 3 % off in the middle; the stack's capacitors 5 %. The shared suite's own quarter measure (in-band level-matched
shape on tone knobs, PDL + breakup onset on Gain) at its six contexts, one engine whose pot values come from HWSC.   pot20.py KNOB..   results in clipsw/pot21.json, resumable"""
import sys,os,json,importlib.util,numpy as np; W=os.path.expanduser("~/hanwell-work/"); os.chdir(W); S_=os.path.expanduser("~/hanwell-lm/tools"); sys.path.insert(0,S_)
import amp_sanity as S
spec=json.load(open("pub/tests/sanity/hanwell.json")); amp=S.Amp(spec,W+"evn/cli_pot21"); PM=S._perceptual(); PM._calibrate(); di=S.guitar_di()[:int(9*S.SR)]
os.chdir(os.path.expanduser("~/hanwell-lm")); rdi=S.clip_real_di({"real_di":spec.get("quarters",{}).get("pdl_di",{})},9.0); os.chdir(W); assert rdi is not None; al=.01; CL=S.ctx_list(amp); st=[0,2.5,5,7.5,10]
V=dict(treble=[("TA (15k linear)","R_TREB=1.12,R_TA=1.2","R_TREB=.88,R_TA=.8"),("TL (10k log)","R_TREB=1.08,R_TL=1.2","R_TREB=.92,R_TL=.8"),("CT","C_TT=1.05","C_TT=.95"),("law","LW_T=1.03","LW_T=.97")],
 middle=[("1k linear","R_MIDA=1.2","R_MIDA=.8"),("2.2k log","R_MIDL=1.2","R_MIDL=.8"),("CM","C_TM=1.05","C_TM=.95"),("law","LW_M=1.03","LW_M=.97")],
 feedback=[("100k log","R_FBPOT=1.2","R_FBPOT=.8"),("law","LW_F=1.03","LW_F=.97")], gain=[("220k linear","R_GUP=1.2","R_GUP=.8"),("220k log","R_GLP=1.2","R_GLP=.8"),("law","LW_G=1.03","LW_G=.97")])
F="clipsw/pot21.json"; R=json.load(open(F)) if os.path.exists(F) else {}
def meas(k,env):
    key=k+"|"+env
    if key in R: return R[key]
    os.environ["HWSC"]="MLP_M=.00301,MIDPAR=1.408696"+(","+env if env else ""); o={}
    for cn,ck in CL:
        r=[]
        for v in st:
            kn=dict(ck,**spec.get("quarter_overlay",{}).get(k,{}),**{k:v})
            if k=="gain": r.append((PM.pdl_of(amp.render(rdi,kn),amp.render(rdi*al,kn)/al),S.breakup_onset(amp,kn)[0]))
            else: r.append(S.shape_of(amp.render(di,kn)))
        if k=="gain": q=[abs(b[1]-a[1])+(abs(b[0]-a[0]) if max(a[0],b[0])>=S.LIMITS["quarter_pdl_floor_db"] else 0) for a,b in zip(r,r[1:])]
        else: d=abs(r[4]-r[0]); m=d>=min(d.max()-6,d.max()/2); q=[float(abs(b[m]-a[m]).max()) for a,b in zip(r,r[1:])]
        o[cn]=[float(x) for x in q]
    R[key]=o; json.dump(R,open(F,"w")); return o
fr=lambda q:np.array(q)/sum(q); hf=lambda q:max(q[0]+q[1],q[2]+q[3])/sum(q)
for k in sys.argv[1:]:
    N0=meas(k,""); vs=[(n,meas(k,a),meas(k,b)) for n,a,b in V[k]]
    for cn,_ in CL:
        q=np.array(N0[cn]); f=fr(q); sgn=1 if q[0]+q[1]>=q[2]+q[3] else -1; H=lambda x:(x[0]+x[1])/sum(x) if sgn>0 else (x[2]+x[3])/sum(x)
        r=lambda g:np.sqrt(sum(np.maximum(0,np.maximum(*[g(np.array(z[cn])) for z in (a,b)]))**2 for _,a,b in vs)); up=r(lambda z:fr(z)-f); dn=r(lambda z:q-z); hh=r(lambda z:H(z)-H(q)); law=[z[cn] for n,a,b in vs if n=="law" for z in (a,b)]
        print(f"POT21 {k} {cn}: quarters {' '.join(f'{v:.2f}' for v in q)} dB, shares {' '.join(f'{100*v:.1f}' for v in f)} %, larger half {100*H(q):.1f} % ({'0-5' if sgn>0 else '5-10'}); law 3 % off: quarter {100*max(fr(z).max() for z in law):.1f} %, least {min(min(z) for z in law):.2f} dB, half {100*max(hf(z) for z in law):.1f} %; all at their ends (rss): quarter {100*(f+up).max():.1f} %, least {(q-dn).min():.2f} dB, half {100*(H(q)+hh):.1f} %; each alone, half: "+", ".join(f"{n} {100*hf(a[cn]):.1f}/{100*hf(b[cn]):.1f}" for n,a,b in vs),flush=True)
print("pot21 done")
