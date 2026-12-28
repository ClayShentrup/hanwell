# single-deck maps on the new values (f12Z3, faP.sh): mP.sh "GAIN:pairs:cases" ..   tag P<gain>
cd ~/hanwell-work; . clipsw/faP.sh; for j in "$@"; do IFS=: read g ps cs <<< "$j"; for n in $(echo $ps | tr , ' '); do GAIN=$g CASES=$cs TAG=P$g nice -n 0 venv/bin/python clipsw/eturn6.py $L14 $FA $FB $n | sed "s/^/gain $g: /"; done; done
