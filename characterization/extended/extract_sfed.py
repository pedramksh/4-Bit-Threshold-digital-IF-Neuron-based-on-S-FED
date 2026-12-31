"""Extract a complete S-FED DeckBuild run. Python 3.9+, no third-party packages.

Run S-FED.in once in a clean DeckBuild working directory. Keep its outputs,
the deck and this script together. Then run: python extract_sfed.py

terminal_data.csv contains one row per bias and frequency. Keep group=validation
out of the fit. gate is the drain-side gate, well is the source-side gate.
The _s_V fields are relative to the source, including V_gd_s_V.

Q_*_C is integrated metal charge. contact_reports.csv preserves the original
text, conversion status and any inferred column and scale. With no unit label,
the script requires one unique numerical match to both gates' integrated
1 MHz self-capacitances, within 10% RMS for each gate. The pilot uses the
nominal zero-source conversion for the same report layout.

dQ_AC_*_C estimates charge changes from the 1 MHz capacitance matrix. Each
grid starts at its lowest gate, well and drain voltages. AC_path_error_C
compares the two integration orders. The estimates are separate from Q_*_C.
qscv.csv preserves the original parameter IDs and values for each gate sweep.
transient.csv includes displacement currents and their integrated changes.

Exit status 2 means the tables were written with unresolved charge fields.
Exit status 1 indicates a missing or invalid required curve.
"""
import csv
import math
import re
import sys
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINS = ("gate", "well", "drain", "source", "bulk")
COLUMNS = tuple(f"{kind}_{a}_{b}_{unit}"
                for kind, unit in (("C", "F"), ("G", "S")) for a, b in product(PINS, repeat=2))
DC = tuple(f"I_{pin}_A" for pin in PINS) + tuple(
    f"{kind}_{pin}_A" for kind in ("IE", "IH") for pin in ("drain", "source"))
DYNAMIC = tuple(f"{kind}_{pin}_A" for kind in ("I", "ID") for pin in PINS)
META = ("grid", "group", "temperature_K", "width_um", "gate_nm", "gap_nm", "tox_nm",
        "source_V", "bulk_V", "gate_V", "well_V", "drain_V", "V_gd_s_V", "V_gs_s_V",
        "V_d_s_V", "V_b_s_V", "frequency_Hz")
COUNTS = Counter()


@dataclass(frozen=True)
class Grid:
    name: str
    group: str
    temp: float
    width: float
    length: float
    gap: float
    oxide: float
    source: float
    bulk: float
    gates: tuple
    drains: tuple
    rf: bool

    def stem(self, i, j):
        return f"{self.name}_g{i:02d}_w{j:02d}"

    def bias(self, i, j, k):
        vg, vw, vd = self.gates[i], self.gates[j], self.drains[k]
        return dict(zip(META, (self.name, self.group, self.temp, self.width, self.length,
                               self.gap, self.oxide, self.source, self.bulk, vg, vw, vd,
                               round(vg - self.source, 9), round(vw - self.source, 9),
                               round(vd - self.source, 9), round(self.bulk - self.source, 9))))


def grids():
    result = []
    for line in (HERE / "S-FED.in").read_text(encoding="utf-8-sig").splitlines():
        if not line.startswith("# GRID sf"):
            continue
        name, group, *params = line[7:].split(",")
        geometry = list(map(float, params[:7]))
        g0, dg, ng, d0, dd, nd, rf = map(int, params[7:])
        if ng < 1 or nd < 2 or dd <= 0 or (ng > 1 and dg <= 0):
            raise ValueError(f"Invalid grid {name}")
        gates = tuple((g0 + i * dg) / 1000 for i in range(ng))
        drains = tuple((d0 + i * dd) / 1000 for i in range(nd))
        result.append(Grid(name, group, *geometry, gates, drains, bool(rf)))
    if not result or len(set(g.name for g in result)) != len(result):
        raise ValueError("Missing or repeated grid metadata in S-FED.in")
    return result


@contextmanager
def table(name, fields):
    path = HERE / name
    partial = path.with_suffix(".csv.part")
    with partial.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        yield writer
    partial.replace(path)


def number(token):
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise ValueError("Non-finite simulator value")
    return value


def pairs(path):
    """Read a DeckBuild EXTRACT curve. The header may include a point count."""
    rows = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        try:
            x, y = map(number, parts)
        except ValueError:
            if rows:
                raise ValueError(f"Invalid data in {path.name}: {line}")
            continue
        rows.append((x, y))
    if not rows:
        raise ValueError(f"Empty curve: {path.name}")
    return rows


def curve(stem, key, drains):
    path = HERE / f"{stem}_{key}.dat"
    data = pairs(path)
    if len(data) != len(drains):
        raise ValueError(f"{path.name}: expected {len(drains)} drain points, found {len(data)}")
    if any(abs(x - target) > 1e-7 for (x, _), target in zip(data, drains)):
        raise ValueError(f"{path.name}: wrong drain grid or repeated bias")
    return [value for _, value in data]


def read_sweep(grid, i, j):
    run = grid.stem(i, j)
    dc = {key: curve(run + "_dc", key, grid.drains) for key in DC}
    for pin, target in (("gate", grid.gates[i]), ("well", grid.gates[j]),
                        ("bulk", grid.bulk), ("source", grid.source)):
        values = curve(run + "_dc", f"V_{pin}_V", grid.drains)
        if any(abs(x - target) > 1e-7 for x in values):
            raise ValueError(f"{run}: wrong {pin} bias, expected {target} V")
    ac = {}
    for tag, hz in (("lf", 1000000), ("rf", 1000000000)):
        if tag == "rf" and not grid.rf:
            continue
        ac[hz] = {key: curve(run + "_" + tag, key, grid.drains) for key in COLUMNS}
    return dc, ac


# Match explicit SI charge units, including the two-dimensional per-width form.
FLOAT = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?"
UNIT = r"(?:[afpnumµ]?C|[Cc]oulombs?)(?:\s*/\s*(?:um|µm|microns?|cm))?(?!\w|\s*[/^²])"
LABEL = r"(?:metal\.ch|(?:electrode|contact|metal|integrated|total)\s+charge|charge|q(?:_\w+)?)"
INLINE = re.compile(r"\b" + LABEL + r"\s*(?:\[\s*(" + UNIT + r")\s*\]|\(\s*(" +
                    UNIT + r")\s*\))?\s*[:=]\s*(" + FLOAT + r")(?![\d.EeDd])\s*(" + UNIT + r")?",
                    re.IGNORECASE)
COLUMN = re.compile(r"^" + LABEL + r"[\[(](" + UNIT + r")[\])]$", re.IGNORECASE)
SCALES = {"ac": 1e-18, "fc": 1e-15, "pc": 1e-12, "nc": 1e-9, "uc": 1e-6,
          "µc": 1e-6, "mc": 1e-3, "c": 1.0, "coulomb": 1.0, "coulombs": 1.0}


def coulombs(value, unit, width):
    if not unit:
        return None
    base, sep, length = unit.lower().replace(" ", "").partition("/")
    factor = width if sep else 1.0
    if length == "cm":
        factor *= 1e-4
    return number(value) * SCALES[base] * factor


def contact(text, width):
    """Recognize a labelled field or a labelled column. Never infer units from magnitude."""
    found = []
    for match in INLINE.finditer(text):
        pre1, pre2, value, post = match.groups()
        unit = pre1 or pre2 or post
        if (pre1 or pre2) and post and (pre1 or pre2).lower() != post.lower():
            return None, "conflicting_units"
        found.append(coulombs(value, unit, width))
    if len(found) == 1 and found[0] is not None:
        return found[0], "labelled"
    if len(found) > 1:
        return None, "multiple_values"
    labels = []
    rows = []
    for line in text.splitlines():
        fields = line.strip().lstrip("#").replace(",", " ").split()
        if fields and all(re.fullmatch(FLOAT, field) for field in fields):
            rows.append(fields)
        else:
            columns = [COLUMN.fullmatch(field) for field in fields]
            labels.extend((idx, len(fields), match[1]) for idx, match in enumerate(columns) if match)
    if len(labels) == len(rows) == 1:
        index, size, unit = labels[0]
        if len(rows[0]) == size:
            return coulombs(rows[0][index], unit, width), "labelled_column"
    return None, "unidentified"



def numeric_record(text):
    """Return an unlabelled single numeric record, preserving field order."""
    rows = []
    for line in text.splitlines():
        fields = line.replace(",", " ").split()
        if fields and all(re.fullmatch(FLOAT, token) for token in fields):
            rows.append(tuple(map(number, fields)))
    if len(rows) == 1:
        return rows[0]
    match = INLINE.search(text)
    if match and not any(match.group(i) for i in (1, 2, 4)):
        if not text[match.end():].strip():
            return (number(match[3]),)
    return ()


def infer_column(grid, samples, records):
    """Test unlabeled numerical fields against independent gate self-capacitances.

    Compare charge changes with integrated Cgg and Cww along both gate axes,
    across all drain voltages. Retain only a unique match. This is a calibration
    of the unknown report format, not a declaration of its native units.
    """
    if len(grid.gates) < 3:
        return None
    size = len(next(iter(records.values()), ()))
    if not size or any(len(row) != size for row in records.values()):
        return None
    checks = []
    for pin in ("gate", "well"):
        data = []
        for other, drain in product(range(len(grid.gates)), range(len(grid.drains))):
            previous = None
            total = 0.0
            for step, voltage in enumerate(grid.gates):
                idx = (step, other, drain) if pin == "gate" else (other, step, drain)
                c = abs(samples[idx][f"C_{pin}_{pin}_F"])
                if previous is None:
                    first = records[idx, pin]
                else:
                    total += (voltage - grid.gates[step-1]) * (previous + c) / 2
                    current = records[idx, pin]
                    data.append((total, [v - v0 for v, v0 in zip(current, first)]))
                previous = c
        checks.append(data)
    candidates = []
    # Width scaling applies only to the per-length forms.
    scales = {s * w for s in SCALES.values() for w in (1, grid.width, grid.width * 1e-4)}
    for col in range(size):
        for scale in scales:
            errors = []
            for check in checks:
                ref = math.fsum(q*q for q, _ in check)
                if not ref:
                    return None
                residual = math.fsum((v[col]*scale - q)**2 for q, v in check)
                errors.append(math.sqrt(residual / ref))
            if max(errors) <= 0.10:
                candidates.append((col, scale))
    return (*candidates[0], size) if len(candidates) == 1 else None


def read_contact(path, width, pin):
    if not path.is_file():
        text, value, status = "", None, "missing"
    else:
        text = path.read_text(encoding="utf-8-sig", errors="replace").strip()
        value, status = contact(text, width) if text else (None, "empty")
    return dict(file=path.name, terminal=pin, status=status, charge_C=value, report=text)


def qscv():
    # Keep all SSF record fields and parameter IDs. Do not hard-code the QSCV column.
    with table("qscv.csv", ("ramp", "point", "voltage_V", "field", "parameter_id", "value")) as out:
        for pin in ("gate", "well"):
            path = HERE / f"check_{pin}_qscv.log"
            header, names, n = [], [], 0
            for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                parts = line.split()
                if not parts:
                    continue
                if parts[0] == "f":
                    names = [token.strip('"').lower() for token in parts[2:]]
                elif parts[0] == "p":
                    header = parts[2:]
                elif parts[0] == "d":
                    data = [number(x) for x in parts[1:]]
                    if not header or len(data) != len(header) or pin not in names:
                        raise ValueError(f"{path.name}: unsupported SSF record layout")
                    # ATLAS assigns the external electrode potentials IDs 2,3,... in f order.
                    voltage = data[header.index(str(2 + names.index(pin)))]
                    for index, (code, value) in enumerate(zip(header, data), 1):
                        out.writerow(dict(ramp=pin, point=n, voltage_V=voltage,
                                          field=index, parameter_id=code, value=value))
                    n += 1
            if not n:
                raise ValueError(f"No QSCV records in {path.name}")
            print(f"{path.name}: {n} recorded points")


def transient():
    fields = ("ramp", "time_s", "drive_V") + DYNAMIC + tuple(f"dQ_{p}_C" for p in PINS)
    with table("transient.csv", fields) as out:
        for pin in ("gate", "well"):
            stem = f"check_{pin}_tran"
            drive = pairs(HERE / f"{stem}_V_{pin}_V.dat")
            data = {key: pairs(HERE / f"{stem}_{key}.dat") for key in DYNAMIC}
            if any(len(values) != len(drive) for values in data.values()):
                raise ValueError(f"{stem}: inconsistent transient curve sizes")
            charges = dict.fromkeys(PINS, 0.0)
            for i, (t, v) in enumerate(drive):
                if i and t <= drive[i - 1][0]:
                    raise ValueError(f"{stem}: nonincreasing time")
                row = dict(ramp=pin, time_s=t, drive_V=v)
                for key, values in data.items():
                    if not math.isclose(t, values[i][0], abs_tol=1e-21, rel_tol=1e-9):
                        raise ValueError(f"{stem} {key}: mismatched transient samples")
                    row[key] = values[i][1]
                for p in PINS:
                    if i:
                        displacement = data[f"ID_{p}_A"]
                        charges[p] += (t - drive[i-1][0]) * (displacement[i-1][1] + displacement[i][1]) / 2
                    row[f"dQ_{p}_C"] = charges[p]
                out.writerow(row)
            print(f"{stem}: {len(drive)} recorded points")


def sign_convention(samples):
    """Choose a signed low-frequency matrix using common-mode invariance.

    Preserve all native C entries. Some exports use positive mutual capacitance
    while others already contain signed derivatives. The gate diagonal sets
    the global sign. A nonconserving or ambiguous matrix is not integrated.
    """
    diag = off = scale = 0.0
    gate = 0.0
    for sample in samples.values():
        gate += sample["C_gate_gate_F"] + sample["C_well_well_F"]
        for a in PINS:
            row = [sample[f"C_{a}_{b}_F"] for b in PINS]
            self_c = sample[f"C_{a}_{a}_F"]
            mutual = math.fsum(row) - self_c
            diag += abs(self_c + mutual)
            off += abs(self_c - mutual)
            scale += sum(abs(c) for c in row)
    if not scale or not gate or min(diag, off) > 0.05 * scale or min(diag, off) >= max(diag, off) / 2:
        return None
    return (1 if gate > 0 else -1, 1 if diag < off else -1)


def integrate(grid, samples, signs, order):
    """Integrate along a specified path from the first bias in a fixed Vs,Vb grid."""
    axes = ("gate", "well", "drain")
    coords = (grid.gates, grid.gates, grid.drains)
    result = {(0, 0, 0): (0.0,) * len(PINS)}
    for axis in order:
        for start in tuple(result):
            idx = list(start)
            for step in range(1, len(coords[axis])):
                before = tuple(idx)
                idx[axis] = step
                after = tuple(idx)
                dv = coords[axis][step] - coords[axis][step - 1]
                driven = axes[axis]
                q = []
                for pos, pin in enumerate(PINS):
                    key = f"C_{pin}_{driven}_F"
                    factor = signs[0] * (signs[1] if pin != driven else 1)
                    dq = factor * dv * (samples[before][key] + samples[after][key]) / 2
                    q.append(result[before][pos] + dq)
                result[after] = tuple(q)
    return result


def ac_charge(grid, samples):
    signs = sign_convention(samples)
    if signs is None:
        print(f"{grid.name}: AC convention ambiguous, omitting integrated charge estimates")
        COUNTS["ambiguous_matrix"] += 1
        return {}
    forward = integrate(grid, samples, signs, (0, 1, 2))
    reverse = integrate(grid, samples, signs, (2, 1, 0))
    estimates = {}
    for idx, values in forward.items():
        row = dict(zip((f"dQ_AC_{p}_C" for p in PINS), values))
        row["AC_path_error_C"] = max(abs(a - b) for a, b in zip(values, reverse[idx]))
        row["AC_charge_sum_C"] = math.fsum(values)
        row["AC_diag_sign"] = signs[0]
        row["AC_mutual_sign"] = signs[0] * signs[1]
        estimates[idx] = row
    return estimates


def fill_charges(grid, samples, records, reports, calibration):
    unlabelled = {key: numeric_record(entry["report"]) for key, entry in records.items()
                  if entry["status"] == "unidentified"}
    candidate = None
    if unlabelled and len(unlabelled) == len(records):
        candidate = infer_column(grid, samples, unlabelled)
        if grid.group == "pilot":
            candidate = calibration.get("nominal")
        elif candidate and grid.group == "nominal" and grid.source == 0:
            calibration["nominal"] = candidate
    for (idx, pin), entry in records.items():
        if candidate and (idx, pin) in unlabelled:
            col, scale, size = candidate
            fields = unlabelled[idx, pin]
            if len(fields) == size:
                entry["charge_C"] = fields[col] * scale
                entry["status"] = "calibrated_against_AC"
                entry["numeric_column"] = col + 1
                entry["scale_to_C"] = scale
        COUNTS[entry["status"]] += 1
        reports.writerow(entry)
        samples[idx][f"Q_{pin}_C"] = entry["charge_C"]


def process(grid, out, reports, calibration):
    samples = {}
    rf = {}
    records = {}
    for i, j in product(range(len(grid.gates)), repeat=2):
        dc, ac = read_sweep(grid, i, j)
        for k in range(len(grid.drains)):
            idx = i, j, k
            row = grid.bias(i, j, k)
            row.update({key: values[k] for key, values in dc.items()})
            row["sum_I_A"] = math.fsum(row[f"I_{pin}_A"] for pin in PINS)
            for pin in PINS:
                name = f"{grid.stem(i, j)}_d{k:02d}_Q_{pin}.dat"
                records[idx, pin] = read_contact(HERE / name, grid.width, pin)
            row.update({key: values[k] for key, values in ac[1000000].items()})
            samples[idx] = row
            if grid.rf:
                rf[idx] = {key: values[k] for key, values in ac[1000000000].items()}

    fill_charges(grid, samples, records, reports, calibration)
    estimates = ac_charge(grid, samples)
    for idx, row in samples.items():
        row.update(estimates.get(idx, {}))
        out.writerow(dict(row, frequency_Hz=1000000))
        if grid.rf:
            # The charge estimates are from the 1 MHz data, even on 1 GHz rows.
            row.update(rf[idx])
            out.writerow(dict(row, frequency_Hz=1000000000))
    print(f"{grid.name} {grid.group}: {len(samples)} DC points, {len(samples) + len(rf)} AC rows",
          flush=True)
    return len(samples) + len(rf)


def main():
    fields = META + DC + ("sum_I_A",) + tuple(f"Q_{p}_C" for p in PINS) + COLUMNS
    fields += tuple(f"dQ_AC_{p}_C" for p in PINS)
    fields += ("AC_path_error_C", "AC_charge_sum_C", "AC_diag_sign", "AC_mutual_sign")
    reports = ("file", "terminal", "status", "charge_C", "numeric_column", "scale_to_C", "report")
    print(f"Reading DeckBuild output from {HERE}")
    COUNTS.clear()
    # Process the nominal grid first so the pilot can use the same report calibration.
    groups = sorted(grids(), key=lambda grid: grid.group == "pilot")
    calibration = {}
    qscv()
    transient()
    count = 0
    with table("terminal_data.csv", fields) as out, table("contact_reports.csv", reports) as raw:
        for grid in groups:
            count += process(grid, out, raw, calibration)
    print(f"terminal_data.csv: {count} rows")
    print("contact_reports.csv:", dict(COUNTS))
    issues = sum(COUNTS[k] for k in ("missing", "empty", "unidentified", "multiple_values",
                                     "conflicting_units"))
    if issues:
        print(f"WARNING: {issues} contact reports missing or without a unique charge conversion. "
              "Their Q_*_C fields are blank. See contact_reports.csv for the original text.")
    if issues or COUNTS["ambiguous_matrix"]:
        return 2
    print("All requested outputs were read.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        sys.exit(f"Extraction stopped: {error}")
