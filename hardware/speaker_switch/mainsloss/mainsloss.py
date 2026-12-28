"""DRAFT, not committed (2026-12-15, from Hanwell 1.4's power-off work; the block's commit is pending).

The family's rule: every amp's speaker switch opens on loss of mains. detector("uh20") already does (its own mains sense dumps its
timing node). detector("rickhouse") had no mains sense: the switch stayed closed at power-off until the + reservoir could no longer
light the VOM1271's LED, seconds later, and stayed closed through any off period shorter than that. This adds a mains-loss input to the
simple topology, so the block has one rule with two realisations: "uh20" senses the secondary itself; "rickhouse" takes a sense node
`mns` that the amp supplies from whatever it already has.

The dump (both polarities): a BSS138 (QPMA's place) with its drain on the delay node pdl through 47 ohm, plus a 1N4148 from the
Darlington's base pdb to that drain. The diode opens the switch as soon as the BSS138 turns on: pdb is pulled to about 0.7 V, against
the Darlington's 1.2-1.3 V (with the zener in rb, below). The 47 ohm discharges the delay capacitor, so the turn-on delay restarts
when the mains comes back. The gate is pulled up from vp through RPMT 3.9M; while the mains is present the sense holds it below its
threshold (BSS138: 0.8 to 1.5 V at 1 mA). A MOSFET, so the sense carries no base current: the whole dump draws tens of microamps
from it, and an amp can take the sense from a supply whose own timing matters (Hanwell's LM3886 mute hold: 33 uA, most of it through the gate clamp; the first draft's
NPN on 16k drew 2.1 mA from it and brought the mute forward from about 70-78 to 45-52 ms).

  sense="neg": mns is a negative supply from the secondary that collapses with the mains, e.g. an LM3886 mute-hold supply (Hanwell: two
    1N4148 from the main secondary into 4.7 uF || 10k, about -34 V). RPMB 1M from the gate to mns; a 1N4148 from ground to the gate
    keeps it within -0.6 V. Gate = (vp RPMB + mns RPMT) / (RPMT + RPMB): the dump turns on when mns rises past about -7 V (vp 34 V).
    One MOSFET, two resistors, two diodes.
  sense="pos": mns is a positive sense (as UH-20's: two 1N4148 from the secondary into 4.7 uF || 10k). QPMB (MMBT5551) holds the
    gate down while mns > about 6.6 V (1M / 100k divider); RPMG 1M from the gate to ground with RPMT. One MOSFET, one transistor,
    four resistors, one diode. (Not yet simulated.)

And in both: a BZX79C12 in series with rb (2.2M), cathode on the delay node, so the Darlington needs pdl above about 13 V: the switch
cannot reclose as the reservoirs die, whatever the dump does at the end.

python mainsloss.py   prints the fragments.  SPDX-License-Identifier: AGPL-3.0-or-later"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import speaker_switch as sw

MAINS = dict(rpmt=3.9e6, rpmb=1e6, rpmg=1e6, rpmac=47.0, rpmb1=1e6, rpmb2=100e3, dz="BZX79C12")


def models(vto=1.3):
    """the dump's BSS138 (onsemi BSS138/D rev. 7: VGS(th) 0.8 / 1.3 / 1.5 V at 1 mA, -2 mV/K; RDS(on) 0.7 typ / 3.5 max at 10 V;
    Ciss 27 / Crss 6 pF; VDSS 50 V, VGS +-20 V) as a level-1 fit with its body diode and capacitances as parts: KP from 0.7 ohm
    at 10 V (the typical part; 3.5 ohm still dumps 22 uF in under a millisecond through 47 ohm)"""
    return (f".subckt BSS138X d g s\nM1 d g s s BSS138L1 W=1 L=1\nDB s d DBSS138\nCGS g s 21p\nCGD g d 6p\nCDS d s 7p\n.ends\n"
            f".model BSS138L1 NMOS(level=1 VTO={vto:g} KP=0.164 LAMBDA=0.01 RD=0.05 RS=0.05)\n"
            ".model DBSS138 D(Is=1e-12 N=1.1 Rs=0.5 BV=50 Cjo=10p)\n")


def mains_dump(sense="neg", **kw):
    """the mains-loss dump on detector("rickhouse")'s delay node pdl and Darlington base pdb; input node mns (module docstring).
    The dump is a BSS138 whose gate sits on a megohm divider: it draws tens of microamps from the sense, so an amp may take the
    sense from a supply whose own timing matters (Hanwell: the LM3886 mute hold's)"""
    p = dict(MAINS, **kw); p.pop("dz", None)
    common = f"XPMA pmac pmg 0 BSS138X\nRPMAC pdl pmac {p['rpmac']:g}\nDPMD pdb pmac D1N4148\nRPMT vp pmg {p['rpmt']:g}\n"
    if sense == "neg":   # gate = (vp RPMB + mns RPMT) / (RPMT + RPMB): on at mns about -7 V; with mns 0 it holds down to vp about 7.5 V;
        # the 1N4148 keeps the gate within -0.6 V while the sense is present (33 uA from mns)
        return ("* mains-loss dump, negative sense: mns about -30 V while the mains is present (amp-blocks/speaker_switch, draft)\n"
                f"RPMB pmg mns {p['rpmb']:g}\nDPMC 0 pmg D1N4148\n" + common)
    if sense == "pos":   # RPMT / RPMG hold the gate up with mns gone; QPMB holds it down while mns is above about 6.6 V (1M / 100k)
        return ("* mains-loss dump, positive sense: mns above about 6.6 V while the mains is present (amp-blocks/speaker_switch, draft)\n"
                f"RPMG pmg 0 {p['rpmg']:g}\nQPMB pmg pmbb 0 Q2N5551\nRPMB1 mns pmbb {p['rpmb1']:g}\nRPMB2 pmbb 0 {p['rpmb2']:g}\n" + common)
    raise ValueError(f"sense {sense!r}: 'neg' or 'pos'")


def zener_in_rb(det, dz="BZX79C12"):
    """the zener in series with rb (cathode on the delay node): the Darlington needs pdl above VZ + 1.3 V"""
    assert det.count("\nRPDB pdl pdb ") == 1
    return det.replace("\nRPDB pdl pdb ", f"\nDPDZ pdz pdl {dz}\nRPDB pdz pdb ")


def detector(sense="neg", **kw):
    """detector("rickhouse") with the zener in rb and the mains-loss dump; kw: RICKHOUSE's and MAINS's keys"""
    dk = {k: v for k, v in kw.items() if k in sw.RICKHOUSE}; mk = {k: v for k, v in kw.items() if k in MAINS}
    assert set(kw) <= set(dk) | set(mk), set(kw) - set(dk) - set(mk)
    return zener_in_rb(sw.detector("rickhouse", **dk), mk.get("dz", MAINS["dz"])) + mains_dump(sense, **mk) + models()


def bom_lines(sense="neg"):
    return ([(1, "onsemi", "BSS138", "N-MOSFET 50 V, SOT-23 (onsemi BSS138/D rev. 7)", "the mains-loss dump"),
             (1, "onsemi", "MMSD4148 / 1N4148", "switching diode", "the dump's diode to the Darlington's base"),
             (1, "onsemi", "BZX79C12", "12 V zener", "in series with the 2.2M (the Darlington needs the delay node above 13 V)"),
             (1, "Vishay", "CRCW06033M90FKEA", "3.9M 1 % 0603", "the dump's gate from vp"),
             (1, "Vishay", "CRCW060347R0FKEA", "47R 1 % 0603", "the dump's drain stopper on the delay capacitor")]
            + ([(1, "Vishay", "CRCW06031M00FKEA", "1M 1 % 0603", "the dump's gate to the negative sense"),
                (1, "onsemi", "MMSD4148 / 1N4148", "switching diode", "the gate clamp (-0.6 V)")] if sense == "neg" else
               [(1, "onsemi", "MMBT5551LT1G", "NPN 160 V, SOT-23", "holds the gate down while the sense is present"),
                (2, "Vishay", "CRCW06031M00FKEA", "1M 1 % 0603", "the gate to ground; the inverter's base from the sense"),
                (1, "Vishay", "CRCW0603100KFKEA", "100k 1 % 0603", "the inverter's base to ground")]))


if __name__ == "__main__":
    for s in ("neg", "pos"): print(detector(s)); print()
