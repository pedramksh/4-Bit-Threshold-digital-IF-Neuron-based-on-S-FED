"""Numerical checks on the signed S-FED outputs. Run after extract_sfed.py."""
import csv
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

from extract_sfed import GATES, PINS, MATRIX

ROOT = Path(__file__).resolve().parent


def read(path):
    with path.open(newline="", encoding="utf-8") as file:
        for record in csv.DictReader(file):
            yield {k: v if k in ("grid", "sweep", "drive", "fit_role", "group", "ramp", "mode", "terminal", "status") or not v
                   else float(v) for k,v in record.items() if k != "report"}


def matrix_check(rows, name, unit):
    for axis in (0,1):
        sums = []
        for r in rows:
            for a in PINS:
                entries = [r[f"{name}_{a}_{b}_{unit}"] if not axis else r[f"{name}_{b}_{a}_{unit}"] for b in PINS]
                sums.append(abs(math.fsum(entries)))
        print(f"  {name} max absolute {'column' if axis else 'row'} sum {max(sums):.6g} {unit}")


def check_current(rows):
    print("DC results from 1 MHz operating points")
    print("  Maximum absolute KCL residual", f"{max(abs(r['sum_I_A']) for r in rows):.6g} A")
    large = [abs(r["sum_I_A"]/r["I_drain_A"]) for r in rows if abs(r["I_drain_A"])>1e-9]
    if large:
        print(f"  Maximum relative KCL residual above 1 nA {max(large):.6g}")
    for p in ("drain", "source"):
        split = [r for r in rows if r[f"IE_{p}_A"] != "" and r[f"IH_{p}_A"] != ""]
        if split:
            residual = max(abs(r[f"I_{p}_A"]-r[f"IE_{p}_A"]-r[f"IH_{p}_A"]) for r in split)
            print(f"  {p} max |I - Ie - Ih| {residual:.6g} A")
        else:
            print(f"  {p} carrier split absent in native logs. Using total current.")
    for p in ("gate", "well", "bulk"):
        print(f"  {p} max |I| {max(abs(r[f'I_{p}_A']) for r in rows):.6g} A")
    zero = [abs(r["I_drain_A"]) for r in rows if r["V_d_s_V"]==0]
    if zero:
        print(f"  max |Id| at Vds=0 {max(zero):.6g} A")
    rev = [r["I_drain_A"] for r in rows if r["V_d_s_V"]<0 and r["requested"]]
    if rev:
        print(f"  {len(rev)} requested reverse points, Id from {min(rev):.6g} to {max(rev):.6g} A")
    wrong = [r for r in rows if r["V_d_s_V"]*r["I_drain_A"] < 0]
    print(f"  Id sign inconsistent with Vds at {len(wrong)} nonzero-Vds points")
    legacy = list(read(ROOT/"legacy_dc.csv"))
    for mode, gate, well in [("B",0,1.2),("C",1.2,1.2),("D",0,0),("E",1.2,0)]:
        corners = [r for r in rows if (r["source_V"],r["bulk_V"],r["gate_V"],r["well_V"],r["drain_V"]) == (0,.6,gate,well,1.2)]
        if not corners:
            continue
        reference = next(r["log_Id_A"] for r in legacy if r["mode"]==mode and r["drain_V"]==1.2)
        result = corners[0]["I_drain_A"]
        print(f"  {mode} Id(1.2 V) {result:.10g} A, archived {reference:.10g} A, change {result/reference-1:+.6%}")


def check_frequency(rows, all_rows):
    by_sweep = defaultdict(dict)
    for r in rows:
        by_sweep[r["sweep"]][r["sample"]] = r
    for stem, low in by_sweep.items():
        high = {r["sample"]:r for r in all_rows if r["sweep"]==stem and r["frequency_Hz"]==1e9}
        if not high:
            continue
        common = set(low) & set(high)
        if not common:
            raise ValueError(f"{stem}: no common LF/RF voltages")
        for kind, unit in (("C","F"),("G","S")):
            keys = [k for k in MATRIX if k.startswith(kind+"_")]
            peak = max(abs(low[v][k]) for v in common for k in keys)
            error = max(abs(low[v][k]-high[v][k]) for v in common for k in keys)
            print(f"  {stem} {len(common)} shared biases, 1 MHz to 1 GHz max delta {kind} {error:.6g} {unit}"
                  f" ({error/peak:.5%} of peak)" if peak else f"{stem} {kind} zero reference")


def gate_sweep(rows, pin, fixed):
    other = "well" if pin=="gate" else "gate"
    candidates = defaultdict(dict)
    for r in rows:
        if (r["source_V"],r["bulk_V"],r["drain_V"],r[other+"_V"]) == (0,.6,.6,fixed):
            candidates[r["grid"]][r[pin+"_V"]] = r
    complete = [s for s in candidates.values() if 0 in s and 1.2 in s]
    if not complete:
        raise ValueError(f"Missing gate sweep for {pin} with {other}={fixed} V")
    points = max(complete, key=len)
    axis = sorted(points)
    key = f"C_{pin}_{pin}_F"
    integral = math.fsum((b-a)*(points[a][key]+points[b][key])/2 for a,b in zip(axis,axis[1:]))
    return integral, len(axis)


def check_gates(rows):
    cv = list(read(Path("qscv.csv")))
    pulses = list(read(Path("transient.csv")))
    center = next(r for r in rows if (r["source_V"],r["bulk_V"],r["drain_V"],r["gate_V"],r["well_V"]) == (0,.6,.6,.6,.6))
    print("Gate cross-checks, Vd=Vb=0.6 V, Vs=0 V")
    for p in GATES:
        data = [r for r in cv if r["ramp"]==p]
        qs = data[-1]["dQ_C"]
        ac, n = gate_sweep(rows,p,.6)
        c0 = (data[60]["C_self_F"]+data[61]["C_self_F"])/2
        g0 = (data[61]["I_drain_A"]-data[59]["I_drain_A"])/.02
        c, g = center[f"C_{p}_{p}_F"], center[f"G_drain_{p}_S"]
        print(f"  {p} QSCV ID {data[1]['parameter_id']:.0f}, center C {c0*1e15:.6f} fF vs AC {c*1e15:.6f} fF")
        print(f"  {p} center dId/dV from QSCV log {g0*1e6:.6g} uS vs signed AC {g*1e6:.6g} uS")
        print(f"  {p} other gate 0.6 V, QSCV integral {qs*1e15:.6f} fC vs {n}-point AC {ac*1e15:.6f} fC, difference {ac/qs-1:+.3%}")
        if abs(c/c0-1)>.05 or abs(g/g0-1)>.10:
            raise ValueError(f"{p}: check sign, orientation and units at the center")
        data = [r for r in pulses if r["ramp"]==p]
        plateau = min(data,key=lambda r:abs(r["time_s"]-490e-12))
        peak = plateau[f"dQ_{p}_C"]
        final = data[-1][f"dQ_{p}_C"]
        kcl = max(abs(math.fsum(r[f"I_{k}_A"] for k in PINS)) for r in data)
        ac, n = gate_sweep(rows,p,1.2)
        print(f"  {p} other gate 1.2 V, pulse integral {peak*1e15:.6f} fC vs {n}-point AC {ac*1e15:.6f} fC, difference {ac/peak-1:+.3%}")
        print(f"  {p} pulse return residual {final*1e15:.6g} fC, {abs(final/peak):.3%} of plateau, max total KCL {kcl:.6g} A")
        if abs(ac/peak-1)>.10 or abs(final/peak)>.05:
            print("  Investigate motion of the driven terminal and frequency dependence.")


def check_contacts():
    path = Path("contact_reports.csv")
    if not path.exists():
        return
    results = list(read(path))
    print("Raw METAL.CH reports, excluded from fitting")
    for pin in PINS:
        group = [r for r in results if r["terminal"]==pin]
        values = [r["raw_C_per_um"] for r in group]
        print(f"  {pin} {len(values)} samples, {min(values):.6g} to {max(values):.6g} C/um")
        center = [r["raw_C_per_um"] for r in group if (r["gate_V"], r["well_V"], r["drain_V"], r["source_V"], r["bulk_V"]) == (.6,.6,.6,0,.6)]
        if len(center)==2:
            print(f"  {pin} repeated center {center[0]:.9g} vs {center[1]:.9g} C/um")
        if pin in GATES:
            other = "well" if pin=="gate" else "gate"
            sweep = {r[pin+"_V"]: r["raw_C_per_um"] for r in group if r["source_V"]==0 and r["drain_V"]==.6 and r[other+"_V"]==.6}
            if 0 in sweep and 1.2 in sweep:
                print(f"  {pin} endpoint change {sweep[1.2]-sweep[0]:.9g} C/um at other gate 0.6 V")


def main():
    all_rows = list(read(Path("terminal_data.csv")))
    rows = [r for r in all_rows if r["frequency_Hz"]==1e6]
    print("1 MHz sample counts",dict(Counter(r["fit_role"] for r in rows)))
    print("Requested biases",sum(int(r["requested"]) for r in rows))
    check_current(rows)
    matrix_check(rows,"C","F")
    matrix_check(rows,"G","S")
    for p in PINS:
        diagonal = [r[f"C_{p}_{p}_F"] for r in rows]
        negative = [r for r in rows if r[f"C_{p}_{p}_F"]<0]
        print(f"  {p} signed diagonal {min(diagonal)*1e15:.6g} to {max(diagonal)*1e15:.6g} fF, "
              f"{len(negative)} negative entries ({sum(r['V_d_s_V']<0 for r in negative)} in reverse bias)")
    check_frequency(rows, all_rows)
    check_gates(rows)
    check_contacts()
    print("Checks are numerical diagnostics. Review the console and held-out data before fitting.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, StopIteration, ZeroDivisionError) as error:
        sys.exit(f"Check stopped: {error}")
