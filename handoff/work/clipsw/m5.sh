# 3 ms: contact 2 for pairs 1 to 4, final values: engine maps with ONE deck late (A, B), then the netlist
cd ~/hanwell-work; P=venv/bin/python; . clipsw/faS.sh; LAG=3 TAG=W3 CASES=Alast,Afirst,Bfirst,Blast $P clipsw/eturn6.py $L14 $FA $FB 2 4 3 1
O=$(for c in Alast Afirst Bfirst Blast; do echo -n "${c}12,${c}02,"; done); LG=3 MT=W3 REL=.8 ONLY=$O $P clipsw/peak4.py 2 4 3 1; echo m5 done
