cd ~/hanwell-work; . clipsw/faS.sh; 
for j in 9.6151:"5 6 7 8 9 10" 4:"5 6 7 8 9 10" 3:"5 6 10" 5:"5 6 10" 7:"5 6 7 8 9 10"; do STR=2 MASTER=10 GAIN=${j%%:*} CASES=Alast,Afirst,Bfirst,Blast TAG=Z${j%%:*} venv/bin/python clipsw/eturn6.py $L14 $FA $FB ${j#*:} | sed "s/^/gain ${j%%:*} master 10: /"; done; echo mMz done
