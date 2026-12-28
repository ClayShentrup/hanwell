cd ~/hanwell-work; 
bash clipsw/m5.sh
TREE=land21 venv/bin/python clipsw/peakF.py $(for f in clipsw/ps_9.6151_*.log clipsw/ps_0_*.log clipsw/ps_10_*.log; do v=$(grep PEAK2 $f | tail -1 | sed 's/.*: \([0-9.]*\) .*/\1/'); b=$(basename $f .log); b=${b#ps_}; [ $(echo "${v:-0} >= .87" | bc) = 1 ] && echo $f ${b%_*} ${b#*_}; done); echo after24 done
