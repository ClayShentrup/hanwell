"""(1.4) the rulings ledger's count: rulings not yet fully in (any status column NOT IN or PARTLY).  python ledger.py [--list]"""
import os, re, sys
rows = []
for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "RULINGS.md")):
    c = [x.strip() for x in line.strip().strip("|").split("|")]
    if len(c) == 8 and c[0].isdigit():
        st = c[3:7]
        if any(re.match(r"(NOT IN|PARTLY|behavioral|OPEN)", s) for s in st): rows.append((c[0], c[2][:90], " / ".join(st)))
print(f"ledger: {len(rows)} rulings not yet in")
if "--list" in sys.argv:
    for n, w, s in rows: print(f"  {n:>3} {w:90s} {s}")
