#!/bin/zsh
# (2026-12-16) after the guard's first pass: the power-on straight from the rail (what the feeds add), then the swing audit with its
# quiet lead-in (settle checked at its end) and a window 4 feed time constants into the playing
P=~/hanwell-work/venv/bin/python; I=~/hanwell-work/integA; export HW_THREADS=1
nice -n 15 $P -u $I/lfcheck.py onnodf "gain=10,master=5,jubilee=10" > $I/lfcheck_onnodf.log 2>&1
nice -n 15 $P -u $I/jswing.py 1 > $I/jswing.log 2>&1
