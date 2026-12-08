#!/usr/bin/env python3
"""
reader.py — one DBIE Quarterly BSR-1 export → values per quarter, or a loud refusal
────────────────────────────────────────────────────────────────────────────────────
STATEWISE_SPEC.md §2, §5. An export is the editor's Chrome download (Export → Excel → Reports) of
one of the three tables declared in `tables.json`:

  t3_6           Table 3.6: state × 23 occupation lines × accounts / credit limit / amount (₹ crore)
  t2_3           Table 2.3: bank group × state × total and small-borrower accounts / amount (₹ crore)
  t3_9_industry  Table 3.9, major sector II. Industry: state × district × sub-sector × detailed
                 sector × activity, amount only (₹ thousand)

Which table it is comes from the title printed in the workbook, never from the file name. Every
shape a wrong export can take raises, never reads as a smaller valid one: an unknown title, a unit
other than the declared one (thousands read as crores would pass every sum), a measure heading out
of the declared order, a row label or sector the declaration does not name, a state the roster
(`core/states.py`) does not claim, a region label that disagrees with the roster, the same key
twice in one quarter, or a quarter-end that is not a quarter-end. An empty cell is kept as None:
RBI prints nil and negligible as blank (Notes on Tables, 11).

    python3 analysis/pipelines/rbi_bsr1/reader.py --xlsx FILE     # print a summary
"""
from __future__ import annotations

import argparse
import calendar
import datetime
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(next(p for p in HERE.parents if (p / ".git").is_dir()) / "analysis"))
from core.states import Resolver, normalise  # noqa: E402

DECLARED = HERE / "tables.json"
MONTHS = {m.upper(): i for i, m in enumerate(calendar.month_abbr) if m}
UNITS = {"crore": "₹ CRORES", "thousand": "₹ THOUSANDS"}


class ExportShapeError(ValueError):
    """The workbook is not an export this pipeline declares."""


def declared() -> dict:
    return json.loads(DECLARED.read_text())["tables"]


def label(v) -> str:
    return " ".join(str(v).split()) if v is not None else ""


def quarter_end(v) -> str:
    """'SEP-2026' or a datetime → '2026-09-30'; anything that is not a quarter-end raises."""
    if isinstance(v, datetime.datetime):
        y, m, d = v.year, v.month, v.day
    else:
        try:
            mon, y = label(v).upper().split("-")
            y, m = int(y), MONTHS[mon[:3]]
        except (ValueError, KeyError):
            raise ExportShapeError(f"period heading {v!r} is not a quarter") from None
        d = calendar.monthrange(y, m)[1]
    if m not in (3, 6, 9, 12) or d != calendar.monthrange(y, m)[1]:
        raise ExportShapeError(f"period heading {v!r} is not a quarter-end")
    return datetime.date(y, m, d).isoformat()


def number(v, where: str):
    if v is None or isinstance(v, (int, float)):
        return v
    raise ExportShapeError(f"{where}: {v!r} is not a number")


def _identify(rows: list[tuple]) -> tuple[str, int]:
    """(declared table key, index of the header row): from the printed title and unit."""
    head = [label(c) for r in rows[:12] for c in r if c is not None]
    tables = declared()
    keys = [k for k, t in tables.items() if any(h.upper().startswith(t["title"]) for h in head)]
    if len(keys) != 1:
        raise ExportShapeError(f"title matches {keys or 'no'} declared table (first cells: {head[:3]})")
    key = keys[0]
    unit = [h for h in head if h.upper().startswith("(") and "AMOUNT" in h.upper()]
    want = UNITS[tables[key]["unit"]]
    if not unit or want not in " ".join(unit[0].upper().split()):
        raise ExportShapeError(f"{key}: unit line {unit!r}, declared {want}")
    hr = next((i for i, r in enumerate(rows[:12]) if "State" in [label(c) for c in r]), None)
    if hr is None:
        raise ExportShapeError(f"{key}: no header row with 'State' in the first 12 rows")
    return key, hr


def _periods(hdr: tuple, sub: tuple, start: int, measures: list[str], where: str) -> list[tuple[int, str, str]]:
    """[(column, quarter, measure label)]: each period heading spans exactly len(measures) columns,
    and the measure row under it must read the declared measures in order."""
    out, width = [], len(measures)
    cols = [i for i in range(start, len(hdr)) if hdr[i] is not None]
    for n, c in enumerate(cols):
        q = quarter_end(hdr[c])
        nxt = cols[n + 1] if n + 1 < len(cols) else len(hdr)
        got = [label(sub[i]) for i in range(c, min(nxt, len(sub)))]
        got = got[:len(got) - next((k for k, v in enumerate(reversed(got)) if v), 0)]
        if got != measures:
            raise ExportShapeError(f"{where} {q}: measures {got}, declared {measures}")
        out += [(c + k, q, measures[k]) for k in range(width)]
    return out


def read_t3_6(rows, hr, spec, res) -> dict:
    hdr, sub = rows[hr], rows[hr + 1]
    names = [label(c) for c in hdr]
    rc, sc, lc = names.index("Region"), names.index("State"), names.index("Occupation Group")
    cols = _periods(hdr, sub, lc + 1, list(spec["measures"]), "t3_6")
    lines = {normalise(l["label"]): l["id"] for l in spec["lines"]}
    skip = {normalise(s) for s in spec["skip_labels"]}
    out: dict = {}
    for i, r in enumerate(rows[hr + 2:], hr + 3):
        if not r or r[sc] is None:
            continue
        st_label = label(r[sc])
        if st_label.startswith("See Notes"):
            continue
        state = res.id(st_label)
        region = normalise(label(r[rc]))
        want = "ALL INDIA" if state == "IN" else normalise(f"{res.region(state)} REGION")
        if region != want:
            raise ExportShapeError(f"t3_6 row {i}: {st_label} printed under {region}, roster says {want}")
        ln = normalise(label(r[lc]))
        if ln in skip:
            if any(r[c] is not None for c, _, _ in cols):
                raise ExportShapeError(f"t3_6 row {i}: the 'of which:' row holds numbers")
            continue
        if ln not in lines:
            raise ExportShapeError(f"t3_6 row {i}: line {label(r[lc])!r} is not declared in tables.json")
        line = lines[ln]
        for c, q, m in cols:
            cell = out.setdefault(q, {}).setdefault(state, {}).setdefault(line, {})
            key = spec["measures"][m]
            if key in cell:
                raise ExportShapeError(f"t3_6 {q} {state} {line}: printed twice")
            cell[key] = number(r[c], f"t3_6 row {i}")
    return out


def read_t2_3(rows, hr, spec, res) -> dict:
    hdr, blk, sub = rows[hr], rows[hr + 1], rows[hr + 2]
    names = [label(c) for c in hdr]
    gc, sc = names.index("Bank Group"), names.index("State")
    blocks, measures = list(spec["blocks"]), list(spec["measures"])
    width = len(blocks) * len(measures)
    pcols = [i for i in range(sc + 1, len(hdr)) if hdr[i] is not None]
    cols = []
    for c in pcols:
        q = quarter_end(hdr[c])
        for b, bl in enumerate(blocks):
            if label(blk[c + b * len(measures)]) != bl:
                raise ExportShapeError(f"t2_3 {q}: block {label(blk[c + b * len(measures)])!r}, declared {bl}")
            for k, ml in enumerate(measures):
                if label(sub[c + b * len(measures) + k]) != ml:
                    raise ExportShapeError(f"t2_3 {q}: measure {label(sub[c + b * len(measures) + k])!r}, declared {ml}")
                cols.append((c + b * len(measures) + k, q, f"{spec['blocks'][bl]}.{spec['measures'][ml]}"))
        if any(hdr[i] is not None for i in range(c + 1, c + width)):
            raise ExportShapeError(f"t2_3 {q}: a period heading inside another's {width} columns")
    out: dict = {}
    for i, r in enumerate(rows[hr + 3:], hr + 4):
        if not r or r[gc] is None:
            continue
        g = label(r[gc])
        if g.startswith("See Notes") or g.startswith("Note"):
            continue
        if g not in spec["groups"]:
            raise ExportShapeError(f"t2_3 row {i}: bank group {g!r} is not declared")
        group, state = spec["groups"][g], res.id(label(r[sc]))
        for c, q, m in cols:
            cell = out.setdefault(q, {}).setdefault(state, {}).setdefault(group, {})
            if m in cell:
                raise ExportShapeError(f"t2_3 {q} {state} {group}: printed twice")
            cell[m] = number(r[c], f"t2_3 row {i}")
    return out


def read_t3_9(rows, hr, spec, res) -> dict:
    hdr = rows[hr]
    names = [label(c) for c in hdr]
    need = ["State", "District", "Major Sector", "Sub-Sector", "Detailed Sector", "Occupation/Activity"]
    missing = [n for n in need if n not in names]
    if missing:
        raise ExportShapeError(f"t3_9: header lacks {missing}")
    sc, dc, mc, uc, ec, ac = (names.index(n) for n in need)
    cols = [(i, quarter_end(hdr[i])) for i in range(ac + 1, len(hdr)) if hdr[i] is not None]
    if not cols:
        raise ExportShapeError("t3_9: no quarter columns")
    subs = {label(k): v for k, v in spec["sub_sectors"].items()}
    out: dict = {q: {} for _, q in cols}
    for i, r in enumerate(rows[hr + 1:], hr + 2):
        if not r or r[sc] is None:
            continue
        if label(r[sc]).startswith("Note"):
            break
        if label(r[mc]) != spec["major_sector"]:
            raise ExportShapeError(f"t3_9 row {i}: major sector {label(r[mc])!r}, declared {spec['major_sector']}")
        if label(r[uc]) not in subs:
            raise ExportShapeError(f"t3_9 row {i}: sub-sector {label(r[uc])!r} is not declared")
        state = res.id(label(r[sc]))
        district = label(r[dc])
        key = " | ".join((subs[label(r[uc])], label(r[ec]), label(r[ac])))
        for c, q in cols:
            cell = out[q].setdefault(state, {}).setdefault(district, {})
            if key in cell:
                raise ExportShapeError(f"t3_9 {q} {state} {district}: {key!r} printed twice")
            cell[key] = number(r[c], f"t3_9 row {i}")
    return out


READERS = {"t3_6": read_t3_6, "t2_3": read_t2_3, "t3_9_industry": read_t3_9}


def read(path: Path, res: Resolver | None = None) -> dict:
    """{'table': key, 'quarters': {quarter: content}} for one export."""
    import openpyxl
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    if len(wb.worksheets) != 1:
        raise ExportShapeError(f"{path.name}: {len(wb.worksheets)} sheets; an export has one")
    ws = wb.worksheets[0]
    # DBIE's workbook declares a sheet one column narrower than it is (Table 3.6, 2026-12-08: 151
    # declared, 152 written), and a read-only read trusts the declaration: the last quarter's
    # Amount column vanished without an error. Read every cell actually written, padded to one width.
    ws.reset_dimensions()
    rows = list(ws.iter_rows(values_only=True))
    width = max((len(r) for r in rows), default=0)
    rows = [tuple(r) + (None,) * (width - len(r)) for r in rows]
    key, hr = _identify(rows)
    quarters = READERS[key](rows, hr, declared()[key], res or Resolver())
    if not quarters:
        raise ExportShapeError(f"{path.name}: no quarters read")
    return {"table": key, "quarters": quarters}


def main() -> int:
    ap = argparse.ArgumentParser(description="Read a DBIE Quarterly BSR-1 export")
    ap.add_argument("--xlsx", type=Path, required=True)
    got = read(ap.parse_args().xlsx)
    qs = sorted(got["quarters"])
    print(f"  {got['table']}: {len(qs)} quarters {qs[0]} → {qs[-1]}, "
          f"{len(got['quarters'][qs[-1]])} states in the newest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
