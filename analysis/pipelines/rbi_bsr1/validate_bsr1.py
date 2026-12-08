#!/usr/bin/env python3
"""
validate_bsr1.py — every state present when it exists, and every sum RBI's tables imply holds
──────────────────────────────────────────────────────────────────────────────────────────────
STATEWISE_SPEC.md §6. BSR-1 prints no growth rates, so the free ground truth is its own
arithmetic. Measured on the first ingest (2026-12-08) every one of these holds to float precision,
so each is checked exactly (|Δ| ≤ 1e-6 crore + 1e-9 relative), never with a prose tolerance:

  E1  Table 3.6: each line's parts sum to it (agriculture = direct + indirect …), and the eight
      heads sum to TOTAL CREDIT; for accounts, credit limit and amount.
  E2  Table 3.6: the states sum to All India, for every line and measure.
  E3  Table 2.3: PSB + private + foreign + SFB = all SCBs, for every state and measure.
  E4  Table 2.3: the states sum to TOTAL, for every bank group and measure.
  E5  Table 2.3's all-SCB credit (amount, accounts) = Table 3.6's TOTAL CREDIT, per state.
  E6  Table 3.9 (Industry), summed over districts and activities = Table 3.6's II. INDUSTRY, per state.

and one presence rule, from the roster's windows (core/states.py):

  W   a state holds values in a quarter if and only if the quarter is inside its window (Telangana
      from Dec 2014, Ladakh from Dec 2019, the two western UTs to Dec 2019 and merged from Mar 2020).

RBI's own inconsistencies are recorded, one by one with the exact difference, in
`analysis/rbi_bsr1/inconsistencies.json` (`--record` writes it; review the diff before committing).
A failure not recorded there fails the gate; so does a recorded one that no longer fails or now
fails by a different amount (a revision RBI made, or a reading that moved). First recorded
2026-12-08: Table 2.3's small-borrower ACCOUNT counts by bank group exceed the all-SCB count by 1–17
in Jun 2017, Sep 2017 and Jun 2021 (6 states and All India); amounts agree.

The population is every row of the local table (`consolidate --check` proves it equals the
committed releases) and every roster state × every saved quarter of each table. Each equation is
data (`equations()`), so the injection harness (`--measure`) mutates one value at a time and
re-evaluates the equations that hold it: enumeration, not sampling.

    python3 analysis/pipelines/rbi_bsr1/validate_bsr1.py
    python3 analysis/pipelines/rbi_bsr1/validate_bsr1.py --measure     # catch rate by injection
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(next(p for p in HERE.parents if (p / ".git").is_dir()) / "analysis"))
from core import manifest  # noqa: E402
from core.states import Resolver  # noqa: E402

PIPELINE = "rbi_bsr1"
GROUPS = ("psb", "pvt", "foreign", "sfb")
THOUSAND_PER_CRORE = 10_000


def load_values(path: Path | None = None) -> dict[tuple, float]:
    """(table, quarter, state, entity, measure) → value, from the local long table."""
    path = path or manifest.consolidated_csv(PIPELINE)
    with path.open() as f:
        return {(r["table"], r["report_date"], r["state"], r["entity"], r["measure"]): float(r["value"])
                for r in csv.DictReader(f)}


def equations(V: dict, tables: dict) -> list[tuple[str, list[tuple], tuple]]:
    """[(check, parts, whole)]: sum of parts must equal whole. Built from the declaration and the
    saved quarters, never from which cells happen to be filled, so an emptied cell still sits in
    its equation (as 0) and a missing whole is a failure."""
    by = defaultdict(set)
    for (t, q, s, e, m) in V:
        by[(t, q)].add(s)
    states = {tq: sorted(ss) for tq, ss in by.items()}
    lines = tables["t3_6"]["lines"]
    kids = defaultdict(list)
    for l in lines:
        if l["parent"]:
            kids[l["parent"]].append(l["id"])
    m36 = list(tables["t3_6"]["measures"].values())
    m23 = [f"{b}.{m}" for b in tables["t2_3"]["blocks"].values() for m in tables["t2_3"]["measures"].values()]
    out = []
    for (t, q), ss in sorted(states.items()):
        if t == "t3_6":
            for s in ss:
                for parent, ch in kids.items():
                    for m in m36:
                        out.append((f"E1 {q} {s} {parent}.{m}", [(t, q, s, c, m) for c in ch], (t, q, s, parent, m)))
            for l in lines:
                for m in m36:
                    out.append((f"E2 {q} {l['id']}.{m}", [(t, q, s, l["id"], m) for s in ss if s != "IN"], (t, q, "IN", l["id"], m)))
        elif t == "t2_3":
            for s in ss:
                for m in m23:
                    out.append((f"E3 {q} {s} {m}", [(t, q, s, g, m) for g in GROUPS], (t, q, s, "all", m)))
                if ("t3_6", q) in states:
                    for m in ("amount", "accounts"):
                        out.append((f"E5 {q} {s} total.{m}", [(t, q, s, "all", f"total.{m}")], ("t3_6", q, s, "total", m)))
            for g in (*GROUPS, "all"):
                for m in m23:
                    out.append((f"E4 {q} {g} {m}", [(t, q, s, g, m) for s in ss if s != "IN"], (t, q, "IN", g, m)))
        elif t == "t3_9_industry":
            subs = list(tables["t3_9_industry"]["sub_sectors"].values())
            for s in ss:
                out.append((f"E6 {q} {s} industry", [(t, q, s, sub, "amount") for sub in subs], ("t3_6", q, s, "industry", "amount")))
    return out


def delta(V: dict, eq: tuple) -> float | None:
    """parts − whole, or None when the equation holds (or has nothing printed)."""
    name, parts, whole = eq
    if whole not in V:
        return float("nan") if any(p in V for p in parts) else None
    d = sum(V.get(p, 0.0) for p in parts) - V[whole]
    return d if abs(d) > 1e-6 + 1e-9 * abs(V[whole]) else None


def failed(V: dict, eq: tuple) -> str | None:
    name, parts, whole = eq
    if whole not in V:
        if any(p in V for p in parts):
            return f"{name}: parts printed, whole missing"
        return None
    got, want = sum(V.get(p, 0.0) for p in parts), V[whole]
    if abs(got - want) > 1e-6 + 1e-9 * abs(want):
        return f"{name}: parts {got:,.4f} ≠ {want:,.4f} (Δ {got - want:,.4f})"
    return None


def presence(V: dict, quarters: dict[str, list[str]], res: Resolver) -> list[str]:
    """W: a state holds values iff the quarter is in its window. Population: every roster state ×
    every saved quarter of every table (`timeline.json`), not the states that happen to appear."""
    held = defaultdict(set)
    for (t, q, s, e, m) in V:
        held[(t, q)].add(s)
    out = []
    for t, qs in quarters.items():
        for q in qs:
            for s in res.states:
                if t == "t3_9_industry" and s == "IN":
                    continue  # Table 3.9 prints districts; All India is not a row of it
                has, should = s in held[(t, q)], res.exists(s, q)
                if has and not should:
                    out.append(f"W {t} {q} {s}: values outside its window")
                elif should and not has:
                    out.append(f"W {t} {q} {s}: no value inside its window")
    return out


def recorded_path() -> Path:
    return manifest.path(PIPELINE, "data_dir") / "inconsistencies.json"


def current(V: dict, eqs: list) -> dict[str, float]:
    """check name → rounded difference, for every equation that fails now."""
    out = {}
    for e in eqs:
        d = delta(V, e)
        if d is not None:
            out[e[0]] = round(d, 4) if d == d else "whole missing"
    return out


def run(V: dict, quarters: dict, tables: dict, res: Resolver,
        recorded: dict[str, float] | None = None) -> tuple[list[str], int, int]:
    eqs = equations(V, tables)
    recorded = recorded or {}
    now = current(V, eqs)
    by = {e[0]: e for e in eqs}
    probs = [failed(V, by[k]) for k in now if recorded.get(k) != now[k]]
    probs += [f"{k}: recorded as RBI's inconsistency (Δ {v}) but now {'holds' if k not in now else f'Δ {now[k]}'}; "
              f"re-record after review" for k, v in recorded.items() if now.get(k) != v]
    return probs + presence(V, quarters, res), len(eqs), sum(1 for k in now if recorded.get(k) == now[k])


def measure(V: dict, tables: dict) -> dict:
    """Inject one error at a time into every value — a 1% shift, then deletion — and count the
    injections some equation catches. Only the equations holding the value can change, so only
    they are re-evaluated (the same `failed` the gate runs). Known-good control: the unmutated
    table must fail nothing."""
    eqs = equations(V, tables)
    holds = defaultdict(list)
    for e in eqs:
        for k in (*e[1], e[2]):
            holds[k].append(e)
    rp = recorded_path()
    recorded = json.loads(rp.read_text())["inconsistencies"] if rp.exists() else {}
    control = [k for k, v in current(V, eqs).items() if recorded.get(k) != v]
    res = {"values": len(V), "equations": len(eqs), "control_unrecorded_failures": len(control)}
    for kind in ("shift_1pct", "delete"):
        caught, missed = 0, []
        for k, v in list(V.items()):
            if v == 0:
                continue  # a zero shifted by 1% or deleted is the same value: nothing to catch
            base = [delta(V, e) for e in holds[k]]
            if kind == "shift_1pct":
                V[k] = v * 1.01          # mutate in place and restore: a copy per injection is O(N²)
            else:
                del V[k]
            hit = any(_differs(delta(V, e), b) for e, b in zip(holds[k], base))
            V[k] = v
            if hit:
                caught += 1
            else:
                missed.append(k)
        res[kind] = {"injected": caught + len(missed), "caught": caught,
                     "missed_by_table": dict(sorted(_count(missed).items())), "missed_example": missed[:3]}
    return res


def _differs(a, b) -> bool:
    """A check's verdict moved: it newly fails, or a recorded failure changed its difference."""
    if a is None or b is None:
        return (a is None) != (b is None)
    return not (a == b or (a != a and b != b))


def _count(keys):
    c = defaultdict(int)
    for k in keys:
        c[f"{k[0]}:{k[2] == 'IN' and 'all-India' or 'state'}"] += 1
    return c


def main() -> int:
    ap = argparse.ArgumentParser(description="BSR-1 state presence and exact sums")
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--record", action="store_true", help="write today's failures as RBI's inconsistencies")
    a = ap.parse_args()
    reader_tables = json.loads((HERE / "tables.json").read_text())["tables"]
    V = load_values()
    if a.measure:
        print(json.dumps(measure(V, reader_tables), indent=1, default=str))
        return 0
    quarters = json.loads(manifest.path(PIPELINE, "timeline").read_text())["tables"]
    undeclared = sorted(set(quarters) - set(reader_tables))
    if undeclared:
        print(f"  ✗ saved tables {undeclared} are not declared in tables.json")
        return 1
    if a.record:
        now = current(V, equations(V, reader_tables))
        recorded_path().write_text(json.dumps({
            "_meta": {"what": "equations (validate_bsr1.py E1–E6) RBI's own BSR-1 figures fail, with the exact "
                              "difference parts − whole; reviewed before commit (STATEWISE_SPEC §6)",
                      "count": len(now)},
            "inconsistencies": dict(sorted(now.items()))}, indent=1, ensure_ascii=False) + "\n")
        print(f"  Recorded {len(now)} inconsistenc(ies) in {recorded_path().name}")
        return 0
    rp = recorded_path()
    recorded = json.loads(rp.read_text())["inconsistencies"] if rp.exists() else {}
    probs, n, known = run(V, quarters, reader_tables, Resolver(), recorded)
    for p in probs[:25]:
        print("  ✗ " + p)
    if len(probs) > 25:
        print(f"  … {len(probs) - 25} more")
    states = len(Resolver().states)
    print(f"  {'✓' if not probs else '✗'} {n:,} sum checks (E1–E6) and presence of {states} roster states "
          f"× {sum(len(q) for q in quarters.values())} table-quarters: {len(probs)} problem(s), "
          f"{known} recorded RBI inconsistenc(ies) as recorded")
    return 0 if not probs else 1


if __name__ == "__main__":
    sys.exit(main())
