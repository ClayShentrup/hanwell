"""Size in dB of every contact's move, deck by deck: dstep.py  (env GAIN, TREE; ladder, FA, FB as eturn5)"""
import sys,os; src=open(os.path.expanduser("~/hanwell-work/clipsw/eturn5.py")).read(); exec(src[:src.index("def turn(")])
print(f"gain {GN:g} {TR_}: dB at the make / break going up; hold+D+E+F = what moves with deck B")
for n in range(1,11):
    a=n-1; A=[FA[a]*(dr[n]-dr[a]),(1-FA[a])*(dr[n]-dr[a])]; B=[FB[a]*(ho[n]-ho[a]),(1-FB[a])*(ho[n]-ho[a])]; f=lambda g:[g(n,1)-g(n,0),g(n,2)-g(n,1)]; D,E,F=f(dekD),f(dekE),f(dekF)
    print(f"{n}-{n+1}: A {A[0]:+.2f} {A[1]:+.2f}  B {B[0]:+.2f} {B[1]:+.2f}  D {D[0]:+.2f} {D[1]:+.2f}  E {E[0]:+.2f} {E[1]:+.2f}  F {F[0]:+.2f} {F[1]:+.2f}  | B+D+E+F {B[0]+D[0]+E[0]+F[0]:+.2f} {B[1]+D[1]+E[1]+F[1]:+.2f}  F late: {B[0]+D[0]+E[0]:+.2f} {B[1]+D[1]+E[1]:+.2f}  E late: {B[0]+D[0]+F[0]:+.2f} {B[1]+D[1]+F[1]:+.2f}  D late: {B[0]+E[0]+F[0]:+.2f} {B[1]+E[1]+F[1]:+.2f}  only B {B[0]:+.2f} {B[1]:+.2f}")
