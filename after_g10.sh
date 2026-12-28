#!/bin/zsh
# (2026-12-16) one waiter: when the G10 chain (pid 84641) ends, run the drain-feed checks in its slot
while kill -0 84641 2>/dev/null; do sleep 30; done
~/hanwell-work/integA/rcchain.sh
