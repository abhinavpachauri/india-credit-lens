#!/usr/bin/env python3
"""
consolidate.py — saved quarters → one long table, rebuilt locally
──────────────────────────────────────────────────────────────────
STATEWISE_SPEC.md §5, §6. The record is the saved releases (`releases/{table}/{quarter}/…json.gz`,
committed); this long table is rebuilt from them, git-ignored, like `rbi_bankwise`'s. One row per
value: report_date, table, state (roster id), entity, measure, value, unit.

  t3_6           entity = line id (`industry.manufacturing`), measure accounts | limit | amount, ₹ crore
  t2_3           entity = bank group (`psb`), measure total.accounts | total.amount | small.…, ₹ crore
  t3_9_industry  entity = sub-sector id (`textiles`), measure amount, summed over the state's
                 districts and activities and converted from ₹ thousand to ₹ crore (÷ 10,000).
                 District and activity detail stays in the releases.

A cell RBI left empty (nil or negligible) is not a row. `timeline.json` lists the saved quarters
per table: the population the calendar and integrity checks iterate.

    python3 analysis/pipelines/rbi_bsr1/consolidate.py            # write
    python3 analysis/pipelines/rbi_bsr1/consolidate.py --check    # the files equal a rebuild
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(next(p for p in HERE.parents if (p / ".git").is_dir()) / "analysis"))
from core import manifest  # noqa: E402

PIPELINE = "rbi_bsr1"
FIELDS = ("report_date", "table", "state", "entity", "measure", "value", "unit")
THOUSAND_PER_CRORE = 10_000


def _fetch():
    name = "rbi_bsr1_fetch"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, HERE / "fetch.py")
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


def num(v: float) -> str:
    return repr(float(v))


def rows_of(table: str, quarter: str, values: dict) -> list[tuple]:
    out = []
    if table in ("t3_6", "t2_3"):
        for state, ents in sorted(values.items()):
            for ent, ms in sorted(ents.items()):
                for m, v in sorted(ms.items()):
                    if v is not None:
                        out.append((quarter, table, state, ent, m, num(v), "crore"))
    elif table == "t3_9_industry":
        for state, districts in sorted(values.items()):
            sums: dict[str, int] = {}
            for acts in districts.values():
                for key, v in acts.items():
                    if v is not None:
                        sub = key.split(" | ", 1)[0]
                        sums[sub] = sums.get(sub, 0) + v
            for sub, v in sorted(sums.items()):
                out.append((quarter, table, state, sub, "amount", num(v / THOUSAND_PER_CRORE), "crore"))
    else:
        raise SystemExit(f"✗ releases hold an undeclared table {table!r}")
    return out


def rows() -> list[tuple]:
    fetch = _fetch()
    have = fetch.saved()
    if not have:
        raise SystemExit("✗ no saved quarters: nothing to consolidate (an empty table is not a result)")
    out = []
    for table, quarters in sorted(have.items()):
        for quarter, path in sorted(quarters.items()):
            out += rows_of(table, quarter, fetch.load(path)["values"])
    return out


def timeline(rs: list[tuple]) -> dict:
    tables: dict[str, list[str]] = {}
    for r in rs:
        tables.setdefault(r[1], set()).add(r[0])
    return {"report_id": PIPELINE, "report_name": "RBI Quarterly BSR-1 by state (DBIE)",
            "tables": {t: sorted(qs) for t, qs in sorted(tables.items())}}


def render(rs: list[tuple]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(FIELDS)
    w.writerows(rs)
    return buf.getvalue().encode()


def main() -> int:
    ap = argparse.ArgumentParser(description="saved quarters → local long table")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    target, tl_path = manifest.consolidated_csv(PIPELINE), manifest.path(PIPELINE, "timeline")
    rs = rows()
    body, tl = render(rs), json.dumps(timeline(rs), indent=1) + "\n"
    counts = ", ".join(f"{t} {len(q)}" for t, q in timeline(rs)["tables"].items())
    if a.check:
        if not tl_path.exists() or tl_path.read_text() != tl:
            print(f"  ✗ {tl_path.name} stale or missing; run consolidate")
            return 1
        same = target.exists() and hashlib.sha256(target.read_bytes()).digest() == hashlib.sha256(body).digest()
        print(f"  {'✓' if same else '✗'} {target.name} {'fresh' if same else 'STALE or missing'}: "
              f"{len(rs):,} values; quarters {counts}")
        return 0 if same else 1
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
    tl_path.write_text(tl)
    print(f"  Wrote {target.name}: {len(rs):,} values; quarters {counts} (local, rebuilt from the committed releases)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
