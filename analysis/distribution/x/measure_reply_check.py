#!/usr/bin/env python3
"""Measure replies.check by enumeration (DECISIONS: no gate without a measured catch rate AND
false-rejection rate). Population: every row any topic in search_queries.json can cite, i.e. every
row a reply could quote; each displayed number in it is one control.

  known-good  the cell's display quoted as shown (with its deflator's change for real credit)
              → must pass. False rejections / goods = the false-rejection rate.
  known-bad   the same sentence with the number altered: last digit ±1, one decimal dropped,
              unit swapped (% ↔ pp, L Cr ↔ Cr) → must fail. An alteration that happens to equal
              another value the row may quote is a COLLISION, counted apart, not as a miss.
  topic scope the same alterations against every row of a topic: what the check catches when a
              draft cites more rows than it quotes (the honest rate; cite the fewest rows).

    python3 analysis/distribution/x/measure_reply_check.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replies as rp  # noqa: E402

SWAP = {"%": "pp", "pp": "%", "L Cr": "Cr", "Cr": "L Cr"}


def render(digits: str, unit: str) -> str:
    return ("₹" if unit in ("L Cr", "Cr") else "") + digits + ({"%": "%", "": ""}.get(unit, " " + unit) if unit != "L Cr" else "L Cr")


def bads(digits: str, unit: str) -> list[tuple[str, str, str]]:
    out = []
    last = int(digits[-1])
    for kind, d in (("+1", (last + 1) % 10), ("-1", (last - 1) % 10)):
        out.append((kind, digits[:-1] + str(d), unit))
    if "." in digits:
        whole, dec = digits.split(".")
        out.append(("rounded", f"{float(digits):.{len(dec) - 1}f}" if len(dec) > 1 else whole, unit))
    if unit in SWAP:
        out.append(("unit", digits, SWAP[unit]))
    return out


def main() -> int:
    doc = rp.load_queries()
    rows = sorted({r for t in doc["topics"] if not t.get("orphaned") for r in t["rows"]})
    good = bad = fr = caught = collide = 0
    misses, false_rejects = [], []
    by_kind: dict[str, list[int]] = {}
    for row in rows:
        c = rp.cells(row)
        allowed = rp.pool([row])
        for cell in c["cells"]:
            toks = rp.tokens(cell["display"])
            if len(toks) != 1:
                continue
            digits, unit = toks[0]
            extra = ""
            if cell["col"] == "real_credit" and cell.get("note") and rp.tokens(cell["note"]):
                d2, u2 = rp.tokens(cell["note"])[0]
                extra = f" Prices: +{d2}{u2}."
            good += 1
            text = f"It was {render(digits, unit)}.{extra}"
            if rp.check(text, [row]):
                fr += 1
                false_rejects.append((row, cell["display"], rp.check(text, [row])))
            for kind, d, u in bads(digits, unit):
                if (d, u) in allowed:
                    collide += 1
                    continue
                bad += 1
                errs = rp.check(f"It was {render(d, u)}.{extra}", [row])
                k = by_kind.setdefault(kind, [0, 0])
                k[1] += 1
                if errs:
                    caught += 1
                    k[0] += 1
                else:
                    misses.append((row, cell["display"], kind, render(d, u)))
    print(f"rows {len(rows)} · known-good {good} · known-bad {bad} · collisions {collide}")
    print(f"false-rejection rate {fr}/{good} = {100 * fr / max(good, 1):.2f}%")
    print(f"catch rate {caught}/{bad} = {100 * caught / max(bad, 1):.2f}%")
    for k, (c_, n) in sorted(by_kind.items()):
        print(f"  {k:<8} {c_}/{n}")
    for x in false_rejects[:8]:
        print("  FALSE REJECT", x)
    for x in misses[:8]:
        print("  MISS", x)
    # Scope: the same alterations judged against a whole TOPIC's rows, the widest a draft may
    # cite. Here an altered number can equal some other cell, so this is the honest catch rate
    # when a draft cites more rows than it quotes.
    print("topic scope, had check not required every cited row to be quoted (it does, since 2026-12-06):")
    for kind_name in ("sector", "measure", "bank"):
        n = c_ = 0
        for t in doc["topics"]:
            if t.get("orphaned") or t["kind"] != kind_name:
                continue
            allowed = rp.pool(t["rows"])
            own = set()
            for row in t["rows"]:
                for cell in rp.cells(row)["cells"]:
                    own.update(rp.tokens(cell["display"]))
            for digits, unit in own:
                for _, d, u in bads(digits, unit):
                    n += 1
                    c_ += (d, u) not in allowed
        print(f"  {kind_name:<8} {c_}/{n} = {100 * c_ / max(n, 1):.1f}% caught")
    return 0 if not fr and not misses else 1


if __name__ == "__main__":
    sys.exit(main())
