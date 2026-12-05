"""
The payments bank roster is time-aware: each month has its own set of reporting banks.

Format detect counts this set and the validator compares names against it, so both must read
the roster's dates the same way. A single `_meta.total` could not hold the April 2026 closure
(Paytm Payments Bank) and the October 2026 entrant (Shinhan Bank) across history.
"""
import json
import sys
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / ".git").is_dir())
sys.path.insert(0, str(ROOT / "analysis"))

from pipelines.atm_pos.validate_atm_pos import load_canonical_names  # noqa: E402


def test_each_month_has_its_own_roster():
    assert len(load_canonical_names("2026-03-31")) == 64   # Paytm still reporting
    assert len(load_canonical_names("2026-04-30")) == 63   # Paytm gone
    assert len(load_canonical_names("2026-09-30")) == 63
    assert len(load_canonical_names("2026-10-31")) == 64   # Shinhan Bank first printed


def test_an_entrant_is_absent_before_its_first_month():
    assert "SHINHAN BANK" not in load_canonical_names("2026-09-30")
    assert "SHINHAN BANK" in load_canonical_names("2026-10-31")


def test_every_ingested_month_matches_its_roster():
    """Population: every extracted month on disk, not a sample."""
    for sec in sorted((ROOT / "analysis/rbi_atm_pos").glob("20*/sections.json")):
        data = json.loads(sec.read_text())
        banks = {r["bank_name"] for r in data["records"] if r.get("record_type") == "bank"}
        roster = load_canonical_names(data["report_date"])
        assert banks == roster, (f"{sec.parent.name}: not on roster {sorted(banks - roster)}, "
                                 f"on roster but not printed {sorted(roster - banks)}")
