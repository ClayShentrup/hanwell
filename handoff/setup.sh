#!/bin/bash
# Sets up this pack on a plain Linux (or Mac) machine.   bash setup.sh REPO [hard]
#   REPO  folder of a clone that holds the branch handoff/1.4 (called rc14-switch in the notes) (its tip is the state of commit c621275; a squash is fine)
#         It must be a local branch there: git -C REPO checkout handoff/1.4. Another name: BRANCH=name bash setup.sh REPO
#   hard  also sets up the hard-pick checks (a second Python environment and longer stimulus files)
# Needs: git, clang++ (C++20), ngspice, ffmpeg, Python 3.10 to 3.13 with venv. See HANDOFF.md.
# The tools look for ~/hanwell-work and ~/hanwell-lm, so both become links to this pack.
set -eo pipefail
PACK=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$1" && pwd); HARD=$2
PUB=${HANWELL_PUBLIC:-https://github.com/ClayShentrup/hanwell}; ROOT=${ROOTSTOCK:-https://github.com/ClayShentrup/rootstock}
PY=${PYTHON:-python3}
for t in git clang++ ngspice ffmpeg $PY; do command -v $t >/dev/null || { echo "missing: $t"; exit 1; }; done
$PY -c "import sys; sys.exit(not (3,10)<=sys.version_info[:2]<=(3,13))" || { echo "needs Python 3.10 to 3.13 (PYTHON=python3.12 bash setup.sh ..)"; exit 1; }
for n in work:hanwell-work hanwell-lm:hanwell-lm; do l="$HOME/${n#*:}"; if [ -L "$l" ] || [ ! -e "$l" ]; then ln -sfn "$PACK/${n%%:*}" "$l"; else echo "$l exists and is not a link: stop"; exit 1; fi; done
cd "$PACK"
[ -d public ] || git clone -q "$PUB" public; git -C public checkout -q refs/tags/v1.3.2; git -C public submodule -q update --init extern/rootstock                      # the released amp: recordings and the 1.3.2 engine
mkdir -p hanwell-lm/extern; [ -d hanwell-lm/extern/rootstock ] || { git clone -q "$ROOT" hanwell-lm/extern/rootstock; git -C hanwell-lm/extern/rootstock checkout -q 4f500b1; }
[ -e hanwell-lm/tests/reference ] || ln -s ../../public/tests/reference hanwell-lm/tests/reference
cd work; mkdir -p evn tmp.noindex split/r expand14/gapr recordings clipsw/scrkeep
for t in land16 land21 eng1; do [ -d $t ] || { git clone -q "$REPO" $t; git -C $t checkout -q -B work-$t "origin/${BRANCH:-handoff/1.4}"; [ $t = land16 ] || git -C $t apply --whitespace=nowarn "$PACK/patches/${t}_from_tip.patch"; }; done   # land16 = the branch's tip; eng1 = what "lad.py make" builds a new ladder on
[ -d venv ] || $PY -m venv venv; venv/bin/pip -q install "numpy==2.2.6" "scipy==1.14.1" "soundfile==0.14.0" "pyloudnorm==0.2.0" PyYAML
venv/bin/python - <<'P'
# the playing the switch tools use: the four public recordings, a second of silence after each
import subprocess,os,numpy as np,soundfile as sf
R=["the-puzzle-remains-lead","shape-of-the-almost-rhythm","shape-of-the-almost-chorus-lead","red-rocks-riff"]; X=[]
for r in R:
    o=f"recordings/{r}.wav"
    if not os.path.exists(o): subprocess.run(["ffmpeg","-loglevel","error","-y","-i",f"../public/docs/play/recordings/{r}.opus","-ac","1","-ar","48000","-c:a","pcm_f32le",o],check=True)
    X.append(sf.read(o)[0])
np.save("expand14/gapr/x.npy",np.concatenate([np.r_[q,np.zeros(48000)] for q in X]).astype("f4")); np.save("expand14/gapr/starts.npy",np.cumsum([0]+[len(q)+48000 for q in X])); print("recordings ready")
P
I=$PACK/hanwell-lm/extern/rootstock/include
venv/bin/python -c "import sys; sys.path.insert(0,'clipsw'); import mkcli; print(mkcli.build('evn/src_eturn5','evn/cli_eturn5',inc='$I'))"      # the engine that turns the switch
venv/bin/python clipsw/decktest.py land21                                                                                                      # evn/cli_D_land21, for the hold
[ -x evn/cli_H_rel132 ] || clang++ -O3 -DNDEBUG -DJK_MAX_THREADS=1 -std=c++20 -I ../public/extern/rootstock/include ../public/tools/hanwell_cli.cpp -o evn/cli_H_rel132         # 1.3.2, with the rootstock version that release pins
if [ "$HARD" = hard ]; then
    mkdir -p harder/iso harder/t5; [ -d harder/iso/v ] || $PY -m venv harder/iso/v; harder/iso/v/bin/pip -q install "mosqito==1.2.1" "numpy==2.2.6" "scipy==1.14.1" "soundfile==0.14.0" "matplotlib==3.10.9" "pandas==2.3.3" "openpyxl==3.1.5" "pyuff==2.5.3"
    clang++ -O2 -std=c++20 -I land21/source/dsp -I "$I" harder/inv131.cpp -o harder/inv131      # 1.3.2's knob numbers for a 1.4 setting; build it again from the tree you judge
    for c in slopes nl; do clang -O2 -ffp-contract=off -shared -fPIC harder/$c.c -o harder/$c.so -lm; done; harder/iso/v/bin/python harder/slopesc.py | tail -1
    [ -f harder/picks.wav ] || venv/bin/python harder/picks.py gen
    [ -f harder/rr/i.wav ] || venv/bin/python - <<'P'
# phm.py's stream: ends.py's picks one after another (the first lines of rr.py)
import sys,os,json; H=os.path.abspath("harder"); __file__=H+"/ends.py"; sys.argv=["ends.py",H+"/../evn/cli_H_rel132","x","0"]; exec(open(H+"/ends.py").read().split("def judge(")[0])
old=json.load(open(H+"/rr/pos.json")); assert json.loads(json.dumps(pos))==old,"the picks don't stand where the stored tables have them"; sf.write(H+"/rr/i.wav",x,FS,subtype="FLOAT"); print("rr/i.wav ready")
P
fi
echo "setup done. First check: cd ~/hanwell-work && venv/bin/python clipsw/fitL.py   (must print 'even spread reaches 0.93..')"
