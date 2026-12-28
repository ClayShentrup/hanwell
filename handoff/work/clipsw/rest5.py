"""The knob resting between two positions (all five decks bridged), engine cli_eturn5 on the four recordings: loudness and peak against the two positions. rest5.py LADDER FA FB pair.. (env GAIN, TREE)"""
import sys,os; src=open(os.path.expanduser("~/hanwell-work/clipsw/eturn5.py")).read(); cut=src.index("MU=json.load"); PN=list(map(int,sys.argv[4:])); exec(src[:cut])
sys.path.insert(0,os.path.expanduser("~/hanwell-lm/tools")); import perceptual as PM; PM._calibrate(); J=json.load(open(os.path.expanduser("~/hanwell-lm/tests/sanity/hanwell.json")))["clip_character"]["loudness"]["real_dis"]; X=[]
for q in J:
    d,_=sf.read(os.path.expanduser("~/hanwell-lm/")+q); d=d if d.ndim==1 else d[:,0]; X.append(d[:6*FS])
def st(n,z,i):
    an,b=n-1,n; vA=[dr[an],dr[an]+FA[an]*(dr[b]-dr[an]),dr[b]]; vB=[ho[an],ho[an]+FB[an]*(ho[b]-ho[an]),ho[b]]; D0=dekD(1,0); P0=dekE(1,0)+dekF(1,0)
    np.savetxt(D_+"/s.txt",[(0.,vA[z]-dr[0],vB[z]-ho[0]+dekD(n,z)-D0,dekE(n,z)+dekF(n,z)-P0)],fmt="%.9f"); sf.write(D_+"/i.wav",X[i].astype("f4"),FS,subtype="FLOAT"); subprocess.run([W+exe,D_+"/i.wav",D_+"/o.wav",*KN],check=True,capture_output=True,env=dict(os.environ,HWSEQ=D_+"/s.txt",HW_THREADS="1")); y=sf.read(D_+"/o.wav")[0]; y=y[:,0] if y.ndim>1 else y; return PM.loudness(y)[0],20*np.log10(np.abs(y).max())
bad=0
for n in PN:
    v=np.array([[st(n,z,i) for i in range(4)] for z in range(3)]); lo,hi=np.minimum(v[0],v[2]),np.maximum(v[0],v[2]); dl=np.maximum(v[1,:,0]-hi[:,0],lo[:,0]-v[1,:,0]).max(); pk=(v[1,:,1]-hi[:,1]).max(); bad+=bool(dl>1 or pk>1); print(f"REST5 gain {GN:g} {n}-{n+1}: bridged against the two positions: loudness at most {dl:+.2f} LU outside them (limit 1), peak {pk:+.2f} dB over the higher (limit 1); from position to position {np.abs(v[2,:,0]-v[0,:,0]).max():.2f} LU",flush=True)
print(f"SUMMARY rest5 gain {GN:g} {os.environ.get('TREE')}: {bad} of {len(PN)} FAIL")
