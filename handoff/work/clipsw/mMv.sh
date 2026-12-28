cd ~/hanwell-work; . clipsw/faS.sh; 
for j in 7:"4 3 2 1" 6:"5 6 7 8 9 10 4 3 2 1" 8:"5 6 7 8 9 10 4 3 2 1" 9:"5 6 7 8 4 3 2 1 9 10"; do STR=2 MASTER=10 GAIN=${j%%:*} CASES=Afirst,Bfirst TAG=Z${j%%:*} venv/bin/python clipsw/eturn6.py $L14 $FA $FB ${j#*:} | sed "s/^/gain ${j%%:*} master 10: /"; done; echo mMv done
