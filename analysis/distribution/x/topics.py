#!/usr/bin/env python3
"""What the X reply engine may search for, derived from the dashboard and approved by the user
(DISTRIBUTION_SPEC §18.4).

A reply is worth posting only where we hold a number the thread lacks, so the topics are the
dashboard's own rows: nothing is searched that no table can answer. The ROWS of each topic are
derived from the table sidecars (`web/public/data/*_table.json` and the per-bank files they list);
the search TERMS and the STATUS belong to the user. Re-running `propose` refreshes the rows, adds
new topics as `proposed`, and keeps every term and approval already given. Only `approved` topics
are ever searched (`replies.py queries`).

Four kinds of topic, one rule each:
  sector   a named line of a credit table (SIBC, NBFC): "Loans against gold jewellery". Lines
           with the same name in several pipelines share one topic.
  measure  a bank-group table (payments, bank-wise: cuts ending `-category`): the topic is what
           the table measures ("credit card POS spend"), not "Private Sector Banks".
  total    the total row of a credit table ("sibc-main total" = non-food bank credit).
  bank     one bank, by its roster id (`analysis/ontology/banks.json`): its bank-wise book and
           every payments table it appears in.
A remainder ("Others", "Other …") is never a topic (DECISIONS: a remainder is not a sector).

    python3 analysis/distribution/x/topics.py propose   # refresh rows, add new topics as proposed
    python3 analysis/distribution/x/topics.py check     # fail if the file is stale vs the sidecars
    python3 analysis/distribution/x/topics.py review    # list topics awaiting the user's decision
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

for _p in Path(__file__).resolve().parents:
    if (_p / ".git").is_dir():
        sys.path.insert(0, str(_p / "analysis"))
        break
from core.paths import ROOT  # noqa: E402
from core import banks as roster  # noqa: E402

DATA = ROOT / "web/public/data"
QUERIES = ROOT / "analysis/distribution/x/search_queries.json"
PIPELINES = ("sibc", "nbfc", "atm_pos", "rbi_bankwise")   # every sidecar with a `_table.json`
STATUSES = {"proposed", "approved", "rejected"}
USER_FIELDS = ("terms", "status", "note")                 # never overwritten by propose

# Words a thread about stock picks, listings or politics carries. A thread with any of them is
# ranked out: a reply there reads as investment commentary (accounts.md "Leave out").
DEFAULT_EXCLUDE = ["IPO", "GMP", "multibagger", "target price", "stock tip", "buy call",
                   "sell call", "breakout", "election", "BJP", "Congress"]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def plain(label: str) -> str:
    """A table label as a person would search it: parentheticals dropped."""
    while re.search(r"\([^()]*\)", label):                  # innermost first: "(Incl. FCNR (B), …)"
        label = re.sub(r"\([^()]*\)", " ", label)
    return " ".join(label.split())


def is_remainder(entity: str) -> bool:
    return bool(re.match(r"(?i)others?\b", entity.strip()))


SEP = " | "   # entity names carry "/" ("SF/MF") and cut ids of bank files carry it too


def row_id(pipeline: str, cut: str, entity: str | None) -> str:
    """`pipeline | cut-or-bank-file | entity`; the cut's total row is entity TOTAL."""
    return SEP.join((pipeline, cut, entity if entity else "TOTAL"))


def load_sidecar(pipeline: str) -> dict:
    path = DATA / f"{pipeline}_table.json"
    if not path.exists():
        raise SystemExit(f"✗ {path.relative_to(ROOT)} is missing: a pipeline with no table cannot "
                         f"be searched, and silence here would read as 'no topics'")
    return json.loads(path.read_text())


def derive() -> dict[str, dict]:
    """Every topic the sidecars support, with its rows. Population: the cuts of each sidecar in
    PIPELINES, plus the per-bank files each sidecar lists under `_banks` / `_books`."""
    topics: dict[str, dict] = {}

    def add(tid: str, kind: str, label: str, row: str):
        t = topics.setdefault(tid, {"id": tid, "kind": kind, "label": label, "rows": []})
        if row not in t["rows"]:
            t["rows"].append(row)

    payments_names = roster.Resolver("atm_pos")
    labels = roster.labels()
    for p in PIPELINES:
        side = load_sidecar(p)
        for cut_id, cut in side["cuts"].items():
            if cut_id.endswith("-category"):
                tid = "measure:" + slug(cut_id.removesuffix("-category"))
                label = cut.get("title") or cut.get("metric") or cut_id
                add(tid, "measure", label, row_id(p, cut_id, None))
                for part in cut["parts"]:
                    add(tid, "measure", label, row_id(p, cut_id, part["entity"]))
                continue
            if cut.get("total"):
                # The table's own total ("non-food bank credit") is what most threads quote.
                add("total:" + cut_id, "total", f"{cut_id} total", row_id(p, cut_id, None))
            for part in cut["parts"]:
                ent = part["entity"]
                if not ent or is_remainder(ent):
                    continue
                add("sector:" + slug(plain(ent)), "sector", plain(ent), row_id(p, cut_id, ent))
        for info in side.get("_banks", {}).values():
            bank_file = json.loads((DATA / info["file"]).read_text())
            for part in bank_file["parts"]:
                bid = payments_names(part["entity"]) if p == "atm_pos" else None
                if bid:
                    add("bank:" + bid, "bank", labels[bid], row_id(p, info["file"], part["entity"]))
        for bid, rel in side.get("_books", {}).items():
            book = json.loads((DATA / rel).read_text())
            for part in book["parts"]:
                add("bank:" + bid, "bank", labels.get(bid, book.get("title", bid)),
                    row_id(p, rel, part["entity"]))
    for t in topics.values():
        t["rows"].sort()
    return topics


def default_terms(t: dict) -> list[str]:
    """Plain phrases; replies.py quotes them for X and matches them as whole words in a thread."""
    return [t["label"]]


def load() -> dict:
    if not QUERIES.exists():
        return {"_meta": {}, "exclude": {"status": "proposed", "terms": DEFAULT_EXCLUDE}, "topics": []}
    return json.loads(QUERIES.read_text())


def merge(current: dict, derived: dict[str, dict]) -> tuple[dict, dict]:
    """Derived fields from the sidecars, user fields from the file. Returns (file, changes)."""
    old = {t["id"]: t for t in current["topics"]}
    out, changes = [], {"new": [], "rows_changed": [], "orphaned": []}
    for tid in sorted(derived):
        d, o = derived[tid], old.get(tid)
        t = {"id": tid, "kind": d["kind"], "label": d["label"]}
        if o:
            for f in USER_FIELDS:
                if f in o:
                    t[f] = o[f]
            if o.get("rows") != d["rows"]:
                changes["rows_changed"].append(tid)
        else:
            t.update(terms=default_terms(d), status="proposed")
            changes["new"].append(tid)
        t["rows"] = d["rows"]
        out.append(t)
    for tid, o in sorted(old.items()):
        if tid not in derived:
            # Kept, never dropped: the user's approval stays visible, and an orphan is never searched.
            out.append({**o, "orphaned": True})
            if not o.get("orphaned"):
                changes["orphaned"].append(tid)
    meta = {
        "purpose": "Search topics for the X reply engine (DISTRIBUTION_SPEC §18.4). rows are derived "
                   "from the table sidecars by topics.py propose; terms, status and note are the "
                   "user's. Only status 'approved' is searched; an orphaned topic is never searched.",
        "statuses": sorted(STATUSES),
        "periods": {p: load_sidecar(p)["_meta"]["period"] for p in PIPELINES},
    }
    return {"_meta": meta, "exclude": current.get("exclude") or
            {"status": "proposed", "terms": DEFAULT_EXCLUDE}, "topics": out}, changes


def validate(doc: dict) -> list[str]:
    errs = []
    for t in doc["topics"]:
        if t.get("status") not in STATUSES:
            errs.append(f"{t['id']}: status {t.get('status')!r} is not one of {sorted(STATUSES)}")
        if t.get("status") == "approved" and not t.get("terms"):
            errs.append(f"{t['id']}: approved with no search terms")
    if doc["exclude"].get("status") not in STATUSES:
        errs.append(f"exclude: status {doc['exclude'].get('status')!r}")
    return errs


def write(doc: dict) -> None:
    QUERIES.write_text(json.dumps(doc, indent=2, ensure_ascii=False))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["propose", "check", "review"])
    a = ap.parse_args()
    current = load()
    doc, changes = merge(current, derive())
    errs = validate(doc)

    if a.command == "propose":
        write(doc)
        n = {s: sum(t.get("status") == s for t in doc["topics"]) for s in sorted(STATUSES)}
        print(f"✓ {QUERIES.relative_to(ROOT)}: {len(doc['topics'])} topics {n}; "
              f"{len(changes['new'])} new, {len(changes['rows_changed'])} with changed rows, "
              f"{len(changes['orphaned'])} newly orphaned")
        for e in errs:
            print(f"  ✗ {e}")
        return 1 if errs else 0

    if a.command == "check":
        stale = changes["new"] + changes["rows_changed"] + changes["orphaned"]
        if not QUERIES.exists():
            print(f"✗ {QUERIES.relative_to(ROOT)} does not exist: run topics.py propose")
            return 1
        if doc["_meta"]["periods"] != current.get("_meta", {}).get("periods"):
            stale.append("periods")
        for e in errs:
            print(f"✗ {e}")
        if stale:
            print(f"✗ search topics are stale vs the sidecars ({len(stale)}: {', '.join(stale[:6])}"
                  f"{' …' if len(stale) > 6 else ''}); run topics.py propose, then review")
        if errs or stale:
            return 1
        print(f"✓ search topics match the sidecars ({len(doc['topics'])} topics)")
        return 0

    # review
    pending = [t for t in doc["topics"] if t.get("status") == "proposed" and not t.get("orphaned")]
    if doc["exclude"]["status"] != "approved":
        print(f"exclude (proposed): {', '.join(doc['exclude']['terms'])}\n")
    for kind in ("total", "sector", "measure", "bank"):
        ts = [t for t in pending if t["kind"] == kind]
        if ts:
            print(f"{kind} · {len(ts)} proposed")
            for t in ts:
                print(f"  {t['id']:<48} {' | '.join(t['terms']):<40} {len(t['rows'])} rows  {t.get('note', '')}")
    print(f"\n{len(pending)} proposed · edit terms/status in {QUERIES.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
