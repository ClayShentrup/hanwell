# single-deck maps on the new values (f12Z4, faQ.sh): mP.sh "GAIN:pairs:cases" ..   tag Q<gain>
cd ~/hanwell-work; . clipsw/faQ.sh; for j in "$@"; do IFS=: read g ps cs <<< "$j"; for n in $(echo $ps | tr , ' '); do GAIN=$g CASES=$cs TAG=Q$g nice -n 0 venv/bin/python clipsw/eturn6.py $L14 $FA $FB $n | sed "s/^/gain $g: /"; done; done
