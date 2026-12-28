"""pub's own texts and tests for the twelve-position Clip switch (0-11); run once, when the final engine goes into pub. pub12.py TREE"""
import sys,re
T=sys.argv[1]
def ed(p,prs):
    s=open(f"{T}/{p}").read()
    for a,b in prs:
        assert a in s,(p,a); s=s.replace(a,b)
    open(f"{T}/{p}","w").write(s); print(p,len(prs))
ed("source/PluginEditor.cpp",[("An 11-position switch.","A 12-position switch."),("from 1 to 10 more","from 1 to 11 more")])
ed("README.md",[("An 11-position switch","A 12-position switch"),("From 1 to 10","From 1 to 11")])
ed("tests/hanwell_tests.cpp",[('{"jubilee", 10}','{"jubilee", 11}'),('{"jubilee", 10 * u()}','{"jubilee", 11 * u()}'),("clip 10","clip 11"),("Clip 10","Clip 11"),("s.pos > 10","s.pos > 11")])
ed("tests/pair_table_test.cpp",[("p.jubilee = 10","p.jubilee = 11")])
