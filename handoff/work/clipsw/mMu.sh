cd ~/hanwell-work; . clipsw/faS.sh; 
for j in 6.53:"5 6 7 8 9 10 4 3 2 1" 7.4:"5 6 7 8 9 10 4 3 2 1" 6.78:"5 6 7 8 9 10 4 3 2 1" 2.5:"5 6 7 8 9 10 4 3" 1:"6 7 8 10" 0:"5 7 8 9 10 6"; do STR=2 MASTER=10 GAIN=${j%%:*} CASES=Afirst,Bfirst TAG=Z${j%%:*} venv/bin/python clipsw/eturn6.py $L14 $FA $FB ${j#*:} | sed "s/^/gain ${j%%:*} master 10: /"; done; echo mMu done
