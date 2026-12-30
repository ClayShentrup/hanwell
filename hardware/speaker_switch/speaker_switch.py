"""The family's speaker switch (UH-20, Hanwell, Rickhouse, Rindu): a shared block, plain parts only, that replaces the speaker relay.
  - two N-channel MOSFETs, common source, in the speaker's hot lead (Texas Instruments CSD19536KCS, 100 V, TO-220; IRLB4030PbF until the R186/softsw family port);
  - a photovoltaic MOSFET driver floating their gates (Vishay VOM1271, integrated fast turn-off). Its LED is sunk by the amp's own
    protection (power-up delay, mains loss, DC detector) where a relay coil was, shunted by RLDK (47k) so hot off-state leakage cannot
    hold the fast turn-off closed;
  - a soft gate (softsw): RGX (30k) from the driver's + output to the gates and CGX (0.47 uF film) gate to source, so the switch opens
    gently (VGS 4.5 to 1.0 V in ~21 ms, tau 14 ms) while staying inside the CSD19536KCS SOA on a stuck-output break;
  - a bidirectional TVS across the switch for the inductive break (Vishay SMCJ..CA, chosen by rail).
Wiring rules (README.md): single-throw only; global feedback and any current sense taken at the amp output (a, before the switch);
total on-resistance <= 50 mOhm hot; protection transistors BC846B/BC856B (65 V VCEO, low hot leakage).

Self-contained (no imports from any amp; ported from UH-20's spk_switch.py):
  models(corner, i_led, tamb, smooth)  the switch's parts as SPICE text (VOM1271 subcircuit, CSD19536KCS card); smooth=True: opt-in
                                       smooth W1 / S1 for whole-amp convergence
  support_models()                     the driver / detector parts (2N5551 Fairchild card, 1N4148 NXP card, BZX79C12 / C18)
  subckt(rail_hi, corner, ..)          ".SUBCKT SPKSW la lk a b": la / lk the LED (anode / cathode), a the amp side, b the speaker side
  tvs_for(rail_hi)                     the SMCJ..CA whose standoff covers the rail (reservoir at +10 % mains, no load)
  design(rail_nom, rail_hi, ..)        RLED, the LED current over +/-10 % mains, RLED's dissipation
  detector(topology, **kw)             a reference protection netlist driving the LED: "uh20" or "rickhouse"
  rds_table(..), vds_table(..), soa_i(..)  the data-sheet checks
  bom(rail_nom, rail_hi, topology)     BOM lines with their data-sheet citations

Sources (the makers' own data sheets; each number below names its table or figure):
  VOM1271: Vishay doc. 83469 rev. 1.9 (08-Aug-2023): Electrical Characteristics (VOC 7.8 V min / 8.4 typ at IF 10 mA, 8.1 / 8.7 /
    8.9 typ at 5 / 20 / 30 mA; ISC 6.0 uA min / 15 typ at 10 mA; VF 1.2-1.6 V at 10 mA; IF max 50 mA), Switching (ton 53 / toff 65 us
    typ, 200 pF, IF 20 mA), Fig. 3 (ISC vs Tamb), Fig. 4 (VOC vs Tamb: about -36 mV/C), Fig. 9 (the bidirectional MOSFET driver
    application, this circuit). SPICE: Vishay's VOM1271.lib (spicemodelvom1271.zip, 23.10.2024), ported to ngspice below.
  CSD19536KCS: Texas Instruments SLPS485C (January 2014, revised May 2024): BVDSS 100 V min; RDS(on) 2.5 / 3.2 mOhm typ / max at VGS
    6 V and 2.3 / 2.7 at 10 V (ID 100 A, 25 C); VGS(th) 2.1 / 2.5 / 3.2 V at 250 uA; VGS +/-20 V; TJ -55..175 C; RthJC 0.4, RthJA 62 C/W;
    Ciss / Coss / Crss 9250 / 1820 / 47 pF at 50 V; Fig. 4-3 (transfer), Fig. 4-5 (capacitances), Fig. 4-6 (VGS(th) vs Tc), Fig. 4-7
    (RDS(on) vs VGS), Fig. 4-8 (normalized RDS(on) vs Tc), Fig. 4-9 (body diode), Fig. 4-10 (SOA, Tc 25 C, single pulse). TI SLUAAO2
    (March 2023), section 5, eq. 1: the SOA current derated linearly to Tc, I(Tc) = I(25) (TJmax - Tc) / (TJmax - 25).
  SMCJ..CA: Vishay General Semiconductor doc. 88394 (rev. 09-Jan-2024), Electrical Characteristics (VBR min / max at IT 1 mA,
    VWM, ID 1 uA at VWM, IPPM, VC at IPPM, 10/1000 us), Fig. 1 (peak pulse power vs pulse width), Fig. 2 (derating vs TJ).
  The soft gate's CGX: a 0.47 uF film capacitor (polyester, 63 V): its value does not fall with the 8-11 V of gate bias as an X7R's would.
  1N4148: NXP (Philips) SPICE model for the 1N4148 / 1N914. BZX79C12 / C18: onsemi BZX79C2V4/D rev. 5 (Dec 2023).

SPDX-License-Identifier: AGPL-3.0-or-later"""
import math

VDSS = 100.0                  # CSD19536KCS BVDSS min, 25 C (SLPS485C)
VGS_MAX = 20.0                # CSD19536KCS VGS absolute max
RDS_MAX_6V = 3.2e-3           # CSD19536KCS RDS(on) max at VGS 6 V, ID 100 A, TA 25 C
VTH_MAX = 3.2                 # CSD19536KCS VGS(th) max at 250 uA, 25 C
VTH_MIN = 2.1                 # and min
TJ_MAX = 175.0
RTHJA = 62.0                  # CSD19536KCS junction to ambient, C/W (no heatsink)
# CSD19536KCS Fig. 4-8, normalized RDS(on) vs Tc at VGS 6 V, ID 100 A
RDS_TJ = [(-55, 0.65), (-25, 0.775), (0, 0.885), (25, 1.00), (50, 1.14), (75, 1.29), (100, 1.46), (125, 1.635), (150, 1.84),
          (175, 2.06)]
# CSD19536KCS Fig. 4-6, VGS(th) typ vs Tc at 250 uA
VTH_TJ = [(-55, 2.95), (-25, 2.80), (0, 2.66), (25, 2.50), (50, 2.32), (75, 2.15), (100, 1.95), (125, 1.75), (150, 1.50), (175, 1.24)]
# fitted card's RDS(on) at 5 A against gate overdrive VGS - VGS(th)
RDS_OD = [(2.0, 3.16), (2.5, 2.78), (2.75, 2.68), (3.0, 2.62), (3.5, 2.51), (5.0, 2.39), (7.5, 2.30)]
# CSD19536KCS Fig. 4-10 (Tc 25 C, single pulse, RthJC max 0.4 C/W), log10 I = b + a log10 VDS (100 us / 1 ms / 10 ms / DC)
SOA = [(1e-4, 4.178, -1.428), (1e-3, 3.517, -1.430), (1e-2, 3.077, -1.432), (None, 2.781, -1.431)]
# soft gate (UH-20 softsw / R186): 30k + 0.47 uF film
RGX, CGX = 30e3, 0.47e-6
# VOM1271: typical VOC by IF at 25 C, minimum distance below typical, and temperature slope of Fig. 4
VOC_TYP = [(5e-3, 8.1), (10e-3, 8.4), (20e-3, 8.7), (30e-3, 8.9)]
VOC_MIN_BELOW_TYP = 0.6
VOC_TC = -0.036
ISC_MIN_OVER_TYP = 6.0 / 15.0  # ISC min 6.0 uA against 15 typ at IF 10 mA
# Vishay SMCJ..CA (doc. 88394): name, VWM, VBR min, VBR max (IT 1 mA), IPPM (A), VC max at IPPM (V)
TVS = [("SMCJ28CA", 28, 31.1, 34.4, 33.0, 45.4), ("SMCJ30CA", 30, 33.3, 36.8, 31.0, 48.4), ("SMCJ33CA", 33, 36.7, 40.6, 28.1, 53.3),
       ("SMCJ36CA", 36, 40.0, 44.2, 25.8, 58.1), ("SMCJ40CA", 40, 44.4, 49.1, 23.3, 64.5), ("SMCJ43CA", 43, 47.8, 52.8, 21.6, 69.4),
       ("SMCJ45CA", 45, 50.0, 55.3, 20.6, 72.7)]
# SMCJ Fig. 1: peak pulse power (W) vs pulse width (s), and Fig. 2's safe-operating line (fraction vs initial TJ)
TVS_PPPM = [(1e-7, 100e3), (1e-6, 36e3), (1e-5, 12e3), (1e-4, 4.3e3), (1e-3, 1.5e3), (1e-2, 0.55e3)]
TVS_DERATE = [(25, 1.0), (150, 0.0)]


def interp(tab, x, log=False):
    """linear interpolation in a [(x, y)] table (log=True: log-log), held at the ends"""
    if x <= tab[0][0]: return tab[0][1]
    if x >= tab[-1][0]: return tab[-1][1]
    for (x0, y0), (x1, y1) in zip(tab, tab[1:]):
        if x0 <= x <= x1:
            if log: return math.exp(math.log(y0) + (math.log(y1) - math.log(y0)) * (math.log(x) - math.log(x0)) / (math.log(x1) - math.log(x0)))
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def tvs_for(rail):
    """the smallest SMCJ..CA whose standoff (VWM, ID 1 uA max) is 10 % above the rail: an open switch then holds the whole DC fault
    with the TVS below its knee, with room for a mains surge. rail = the reservoir at +10 % mains with no load"""
    for t in TVS:
        if t[1] >= 1.1 * rail: return t
    raise ValueError(f"no SMCJ..CA in the table covers a {rail} V rail")


def voc(i_led, tamb, minimum=True):
    """the VOM1271's open-circuit output at an LED current and ambient: the typical table, less the minimum's 0.6 V, along Fig. 4's slope"""
    v = interp(VOC_TYP, i_led) + VOC_TC * (tamb - 25)
    return v - VOC_MIN_BELOW_TYP if minimum else v


def rds_max(vgs, tj):
    """one CSD19536KCS's data-sheet worst RDS(on) at a gate drive and junction temperature"""
    od = vgs - (VTH_MAX + interp(VTH_TJ, tj) - interp(VTH_TJ, 25))
    if od < RDS_OD[0][0]: return float("inf")
    return RDS_MAX_6V * interp(RDS_TJ, tj) * max(1.0, interp(RDS_OD, od) / interp(RDS_OD, 6.0 - VTH_MAX))


def rds_table(i_led, tambs=(-40, 0, 25, 50, 70, 85, 100), i_rms=5.1):
    """the switch's on-resistance, datasheet worst case: rds_max() at the driver's lowest VOC and TJ = Tamb + dissipation rise.
    Rows: (Tamb, VGS min, VGS max, TJ, total ohm)"""
    rows = []
    for ta in tambs:
        vmin, vmax = voc(i_led, ta, True), voc(i_led, ta, False) + VOC_MIN_BELOW_TYP
        r1 = rds_max(vmin, ta)
        for _ in range(4): r1 = rds_max(vmin, ta + i_rms ** 2 * r1 * RTHJA)
        rows.append((ta, vmin, vmax, ta + i_rms ** 2 * r1 * RTHJA, 2 * r1))
    return rows


def soa_i(vds, tp, tc=80.0):
    """the CSD19536KCS's SOA current at VDS for a single pulse tp (Fig. 4-10, log-log between its lines; from 10 ms to DC by 100 ms),
    derated to the case temperature tc (TI SLUAAO2 eq. 1)"""
    li = lambda k: SOA[k][1] + SOA[k][2] * math.log10(vds)
    if tp <= SOA[0][0]: lg = li(0)
    elif tp >= SOA[2][0]: lg = li(2) + (li(3) - li(2)) * min(math.log10(tp / SOA[2][0]), 1.0)
    else:
        k = 0 if tp < SOA[1][0] else 1
        lg = li(k) + (li(k + 1) - li(k)) * math.log10(tp / SOA[k][0]) / math.log10(SOA[k + 1][0] / SOA[k][0])
    return 10 ** lg * (TJ_MAX - tc) / (TJ_MAX - 25)


def vds_table(rails):
    """VDSS against twice each rail, and the TVS's clamp (VC max at IPPM) against VDSS. Rows: (rail, 2 x rail, VDSS, TVS, VC, margin)"""
    return [(r, 2 * r, VDSS, tvs_for(r)[0], tvs_for(r)[5], VDSS - tvs_for(r)[5]) for r in rails]


def models(corner="typ", i_led=17e-3, tamb_worst=70.0, smooth=False, vth=None):
    """SPICE text for the switch's parts (VOM1271 + CSD19536KCS). smooth=True: opt-in smooth W1 / S1 conductances for whole-amp convergence."""
    vt = 0.025852
    if corner == "typ":
        g1, pd_is = 0.0015, 8.377e-12
    else:
        isc_typ = 0.0015 * i_led
        isc = isc_typ * ISC_MIN_OVER_TYP * (1 - 0.0045 * (tamb_worst - 25))
        g1 = 0.0015 * isc / isc_typ
        pd_is = isc / math.exp(voc(i_led, tamb_worst, True) / (22.5173 * vt))
    tj = 25.0 if corner == "typ" else tamb_worst + 10
    rfix = 2.18e-3 if corner == "typ" else RDS_MAX_6V * interp(RDS_TJ, tj) - 0.33e-3
    vth25 = vth if vth is not None else (2.5 if corner == "typ" else VTH_MAX)
    vto = 3.7374 + (vth25 - 2.5) + (interp(VTH_TJ, tj) - interp(VTH_TJ, 25))
    if smooth:
        s1 = "BS1 OM OP I = V(OM,OP) * (1e-8 + 0.5 * (1 - tanh((V(N004) - 0.521) / 0.01)))\n"
        w1 = "BW1 N003 N004 I = V(N003,N004) * (1e-8 + 5 * (1 + tanh((i(Vsense) - 1.675u) / 0.3u)))\n"
    else:
        s1, w1 = "S1 OM OP N004 0 FastTurnOff\n", "W1 N003 N004 Vsense CSW_1\n"
    return f"""* VOM1271 (Vishay VOM1271.lib ported to ngspice; RDUMMY 10Meg per LEDGER #76; corner {corner}: G1 {g1:.6g} S/V, PD13 IS {pd_is:.6g})
.SUBCKT VOM1271 A K OP OM
D1 A N005 TS8510VA
Vsense N005 K 0
H1 N001 0 Vsense 1
R1 N002 N001 10k
C1 N002 0 160p
RDUMMY OM 0 10Meg
G1 OM OP N002 0 {g1:.6g}
D2 OP OM PD13
{s1}V1 N003 0 1
R2 N004 0 10
C3 N004 0 10u
{w1}.model TS8510VA D(IS=59.194E-18 N=1.6363 RS=0.1 IKF=10.526E-3 CJO=1.0000E-12 M=.3333 VJ=.75 BV=100 IBV=100.00E-6 TT=5.0000E-9)
.model PD13 D(IS={pd_is:.6g} N=22.5173 RS=208 IKF=9)
.model FastTurnOff SW(Ron=100Meg Roff=1 VT=521mV VH=0)
.model CSW_1 CSW(Ron=1m Roff=100Meg It=10uA Ih=9uA)
.ENDS
* CSD19536KCS (TI SLPS485C, May 2024), fitted VDMOS card (UH-20 spk_switch.py). corner {corner}: VGS(th) {vth25:.2f} V at 25 C, fixed R {rfix * 1e3:.3f} mOhm, TJ {tj:.0f} C (Vto {vto:.4f})
.model CSD19536 VDMOS(Vto={vto:.4f} Kp=1334.2 ksubthres=0.21079 Rd={rfix * 0.616:.6g} Rs={rfix * 0.384:.6g} Rg=1.4 lambda=0.001 Cgs=9.2n
+ Cgdmax=1.4n Cgdmin=0.04n A=0.1 Cjo=14n Vj=0.7 M=0.48 Is=1e-11 N=1 Rb=1.1m BV=105 IBV=250u)
"""


def tvs_model(t, corner="typ"):
    """one SMCJ..CA as two junctions back to back with a series resistance: VBR (at 1 mA) at its midpoint ("typ") or its maximum
    ("worst"), and VC at IPPM the table's maximum in both. Junction capacitance from Fig. 4 (about 2 nF at 0 V)"""
    name, vwm, vbr_min, vbr_max, ippm, vc = t
    vbr = vbr_max if corner == "worst" else (vbr_min + vbr_max) / 2
    vt, nf, isf = 0.025852, 1.5, 1e-12
    vf = lambda i: nf * vt * math.log(i / isf + 1)
    bv = vbr - vf(1e-3)
    r = (vc - bv - vt * math.log(ippm / 1e-3) - vf(ippm)) / ippm
    return (f".model D{name} D(IS={isf:g} N={nf} BV={bv:.4f} IBV=1m NBV=1 CJO=2n M=0.33)\n", f"{r:.4f}")


def subckt(rail, corner="typ", name="SPKSW", i_led=17e-3, tamb_worst=70.0, rgx=RGX, cgx=CGX, fast=False):
    """the switch as a subcircuit: SPKSW la lk a b. The two CSD19536KCS's sources meet at s and their gates at g; the VOM1271 floats
    on them (its + output through RGX 30k to g, - on s; CGX 0.47 uF film from g to s: the soft gate). The SMCJ..CA TVS sits across a-b."""
    t = tvs_for(rail); tm, rt = tvs_model(t, corner)
    gate = f"XDRV la lk gd s VOM1271\nRGX gd g {rgx:g}\nCGX g s {cgx:g}\n" if rgx else "XDRV la lk g s VOM1271\n"
    fst = ("* the fast opening's VO617A-3: LED fa -> 0, phototransistor across CGX\nVFL fa fl 0\nDFL fl 0 TCETLED\n"
           "BFP s fpb I=0.5/242.6*max(I(VFL),0)\nQFP g fpb s TCETQ\nRFPE fpb s 10Meg\n") if fast else ""
    return f"""* {name}: the speaker switch (amp-blocks/speaker_switch, UH-20 R186): VOM1271 on two CSD19536KCS (common source){f', soft gate {rgx / 1e3:g}k / {cgx * 1e6:g} uF' if rgx else ''}, {t[0]} across it
.SUBCKT {name} la lk a b{' fa' if fast else ''}
{gate}{fst}MA a g s CSD19536
MB b g s CSD19536
DTA a t1 D{t[0]}
RTV t1 t2 {rt}
DTB b t2 D{t[0]}
{tm}.ENDS
"""


def support_models():
    """the driver / detector parts every topology here uses"""
    return """* 1N4148: NXP (Philips) 1N4148 / 1N914 SPICE model
.model D1N4148 D(IS=4.352n N=1.906 BV=110 IBV=0.0001 RS=0.6458 CJO=0.7048p VJ=0.869 M=0.03 FC=0.5 TT=3.48n)
* BZX79C12 / BZX79C18: onsemi BZX79C2V4/D rev. 5
.model BZX79C12 D(IS=1e-14 N=1 BV=12.05 IBV=5m NBV=1.5 RS=17 CJO=65p M=0.33)
.model BZX79C18 D(IS=1e-14 N=1 BV=17.95 IBV=5m NBV=1.5 RS=37 CJO=47p M=0.33)
* 2N5551 / MMBT5551: the Fairchild card as its data sheet prints it (VCEO 160 V)
.model Q2N5551 NPN(Is=2.511f Xti=3 Eg=1.11 Vaf=100 Bf=242.6 Ne=1.249 Ise=2.511f Ikf=.3458 Xtb=1.5 Br=3.197 Nc=2 Isc=0 Ikr=0 Rc=1
+ Cjc=4.883p Mjc=.3047 Vjc=.75 Fc=.5 Cje=18.79p Mje=.3416 Vje=.75 Tr=1.202n Tf=560p Itf=50m Vtf=5 Xtf=8 Rb=10)
"""


E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1]


def e24(x):
    d = 10 ** math.floor(math.log10(x)); return min((v * d for v in E24 + [10.0]), key=lambda v: abs(v - x))


def rcode(r):
    """Yageo's value code: 1600 -> 1K6, 2200 -> 2K2, 470 -> 470R"""
    if r < 1e3: return f"{r:g}R"
    k = r / 1e3; i = int(k); f = round((k - i) * 10)
    return f"{i}K{f}" if f else f"{i}K"


def design(rail_nom, rail_hi, rail_lo=None, i_led=17e-3, vf=1.45, vce_sink=0.75):
    """the LED's resistor from the + reservoir (E24, 1 W) for i_led at the nominal rail, through a Darlington sink"""
    rail_lo = rail_lo if rail_lo is not None else 0.9 * rail_nom
    rled = e24((rail_nom - vf - vce_sink) / i_led)
    i = lambda v: (v - vf - vce_sink) / rled
    return dict(rled=rled, i_nom=i(rail_nom), i_lo=i(rail_lo), i_hi=i(rail_hi), p_hi=i(rail_hi) ** 2 * rled,
                ok=i(rail_hi) <= 50e-3 and i(rail_lo) >= 5e-3, tvs=tvs_for(rail_hi)[0])


UH20 = dict(rf=4.7e3, cf=220e-6, rqd=1e3, rqd1b=22e3, cac=4.7e-6, rac=10e3, rqb1=562e3, rqb2=56.2e3, rqbf=2.7e6, rqa=470e3, rqac=470.0,
            rtd=100e3, ctd=22e-6, dz="BZX79C18", rzr=10e3, rq1b=68e3, rq2b=47e3, rled=2.0e3, rldk=47e3)
RICKHOUSE = dict(rf=22e3, cf=47e-6, rl=243e3, cl=3.9e-6, rb=221e3, re=100e3, rled=1.5e3, rldk=47e3)


def detector(topology="rickhouse", **kw):
    """the protection that sinks the LED, as a netlist fragment. RLDK (47k across la-lk, UH-20 2026-12-25) carries hot off-state leakage
    past the VOM1271 LED so the fast turn-off always releases cleanly at 70 C."""
    if topology == "rickhouse":
        p = dict(RICKHOUSE, **kw)
        rldk = f"RLDK la lk {p['rldk']:g}\n" if p.get("rldk") else ""
        return f"""* speaker switch drive: Rickhouse's detector and delay (amp-blocks/speaker_switch detector("rickhouse"))
RPDF po pdf {p['rf']:g}
CPDF pdf 0 {p['cf']:g}
QPD1 pdb pdf pd1e Q2N5551
DPD1 pd1e 0 D1N4148
QPD2 pdb 0 pdf Q2N5551
RPDL vp pdl {p['rl']:g}
CPDL pdl 0 {p['cl']:g}
RPDB pdl pdb {p['rb']:g}
RLED vp lr {p['rled']:g}
VLED lr la 0
{rldk}QPDR lk pdb pde Q2N5551
QPDS lk pde 0 Q2N5551
RPDE pde 0 {p['re']:g}
"""
    if topology == "uh20":
        p = dict(UH20, **kw)
        rldk = f"RLDK la lk {p['rldk']:g}\n" if p.get("rldk") else ""
        return f"""* speaker switch drive: UH-20's protection (amp-blocks/speaker_switch detector("uh20"))
DAC1 sta pracn D1N4007
DAC2 stb pracn D1N4007
CAC pracn 0 {p['cac']:g}
RAC pracn 0 {p['rac']:g}
RQB1 pracn prqbb {p['rqb1']:g}
RQB2 prqbb 0 {p['rqb2']:g}
RQBF prt prqbb {p['rqbf']:g}
QB prqab prqbb 0 Q2N5551
RQA vp prqab {p['rqa']:g}
QA prqac prqab 0 Q2N5551
RQAC prt prqac {p['rqac']:g}
RTD vp prt {p['rtd']:g}
CTD prt 0 {p['ctd']:g}
DZR przr prt {p['dz']}
RZR przr prq1b {p['rzr']:g}
RQ1B prq1b 0 {p['rq1b']:g}
QR1 lk prq1b prq2b Q2N5551
QR2 lk prq2b 0 Q2N5551
RQ2B prq2b 0 {p['rq2b']:g}
RLED vp lr {p['rled']:g}
VLED lr la 0
{rldk}RDDC po prdc {p['rf']:g}
CDDC prdc 0 {p['cf']:g}
RQD1 prdc prd1r {p['rqd']:g}
DQD1 prd1r prd1b D1N4148
RQD1B prd1b 0 {p['rqd1b']:g}
QD1 prqbb prd1b 0 Q2N5551
RQD2 prdc prd2r {p['rqd']:g}
DQD2 prd2e prd2r D1N4148
QD2 prqbb 0 prd2e Q2N5551
"""
    raise ValueError(f"unknown topology {topology!r}: 'rickhouse', 'uh20', or bring your own fragment (README.md)")


def bom(rail_nom, rail_hi, topology="rickhouse", rail_lo=None, i_led=17e-3):
    """BOM lines (qty, maker, part, description with its source, role)."""
    t = tvs_for(rail_hi); d = design(rail_nom, rail_hi, rail_lo, i_led)
    nq = 4 if topology == "rickhouse" else 6
    return [
        (1, "Vishay", "VOM1271T", "photovoltaic MOSFET driver with integrated fast turn-off, SOP-4, 3750 Vrms (Vishay doc. 83469 rev. 1.9)",
         f"floats the switch's gates on their common source (Fig. 9); its LED takes the relay coil's place ({d['i_nom'] * 1e3:.1f} mA)"),
        (2, "Texas Instruments", "CSD19536KCS", "N-MOSFET 100 V, RDS(on) 3.2 mOhm max at VGS 6 V (2.7 at 10 V), VGS(th) 2.1-3.2 V, VGS +/-20 V, TO-220 (SLPS485C, May 2024)",
         "the switch: back to back, common source, in the speaker's hot lead after the Zobel; no heatsink; Fig. 4-10 SOA covers soft-gate linear-region break"),
        (1, "Yageo", "MFR-25FBF52-30K", "30k, 1 %, 1/4 W metal film", "RGX: soft-gate resistor from VOM1271 + output to MOSFET gates"),
        (1, "WIMA", "MKS2C034701A00KSSD", "0.47 uF, 63 V, 10 %, polyester film", "CGX: soft-gate capacitor from gates to common source"),
        (1, "Yageo", "MFR-25FBF52-47K", "47k, 1 %, 1/4 W metal film", "RLDK: shunt across VOM1271 LED so hot off-state leakage cannot hold fast turn-off closed"),
        (1, "Vishay", f"{t[0]}-M3/52", f"bidirectional TVS, VWM {t[1]} V, VBR {t[2]}-{t[3]} V at 1 mA, VC {t[5]} V at {t[4]} A, 1500 W 10/1000 us, SMC (Vishay doc. 88394)",
         "across the switch (drain to drain): clamps the speaker's inductive kick when it opens under current"),
        (1, "Yageo", f"FMP100FBF52-{rcode(d['rled'])}", f"{d['rled']:g} ohm, 1 %, 1 W metal film (Yageo FMP data sheet)",
         f"the LED's resistor from the + reservoir ({d['i_lo'] * 1e3:.1f}-{d['i_hi'] * 1e3:.1f} mA over +/-10 % mains; {d['p_hi']:.2f} W at +10 %)"),
        (nq, "onsemi", "BC846B", "NPN, VCEO 65 V, VCBO 80 V, 100 mA, ICBO 15 nA max at 25 C, SOT-23 (onsemi BC846ALT1/D)",
         "driver and detector transistors (low hot leakage)"),
    ]


def wiring_check(netlist, a="po", b="spk", feedback=(), speaker=()):
    """the wiring rules against an amp's netlist text."""
    bad, els = [], {}
    for ln in netlist.splitlines():
        f = ln.split()
        if not f or f[0][0] in "*.+": continue
        n = f[1:-1] if f[0][0] in "XxQqMm" else f[1:3]
        if f[0][0] in "Qq": n = f[1:4]
        if f[0][0] in "Mm": n = f[1:4]
        els[f[0].upper()] = n
    for e in feedback:
        n = els.get(e.upper())
        if n is None: bad.append(f"feedback element {e} not in the netlist")
        elif a not in n or b in n: bad.append(f"feedback element {e} on {n}: must touch {a} (before the switch), not {b}")
    sw = [k for k, n in els.items() if a in n and b in n and k[0] == "X"]
    if len(sw) != 1: bad.append(f"expected one switch instance between {a} and {b}, found {sw}")
    allowed = {e.upper() for e in speaker} | set(sw)
    for k, n in els.items():
        if b in n and k not in allowed: bad.append(f"{k} {n} on the speaker side: only the switch and the speaker may connect there")
    return bad
