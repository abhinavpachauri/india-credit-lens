#!/usr/bin/env python3
"""The X reply engine (DISTRIBUTION_SPEC §18): what the user approves stays approved, nothing
unapproved is searched, and no reply reaches the user with a number the dashboard does not show.

Run: python3 -m pytest analysis/tests/test_x_replies.py -q
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "distribution/x"))

import replies as rp  # noqa: E402
import topics as tp   # noqa: E402

GOLD = "sibc | sibc-pl | Loans against gold jewellery"


def _gold_cells():
    c = rp.cells(GOLD)
    return {x["col"]: x["display"] for x in c["cells"]}, {x["col"]: x["display"] for x in c["total"]}


# ── numbers ───────────────────────────────────────────────────────────────────────────────────

def test_tokens_read_units_and_skip_structure():
    t = rp.tokens("₹5.77L Cr, +82.6%, -1.32 pp, 23.23 lakh, ₹90,562 Cr in Oct 2026 (FY27, Q2), top 5, 2026")
    assert t == [("5.77", "L Cr"), ("82.6", "%"), ("1.32", "pp"), ("23.23", "lakh"), ("90562", "Cr")]


def test_tokens_keep_a_bare_count_of_ten_or_more():
    assert rp.tokens("33 banks") == [("33", "")]


def test_x_length_weighs_rupee_as_two():
    assert rp.x_length("₹1") == 3


# ── check ─────────────────────────────────────────────────────────────────────────────────────

def test_check_passes_displayed_values():
    own, total = _gold_cells()
    text = f"Bank gold loans: {own['size']}, up {own['growth']} on the year, against {total['growth']} for all personal loans."
    assert rp.check(text, [GOLD]) == []


def test_check_rejects_a_rounded_value():
    own, _ = _gold_cells()
    rounded = own["growth"].split(".")[0] + "%"
    assert any("not a displayed value" in e for e in rp.check(f"Gold loans grew {rounded}.", [GOLD]))


def test_check_rejects_unit_swap():
    own, _ = _gold_cells()
    swapped = own["growth"].replace("%", " pp")
    assert any("not a displayed value" in e for e in rp.check(f"Gold loans grew {swapped}.", [GOLD]))


def test_check_rejects_number_from_an_uncited_row():
    other = rp.cells("sibc | sibc-pl | Vehicle Loans")["cells"][0]["display"]
    own, _ = _gold_cells()
    if rp.tokens(other)[0] not in rp.pool([GOLD]):
        assert rp.check(f"Gold loans were {other}.", [GOLD])


def test_check_rejects_link_tag_mention_advice_and_no_number():
    own, _ = _gold_cells()
    errs = " ".join(rp.check(f"Buy now {own['growth']} #Gold @someone indiacreditlens.com", [GOLD]))
    for word in ("link", "mentions", "hashtag", "SEBI"):
        assert word in errs
    assert any("no number" in e for e in rp.check("Gold loans are growing fast.", [GOLD]))
    assert rp.check(f"Gold loans grew {own['growth']}.", []) != []


def test_check_rejects_a_decorative_row():
    own, _ = _gold_cells()
    errs = rp.check(f"Gold loans grew {own['growth']}.", [GOLD, "sibc | sibc-pl | Vehicle Loans"])
    assert any("quotes none of its numbers" in e for e in errs)


def test_real_credit_needs_its_deflators_change():
    own, _ = _gold_cells()
    note = next(x["note"] for x in rp.cells(GOLD)["cells"] if x["col"] == "real_credit")
    change = rp.tokens(note)[0]
    bare = f"Net of prices, gold loans grew {own['real_credit']}."
    assert any("deflator" in e for e in rp.check(bare, [GOLD]))
    named = f"Net of consumer prices (+{change[0]}{change[1]}), gold loans grew {own['real_credit']}."
    assert rp.check(named, [GOLD]) == []


def test_unknown_row_raises():
    try:
        rp.cells("sibc | sibc-pl | No Such Line")
    except KeyError:
        return
    raise AssertionError("an unknown row must raise, never read as a row with nothing to quote")


# ── topics ────────────────────────────────────────────────────────────────────────────────────

def test_plain_drops_nested_parentheses():
    assert tp.plain("Advances against Fixed Deposits (Including FCNR (B), NRNR Deposits etc.)") == \
        "Advances against Fixed Deposits"


def test_remainders_are_never_topics():
    derived = tp.derive()
    assert not [t for t in derived if t.startswith("sector:other")]


def test_merge_keeps_user_fields_and_orphans_loudly():
    derived = {"sector:gold": {"id": "sector:gold", "kind": "sector", "label": "Gold", "rows": ["a"]},
               "sector:new": {"id": "sector:new", "kind": "sector", "label": "New", "rows": ["b"]}}
    current = {"exclude": {"status": "approved", "terms": ["IPO"]}, "topics": [
        {"id": "sector:gold", "kind": "sector", "label": "Gold", "terms": ["gold loan"],
         "status": "approved", "note": "mine", "rows": ["old"]},
        {"id": "sector:gone", "kind": "sector", "label": "Gone", "terms": ["x"], "status": "approved", "rows": []}]}
    orig = tp.load_sidecar
    tp.load_sidecar = lambda p: {"_meta": {"period": "2026-11-30"}}
    try:
        doc, ch = tp.merge(current, derived)
    finally:
        tp.load_sidecar = orig
    by = {t["id"]: t for t in doc["topics"]}
    assert by["sector:gold"]["terms"] == ["gold loan"] and by["sector:gold"]["status"] == "approved"
    assert by["sector:gold"]["rows"] == ["a"] and ch["rows_changed"] == ["sector:gold"]
    assert by["sector:new"]["status"] == "proposed" and ch["new"] == ["sector:new"]
    assert by["sector:gone"]["orphaned"] and ch["orphaned"] == ["sector:gone"]
    assert rp.approved(doc) == [by["sector:gold"]]          # an orphan is never searched


# ── queries and rank ──────────────────────────────────────────────────────────────────────────

DOC = {"exclude": {"status": "approved", "terms": ["IPO"]}, "topics": [
    {"id": "sector:gold", "kind": "sector", "terms": ["gold loan"], "status": "approved", "rows": [GOLD]},
    {"id": "sector:card", "kind": "sector", "terms": ["credit card"], "status": "proposed", "rows": []}]}


def test_queries_search_only_approved_terms_with_exclusions():
    qs = rp.queries(DOC, "2026-12-05")
    assert len(qs) == 1 and '"gold loan"' in qs[0] and "credit card" not in qs[0]
    assert '-IPO' in qs[0] and "since:2026-12-05" in qs[0]


def test_rank_drops_with_reasons():
    now = datetime(2026, 12, 6, 10, 0, tzinfo=rp.IST)
    iso = lambda h: (now - timedelta(hours=h)).isoformat()  # noqa: E731
    base = {"likes": 50, "replies": 4}
    cands = [
        {**base, "url": "u1", "author": "@a", "text": "RBI: gold loan growth is wild", "posted_at": iso(2)},
        {**base, "url": "u2", "author": "@b", "text": "gold loan stocks before the IPO in India", "posted_at": iso(2)},
        {**base, "url": "u3", "author": "@c", "text": "gold loan rates in India", "posted_at": iso(30)},
        {**base, "url": "u4", "author": "@d", "text": "credit card rewards in India", "posted_at": iso(2)},
        {**base, "url": "u5", "author": "@e", "text": "my gold loan app is great", "posted_at": iso(2)},
        {**base, "url": "u6", "author": "@f", "text": "RBI gold loan rules", "posted_at": iso(2)},
        {**base, "url": "u1", "author": "@a", "text": "RBI: gold loan growth is wild", "posted_at": iso(2)},
    ]
    log = {"replies": [{"thread": "x", "author": "@f", "posted_at": iso(48)}]}
    kept, dropped = rp.rank(cands, DOC, log, now, top=3)
    reasons = {d["url"]: d["reason"] for d in dropped}
    assert [k["url"] for k in kept] == ["u1"]
    assert reasons["u2"].startswith("excluded term")
    assert "old" in reasons["u3"]
    assert reasons["u4"] == "no approved topic in the text"
    assert reasons["u5"] == "no Indian context"
    assert "within" in reasons["u6"]
    assert reasons["u1"] == "duplicate in capture"


def test_rank_refuses_a_drifted_capture():
    try:
        rp.rank([{"url": "u"}], DOC, {"replies": []}, datetime.now(rp.IST))
    except SystemExit:
        return
    raise AssertionError("a capture missing fields must stop, not rank on defaults")


BANKS = {"exclude": {"status": "approved", "terms": []}, "topics": [
    {"id": "bank:sbi", "kind": "bank", "terms": ["State Bank of India"], "status": "approved", "rows": []},
    {"id": "bank:boi", "kind": "bank", "terms": ["Bank of India"], "status": "approved", "rows": []},
    {"id": "sector:gold", "kind": "sector", "terms": ["gold loan"], "status": "approved", "rows": []}]}


def test_the_longest_nested_name_wins():
    ids = [t["id"] for t in rp.match_topics("State Bank of India raised loan rates", BANKS)]
    assert ids == ["bank:sbi"]


def test_a_bank_needs_a_credit_word():
    assert rp.match_topics("Bank of India branch was closed today", BANKS) == []
    assert [t["id"] for t in rp.match_topics("Bank of India card spends jumped", BANKS)] == ["bank:boi"]


def test_bank_searches_carry_the_credit_words():
    qs = rp.queries(BANKS, "2026-12-05")
    bank_q = [q for q in qs if "Bank of India" in q]
    assert bank_q and all("credit OR loan" in q for q in bank_q)
    assert not any("credit OR loan" in q for q in qs if '"gold loan"' in q)


def test_every_credit_table_total_is_a_topic():
    derived = tp.derive()
    assert "total:sibc-main" in derived and derived["total:sibc-main"]["rows"] == ["sibc | sibc-main | TOTAL"]


def test_capture_reads_x_timestamps_and_tells_empty_from_failed(tmp_path):
    ok = tmp_path / "ok.json"
    ok.write_text('{"page": "p", "n": 1, "empty": false, "skipped": [], "posts": [{"url": "u"}]}')
    empty = tmp_path / "empty.json"
    empty.write_text('{"page": "p", "n": 0, "empty": true, "skipped": [], "posts": []}')
    failed = tmp_path / "failed.json"
    failed.write_text('{"page": "p", "n": 0, "empty": false, "skipped": [], "posts": []}')
    assert rp.read_capture(str(ok)) == [{"url": "u"}]
    assert rp.read_capture(str(empty)) == []
    assert rp.read_capture(str(failed)) is None
    assert datetime.fromisoformat("2026-12-06T03:12:00.000Z").tzinfo is not None


def test_capture_is_read_from_saved_page_text(tmp_path):
    page = tmp_path / "cap.txt"
    page.write_text('Title: x\n---\nICL_CAPTURE_BEGIN{"page": "/search", "n": 1, "empty": false, '
                    '"skipped": [], "posts": [{"url": "u"}]}ICL_CAPTURE_END\n')
    assert rp.read_capture(str(page)) == [{"url": "u"}]
