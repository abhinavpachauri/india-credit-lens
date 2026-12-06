#!/usr/bin/env python3
"""Does the story pool find what the editor picked? (DISTRIBUTION_SPEC §19.3, measured per DECISIONS)

The 30 X posts of batch 2026-11-07 were picked by hand from September 2026 data. Replaying the
pool one reading back (`stories.build(back=1)`, September for SIBC, NBFC and payments) asks, for
each post's row: is it in the pool, and where does it rank among its pipeline's stories?

That is agreement with one editor on one month, not a catch rate against a truth. Its use is the
miss list: a post the pool leaves out names a factor the score does not see.

    python3 analysis/distribution/measure_stories.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stories  # noqa: E402

BATCH = "2026-11-07"
# post slug → (row id pattern: pipeline, table, entity prefix). Entity "TOTAL" is the table's total.
PICKED = {
    "non-food-credit-new-high":      ("sibc", "sibc-main", "TOTAL"),
    "medium-firms-fastest":          ("sibc", "sibc-ind-size", "Medium"),
    "services-share-of-new":         ("sibc", "sibc-main", "Services"),
    "construction-credit-peak":      ("sibc", "sibc-industry-type", "Construction"),
    "hdfc-sbi-card-value-at-shops":  ("atm_pos", "atm_pos_banks/cc-pos-txn-val-banks.json", "HDFC BANK"),
    "card-balances-net-of-cpi":      ("sibc", "sibc-pl", "Credit Card"),
    "gold-loans-net-of-cpi":         ("sibc", "sibc-pl", "Loans against gold"),
    "fertiliser-credit-peak":        ("sibc", "sibc-chemicals-sub", "Fertiliser"),
    "card-swipes-vs-value-at-shops": ("atm_pos", "cc-pos-txn-vol-category", "TOTAL"),
    "petroleum-net-of-fuel-prices":  ("sibc", "sibc-industry-type", "Petroleum"),
    "axis-upi-qr-one-month-jump":    ("atm_pos", "atm_pos_banks/upi-qr-banks.json", "AXIS BANK"),
    "bank-credit-to-nbfcs":          ("sibc", "sibc-services", "Non-Banking Financial"),
    "infrastructure-is-power":       ("sibc", "sibc-infra-sub", "Power"),
    "card-spend-leads-balances":     ("atm_pos", "cc-pos-txn-val-category", "TOTAL"),
    "loans-against-fixed-deposits":  ("sibc", "sibc-pl", "Advances against Fixed"),
    "nbfc-retail-gold-loans":        ("nbfc", "nbfc-main", "Retail"),
    "chemicals-credit-vs-output":    ("sibc", "sibc-industry-type", "Chemicals"),
    "debit-cards-at-shops-and-atms": ("atm_pos", "dc-pos-txn-val-category", "TOTAL"),
    "housing-share-of-new":          ("sibc", "sibc-pl", "Housing"),
    "wholesale-vs-retail-trade":     ("sibc", "sibc-trade-sub", "Wholesale"),
    "bharat-qr-shrinks":             ("atm_pos", "bharat-qr-category", "TOTAL"),
    "idfc-first-cards":              ("atm_pos", "atm_pos_banks/credit-cards-banks.json", "IDFC"),
    "sugar-credit-shrinks":          ("sibc", "sibc-industry-type", "Food Processing"),
    "cement-credit-net-of-prices":   ("sibc", "sibc-industry-type", "Cement"),
    "small-finance-bank-cards":      ("atm_pos", "cc-category", "Small Finance"),
    "electronics-credit-vs-output":  ("sibc", "sibc-engineering-sub", "Electronics"),
    "steel-credit-net-of-prices":    ("sibc", "sibc-basic-metal-sub", "Iron and Steel"),
    "onsite-atms-private-banks":     ("atm_pos", "atm-onsite-category", "Private Sector"),
    "education-loans-slowest":       ("sibc", "sibc-pl", "Education"),
    "commercial-real-estate-peak":   ("sibc", "sibc-services", "Commercial Real Estate"),
}


def find(rows, pipeline, table, entity):
    hits = [r for r in rows if r["pipeline"] == pipeline
            and r["id"].split(stories.topics.SEP)[1] == table and r["entity"].startswith(entity)]
    return hits[0] if hits else None


def main() -> int:
    doc = stories.build(back=1, keep_all=True)
    pool, rows = doc["stories"], doc["all"]
    rank = {s["id"]: s["rank"] for s in pool}
    in_pool = top10 = top20 = 0
    misses = []
    print(f"{'post':<32} {'row':<58} score  rank  factors / traps")
    for slug, (p, t, e) in PICKED.items():
        r = find(rows, p, t, e)
        if not r:
            print(f"{slug:<32} ✗ row not found ({p} | {t} | {e}…)")
            misses.append((slug, "row not found"))
            continue
        k = rank.get(r["id"])
        in_pool += k is not None
        top10 += bool(k and k <= 10)
        top20 += bool(k and k <= 20)
        fs = ",".join(x for x in r["factors"] if x != "record_kind")
        tr = ",".join(x["trap"] for x in r["traps"])
        print(f"{slug:<32} {r['id'][:58]:<58} {r['score']:>4.0f}  {k or '—':>4}  [{fs}] {tr}")
        if k is None:
            misses.append((slug, f"score {r['score']:.0f} [{fs}]"))
    n = len(PICKED)
    sizes = ", ".join(f"{p} {sum(s['pipeline'] == p for s in pool)}"
                      for p in sorted({s["pipeline"] for s in pool}))
    print(f"\nin pool {in_pool}/{n} ({100 * in_pool / n:.0f}%) · in its pipeline's top 10 {top10}/{n}, "
          f"top 20 {top20}/{n} · pool {len(pool)} stories ({sizes})")
    for slug, why in misses:
        print(f"  miss {slug}: {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
