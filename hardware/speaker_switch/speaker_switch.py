"""The family's speaker switch (UH-20, Hanwell, Rickhouse, Rindu): a shared block, plain parts only, that replaces the speaker relay.
  - two N-channel MOSFETs, common source, in the speaker's hot lead (Infineon IRLB4030PbF, 100 V, logic level);
  - a photovoltaic MOSFET driver floating their gates (Vishay VOM1271, integrated fast turn-off). Its LED is sunk by the amp's own
    protection (power-up delay, mains loss, DC detector) where a relay coil was;
  - a bidirectional TVS across the switch for the inductive break (Vishay SMBJ..CA, chosen by rail).
Wiring rules (README.md): single-throw only; global feedback and any current sense taken at the amp output (a, before the switch);
total on-resistance <= 50 mOhm hot; every driver / detector transistor >= 80 V VCEO (MMBT5551); the detector's base feed sized so
the common-base (negative) leg can sink it.

Self-contained (no imports from any amp; first written for UH-20 power05, 2026-12-10):
  models(corner, i_led, tamb, smooth)  the switch's parts as SPICE text (VOM1271 subcircuit, IRLB4030 card); smooth=True: the opt-in
                                       smooth W1 / S1 for whole-amp convergence (see models())
  support_models()                     the driver / detector parts (2N5551 Fairchild card, 1N4148 NXP card, BZX79C12 / C18)
  subckt(rail_hi, corner, ..)          ".SUBCKT SPKSW la lk a b": la / lk the LED (anode / cathode), a the amp side, b the speaker side
  tvs_for(rail_hi)                     the SMBJ..CA whose standoff covers the rail (reservoir at +10 % mains, no load)
  design(rail_nom, rail_hi, ..)        RLED, the LED current over +/-10 % mains, RLED's dissipation
  detector(topology, **kw)             a reference protection netlist driving the LED: "uh20" or "rickhouse" (see the function)
  rds_table(..), vds_table(..)         the data-sheet checks
  bom(rail_nom, rail_hi, topology)     BOM lines with their data-sheet citations
  verify.py                            the verifier (checks 1-5 and the detector's DC threshold sweep)

Sources (the makers' own data sheets; each number below names its table or figure):
  VOM1271: Vishay doc. 83469 rev. 1.9 (08-Aug-2023): Electrical Characteristics (VOC 7.8 V min / 8.4 typ at IF 10 mA, 8.1 / 8.7 /
    8.9 typ at 5 / 20 / 30 mA; ISC 6.0 uA min / 15 typ at 10 mA; VF 1.2-1.6 V at 10 mA; IF max 50 mA), Switching (ton 53 / toff 65 us
    typ, 200 pF, IF 20 mA), Fig. 3 (ISC vs Tamb), Fig. 4 (VOC vs Tamb: about -36 mV/C), Fig. 9 (the bidirectional MOSFET driver
    application, this circuit). SPICE: Vishay's VOM1271.lib (spicemodelvom1271.zip, 23.10.2024), ported to ngspice below.
  IRLB4030PbF: Infineon data sheet rev. 2.1 (2026-08-12): V(BR)DSS 100 V min; RDS(on) 4.3 mOhm max at VGS 10 V, 4.5 mOhm max at
    VGS 4.5 V (TJ 25 C); VGS(th) 1.0-2.5 V; VGS +/-16 V max; EAS 305 mJ; RthJA 62 C/W; Ciss 11360 / Coss 670 / Crss 290 pF at 50 V;
    Fig. 4 (normalized RDS(on) vs TJ), Fig. 5 (capacitances), Fig. 7 (body diode), Fig. 10 (V(BR)DSS vs TJ). No vendor card is
    published for it: the VDMOS card below is fitted to those tables and figures.
  SMBJ..CA: Vishay General Semiconductor doc. 88392 (rev. 09-Jan-2024), Electrical Characteristics (VBR min / max at IT 1 mA,
    VWM, ID 1 uA at VWM, IPPM, VC at IPPM, 10/1000 us), Fig. 1 (peak pulse power vs pulse width), Fig. 2 (derating vs TJ).
  2N5551 / MMBT5551: onsemi MMBT5551/D rev. 3 (Sept 2021): VCEO 160 V, VCBO 180 V, IC 600 mA, hFE 80 min at 1 and 10 mA (250 max),
    30 min at 50 mA; SPICE: the Fairchild card printed on its 2N5551 / MMBT5551 data sheet. (onsemi lists its own TO-92 2N5551 as
    obsolete; the SOT-23 MMBT5551 is in production.)
  1N4148: NXP (Philips) SPICE model for the 1N4148 / 1N914. BZX79C12 / C18: onsemi BZX79C2V4/D rev. 5 (Dec 2023): VZ 11.4-12.7 /
    16.8-19.1 V at 5 mA, ZZ 25 / 45 ohm max.

SPDX-License-Identifier: AGPL-3.0-or-later"""
import math

VDSS = 100.0                  # IRLB4030 V(BR)DSS min, 25 C
VGS_MAX = 16.0                # IRLB4030 VGS absolute max
RDS_MAX_4V5 = 4.5e-3          # IRLB4030 RDS(on) max at VGS 4.5 V, TJ 25 C (the table)
RTHJA = 62.0                  # IRLB4030 junction to ambient, C/W (no heatsink)
# IRLB4030 Fig. 4, normalized RDS(on) vs TJ (digitised from the data sheet's curve)
RDS_TJ = [(-60, 0.50), (-40, 0.60), (-20, 0.70), (0, 0.84), (25, 1.00), (50, 1.10), (75, 1.22), (100, 1.39), (125, 1.60), (150, 1.85),
          (175, 2.45)]
# VOM1271: typical VOC by IF at 25 C (Electrical Characteristics), the minimum's distance below typical (7.8 vs 8.4 at 10 mA), and
# the temperature slope of Fig. 4 (10 mA: 10.4 V at -40 C, 5.3 V at 100 C)
VOC_TYP = [(5e-3, 8.1), (10e-3, 8.4), (20e-3, 8.7), (30e-3, 8.9)]
VOC_MIN_BELOW_TYP = 0.6
VOC_TC = -0.036
ISC_MIN_OVER_TYP = 6.0 / 15.0  # ISC min 6.0 uA against 15 typ at IF 10 mA
# Vishay SMBJ..CA (doc. 88392): name, VWM, VBR min, VBR max (IT 1 mA), IPPM (A), VC max at IPPM (V)
TVS = [("SMBJ28CA", 28, 31.1, 34.4, 13.2, 45.4), ("SMBJ30CA", 30, 33.3, 36.8, 12.4, 48.4), ("SMBJ33CA", 33, 36.7, 40.6, 11.3, 53.3),
       ("SMBJ36CA", 36, 40.0, 44.2, 10.3, 58.1), ("SMBJ40CA", 40, 44.4, 49.1, 9.3, 64.5), ("SMBJ43CA", 43, 47.8, 52.8, 8.6, 69.4),
       ("SMBJ45CA", 45, 50.0, 55.3, 8.3, 72.7)]
# SMBJ Fig. 1: peak pulse power (W) vs pulse width (s), and Fig. 2's safe-operating line (fraction vs initial TJ)
TVS_PPPM = [(1e-7, 40e3), (1e-6, 15e3), (1e-5, 6e3), (1e-4, 2e3), (1e-3, 0.6e3), (1e-2, 0.2e3)]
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
    """the smallest SMBJ..CA whose standoff (VWM, ID 1 uA max) is 10 % above the rail: an open switch then holds the whole DC fault
    with the TVS below its knee, with room for a mains surge. rail = the reservoir at +10 % mains with no load (the most the open
    switch can see)"""
    for t in TVS:
        if t[1] >= 1.1 * rail: return t
    raise ValueError(f"no SMBJ..CA in the table covers a {rail} V rail")


def voc(i_led, tamb, minimum=True):
    """the VOM1271's open-circuit output (the gate drive: the MOSFETs' gates draw only leakage, 100 nA max each) at an LED current
    and ambient: the typical table, less the minimum's 0.6 V, along Fig. 4's slope"""
    v = interp(VOC_TYP, i_led) + VOC_TC * (tamb - 25)
    return v - VOC_MIN_BELOW_TYP if minimum else v


def rds_table(i_led, tambs=(-40, 0, 25, 50, 70, 85, 100), i_rms=5.1):
    """the switch's on-resistance, datasheet worst case: RDS(on) max at VGS 4.5 V (the gate drive must be at least that: checked) times
    Fig. 4 at TJ = Tamb + the dissipation's rise (i_rms through one FET, no heatsink). Rows: (Tamb, VGS min, VGS max, TJ, total ohm)"""
    rows = []
    for ta in tambs:
        vmin, vmax = voc(i_led, ta, True), voc(i_led, ta, False) + VOC_MIN_BELOW_TYP   # max: typical + the same spread
        r1 = RDS_MAX_4V5 * interp(RDS_TJ, ta)
        for _ in range(4): r1 = RDS_MAX_4V5 * interp(RDS_TJ, ta + i_rms ** 2 * r1 * RTHJA)
        rows.append((ta, vmin, vmax, ta + i_rms ** 2 * r1 * RTHJA, 2 * r1))
    return rows


def vds_table(rails):
    """VDSS against twice each rail, and the TVS's clamp (VC max at IPPM) against VDSS. Rows: (rail, 2 x rail, VDSS, TVS, VC, margin)"""
    return [(r, 2 * r, VDSS, tvs_for(r)[0], tvs_for(r)[5], VDSS - tvs_for(r)[5]) for r in rails]


def models(corner="typ", i_led=17e-3, tamb_worst=70.0, smooth=False):
    """SPICE text for the switch's parts. corner "typ": Vishay's VOM1271 model (typical, 25 C), the IRLB4030 card at its typical RDS(on), the
    TVS at its mid breakdown. corner "worst": the VOM1271 at its minimum and tamb_worst (ISC x 6/15 x Fig. 3's fall, VOC per voc()),
    the IRLB4030 at RDS(on) max x Fig. 4 at tamb_worst + 10 C, the TVS at VBR max / VC max (the most voltage on the MOSFETs)

    smooth=True (opt-in, 2026-12-11): the VOM1271's two hard switches as smooth conductances, for whole-amp transients that stall on
    them. The default (smooth=False, Vishay's W1 / S1 as ported) stays the reference: verify.py checks it against the data sheet.
      W1 (the fast turn-off's sense switch): 0.1 ohm on, a tanh in the LED current centred at 1.675 uA, 0.3 uA wide, so N004 still
         falls below S1's 0.521 V threshold at about 1 uA of LED current, as the abrupt card's turn-off does (N004 rests at 0.990 V
         instead of 1.0 V).
      S1 (the turn-off switch): 1 ohm below 0.521 V, 100 Meg above, a 10 mV tanh.
    Known deviations from the abrupt card (verify.py, Rickhouse's rails, both corners):
      - turn-off early: LED off -> VGS 1.0 V in 81 us (85), slow off 59-60 us (65; the data sheet's toff 65 us typ);
      - MOSFET VDS peak at the break 0.3 V higher (44.9 / 46.0 V against 44.6 / 45.7 V; the clamp a - b identical);
      - the MOSFETs' break energy as verify.py reports it (the |V x I| integral over the clamp window) 0.06-0.10 mJ against
        0.12-0.39 mJ: that integral counts the Coss exchange as dissipation, and the abrupt S1's step rings more (both under 0.2 %
        of EAS 305 mJ);
      - otherwise identical to the printed digit, except at the numerical floor: check 3's 40 Hz residuals (below -166 dB) and one
        of check 6's trip times (4.92 against 4.93 s).
    Whole amp (Rickhouse, +rail short at Sag 10, power-up from cold to 6.6 s, actual time points): against the abrupt card on
    Hanwell's gear set, this variant on another gear set agreed: trip 98.54 against 98.55 ms, speaker 100 ms after the trip 69.5 mV
    in both, 41.0 against 41.2 V across the switch, TVS energy 0.93 against 0.92 mJ. Sharper versions (W1 at 1 mOhm or a 0.1 uA
    tanh; S1 with a 2-5 mV tanh) matched the turn-off to 1 us but stalled ngspice at the break."""
    vt = 0.025852
    if corner == "typ":
        g1, pd_is = 0.0015, 8.377e-12
    else:
        isc_typ = 0.0015 * i_led                    # the model's own ISC (15 uA at 10 mA, as the table's typical)
        isc = isc_typ * ISC_MIN_OVER_TYP * (1 - 0.0045 * (tamb_worst - 25))   # Fig. 3: about -0.45 %/C at 10 mA
        g1 = 0.0015 * isc / isc_typ
        pd_is = isc / math.exp(voc(i_led, tamb_worst, True) / (22.5173 * vt))
    rfix = 3.51e-3 if corner == "typ" else 3.51e-3 * (RDS_MAX_4V5 / 3.6e-3) * interp(RDS_TJ, tamb_worst + 10)
    if smooth:
        s1 = "BS1 OM OP I = V(OM,OP) * (1e-8 + 0.5 * (1 - tanh((V(N004) - 0.521) / 0.01)))\n"
        w1 = "BW1 N003 N004 I = V(N003,N004) * (1e-8 + 5 * (1 + tanh((i(Vsense) - 1.675u) / 0.3u)))\n"
    else:
        s1, w1 = "S1 OM OP N004 0 FastTurnOff\n", "W1 N003 N004 Vsense CSW_1\n"
    return f"""* VOM1271 (Vishay's VOM1271.lib, 23.10.2024, ported to ngspice: the 13 series photodiodes (LTspice's n=13) as one diode with
*   N and RS x 13; nodes renamed; .backanno dropped; the LED's RS 1 uOhm -> 0.1 ohm: 1 uOhm stalls ngspice's timestep in a whole amp
*   (a 1e6 S conductance), and 0.1 ohm adds 1.7 mV to VF at 17 mA, inside the data sheet's 1.2-1.6 V.
*   The fast turn-off's sense switch W1: Ih 10 uA -> 9 uA (on above 19 uA, off below 1 uA). Vishay's It = Ih puts its off threshold
*   at exactly 0 A, so the fast turn-off engaged only if the LED current went negative: a real driver's off-state leakage (pA from an
*   off Darlington) held it on and the gates bled down over seconds (in the whole amp: VGS still 2.0 V 17 s after a -28 V fault had
*   dumped the timing node). At 1 uA the LED gives about 1.5 nA of photocurrent (ISC / IF, 15 uA / 10 mA): it is off.
*   Checked against the data sheet (doc. 83469 rev. 1.9, p. 2, Switching Characteristics: toff 65 us typ, CL 200 pF, IF 20 mA, PW 2 ms;
*   p. 3, Fig. 5: toff about 60-70 us over IF 10-50 mA): with the LED ramped down over 2 ms and left at 0.1 uA (verifier check 5,
*   "slow off") the patched model takes VGS from the LED's 1 uA to 1.0 V in 65 us, typical and worst corners; the original never did
*   (4 ms observed); with the LED stepped to 0 V both take 85 us. In the whole amp (-28 V fault) 58 us from LED < 1 uA to VGS < 1 V.
*   The data sheet gives no turn-off discharge current: the turn-off switch is Vishay's own (S1, 1 ohm), unchanged. corner {corner}: G1 {g1:.6g} S/V, PD13 IS {pd_is:.6g})
.SUBCKT VOM1271 A K OP OM
D1 A N005 TS8510VA
Vsense N005 K 0
H1 N001 0 Vsense 1
R1 N002 N001 10k
C1 N002 0 160p
RDUMMY OM 0 1G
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
* IRLB4030PbF, fitted (no vendor card): transfer (Fig. 3, VDS 50 V: 10 / 53 / 121 / 201 / 470 / 761 A at VGS 2.4 / 2.6 / 2.8 / 3.0 /
*   3.6 / 4.2 V against the curve's 10 / 60 / 135 / 250 / 500 / 750), RDS(on) 3.6 / 3.5 mOhm at VGS 4.5 / 10 V (typ 3.6 / 3.4;
*   corner {corner}: total fixed part {rfix * 1e3:.3f} mOhm), Ciss / Coss / Crss 12.5 / 5.0 / 1.7 nF at 1 V, 11.4 / 1.5 / 0.48 at
*   10 V, 11.1 / 0.64 / 0.26 at 50 V (Fig. 5: 12.5 / 5.5 / 1.8, 11.8 / 1.55 / 0.50, 11.4 / 0.67 / 0.29), body diode 0.49 / 0.59 /
*   0.68 / 0.86 V at 0.1 / 1 / 10 / 100 A (Fig. 7: 0.5 / 0.58 / 0.67 / 0.85), breakdown 105 V at 250 uA (100 V min), RG 2.1 ohm
.model IRLB4030 VDMOS(Vto=2.4 Kp=5500 Rd={rfix / 2:.6g} Rs={rfix / 2:.6g} Rg=2.1 Cgs=11n Cgdmax=3.5n Cgdmin=0.21n A=0.45 Cjo=6.0n Vj=0.7 M=0.65
+ Is=3.5e-7 N=1.52 Rb=0.9m BV=105 IBV=250u)
"""


def tvs_model(t, corner="typ"):
    """one SMBJ..CA as two junctions back to back with a series resistance: VBR (at 1 mA) at its midpoint ("typ") or its maximum
    ("worst"), and VC at IPPM the table's maximum in both (the resistance takes the rest). Junction capacitance from Fig. 4 (about
    0.4 nF at 0 V for the 33-45 V types, two junctions in series)"""
    name, vwm, vbr_min, vbr_max, ippm, vc = t
    vbr = vbr_max if corner == "worst" else (vbr_min + vbr_max) / 2
    vt, nf, isf = 0.025852, 1.5, 1e-12
    vf = lambda i: nf * vt * math.log(i / isf + 1)
    bv = vbr - vf(1e-3)                                   # at 1 mA: the forward junction's drop + BV
    r = (vc - bv - vt * math.log(ippm / 1e-3) - vf(ippm)) / ippm
    return (f".model D{name} D(IS={isf:g} N={nf} BV={bv:.4f} IBV=1m NBV=1 CJO=0.8n M=0.33)\n", f"{r:.4f}")


def subckt(rail, corner="typ", name="SPKSW", i_led=17e-3, tamb_worst=70.0):
    """the switch as a subcircuit: SPKSW la lk a b. The two IRLB4030s' sources meet at s and their gates at g; the VOM1271 floats on
    them (its + output on g, - on s), as Vishay's Fig. 9. The TVS sits across a-b. Include models(corner) once in the netlist.
    rail = the reservoir at +10 % mains with no load (it picks the TVS)"""
    t = tvs_for(rail); tm, rt = tvs_model(t, corner)
    return f"""* {name}: the speaker switch (amp-blocks/speaker_switch): VOM1271 on the gates of two IRLB4030 (common source), {t[0]} across it
.SUBCKT {name} la lk a b
XDRV la lk g s VOM1271
MA a g s IRLB4030
MB b g s IRLB4030
DTA a t1 D{t[0]}
RTV t1 t2 {rt}
DTB b t2 D{t[0]}
{tm}.ENDS
"""


def support_models():
    """the driver / detector parts every topology here uses (sources in the module docstring)"""
    return """* 1N4148: NXP (Philips) 1N4148 / 1N914 SPICE model
.model D1N4148 D(IS=4.352n N=1.906 BV=110 IBV=0.0001 RS=0.6458 CJO=0.7048p VJ=0.869 M=0.03 FC=0.5 TT=3.48n)
* BZX79C12 / BZX79C18: onsemi BZX79C2V4/D rev. 5: VZ 11.4..12.7 / 16.8..19.1 V at 5 mA (BV the midpoint), ZZ 25 / 45 ohm max at 5 mA
*   (RS = ZZ less the junction's own 7.8 ohm), 65 / 47 pF at 0 V; NBV 1.5 a generic avalanche knee
.model BZX79C12 D(IS=1e-14 N=1 BV=12.05 IBV=5m NBV=1.5 RS=17 CJO=65p M=0.33)
.model BZX79C18 D(IS=1e-14 N=1 BV=17.95 IBV=5m NBV=1.5 RS=37 CJO=47p M=0.33)
* 2N5551 / MMBT5551: the Fairchild card as its data sheet prints it (VCEO 160 V; onsemi MMBT5551/D rev. 3)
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
    """the LED's resistor from the + reservoir (E24, 1 W) for i_led at the nominal rail, through a Darlington sink (vce_sink: two
    MMBT5551 saturated, about 0.75 V at 17 mA), and what it gives over the mains: rail_lo (default 0.9 x nominal: -10 % mains) to
    rail_hi (+10 %, no load). The VOM1271's IF is 50 mA max; the worst-case gate drive (rds_table) is checked at the lowest current"""
    rail_lo = rail_lo if rail_lo is not None else 0.9 * rail_nom
    rled = e24((rail_nom - vf - vce_sink) / i_led)
    i = lambda v: (v - vf - vce_sink) / rled
    return dict(rled=rled, i_nom=i(rail_nom), i_lo=i(rail_lo), i_hi=i(rail_hi), p_hi=i(rail_hi) ** 2 * rled,
                ok=i(rail_hi) <= 50e-3 and i(rail_lo) >= 5e-3, tvs=tvs_for(rail_hi)[0])


# reference protections that drive the LED. Interface nodes: po (the amp output, where the global feedback is taken: the switch's a
# side), vp (the + reservoir), 0, la / lk (the LED: connect them to the SPKSW instance); "uh20" also needs sta / stb (the
# transformer secondary's two ends, for its mains-loss sense)
UH20 = dict(rf=4.7e3, cf=220e-6, rqd=1e3, rqd1b=22e3, cac=4.7e-6, rac=10e3, rqb1=1e6, rqb2=100e3, rqbf=4.7e6, rqa=470e3, rqac=47.0,
            rtd=100e3, ctd=22e-6, dz="BZX79C18", rzr=10e3, rq1b=100e3, rq2b=47e3, rled=1.6e3)
RICKHOUSE = dict(rf=47e3, cf=22e-6, rl=100e3, cl=22e-6, rb=2.2e6, re=100e3, rled=1.5e3)


def detector(topology="rickhouse", **kw):
    """the protection that sinks the LED, as a netlist fragment (models: support_models()).
    "rickhouse" (Rickhouse design.DC_PROTECT, 2026-12-10; the simplest, no mains sense): po through rf into cf (bipolar electrolytic);
      + DC: a 2N5551 base on the filter, a 1N4148 in its emitter; - DC: a second 2N5551 common base, emitter on the filter. Both
      collectors pull the Darlington's base (rb from the delay node rl / cl on vp) down. The common-base leg must sink rb's whole
      current through rf: rb 2.2M (not 220k) puts the - trip near the + one.
    "uh20" (UH-20 supply.protection(), power05): a mains sense (two 1N4148 from the secondary into cac || rac) saturates Q_B, which
      holds Q_A (the timing node's dump) off; the timing node (rtd into ctd, 2.2 s) closes the switch through a BZX79C18 and a
      Darlington; the DC detector (rf into cf; Q_D1 / Q_D2 behind series 1N4148s and rqd) steals Q_B's base current, so a DC fault
      dumps the timing node exactly as a mains loss does. (UH-20's mute and reference fast start, also on the timing node, are left
      out: they are the amp's own.)
    kw overrides the topology's values (UH20 / RICKHOUSE)."""
    if topology == "rickhouse":
        p = dict(RICKHOUSE, **kw)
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
QPDR lk pdb pde Q2N5551
QPDS lk pde 0 Q2N5551
RPDE pde 0 {p['re']:g}
"""
    if topology == "uh20":
        p = dict(UH20, **kw)
        return f"""* speaker switch drive: UH-20's protection (amp-blocks/speaker_switch detector("uh20"))
DAC1 sta pracn D1N4148
DAC2 stb pracn D1N4148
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
RDDC po prdc {p['rf']:g}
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
    """BOM lines (qty, maker, part, description with its source, role). The switch, the LED's resistor, and the driver / detector
    transistors the wiring rules ask for (>= 80 V: MMBT5551)"""
    t = tvs_for(rail_hi); d = design(rail_nom, rail_hi, rail_lo, i_led)
    nq = 4 if topology == "rickhouse" else 6
    return [
        (1, "Vishay", "VOM1271T", "photovoltaic MOSFET driver with integrated fast turn-off, SOP-4, 3750 Vrms; VOC 7.8 V min / 8.4 typ at "
         "IF 10 mA, ISC 6 uA min / 15 typ, IF 50 mA max (Vishay doc. 83469 rev. 1.9, Electrical Characteristics)",
         f"floats the switch's gates on their common source (Fig. 9); its LED takes the relay coil's place ({d['i_nom'] * 1e3:.1f} mA)"),
        (2, "Infineon", "IRLB4030PBF", "N-MOSFET 100 V, RDS(on) 4.5 mOhm max at VGS 4.5 V (4.3 at 10 V), VGS +/-16 V, TO-220AB "
         "(Infineon data sheet rev. 2.1, 2026-08-12)", "the switch: back to back, common source, in the speaker's hot lead after the Zobel; "
         "no heatsink"),
        (1, "Vishay", f"{t[0]}-M3/52", f"bidirectional TVS, VWM {t[1]} V, VBR {t[2]}-{t[3]} V at 1 mA, VC {t[5]} V at {t[4]} A, 600 W "
         "10/1000 us, SMB (Vishay doc. 88392, Electrical Characteristics, Fig. 1)", "across the switch (drain to drain): clamps the "
         "speaker's inductive kick when it opens under current"),
        (1, "Yageo", f"FMP100FBF52-{rcode(d['rled'])}", f"{d['rled']:g} ohm, 1 %, 1 W metal film (Yageo FMP data sheet)",
         f"the LED's resistor from the + reservoir ({d['i_lo'] * 1e3:.1f}-{d['i_hi'] * 1e3:.1f} mA over +/-10 % mains; "
         f"{d['p_hi']:.2f} W at +10 %)"),
        (nq, "onsemi", "MMBT5551", "NPN, VCEO 160 V, VCBO 180 V, 600 mA, hFE 80-250 at 10 mA, SOT-23 (onsemi MMBT5551/D rev. 3)",
         "every driver and detector transistor (the family's >= 80 V rule)"),
    ]


def wiring_check(netlist, a="po", b="spk", feedback=(), speaker=()):
    """the wiring rules against an amp's netlist text (one element per line, nodes after the name; subcircuit instances' last field
    is their subcircuit). a / b: the switch's amp and speaker nodes; feedback: the names of the elements that take the global feedback
    or current sense off the output (each must touch a and not b); speaker: the speaker model's elements (the only ones allowed on b
    besides the switch). Returns a list of problems (empty: pass). Single-throw: nothing but the speaker may tie b to ground or a rail"""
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
