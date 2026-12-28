cd ~/hanwell-work; . clipsw/faS.sh; 

for g in 3 5; do MASTER=10 GAIN=$g CASES=Alast,Afirst,Bfirst,Blast TAG=M$g venv/bin/python clipsw/eturn6.py $L14 $FA $FB 9 | sed "s/^/gain $g master 10: /"; done
echo mMx done
