cd ~/hanwell-work; A=Alast,Afirst,Bfirst,Blast; D=Flast,Ffirst,Elast,Efirst; P=venv/bin/python
$P -W ignore clipsw/pot20.py treble middle feedback gain
bash clipsw/mS.sh 10:10:Dlast,Dfirst,Elast,Efirst 0:10:Dlast,Dfirst,Elast,Efirst 9.6151:10:Dlast,Dfirst,Elast,Efirst 0:5,4,3,2,1:$A
. clipsw/faS.sh; for g in 1 2; do for n in 9 5 $([ $g = 2 ] && echo 8 7 10); do MASTER=10 GAIN=$g CASES=$A TAG=M$g $P clipsw/eturn6.py $L14 $FA $FB $n | sed "s/^/gain $g master 10: /"; done; done
for g in 3 4 1 0; do $P clipsw/lad.py hold land21 $g 4.3 his; done; for g in 2 3 4 5 1 0 9.6151 10; do $P clipsw/holdpct.py $g; done; $P clipsw/gainmove.py land21 5 9.6151 10 4 3 2 1 0; for g in 2 3 4; do $P clipsw/lad.py hold land21 $g 4.3 his 5 8 11; done; echo low hold done
for g in 10 9.6151 5; do $P clipsw/lad.py hold land21 $g 4.3 his 8; done; echo ends done
bash clipsw/mS.sh 0:5,4,3,2,1:$D
bash clipsw/mQ.sh 10:8:$A 9.6151:9,8:$D 0:9,8:$D 3:9,8:$A 6:9,8:$A 3:9,8:$D 6:9,8:$D 10:9,8:$D
bash clipsw/mP.sh 10:6,7:$A 9.6151:7,6:$D 0:7,6:$D 10:7,6:$D 9.6151:5,3,2,1,4:Elast,Efirst 10:3,4,5,1,2:Bfirst 6:5,3,7:Afirst,Bfirst,Blast; echo p8 done
