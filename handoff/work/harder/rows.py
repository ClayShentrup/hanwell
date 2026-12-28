import json,glob,os,numpy as np,soundfile as sf
R="harder/rr/"; pos=json.load(open(R+"pos.json")); FS=48000; db=lambda v:20*np.log10(max(v,1e-12)); W=(("first 20 ms",0,.02),("20-100 ms",.02,.1),("held",.1,9)); n={}
def falls(y):
    o=[]
    for k,P in pos.items():
        for nm,a,b in W:
            v=[db(np.sqrt(np.mean(y[q+int(a*FS):q+min(L,int(b*FS))]**2))) for q,L in P]
            for i in range(1,len(v)):
                j=int(np.argmax(v[:i])); o.append((v[i]-v[j],k,nm,-36+3*i,-36+3*j))
    return o
if __name__=="__main__":
    for f in sorted(glob.glob(R+"land6_*.wav")+glob.glob(R+"rel132_*.wav")):
        if f.endswith(".new.wav"): continue
        o=[q for q in falls(sf.read(f)[0][:,0].astype(float)) if q[0]<-.3]; c={}
        for d,k,nm,l,j in o: c[(k,nm)]=min(c.get((k,nm),(0,)),(d,l,j))
        print(os.path.basename(f)[:-4],len(o),"; ".join(f"{k} {nm} {v[0]:.2f} ({v[1]} against {v[2]})" for (k,nm),v in sorted(c.items(),key=lambda q:q[1][0])))
