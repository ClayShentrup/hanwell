"""STUDY: the shared suite's own quarters check (all its measures) on evn/cli_pot20 for one knob, called directly: the suite's whole program wants a build stamp of the checked-out engine, which this test engine is not.  HWSC=.. midsuite.py KNOB"""
import sys,os,json; from concurrent.futures import ThreadPoolExecutor; S_=os.path.expanduser("~/hanwell-lm/tools"); sys.path.insert(0,S_); os.chdir(os.path.expanduser("~/hanwell-lm")); import amp_sanity as S
s=json.load(open(os.path.expanduser("~/hanwell-work/pub/tests/sanity/hanwell.json"))); s["quarter_knobs"]=[sys.argv[1]]; amp=S.Amp(s,os.environ.get("CLI",os.path.expanduser("~/hanwell-work/evn/cli_pot20"))); R=S.Report(); print("HWSC",os.environ.get("HWSC"))
with ThreadPoolExecutor(1) as pool: S.t_quarters(amp,R,pool,False,S.guitar_di())
