#!/bin/zsh
# (2026-12-16) the drain feeds: the low-frequency response and power-on, then the J201 stages' swing at the headroom audit's rows
P=~/hanwell-work/venv/bin/python; I=~/hanwell-work/integA; export HW_THREADS=1   # (all three under the settled-start guard, spiceguard.py)
nice -n 15 $P -u $I/lfcheck.py ac "gain=10,master=5,jubilee=10" "gain=10,master=10,jubilee=0" "gain=5,master=5,jubilee=5" > $I/lfcheck_ac.log 2>&1
nice -n 15 $P -u $I/lfcheck.py on "gain=10,master=5,jubilee=10" > $I/lfcheck_on.log 2>&1
nice -n 15 $P -u $I/jswing.py 1 > $I/jswing.log 2>&1
