"""rbi_bsr1 (STATEWISE_SPEC.md): the state roster, the reader's refusals, the calendar, the exact
sum checks and the release saver. Synthetic inputs only: a test that read the live releases would
turn into a test of nothing when the data moves on."""
from __future__ import annotations

import datetime
import importlib.util
import sys
from pathlib import Path

import pytest

ANALYSIS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ANALYSIS))
from core.states import Resolver, UnknownState, normalise, validate  # noqa: E402

P = ANALYSIS / "pipelines" / "rbi_bsr1"


def _mod(name):
    key = f"rbi_bsr1_{name}"
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, P / f"{name}.py")
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


reader, fetch, cal, val = _mod("reader"), _mod("fetch"), _mod("validate_calendar"), _mod("validate_bsr1")


# ── the roster ────────────────────────────────────────────────────────────────
def test_every_spelling_rbi_uses_resolves_to_one_id():
    r = Resolver()
    assert r.id("Tamil Nadu") == r.id("TAMIL NADU") == "IN-TN"
    assert r.id("NCT OF DELHI") == r.id("Delhi") == "IN-DL"
    assert r.id("DADRA AND NAGAR HAVELI AND DAMAN AND DIU") == r.id("Dadra & Nagar Haveli and Daman & Diu") == "IN-DH"
    assert r.id("TOTAL") == r.id("All India") == "IN"


def test_an_unclaimed_state_raises_rather_than_reading_as_absent():
    with pytest.raises(UnknownState):
        Resolver().id("Tamilnadu")


def test_the_roster_is_consistent_and_windows_follow_the_reorganisations():
    r = Resolver()
    assert validate(list(r.states.values())) == []
    assert not r.exists("IN-TG", "2014-03-31") and r.exists("IN-TG", "2014-12-31")
    assert not r.exists("IN-LA", "2019-09-30") and r.exists("IN-LA", "2019-12-31")
    assert r.exists("IN-DN", "2019-12-31") and not r.exists("IN-DN", "2020-03-31")
    assert not r.exists("IN-DH", "2019-12-31") and r.exists("IN-DH", "2020-03-31")


def test_a_name_claimed_twice_is_a_roster_error():
    assert validate([{"id": "A", "name": "X"}, {"id": "B", "name": "x"}])


def test_and_reads_as_ampersand():
    assert normalise("Jammu and  Kashmir") == normalise("JAMMU & KASHMIR")


# ── the reader ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("v,q", [("SEP-2026", "2026-09-30"), ("MAR-2014", "2014-03-31"),
                                 (datetime.datetime(2017, 6, 30), "2017-06-30")])
def test_period_headings_become_quarter_ends(v, q):
    assert reader.quarter_end(v) == q


@pytest.mark.parametrize("v", ["AUG-2026", "2026", datetime.datetime(2026, 9, 29)])
def test_a_heading_that_is_not_a_quarter_end_raises(v):
    with pytest.raises(reader.ExportShapeError):
        reader.quarter_end(v)


def _t36_rows(line="I. AGRICULTURE", unit="(Amount in  ₹ Crores)", measures=("No. of Accounts", "Credit Limit", "Amount")):
    return [
        (None, None, "TABLE NO. 3.6 - STATE - WISE CLASSIFICATION", None, None, None, None, None),
        (None, None, unit, None, None, None, None, None),
        (None, None, "Region", "State", "Occupation Group", "SEP-2026", None, None),
        (None, None, None, None, None, *measures),
        (None, None, "SOUTHERN REGION", "Tamil Nadu", line, 10, 20.5, 15.25),
    ]


def test_table_3_6_reads_a_declared_line():
    rows = _t36_rows()
    key, hr = reader._identify(rows)
    got = reader.read_t3_6(rows, hr, reader.declared()[key], Resolver())
    assert got == {"2026-09-30": {"IN-TN": {"agriculture": {"accounts": 10, "limit": 20.5, "amount": 15.25}}}}


@pytest.mark.parametrize("rows", [
    _t36_rows(unit="(Amount in ₹ Lakhs)"),                       # lakhs read as crores would pass every sum
    _t36_rows(line="IX. SPACE"),                                 # an undeclared line is a decision
    _t36_rows(measures=("Credit Limit", "No. of Accounts", "Amount")),   # swapped columns add up the same
])
def test_table_3_6_refuses_a_wrong_shape(rows):
    with pytest.raises(reader.ExportShapeError):
        key, hr = reader._identify(rows)
        reader.read_t3_6(rows, hr, reader.declared()[key], Resolver())


def test_a_state_under_the_wrong_region_is_refused():
    rows = _t36_rows()
    rows[-1] = (None, None, "NORTHERN REGION", *rows[-1][3:])
    with pytest.raises(reader.ExportShapeError, match="roster says"):
        key, hr = reader._identify(rows)
        reader.read_t3_6(rows, hr, reader.declared()[key], Resolver())


# ── the calendar ──────────────────────────────────────────────────────────────
def test_latest_due_quarter():
    assert cal.latest_due(datetime.date(2026, 12, 8), 120) == "2026-06-30"
    assert cal.latest_due(datetime.date(2026, 4, 30), 120) == "2025-12-31"
    assert cal.latest_due(datetime.date(2026, 4, 29), 120) == "2025-09-30"


def test_unpublished_quarters_are_not_missing_and_an_overdue_quarter_fails():
    tables = {"t": {"first_quarter": "2014-03-31"}}
    c = {"lag_ceiling_days": 120, "not_published": ["2014-06-30", "2014-09-30"], "history_required": {"t": True}}
    have = {"t": set(cal.quarter_ends("2014-03-31", "2026-06-30")) - {"2014-06-30", "2014-09-30"}}
    ok, _ = cal.check(have, tables, c, datetime.date(2026, 12, 8))
    assert ok
    ok, lines = cal.check({"t": have["t"] - {"2026-06-30"}}, tables, c, datetime.date(2026, 12, 8))
    assert not ok and any("OVERDUE" in l for l in lines)
    ok, _ = cal.check({"t": have["t"] - {"2020-03-31"}}, tables, c, datetime.date(2026, 12, 8))
    assert not ok


# ── the sums ──────────────────────────────────────────────────────────────────
def _V():
    """One quarter, two states and All India, Table 3.6 only, every line of every state filled so
    that parts add to wholes."""
    tables = reader.declared()
    V = {}
    leaves = [l["id"] for l in tables["t3_6"]["lines"]
              if not any(m["parent"] == l["id"] for m in tables["t3_6"]["lines"])]
    parents = {l["id"]: l["parent"] for l in tables["t3_6"]["lines"]}
    for s, base in (("IN-TN", 1.0), ("IN-KA", 2.0)):
        for i, leaf in enumerate(leaves):
            for m in ("accounts", "limit", "amount"):
                v, node = base * (i + 1), leaf
                while node:
                    V[("t3_6", "2026-09-30", s, node, m)] = V.get(("t3_6", "2026-09-30", s, node, m), 0) + v
                    node = parents[node]
    for (t, q, s, e, m), v in list(V.items()):
        V[(t, q, "IN", e, m)] = V.get((t, q, "IN", e, m), 0) + v
    return V, tables


def test_consistent_figures_pass_and_a_shifted_value_fails():
    V, tables = _V()
    eqs = val.equations(V, tables)
    assert eqs and not [e for e in eqs if val.failed(V, e)]
    V[("t3_6", "2026-09-30", "IN-TN", "personal.housing", "amount")] += 1
    assert [e for e in eqs if val.failed(V, e)]


def test_an_emptied_cell_still_sits_in_its_equation():
    V, tables = _V()
    del V[("t3_6", "2026-09-30", "IN-KA", "trade.retail", "amount")]
    assert [e for e in val.equations(V, tables) if val.failed(V, e)]


def test_a_recorded_inconsistency_passes_only_at_its_exact_difference():
    V, tables = _V()
    k = ("t3_6", "2026-09-30", "IN-TN", "trade", "accounts")
    V[k] -= 3          # parts now exceed the whole by 3, as RBI's 2.3 account counts do
    res = Resolver()
    quarters = {}      # presence is tested on the live roster windows elsewhere
    name, up = "E1 2026-09-30 IN-TN trade.accounts", "E1 2026-09-30 IN-TN total.accounts"
    rec = {name: 3.0, up: -3.0}     # the line sits in two equations: its parts', and its parent's
    probs, _, known = val.run(V, quarters, tables, res, rec)
    assert [p for p in probs if p.startswith("E1")] == [] and known == 2
    probs, _, _ = val.run(V, quarters, tables, res, {**rec, name: 2.0})
    assert any(name in p for p in probs)
    V[k] += 3
    probs, _, _ = val.run(V, quarters, tables, res, rec)
    assert any("now holds" in p for p in probs)


def test_a_state_outside_its_window_or_absent_inside_it_fails():
    res = Resolver()
    V = {("t3_6", "2014-03-31", s, "total", "amount"): 1.0 for s in res.states if res.exists(s, "2014-03-31")}
    assert val.presence(V, {"t3_6": ["2014-03-31"]}, res) == []
    V[("t3_6", "2014-03-31", "IN-TG", "total", "amount")] = 1.0
    assert val.presence(V, {"t3_6": ["2014-03-31"]}, res)
    del V[("t3_6", "2014-03-31", "IN-TG", "total", "amount")]
    del V[("t3_6", "2014-03-31", "IN-TN", "total", "amount")]
    assert val.presence(V, {"t3_6": ["2014-03-31"]}, res)


# ── the saver ─────────────────────────────────────────────────────────────────
def test_a_revised_quarter_is_refused_unless_accepted(tmp_path, monkeypatch):
    x = tmp_path / "x.xlsx"
    x.write_bytes(b"x")
    body = {"IN-TN": {"total": {"amount": 1.0}}}
    monkeypatch.setattr(fetch.reader, "read", lambda p: {"table": "t3_6", "quarters": {"2026-09-30": body}})
    fetch.save([x], root=tmp_path / "r", today="2026-12-08")
    with pytest.raises(fetch.SaveRefused, match="no quarter"):
        fetch.save([x], root=tmp_path / "r", today="2026-12-09")
    body["IN-TN"]["total"]["amount"] = 2.0
    with pytest.raises(fetch.SaveRefused, match="revised"):
        fetch.save([x], root=tmp_path / "r", today="2026-12-09")
    fetch.save([x], accept={"t3_6:2026-09-30"}, root=tmp_path / "r", today="2026-12-09")
    assert len(list((tmp_path / "r" / "t3_6" / "2026-09-30").glob("*.json.gz"))) == 2


def test_a_newer_quarter_must_come_with_the_latest_saved_ones(tmp_path, monkeypatch):
    x = tmp_path / "x.xlsx"
    x.write_bytes(b"x")
    q = {"2026-06-30": {"IN-TN": {"total": {"amount": 1.0}}}}
    monkeypatch.setattr(fetch.reader, "read", lambda p: {"table": "t3_6", "quarters": dict(q)})
    fetch.save([x], root=tmp_path / "r", today="2026-12-08")
    q.clear()
    q["2026-09-30"] = {"IN-TN": {"total": {"amount": 1.0}}}
    with pytest.raises(fetch.SaveRefused, match="re-read"):
        fetch.save([x], root=tmp_path / "r", today="2026-12-09")
