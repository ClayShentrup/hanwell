"""One way to build a test engine: its tables solved once here, from the same sources, by the tree's own recorder (tools/hanwell_tables.cpp), and put INSIDE the program, so no file on disk can go with the wrong engine. The program replays them through hw::useTables(), which checks every value they come from, and stops (exit 4) if it turns any down. One thread.
build(src, exe, extra=[]): src holds source/ and tools/; include = Rootstock's.   python mkcli.py TREE EXE [flags]
python mkcli.py check EXE_NEW EXE_PLAIN: ten renders, bit for bit"""
import sys,os,subprocess,tempfile,hashlib,shutil,time
FL=["-O3","-DNDEBUG","-DJK_MAX_THREADS=1","-std=c++20"]; H="hw::useTables("
def sources(src,inc): return sorted(os.path.join(d,f) for r in (src+"/source/dsp",src+"/tools",inc) for d,_,fs in os.walk(r,followlinks=False) for f in fs if f.endswith((".h",".cpp",".hpp")))
def key(src,inc,extra):
    h=hashlib.sha256(); h.update(open(os.path.abspath(__file__),"rb").read()); h.update(subprocess.run(["clang++","--version"],capture_output=True).stdout); h.update(repr(FL+list(extra)).encode())
    for f in sources(src,inc): h.update(os.path.basename(f).encode()); h.update(open(f,"rb").read())
    return h.hexdigest()
def build(src,exe,extra=(),inc=None):
    src=os.path.abspath(src); exe=os.path.abspath(exe); inc=inc or src+"/extern/rootstock/include"; k=key(src,inc,extra)
    if os.path.exists(exe) and os.path.exists(exe+".id") and open(exe+".id").read()==k: return exe
    D=tempfile.mkdtemp(prefix="mkcli_")
    try:
        c=["nice","-n",str(max(0,10-os.nice(0))),"clang++",*FL,*extra,"-I",inc]; subprocess.run(c+[src+"/tools/hanwell_tables.cpp","-o",D+"/rec"],check=True); subprocess.run([D+"/rec",D+"/t.bin"],check=True,stdout=subprocess.DEVNULL)
        s=open(src+"/tools/hanwell_cli.cpp").read(); a="int main(int argc, char** argv) {"; assert s.count(a)==1; s=s.replace(a,'extern "C" const unsigned char hwt_a[], hwt_z[];\n'+a+f'\n    if (!{H}hwt_a, (size_t)(hwt_z - hwt_a))) {{ std::fprintf(stderr, "the tables inside this program are not its sources\' own\\n"); return 4; }}')
        # the program's includes are relative to tools/: compiled from the tree's own folder through -iquote
        open(D+"/cli.cpp","w").write(s); u="_" if sys.platform=="darwin" else ""; se="__DATA,__const" if u else ".rodata"; open(D+"/t.s","w").write(f'.section {se}\n.globl {u}hwt_a, {u}hwt_z\n.p2align 4\n{u}hwt_a:\n.incbin "{D}/t.bin"\n{u}hwt_z:\n.byte 0\n'+("" if u else '.section .note.GNU-stack,"",@progbits\n'))   # (handoff copy) Linux as well as macOS
        subprocess.run(c+["-iquote",src+"/tools",D+"/cli.cpp",D+"/t.s","-o",exe+".new"],check=True); os.replace(exe+".new",exe); open(exe+".id","w").write(k); return exe
    finally: shutil.rmtree(D)
def check(new,old):
    import numpy as np, soundfile as sf
    D=tempfile.mkdtemp(prefix="mkcli_"); DI=os.path.expanduser("~/hanwell-lm/tests/reference/signals/"); R=[f for f in sorted(os.listdir(DI)) if f.endswith(".flac")][:4]; bad=0; tn=to=0
    C=[(0,"gain=9.6151 clip=1 master=4.3 sag=3.8737"),(1,"gain=9.6151 clip=1 master=10 sag=10"),(2,"gain=5 clip=0 master=10 sag=5"),(3,"gain=2 clip=10 master=4.3 sag=0"),(0,"gain=10 clip=7 master=10 bass=10 middle=10 treble=10"),(1,"gain=0 clip=3 master=10 bright=0"),(2,"gain=7 clip=5 master=2 cabmode=0 feedback=0"),(3,"gain=9.6151 clip=2 presence=10 feedback=10 cabmode=0"),(0,"gain=9 clip=4 echo=5 reverb=5"),(2,"gain=8 clip=9 master=7 trim=6 cabmode=0")]
    try:
        for i,(r,k) in enumerate(C):
            x,fs=sf.read(DI+R[r]); sf.write(D+"/i.wav",x[fs:fs*4],fs,subtype="FLOAT"); H_=[]
            for e in (new,old): t=time.time(); subprocess.run([e,D+"/i.wav",D+"/o.wav",*k.split()],check=True,capture_output=True); d=time.time()-t; H_.append(open(D+"/o.wav","rb").read()); tn+=d*(e==new); to+=d*(e==old)
            same=H_[0]==H_[1]; bad+=not same; y,_=sf.read(D+"/o.wav"); print(f"  {i+1} {R[r]} {k}: {'the same file' if same else 'DIFFERS'}, {20*np.log10(np.std(y)+1e-12):.1f} dB rms",flush=True)
        print(f"MKCLI check: {10-bad} of 10 renders bit for bit the same; {tn:.1f} s against {to:.1f} s: {'pass' if not bad else 'FAIL'}")
    finally: shutil.rmtree(D)
    return bad
if __name__=="__main__":
    if sys.argv[1]=="check": sys.exit(check(*sys.argv[2:4])>0)
    print(build(sys.argv[1],sys.argv[2],sys.argv[3:]))
