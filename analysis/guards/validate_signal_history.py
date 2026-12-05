#!/usr/bin/env python3
"""
Check 2e: Signal history integrity validation.

Validates:
  A. registry.json schema — required fields, valid status values, known pipelines/domains
  B. signals.db integrity — tables present, layer-1 metrics have rows, no orphaned metric_ids,
                            registry current_status matches DB latest
  C. Continuity — every L1 compute signal in registry has at least one DB row

Exit 0 = all checks pass. Exit 1 = failures found.

Run directly or via run_evals.py / run_atm_pos_evals.py.
"""

import json
import sqlite3
import sys
from pathlib import Path

import sys
sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / ".git").is_dir()) / "analysis"))
from core.paths import ROOT as REPO
from core import cadence
ANAL  = REPO / "analysis"
SIG   = ANAL / "signals"
REG   = SIG / "registry.json"
DB    = SIG / "signals.db"

VALID_STATUSES  = {"new", "active", "strengthening", "weakening", "stable", "declining", "reversed", "absent", "unknown", "pending", "retired"}
REQUIRED_SIG    = {"id", "pipeline", "domain", "type", "first_seen", "current_status", "title"}
VALID_SIG_TYPES = {"data", "inference", "hypothesis", "insight", "gap", "opportunity"}
VALID_LAYERS    = {1, 2, 3}

failures: list[str] = []
warnings: list[str] = []

def fail(msg: str) -> None:
    failures.append(msg)

def warn(msg: str) -> None:
    warnings.append(msg)

def load_json(path: Path) -> dict | list | None:
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        fail(f"File not found: {path}")
        return None
    except json.JSONDecodeError as e:
        fail(f"JSON parse error in {path}: {e}")
        return None

# ─── Check A: registry.json schema ───────────────────────────────────────────

def check_registry(reg: dict) -> set[str]:
    """Validate registry schema. Returns set of known pipelines."""
    known_pipelines: set[str] = set()
    known_domains: set[str] = set()

    # _meta
    meta = reg.get("_meta", {})
    if not meta.get("schema_version"):
        fail("registry._meta.schema_version missing")
    if not meta.get("last_updated"):
        warn("registry._meta.last_updated missing")

    # pipelines
    pipelines = reg.get("pipelines", {})
    if not pipelines:
        fail("registry.pipelines is empty")
    known_pipelines = set(pipelines.keys())

    # domains
    domains = reg.get("domains", {})
    if not domains:
        fail("registry.domains is empty")
    known_domains = set(domains.keys())

    # signals
    signals = reg.get("signals", {})
    if not signals:
        fail("registry.signals is empty")

    for sig_id, sig in signals.items():
        # ID must match key
        if sig.get("id") != sig_id:
            fail(f"registry.signals['{sig_id}'].id mismatch: '{sig.get('id')}'")

        # Required fields
        missing = REQUIRED_SIG - set(sig.keys())
        if missing:
            fail(f"registry.signals['{sig_id}'] missing fields: {missing}")
            continue

        # Pipeline must be known
        if sig["pipeline"] not in known_pipelines:
            fail(f"registry.signals['{sig_id}'].pipeline '{sig['pipeline']}' not in pipelines registry")

        # Domain must be known
        if sig["domain"] not in known_domains:
            fail(f"registry.signals['{sig_id}'].domain '{sig['domain']}' not in domains registry")

        # Type must be valid
        if sig["type"] not in VALID_SIG_TYPES:
            warn(f"registry.signals['{sig_id}'].type '{sig['type']}' unexpected — expected one of {VALID_SIG_TYPES}")

        # current_status must be valid
        if sig["current_status"] not in VALID_STATUSES:
            fail(f"registry.signals['{sig_id}'].current_status '{sig['current_status']}' invalid")

        # first_seen format YYYY-MM-DD (None allowed for signals not yet appended)
        fs = sig.get("first_seen")
        if fs is not None and (not isinstance(fs, str) or len(fs) != 10 or fs[4] != "-" or fs[7] != "-"):
            fail(f"registry.signals['{sig_id}'].first_seen '{fs}' is not YYYY-MM-DD")

        # layer field
        layer = sig.get("layer")
        if layer is None:
            warn(f"registry.signals['{sig_id}'] missing 'layer' field (expected 1, 2, or 3)")
        elif layer not in VALID_LAYERS:
            fail(f"registry.signals['{sig_id}'].layer '{layer}' invalid — must be 1, 2, or 3")

        # Cadence — how often the VALUE can change, not how often the source publishes.
        # Required, because the alternative is what we had: every signal assumed monthly, the
        # assumption written nowhere, and the first quarterly source inheriting it silently.
        declared = sig.get("cadence")
        if declared is None:
            fail(f"registry.signals['{sig_id}'] declares no cadence — a signal that does not "
                 f"say how often it can change is a signal every reader assumes is monthly")
        elif not cadence.is_valid(declared):
            fail(f"registry.signals['{sig_id}'].cadence '{declared}' invalid — one of {cadence.CADENCES}")
        elif (declared == "annual") != bool((sig.get("compute") or {}).get("annual")):
            # Two names for one fact, kept in step by a check rather than by memory: the FY
            # signals have carried `compute.annual` since long before this field existed.
            fail(f"registry.signals['{sig_id}']: cadence '{declared}' disagrees with "
                 f"compute.annual={bool((sig.get('compute') or {}).get('annual'))}")

        # layer=1 data signals must have a compute spec
        if layer == 1 and sig.get("pipeline") == "sibc" and sig.get("type") == "data":
            if "compute" not in sig:
                warn(f"registry.signals['{sig_id}'] is layer=1 SIBC data signal but missing 'compute' spec")

    return known_pipelines


# ─── Check B: signals.db integrity ───────────────────────────────────────────

def check_db(reg_signals: dict, known_pipelines: set[str]) -> sqlite3.Connection | None:
    """
    B1. DB file exists and has expected tables.
    B2. Every layer-1 compute signal has at least one row in signals table (continuity).
    B3. No orphaned metric_ids (present in DB but not registry).
    (B4, "metric_ranges populated", was removed with the table on 2026-09-26: nothing read it.)
    B5. registry current_status matches the latest DB row status per L1 signal.

    Returns the open connection for reuse, or None on failure.
    """
    if not DB.exists():
        fail(f"signals.db not found at {DB} — run core/generate_signal_history.py append first")
        return None

    try:
        conn = sqlite3.connect(DB)
    except Exception as e:
        fail(f"Cannot open signals.db: {e}")
        return None

    # B1: tables exist
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    for expected in ("signals", "ingestion_log"):
        if expected not in tables:
            fail(f"signals.db missing table '{expected}'")
    if "signals" not in tables:
        conn.close()
        return None

    # B2: layer-1 compute signals should have DB rows (continuity)
    compute_signals = {
        sig_id for sig_id, sig in reg_signals.items()
        if sig.get("layer") == 1 and sig.get("compute")
    }
    db_metric_ids = {r[0] for r in conn.execute(
        "SELECT DISTINCT metric_id FROM signals"
    ).fetchall()}

    # Some methods are ANOMALY-SURFACED: they emit a row only when something is
    # worth flagging, so zero rows is their honest null, not a continuity gap.
    # `sibc-services-divergence` sat as a standing WARN for months for exactly
    # this reason — verified 2026-09-09 by recompute: it examines all 10 services
    # children in every period and flags none, because the flag rule requires
    # OPPOSITE YoY signs and every services sub-sector is growing.
    #
    # But "no rows" is also what an unwired signal looks like, and this project
    # has met that costume ten times. So the null is only accepted when the
    # method is demonstrably alive somewhere: if NO signal on the method has a
    # single row anywhere in the DB, the method itself is dead and that FAILS.
    # Declared here, beside the reader, so the two cannot drift.
    ANOMALY_SURFACED = {
        "csv_sector_divergence",   # child contradicts parent — flagged rows only
        "csv_bank_divergence",     # bank contradicts its category
        "csv_bank_step",           # a break in one bank's share (signals/README.md, "Story readings")
    }

    def method_of(sig_id: str) -> str:
        return ((reg_signals.get(sig_id, {}).get("compute") or {}).get("method", ""))

    live_methods = {
        method_of(mid) for mid in db_metric_ids if method_of(mid)
    }

    missing_from_db = compute_signals - db_metric_ids
    unexplained, honest_nulls = [], []
    for sid in sorted(missing_from_db):
        method = method_of(sid)
        if method in ANOMALY_SURFACED:
            if method in live_methods:
                honest_nulls.append(sid)          # flagged nothing; the method works
            else:
                fail(f"'{sid}' has no rows AND no signal on method '{method}' has "
                     f"any — the method is not producing, which is indistinguishable "
                     f"from an honest null unless we say so")
        else:
            unexplained.append(sid)

    for sid in unexplained[:10]:
        warn(f"Layer-1 compute signal '{sid}' has no rows in signals.db")
    if len(unexplained) > 10:
        warn(f"  ... and {len(unexplained) - 10} more layer-1 signals not in DB")
    for sid in honest_nulls:
        print(f"     B · {sid}: 0 rows — anomaly-surfaced, nothing flagged (expected)")

    # B3: orphaned metric_ids in DB not in registry
    all_reg_ids = set(reg_signals.keys())
    orphaned = db_metric_ids - all_reg_ids
    if orphaned:
        for sid in sorted(orphaned)[:5]:
            fail(f"signals.db has metric_id '{sid}' not found in registry.json")

    # B5: registry current_status matches latest DB status per L1 signal
    db_latest_status: dict[str, str] = {}
    for row in conn.execute(
        """SELECT s.metric_id, s.status
           FROM signals s
           WHERE s.entity_type='aggregate' AND s.entity_id='total'
             AND s.period = (
               SELECT MAX(s2.period) FROM signals s2
               WHERE s2.metric_id=s.metric_id AND s2.pipeline=s.pipeline
             )"""
    ).fetchall():
        db_latest_status[row[0]] = row[1]

    status_mismatches = 0
    for sig_id, sig in reg_signals.items():
        if sig.get("layer") != 1:
            continue
        reg_status = sig.get("current_status", "unknown")
        db_status  = db_latest_status.get(sig_id)
        # `absent` is a reading that cannot exist (a reason, not a status), and the sync skips it
        # exactly as it skips `unknown`: comparing it would fail every flag-only signal whose last
        # rows are absences (the 2023 merger window, signals/README.md "Series breaks").
        if db_status == "absent":
            continue
        if db_status and db_status != reg_status:
            fail(
                f"Status mismatch '{sig_id}' — registry='{reg_status}', DB latest='{db_status}'"
            )
            status_mismatches += 1

    # B6: no published `alloc` may exceed the bound coherence puts on it
    #
    # `alloc` = 100 * delta_i / net answers "of the net new units, how many went here".
    # When entities move against each other the net shrinks toward zero while the
    # numerators do not, so one entity's share of the net LEGITIMATELY exceeds 100%:
    # in May 2026 public banks added 204,595 POS terminals against a net of -55,885,
    # which is -366% and perfectly true.
    #
    # THIS CHECK ASSERTED THE WRONG THING UNTIL 2026-09-12. It failed anything over
    # 100% with the message "a share cannot exceed the whole" — false for a NET
    # denominator, and already contradicted in two places the author had read:
    # signals/README.md ("its only justification is the bound — no share beyond
    # +/-111%") and the allocation docstring ("at coherence 0.12 a share can
    # legitimately read 833%"). It stayed quiet only because none of the 134 windows
    # that existed then landed between 100% and 111%. At 520 windows, 30 do — and it
    # fired on 100.003%, where one category took all of the growth and two others
    # shrank by a rounding whisker. No threshold fixes that: even coherence_min=1.00
    # leaks 5 windows while withholding 62% of them.
    #
    # What IS provable, because |delta_i| <= gross for any single entity:
    #
    #       |share_i|  =  |delta_i| / |net|  <=  gross / |net|  =  1 / coherence
    #
    # So the bound is the property to assert, and it is the same property that
    # justifies `coherence_min` existing at all (0.90 -> no share past 111%). It still
    # catches what this check was built for: an invented 137% in a low-coherence
    # window breaches its own bound and fails.
    # THE BOUND IS A PROPERTY OF THE SUM-OF-PARTS DENOMINATOR, AND SINCE 2026-09-22 NOT
    # EVERY CUT USES ONE. The derivation above needs |delta_i| <= gross AND net == sum of the
    # same deltas. On an "of which" cut the denominator is the PARENT's own published
    # movement — an independent quantity — so the two are unrelated and no bound exists.
    #
    # Live case: bank credit to NBFCs GREW Rs 14,800 Cr over the year to May 2025 while both
    # named sub-types SHRANK (HFCs -16,385, PFIs -6,632) — all the growth is in the NBFCs RBI
    # does not name. HFCs read -110.7% of the parent's net, which is true: their book fell by
    # more than the whole line grew. (Over the sum of the parts it read +71.2% — a POSITIVE
    # share of a NEGATIVE net, which is the misleading version this rule removed.)
    #
    # So the bound is asserted where it is provable, and branch 2 gets the guard that is
    # actually meaningful there: its shares must NOT sum to 100, because that is precisely
    # what dividing by the parts again would produce. A `coverage` row marks branch 2.
    BOUND_TOLERANCE_PP = 0.5   # rounding room; stored values carry 4 decimals

    of_which = {
        (pl, per, mid[: -len("-allocation")])
        for pl, per, mid in conn.execute(
            """SELECT pipeline, period, metric_id FROM signals
               WHERE entity_type='coverage'"""
        )
    }
    coherence = {
        (pl, per, mid[: -len("-momentum")]): val
        for pl, per, mid, val in conn.execute(
            """SELECT pipeline, period, metric_id, value FROM signals
               WHERE entity_type='aggregate' AND entity_id='coherence'"""
        )
    }
    breaches, unbounded = [], []
    for pl, mid, per, eid, val in conn.execute(
        """SELECT pipeline, metric_id, period, entity_id, value FROM signals
           WHERE entity_type='alloc' ORDER BY ABS(value) DESC"""
    ):
        if (pl, per, mid[: -len("-allocation")]) in of_which:
            continue                      # branch 2 — no bound exists; checked below instead
        coh = coherence.get((pl, per, mid[: -len("-allocation")]))
        if coh is None:
            # An `alloc` row with no coherence row is not a pass — it is a share whose
            # bound cannot be computed, which is the absence-shaped failure this
            # codebase keeps paying for.
            unbounded.append((pl, mid, per, eid, val))
            continue
        if coh > 0 and abs(val) > 100.0 / coh + BOUND_TOLERANCE_PP:
            breaches.append((pl, mid, per, eid, val, coh))

    for pl, mid, per, eid, val, coh in breaches[:5]:
        fail(
            f"allocation share beyond its bound — {mid} {per} ({pl}): "
            f"'{eid}' at {val:.1f}% of net, but coherence {coh:.4f} bounds it at "
            f"+/-{100.0 / coh:.1f}%. Either the momentum rows and the allocation rows "
            f"disagree, or the share was computed against the wrong net."
        )
    for pl, mid, per, eid, val in unbounded[:5]:
        fail(
            f"allocation share with no coherence row — {mid} {per} ({pl}): "
            f"'{eid}' at {val:.1f}%, and nothing to bound it against."
        )

    # B6b: an "of which" cut's shares must NOT account for all the new money. They are shares
    # of the PARENT's movement while the parts are only a fraction of it, so a tidy 100 means
    # the denominator silently reverted to the sum of the parts — the defect, not the fix.
    #
    # Population (fixed 2026-12-03): EVERY "of which" cut is tested, and only the report is
    # truncated. It used to test `list(sums.items())[:5]` — the first five cuts in whatever
    # order SQLite returned rows — so 132 of 137 cuts were never read, and an append to an
    # unrelated pipeline reshuffled which five. That is how two bank-wise cuts surfaced.
    #
    # Exemption: a cut whose named parts ARE the parent (coverage within COVERAGE_WHOLE_PP of
    # 100%) legitimately sums to 100 — the parts' move is the parent's move — and there the
    # reverted denominator gives the same numbers, so it is neither detectable nor harmful.
    # Live cases: bank-wise gross credit 2018-09 (coverage 100.17%), agriculture 2026-06
    # (100.01%): every SCB is listed, so the banks are the whole.
    COVERAGE_WHOLE_PP = 0.5
    coverage_of = {
        (pl, per, mid[: -len("-allocation")]): val
        for pl, per, mid, val in conn.execute(
            """SELECT pipeline, period, metric_id, value FROM signals
               WHERE entity_type='coverage'"""
        )
    }
    sums: dict = {}
    for pl, mid, per, val in conn.execute(
        """SELECT pipeline, metric_id, period, value FROM signals
           WHERE entity_type='alloc'"""
    ):
        key = (pl, per, mid[: -len("-allocation")])
        if key in of_which:
            sums[(pl, mid, per)] = sums.get((pl, mid, per), 0.0) + val
    reverted = [
        (pl, mid, per) for (pl, mid, per), s in sorted(sums.items())
        if abs(s - 100.0) < 0.01
        and abs((coverage_of.get((pl, per, mid[: -len("-allocation")])) or 0.0) - 100.0)
            >= COVERAGE_WHOLE_PP
    ]
    for pl, mid, per in reverted[:5]:
        fail(
            f"'of which' allocation sums to 100 — {mid} {per} ({pl}): the parts are a "
            f"SUBSET of this cut, so their shares of the new money cannot account for "
            f"all of it. The denominator has reverted to the sum of the parts."
            + (f" ({len(reverted)} cuts in all)" if len(reverted) > 5 else "")
        )

    # Summary
    total_rows   = conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
    pipeline_rows = conn.execute(
        "SELECT pipeline, COUNT(DISTINCT period), COUNT(*) FROM signals GROUP BY pipeline"
    ).fetchall()

    print(f"     B ✓ {total_rows} signal rows")
    for pl, n_periods, n_rows in pipeline_rows:
        print(f"       {pl}: {n_periods} period(s), {n_rows} rows")
    if not unexplained:
        print(f"     B ✓ continuity: all {len(compute_signals)} L1 compute signals accounted for")
    if not status_mismatches:
        print(f"     B ✓ status sync: registry matches DB latest for all L1 signals")
    if not breaches and not unbounded:
        n_alloc = conn.execute(
            "SELECT COUNT(*) FROM signals WHERE entity_type='alloc'"
        ).fetchone()[0]
        print(f"     B ✓ allocation sanity: all {n_alloc} alloc shares within the bound "
              f"coherence puts on them (|share| <= 100/coherence)")

    return conn


# ─── main ─────────────────────────────────────────────────────────────────────

def main() -> int:
    print("Check 2e: signal history integrity")
    print()

    reg = load_json(REG)
    if reg is None:
        print("FAIL — registry.json missing or unparseable")
        return 1

    # Check A
    print("  A. registry.json schema ...")
    known_pipelines = check_registry(reg)
    reg_signals = reg.get("signals", {})
    if not failures:
        print(f"     ✓ {len(reg_signals)} signals, {len(known_pipelines)} pipelines, {len(reg.get('domains', {}))} domains")

    # Check B (includes continuity + status sync, both sourced from DB)
    print("\n  B. signals.db integrity ...")
    conn = check_db(reg_signals, known_pipelines)
    if conn:
        conn.close()

    print()

    if warnings:
        for w in warnings:
            print(f"  WARN: {w}")
        print()

    if failures:
        for f_msg in failures:
            print(f"  FAIL: {f_msg}")
        print(f"\n  {len(failures)} failure(s), {len(warnings)} warning(s)")
        return 1
    else:
        print(f"  All checks passed  ({len(warnings)} warning(s))")
        return 0

if __name__ == "__main__":
    sys.exit(main())
