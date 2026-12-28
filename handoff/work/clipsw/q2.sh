# hiss, bridged states on the final values
cd ~/hanwell-work; . clipsw/faS.sh; P=venv/bin/python
(cd noise; NC=12 ../$P hissrow.py ~/hanwell-work/$TREE/hw 14$TREE > hissrow_14$TREE.log 2>&1; ../$P hisscmp.py 14$TREE 131k | tail -3; NC=12 QUIET="9.6151,4.3 10,10" ../$P hissrow.py ~/hanwell-work/$TREE/hw ${TREE}q > hissrow_${TREE}q.log 2>&1; ../$P hisscmp.py ${TREE}q tSq | tail -3)
for g in 9.6151 10 5 0; do GAIN=$g $P clipsw/rest5.py $L14 $FA $FB 1 2 3 4 5 6 7 8 9 10; done; echo q2 done
