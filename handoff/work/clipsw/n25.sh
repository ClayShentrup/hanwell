# decks D and E alone late at 10-11 once more, contacts now matched by time (peak4.py)
cd ~/hanwell-work; 
O=$(for c in Elast Efirst Dlast Dfirst; do for u in 0 1; do for h in 1 2 3 4; do echo -n "$c$u$h,"; done; done; done)
for g in 10 9.6151 0; do ONLY=$O GAIN=$g MT=S$g TREE=land21 REL=.8 venv/bin/python clipsw/peak4.py 10 | sed "s/^/gain $g D E: /"; done; echo n23 done
