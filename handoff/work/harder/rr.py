"""Renders for the hard-pick rule: ends.py's stream at the settings the rule must judge, every output kept.  python rr.py   -> harder/rr/TAG_m_gG_MM_bB_tT_cC.wav + rr/pos.json"""
import os,sys,json,subprocess
H=os.path.dirname(os.path.abspath(__file__)); sys.argv=["ends.py",H+"/../evn/cli_H_land6","x","0"]; exec(open(H+"/ends.py").read().split("def judge(")[0]); R=H+"/rr"; os.makedirs(R,exist_ok=True); sf.write(R+"/i.wav",x,FS,subtype="FLOAT"); json.dump(pos,open(R+"/pos.json","w"))
A=[(10,10,b,10) for b in (0,5,10)]+[(8,10,0,10)]+[(10,10,0,t) for t in (7.7,8.5,9,9.5)]+[(10,10,10,9.5),(10,9,0,10),(10,9.5,0,10)]
J=[("land6",m,*a,1) for a in A for m in (0,1,2,3)]+[("rel132",m,*a,4.7) for a in A for m in (0,1)]+[("rel132",m,g,10,0,10,0) for g in (10,8) for m in (0,1)]
for tag,m,g,M,b,t,c in J:
    o=f"{R}/{tag}_{m}_g{g:g}_M{M:g}_b{b:g}_t{t:g}_c{c:g}.wav"
    if os.path.exists(o): continue
    p=subprocess.run([f"{H}/../evn/cli_H_{tag}",R+"/i.wav",o+".new.wav",f"clip={c}","sag=0",f"gain={g}",f"master={M}",f"bass={b}",f"treble={t}",(f"cab={m}" if tag=="rel132" else f"cabmode={m}"),"echo=0","reverb=0"],capture_output=True,text=True,env=dict(os.environ,HW_THREADS="1")); assert p.returncode==0,p.stderr[-300:]
    os.replace(o+".new.wav",o); print(os.path.basename(o),flush=True)
print("rr done")
