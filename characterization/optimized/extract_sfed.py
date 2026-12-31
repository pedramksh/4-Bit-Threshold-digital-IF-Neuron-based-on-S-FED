"""Read the quick and optimized S-FED jobs from ATLAS SSF logs. Python 3.9+.

Run in the directory containing S-FED.in and the logs. For the archived quick
job, use --raw and --out to keep the original exports intact. The matrix in
terminal_data.csv is signed, response first, after checking the SSF field IDs
against DeckBuild's EXTRACT output and the QSCV sweeps in ATLAS 5.38.0.R.
"""
import argparse
import csv
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from itertools import product
from pathlib import Path

PINS = ("gate", "well", "drain", "source", "bulk")
GATES = PINS[:2]
VOLTAGE = {p: 2+i for i, p in enumerate(PINS)}
CURRENT = {p: 20+i for i, p in enumerate(PINS)}
DC = {f"I_{p}_A": CURRENT[p] for p in PINS}
DC.update({f"{name}_{p}_A": code+PINS.index(p) for name, code in
           (("IE", 1007000), ("IH", 1022000)) for p in ("drain", "source")})
MATRIX = {f"{kind}_{a}_{b}_{unit}": code+i*1000+j
          for kind, unit, code in (("C", "F", 2000000), ("G", "S", 3000000))
          for i, a in enumerate(PINS) for j, b in enumerate(PINS)}
META = ("grid", "group", "sweep", "drive", "sample", "requested", "fit_role", "frequency_Hz",
        "temperature_K", "width_um", "gate_nm", "gap_nm", "tox_nm",
        "source_V", "bulk_V", "gate_V", "well_V", "drain_V", "V_gd_s_V", "V_gs_s_V",
        "V_d_s_V", "V_b_s_V")
DYNAMIC = {f"I_{p}_A": CURRENT[p] for p in PINS}
DYNAMIC.update({f"ID_{p}_A": 1005000+i for i, p in enumerate(PINS)})


@dataclass(frozen=True)
class Sweep:
    stem: str
    group: str
    drive: str
    # Nominal values in mV. Non-driven contacts are fixed.
    fixed: dict
    axis: tuple
    rf: bool


def plan(deck):
    sweeps = []
    for line in deck.splitlines():
        if line.startswith("# SWEEP sf"):
            stem, group, drive, source, bulk, gate, well, drain, first, step, last, rf = line[8:].split(",")
            fixed = dict(source=int(source), bulk=int(bulk), gate=int(gate), well=int(well), drain=int(drain))
            del fixed[drive]
            axis = tuple(range(int(first), int(last)+1, int(step)))
            if len(axis) < 2 or axis[-1] != int(last):
                raise ValueError(f"{stem}: invalid axis")
            sweeps.append(Sweep(stem, group, drive, fixed, axis, rf == "1"))
        elif line.startswith("# GRID sf"):
            # Original quick-job metadata, including the independent gate loops.
            name, group, temp, width, length, gap, oxide, vs, vb, *rest = line[7:].split(",")
            if tuple(map(float, (temp, width, length, gap, oxide))) != (300, 1, 10, 5, .8):
                raise ValueError(f"{name}: expected the nominal S-FED device")
            start, spacing, count, d0, dd, nd, rf = map(int, rest)
            axis = tuple(d0+k*dd for k in range(nd))
            for i, j in product(range(count), repeat=2):
                fixed = dict(gate=start+i*spacing, well=start+j*spacing,
                             source=round(float(vs)*1000), bulk=round(float(vb)*1000))
                sweeps.append(Sweep(f"{name}_g{i:02d}_w{j:02d}", group, "drain", fixed, axis, bool(rf)))
    if not sweeps or len(set(s.stem for s in sweeps)) != len(sweeps):
        raise ValueError("Missing or repeated sweep definitions")
    return sweeps


def ssf(path):
    """Use the declared IDs instead of positional columns. Fail on unknown layouts."""
    ids, fields, records = [], {}, []
    names, geometry = (), ()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "z":
            geometry = tuple(map(float, parts[1:]))
        elif parts[0] == "f":
            names = tuple(p.strip('"').lower() for p in parts[2:])
        elif parts[0] == "p":
            ids = list(map(int, parts[2:]))
            if len(ids) != int(parts[1]) or len(set(ids)) != len(ids):
                raise ValueError(f"{path.name}: inconsistent field IDs")
        elif parts[0] == "Q":
            fields[int(parts[1])] = parts[-1].strip('"')
        elif parts[0] == "d":
            values = [float(p.replace("D", "E")) for p in parts[1:]]
            if len(values) != len(ids) or not all(map(math.isfinite, values)):
                raise ValueError(f"{path.name}: malformed or nonfinite record")
            records.append(dict(zip(ids, values)))
    if names != PINS or geometry != (.01, .0008, 300) or not records:
        raise ValueError(f"{path.name}: unexpected device, contact order or missing data")
    for key in MATRIX.values():
        if key in ids and fields.get(key) != ("F" if key < 3000000 else "Mhos"):
            raise ValueError(f"{path.name}: unexpected matrix units for ID {key}")
    return records


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"Empty output {path.name}")
    with path.with_suffix(".csv.part").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    path.with_suffix(".csv.part").replace(path)


def compare_export(path, x, y):
    """Cross-check against the old EXTRACT files when they exist."""
    data = path.read_text(encoding="utf-8-sig").splitlines()
    if int(data[1].split()[0]) != len(x) or len(data[4:]) != len(x):
        raise ValueError(f"{path.name}: wrong sample count")
    for line, a, b in zip(data[4:], x, y):
        u, v = map(float, line.split())
        if not math.isclose(u, a, abs_tol=1e-14, rel_tol=1e-9) or not math.isclose(v, b, rel_tol=1e-9, abs_tol=1e-30):
            raise ValueError(f"{path.name}: value differs from log")


def crosscheck(raw, stem, records, fields, xcode, seen):
    for key, code in fields.items():
        path = raw/f"{stem}_{key}.dat"
        if path.is_file():
            compare_export(path, [r[xcode] for r in records], [r[code] for r in records])
            seen.add(path.name)


def read_sweep(raw, sweep, tag, seen):
    stem = f"{sweep.stem}_{tag}"
    path = raw/f"{stem}.log"
    records = ssf(path)
    code = VOLTAGE[sweep.drive]
    hz = {"dc": 0, "lf": 1e6, "rf": 1e9}[tag]
    fields = {f"V_{p}_V": VOLTAGE[p] for p in sweep.fixed}
    fields.update(DC if tag == "dc" else dict(MATRIX, freq_Hz=40))
    crosscheck(raw, stem, records, fields, code, seen)
    # ATLAS can insert cutbacks. Match by actual voltage and keep these rows,
    # including sub-millivolt points. Never take the last N rows of a log.
    expected = {v/1000 for v in sweep.axis}
    actual = [r[code] for r in records]
    if any(b <= a for a, b in zip(actual, actual[1:])):
        raise ValueError(f"{path.name}: repeated or reversed sweep voltage")
    if min(actual) < min(expected)-1e-7 or max(actual) > max(expected)+1e-7:
        raise ValueError(f"{path.name}: unexpected voltage range")
    if any(not any(abs(x-v) < 1e-7 for x in actual) for v in expected):
        raise ValueError(f"{path.name}: missing requested bias")
    rows = []
    for record in records:
        if record.get(40, 0) != hz or any(abs(record[VOLTAGE[k]]-v/1000) > 1e-7 for k, v in sweep.fixed.items()):
            raise ValueError(f"{path.name}: wrong frequency or fixed bias")
        v = {p: record[VOLTAGE[p]] for p in PINS}
        source = v["source"]
        row = dict(grid=sweep.stem.split("_")[0], group=sweep.group, sweep=sweep.stem,
                   drive=sweep.drive, sample=record[code], requested=int(any(abs(record[code]-x) < 1e-7 for x in expected)),
                   fit_role="", frequency_Hz=hz, temperature_K=300, width_um=1, gate_nm=10, gap_nm=5, tox_nm=.8)
        row.update({f"{k}_V": v[k] for k in ("source", "bulk", "gate", "well", "drain")})
        row.update({name: round(v[p]-source, 10) for name, p in
                    (("V_gd_s_V","gate"), ("V_gs_s_V","well"), ("V_d_s_V","drain"), ("V_b_s_V","bulk"))})
        # ATLAS chooses a different SSF schema after a LOG with J.DISP.
        # The total currents are required. The carrier split is optional.
        row.update({f"I_{p}_A": record[idx] for p, idx in CURRENT.items()})
        carrier_ids = [idx for idx in DC.values() if idx not in CURRENT.values()]
        if any(idx in record for idx in carrier_ids) and not all(idx in record for idx in carrier_ids):
            raise ValueError(f"{path.name}: incomplete carrier-current fields")
        row.update({key: record.get(idx, "") for key, idx in DC.items() if idx in carrier_ids})
        row["sum_I_A"] = math.fsum(record[i] for i in CURRENT.values())
        if tag != "dc":
            # 5.38.0.R reports negative self entries. The first index is the
            # responding electrode, as checked against finite differences.
            row.update({key: -record[idx] for key, idx in MATRIX.items()})
        rows.append(row)
    return rows


def read_terminal(raw, sweeps, seen):
    rows = []
    dc_error = 0.0
    independent = set()
    held_out = set()
    for sweep in sweeps:
        low = read_sweep(raw, sweep, "lf", seen)
        if (raw/f"{sweep.stem}_dc.log").exists():
            dc = read_sweep(raw, sweep, "dc", seen)
            if [r["sample"] for r in dc] != [r["sample"] for r in low]:
                raise ValueError(f"{sweep.stem}: DC and AC voltage axes differ")
            dc_error = max(dc_error, max(abs(a["I_drain_A"]-b["I_drain_A"]) for a, b in zip(dc, low)))
        for row in low:
            key = tuple(round(row[f"{p}_V"], 9) for p in PINS)
            if sweep.group == "validation":
                if key in independent or key in held_out:
                    raise ValueError(f"{sweep.stem}: holdout overlaps a training bias")
                held_out.add(key)
                row["fit_role"] = "validation"
            elif sweep.group in ("pilot", "diagnostic"):
                row["fit_role"] = "diagnostic"
            elif key in held_out:
                raise ValueError(f"{sweep.stem}: training bias overlaps a holdout")
            elif key in independent:
                row["fit_role"] = "repeat"
            elif not row["requested"]:
                row["fit_role"] = "cutback"
            else:
                row["fit_role"] = "train"
                independent.add(key)
            rows.append(row)
        if sweep.rf:
            high = read_sweep(raw, sweep, "rf", seen)
            for row in high:
                row["fit_role"] = "frequency_check"
            rows.extend(high)
    print(f"Maximum separate DC-to-AC drain-current difference {dc_error:.6g} A" if any(raw.glob("*_dc.log"))
          else "DC currents read from the AC operating points.")
    return rows


def quasicv(raw):
    rows = []
    for pin in GATES:
        path = raw/f"check_{pin}_qscv.log"
        data = ssf(path)
        key = 1045000+PINS.index(pin)
        target = dict(gate=.6, well=.6, drain=.6, source=0, bulk=.6)
        del target[pin]
        if len(data) != 121 or any(abs(r[VOLTAGE[pin]]-n*.01) > 1e-7 or
                any(abs(r[VOLTAGE[p]]-v) > 1e-7 for p, v in target.items()) for n, r in enumerate(data)):
            raise ValueError(f"{path.name}: unexpected QSCV grid or background")
        charge = 0.0
        for n, record in enumerate(data):
            c = record[key]
            if c != record[2229] or (n and c <= 0):
                raise ValueError(f"{path.name}: invalid QSCV electrode and sum fields")
            # The first record is a zero placeholder in the supplied run.
            voltage = record[VOLTAGE[pin]]
            if n:
                charge += c*(voltage-data[n-1][VOLTAGE[pin]])
            rows.append(dict(ramp=pin, point=n, voltage_V=voltage, midpoint_V=round(voltage-.005, 6) if n else "",
                             parameter_id=key, C_self_F=c if n else "", dQ_C=charge, I_drain_A=record[22],
                             I_source_A=record[23], summed_field_2229=record[2229]))
    return rows


def transient(raw, seen):
    rows = []
    for pin in GATES:
        stem = f"check_{pin}_tran"
        data = ssf(raw/f"{stem}.log")
        crosscheck(raw, stem, data, {**DYNAMIC, **{f"V_{p}_V": VOLTAGE[p] for p in PINS}}, 61, seen)
        target = dict(gate=1.2, well=1.2, drain=.6, source=0, bulk=.6)
        del target[pin]
        if (data[0][61] > 1e-12 or abs(data[-1][61]-1e-9) > 1e-14 or
            abs(data[-1][VOLTAGE[pin]]) > 1e-5 or abs(max(r[VOLTAGE[pin]] for r in data)-1.2) > 1e-5):
            raise ValueError(f"{stem}: incomplete transient")
        q = dict.fromkeys(PINS, 0.0)
        for n, record in enumerate(data):
            t = record[61]
            if any(abs(record[VOLTAGE[p]]-v) > 1e-7 for p, v in target.items()):
                raise ValueError(f"{stem}: incorrect background")
            if n:
                dt = t-data[n-1][61]
                if not 0 < dt <= 1.01e-12:
                    raise ValueError(f"{stem}: invalid time step {dt} s")
                for i, p in enumerate(PINS):
                    q[p] += dt*(record[1005000+i]+data[n-1][1005000+i])/2
            row = dict(ramp=pin, time_s=t, drive_V=record[VOLTAGE[pin]])
            row.update({k: record[idx] for k, idx in DYNAMIC.items()})
            row.update({f"dQ_{p}_C": v for p, v in q.items()})
            rows.append(row)
    return rows


def console(raw, out, sweeps):
    """Recover the contact measurements in DeckBuild's console, for audit only."""
    path = raw/".S-FED"/"deckbuild"/"rto.xml"
    if not path.exists():
        print("No DeckBuild rto.xml available. Check the simulator console for warnings.")
        return
    root = ET.parse(path).getroot()
    lines = [el.text or "" for el in root]
    warnings = Counter(line.strip() for text in lines for line in text.splitlines() if "Warning:" in line)
    print("DeckBuild elapsed seconds", int(root[-1].get("timestamp"))-int(root[0].get("timestamp")))
    print("Simulator warnings", dict(warnings))
    print("ATLAS terminations", sum("ATLAS version" in line and "finished at" in line for line in lines))
    print("Deck reached quit", any(line.strip()=="quit" and el.get("simulator")=="atlas" for el,line in zip(root,lines)))
    if any("error" in text.lower() for text in lines):
        print("Inspect console for error messages.")
    by_stem = {s.stem:s for s in sweeps}
    contacts = []
    for i, text in enumerate(lines):
        match = re.fullmatch(r"measure metal.ch contact=(\d+) outfile=(sf\d+_g\d+_w\d+)_d(\d+)_Q_(\w+).dat", text.strip())
        if not match:
            continue
        number, stem, pos, pin = match.groups()
        report = lines[i+1].strip()
        charge = re.search(r"Contact charge\s+is\s+([+\-0-9.Ee]+)\s+coulombs\s+/um width", report)
        if not charge or pin != PINS[int(number)-1]:
            raise ValueError(f"{stem}: unknown contact format or contact number")
        sweep = by_stem[stem]
        contacts.append(dict(sweep=stem, contact=number, terminal=pin, drain_V=sweep.axis[int(pos)]/1000,
                             **{f"{p}_V": v/1000 for p,v in sweep.fixed.items()},
                             raw_C_per_um=float(charge[1]), status="excluded_inconsistent", report=report))
    if contacts:
        if len(contacts) != 5*sum(len(s.axis) for s in sweeps) or len({(r["sweep"],r["terminal"],r["drain_V"]) for r in contacts}) != len(contacts):
            raise ValueError("Incomplete or duplicated contact report set")
        write_csv(out/"contact_reports.csv", contacts)
        print(f"Recovered {len(contacts)} raw contact reports. Excluded from fitting.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path.cwd())
    parser.add_argument("--out", type=Path, default=Path.cwd())
    args = parser.parse_args()
    raw, out = args.raw.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    deck = (raw/"S-FED.in").read_text(encoding="utf-8-sig")
    sweeps = plan(deck)
    seen = set()
    rows = read_terminal(raw, sweeps, seen)
    cv = quasicv(raw)
    pulses = transient(raw, seen)
    if any(raw.glob("*_dc.log")):
        exports = {path.name for path in raw.glob("*.dat")}
        if exports != seen:
            raise ValueError(f"Unchecked exports {sorted(exports-seen)[:5]}")
    write_csv(out/"terminal_data.csv", rows)
    write_csv(out/"qscv.csv", cv)
    write_csv(out/"transient.csv", pulses)
    print(f"{len(sweeps)} sweeps, {len(rows)} terminal rows, {len(cv)} QSCV rows, {len(pulses)} pulse samples")
    print("1 MHz role counts", dict(Counter(r["fit_role"] for r in rows if r["frequency_Hz"]==1e6)))
    print("Carrier-split data present", sum(r["IE_drain_A"] != "" for r in rows), "of", len(rows), "rows")
    print("Requested biases and extra solver points by frequency",
          dict(Counter((int(r["frequency_Hz"]), "requested" if r["requested"] else "extra") for r in rows)))
    print(f"Checked {len(seen)} DeckBuild curve exports against the native logs.")
    console(raw, out, sweeps)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError, ET.ParseError) as error:
        sys.exit(f"Extraction stopped: {error}")
