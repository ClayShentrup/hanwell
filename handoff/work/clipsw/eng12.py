"""Clip's switch at any length, engine and plug-in: python eng12.py TREE. The count comes from the generated header (CLIP_N), so no number of positions stands in the code; the ladder's values are not touched."""
import sys,os,re; T=os.path.expanduser("~/hanwell-work/")+sys.argv[1]; 
def ed(f,*r):
    p=f"{T}/{f}"; s=open(p).read()
    for a,b in r: assert s.count(a)==1,(f,a,s.count(a)); s=s.replace(a,b)
    open(p,"w").write(s)
ed("source/dsp/Hanwell.h",
 ("clampd(np.jubilee, 0, 10));   // (1.4) Clip is an 11-position switch","clampd(np.jubilee, 0, hwc::CLIP_N));   // (1.4) Clip is a 12-position switch"),
 ("static double clipDeck(const double* t, double s) { s = clampd(s, 1, 10) - 1; const int i = std::min(8, (int)s);","static double clipDeck(const double* t, double s) { s = clampd(s, 1, hwc::CLIP_N) - 1; const int i = std::min(hwc::CLIP_N - 2, (int)s);"),
 ("double dr[10], ho[10], po[10];","double dr[CLIP_N], ho[CLIP_N], po[CLIP_N];"),("for (int i = 0; i < 10; ++i) { dr[i] = dbOf(CLIP_RF[i]","for (int i = 0; i < CLIP_N; ++i) { dr[i] = dbOf(CLIP_RF[i]"),
 ("// Clip (1.4, an 11-position switch)","// Clip (1.4, a 12-position switch)"),("// (1.4) Clip's switch positions 1-10:","// (1.4) Clip's switch positions 1-11:"),
 ("(C: position 0 lights A, 1-10 light B,","(C: position 0 lights A, 1-11 light B,"),("}   // 1-10: the hold; the fade","}   // 1-11: the hold; the fade"),("position 0 lights A (the wiper drives the gate), 1-10 B","position 0 lights A (the wiper drives the gate), 1-11 B"))
ed("source/PluginProcessor.cpp",("An 11-position switch: the same 0-10 range in steps of 1","A 12-position switch: 0 to 11 in steps of 1"),('"Clip", NormalisableRange<float>(0.f, 10.f, 1.f)','"Clip", NormalisableRange<float>(0.f, (float)hwc::CLIP_N, 1.f)'))
ed("source/dsp/HanwellMigrate.h",("from 1.4's eleven positions","from 1.4's twelve positions"))
ed("hw/design.py",('    out.append("}"); return',"""    out.append(f"constexpr int CLIP_N = {len(D['CLIP_RF'])};   // the Clip switch's positions above 0"); out.append("}"); return"""))
print(sys.argv[1],"engine and plug-in: any length")
