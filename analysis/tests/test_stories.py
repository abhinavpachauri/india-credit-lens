#!/usr/bin/env python3
"""The story pool (DISTRIBUTION_SPEC §19.3): every number is a dashboard cell, what the rules
leave out stays out, and each factor and trap fires on the case it names.

Run: python3 -m pytest analysis/tests/test_stories.py -q
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "distribution"))

import stories as st  # noqa: E402

POOL = st.build(keep_all=True)


def _row(story_id):
    pipeline, table, entity = story_id.split(st.topics.SEP)
    side = st.topics.load_sidecar(pipeline)
    cut = side["cuts"].get(table) or json.loads((st.topics.DATA / table).read_text())
    return cut["total"] if entity == "TOTAL" else next(p for p in cut["parts"] if p["entity"] == entity)


# ── numbers ───────────────────────────────────────────────────────────────────────────────────

def test_every_cell_is_the_dashboards_display_string():
    for s in POOL["all"]:
        row = _row(s["id"])
        for col, shown in s["cells"].items():
            if col.endswith("_note"):
                assert row[col.removesuffix("_note")]["note"] == shown
            elif col == "growth_prior":
                assert row["growth"]["series_display"][-2] == shown
            else:
                assert row[col]["display"] == shown, (s["id"], col)


def test_the_stored_pool_depends_on_the_sidecars_alone():
    assert not any("used" in s for s in POOL["stories"])
    assert POOL["stories"] == [s for s in POOL["all"] if s["score"] >= st.FLOOR]


# ── population ────────────────────────────────────────────────────────────────────────────────

def test_remainders_and_small_bases_never_reach_the_pool():
    for s in POOL["all"]:
        assert not st.topics.is_remainder(s["entity"]) or s["entity"] == "TOTAL"
        assert not _row(s["id"]).get("small_base")


def test_every_pipeline_is_read_and_ranked_from_one():
    assert {s["pipeline"] for s in POOL["stories"]} == set(st.topics.PIPELINES)
    for p in st.topics.PIPELINES:
        assert [s["rank"] for s in POOL["stories"] if s["pipeline"] == p][:3] == [1, 2, 3]


# ── replay ────────────────────────────────────────────────────────────────────────────────────

def test_truncate_reads_the_table_one_reading_back():
    cell = {"display": "3%", "sort": 3, "series": [1, 2, 3], "series_display": ["1%", "2%", "3%"]}
    back = st.truncate({"growth": cell, "periods": {"growth": ["Aug 26", "Sep 26", "Oct 26"]}}, 1)
    assert back["growth"]["display"] == "2%" and back["growth"]["sort"] == 2
    assert back["periods"]["growth"] == ["Aug 26", "Sep 26"]
    no_past = st.truncate({"output": {"display": "5%", "sort": 5}}, 1)["output"]
    assert no_past["display"] is None                 # no series: no past reading, not today's


# ── factors and traps ─────────────────────────────────────────────────────────────────────────

def _cut(n=6):
    labels = ["May 26", "Jun 26", "Jul 26", "Aug 26", "Sep 26", "Oct 26"][-n:]
    return {"periods": {"growth": labels, "size": labels}}


def _g(series):
    return {"display": f"{series[-1]}%", "sort": series[-1], "series": series,
            "series_display": [f"{v}%" for v in series]}


def test_prices_that_ate_the_growth_are_a_twist():
    row = {"growth": _g([20, 21, 22, 21, 22, 22.6]), "real_credit": {"sort": 8.7}}
    f, _ = st.factors(row, _cut(), None, None)
    assert f["real_twist"]
    row["real_credit"]["sort"] = 15.6
    assert not st.factors(row, _cut(), None, None)[0]["real_twist"]


def test_a_material_row_gaining_weight_is_a_tilt_and_a_sliver_is_not():
    row = {"growth": _g([20, 21, 22, 21, 22, 23]), "new": {"sort": 38.9}, "of_cut": {"sort": 28.3, "series": [28, 28.3]}}
    assert not st.factors(row, _cut(), None, None)[0]["tilt"]           # 1.37×: under the bar
    row["new"]["sort"] = 45.0
    assert st.factors(row, _cut(), None, None)[0]["tilt"]
    row["of_cut"]["sort"] = 4.0
    assert not st.factors(row, _cut(), None, None)[0]["tilt"]


def test_a_swing_that_undoes_the_last_is_a_whipsaw():
    row = {"growth": _g([8, 9, 10, 9, -12.5, 22.6])}
    _, traps = st.factors(row, _cut(), None, None)
    assert "whipsaw" in [t["trap"] for t in traps]


def test_a_hole_in_the_history_reads_no_flip():
    cut = {"periods": {"growth": ["Mar 26", "Apr 26", "May 26", "Jun 26", "Aug 26"]}}
    row = {"growth": _g([5, 6, 5, 6, -4])}
    f, traps = st.factors(row, cut, None, None)
    assert not f["flip"] and "history_gap" in [t["trap"] for t in traps]


def test_quarterly_readings_are_adjacent():
    cut = {"periods": {"growth": ["Sep 25", "Dec 25", "Mar 26", "Jun 26"]}}
    row = {"growth": _g([5, 6, 5, -4])}
    f, traps = st.factors(row, cut, None, None)
    assert f["flip"] and not traps


def test_one_bank_that_is_the_whole_move_is_named():
    def size(series):
        return {"size": {"series": series}}
    bank_file = {"total": size([100] * 12 + [100, 120]),
                 "parts": [{"entity": "A", **size([50] * 12 + [50, 68])},
                           {"entity": "B", **size([50] * 12 + [50, 52])}]}
    hit = st.one_bank(bank_file)
    assert hit and hit["bank"] == "A" and hit["window"] == "month"
