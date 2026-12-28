"""TEST BUILD of a tree's engine in which each Clip deck stands on a position of its own (HWD=A,B,D,E,F: positions, 1 to the last): every value comes from that tree's generated constants (hw/design.py), none from a tool.
HWD_ADD=drive,hold in dB: what parts off their values do to the drive op-amp's and the hold op-amp's gain. A position that does not exist, or a list of the wrong length, stops the program.   python decktest.py TREE  -> evn/cli_D_TREE (refused if the header isn't design.py's)"""
import sys,os,re,subprocess,shutil,hashlib; W=os.path.expanduser("~/hanwell-work/"); sys.path.insert(0,W+"clipsw"); import mkcli as MK; T=sys.argv[1]; S=f"{W}evn/src_D_{T}"
def build(T):
    S=f"{W}evn/src_D_{T}"; h=subprocess.run([sys.executable,"-c","import design; print(design.header(),end='')"],cwd=f"{W}{T}/hw",capture_output=True,text=True); assert h.returncode==0,h.stderr[-400:]
    assert h.stdout==open(f"{W}{T}/source/dsp/HanwellCircuit.h").read(),f"{T}: HanwellCircuit.h is not what hw/design.py writes: run design.py first"
    exe=f"{W}evn/cli_D_{T}"; key=hashlib.sha256((h.stdout+MK.key(W+T,f"{W}{T}/extern/rootstock/include",())+open(__file__).read()).encode()).hexdigest()
    if os.path.exists(exe+".key") and open(exe+".key").read()==key: return exe
    shutil.rmtree(S,ignore_errors=True); os.makedirs(S); [subprocess.run(["cp","-R",f"{W}{T}/{d}",S+"/"+d],check=True) for d in ("source","tools")]; p=S+"/source/dsp/Hanwell.h"; s=open(p).read()
    def sub(a,b):
        nonlocal s; assert s.count(a)==1,(a,s.count(a)); s=s.replace(a,b)
    sub("const double gDb = at(dr);","""struct DeckTest { double p[5], add[2] = {0, 0}; bool on = false; };
          static const DeckTest dt = [] { DeckTest o; const char* e = std::getenv("HWD"); const char* q = std::getenv("HWD_ADD"); char x;
              if (e && *e) { if (std::sscanf(e, "%lf,%lf,%lf,%lf,%lf%c", o.p, o.p + 1, o.p + 2, o.p + 3, o.p + 4, &x) != 5) { std::fprintf(stderr, "HWD: five positions wanted\\n"); std::exit(3); }
                  for (double v : o.p) if (v < 1 || v > CLIP_N || v != std::floor(v)) { std::fprintf(stderr, "HWD: no position %g\\n", v); std::exit(3); } o.on = true; }
              if (q && *q && std::sscanf(q, "%lf,%lf%c", o.add, o.add + 1, &x) != 2) { std::fprintf(stderr, "HWD_ADD: two figures wanted\\n"); std::exit(3); } return o; }();
          auto dk = [&](const double* t, int d) { return dt.on ? t[(int)dt.p[d] - 1] : at(t); };
          const double gDb = dk(dr, 0) + dt.add[0];""")
    sub("(at(ho) + holdLawDb(at(HOLD_RB), gainA)) / 20)","(dk(ho, 1) + dt.add[1] + holdLawDb(dk(HOLD_RB, 2), gainA)) / 20)"); sub("std::pow(10.0, at(po) / 20) * xfade(at(CLIP_HPT),","std::pow(10.0, dk(po, 3) / 20) * xfade(dk(CLIP_HPT, 4),"); s="#include <cstdio>\n#include <cstdlib>\n"+s if not s.startswith("#pragma once") else s.replace("#pragma once","#pragma once\n#include <cstdio>\n#include <cstdlib>",1); open(p,"w").write(s)
    MK.build(S,exe,inc=f"{W}{T}/extern/rootstock/include"); open(exe+".key","w").write(key); return exe
def const(T,name):   # one array of that tree's constants
    m=re.search(rf"constexpr double {name}\[(\d+)\] = \{{(.*?)\}};",open(f"{W}{T}/source/dsp/HanwellCircuit.h").read()); v=[float(x) for x in m[2].split(",")]; assert len(v)==int(m[1]); return v
if __name__=="__main__": print(build(T),"positions",len(const(T,"CLIP_RF")),"deck D",const(T,"HOLD_RB"))
