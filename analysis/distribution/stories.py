#!/usr/bin/env python3
"""The story pool: the month's strongest findings, ranked, for every channel (DISTRIBUTION_SPEC §19.3).

A story is **one row of one Layer-1 table against its market** (§16.1): a sector against its
parent, a bank group or a bank against all banks, or a table's own total. Every number a story
carries is a cell's `display` string from the table sidecars (`web/public/data/*_table.json` and
the per-bank files they list), which gate 5.9d already traces, so the pool adds no number of its
own. X posts and LinkedIn read the same file; a channel adds a renderer, never a second way of
finding stories (§1).

Score, on the row's own growth series (the `is_news.py` factors, read from the sidecar):
  record     growth at an all-time high or low on a series that has changed direction   2
  flip       growth changed sign (growing ↔ shrinking) since the last reading           2
  magnitude  growth moved more than 2× its own typical move since the last reading      2
  real_twist real growth is under half of nominal, or of the other sign (prices did it)  2
  tilt       its slice of the new money is ≥ 1.5× or ≤ 1/1.5 its slice of the table,
             for a row holding ≥ 10% of the table                                       2
  gap        growth sits further from the market's than 2× the cut's typical gap        1
  far_gap    … and further than 4× (so a gap that far is a story by itself)             1
A story needs a strong factor (score ≥ 2, `is_news.READ_FLOOR`); `gap` alone never makes one.
Ranked within each pipeline by score × (1 + the row's % of its book / 10): at the same score a
big line outranks a sliver. Channels mix pipelines (§16.4); the pool does not cap any table
(a cap of 2 per table dropped 8 of the editor's 30 September picks, measure_stories.py).

Traps, listed on the story and never ranked first (a trap undercuts the reading):
  base        the month a year back was itself an outlier move (> 3× typical, DECISIONS "move")
  share_step  the row's share of its cut moved ≥ 2 points in one reading (§17.5)
  one_bank    one bank is ≥ 70% of the market's change over the year or month (signals/dominance.py
              thresholds), read from the same metric's per-bank file
  whipsaw     this reading undoes an outsized move of the reading before (both > 2× typical, opposite
              signs): usually timing, such as a festive month landing a month apart, not trend
  history_gap the last two growth readings are not adjacent, so flip and magnitude are not read

Population, a design decision (DECISIONS): every cut of every sidecar in `topics.PIPELINES`,
its parts and its total, plus each per-bank file the sidecar lists under `_banks`. Left out, with
the count printed: remainders (never a sector), small-base banks (the minimum-base rule selects),
rows whose current growth is absent (its reason stays on the dashboard), and the
per-bank books (`_books`): a bank's sector needs the all-bank row of that sector as its market,
which is a later step.

Used: a story a channel has posted in the last 30 days is marked when the pool is READ (`show`),
with the channel and date, never hidden and never stored, so the file depends on the sidecars
alone. Channels record the story id they used (X batch posts: `"story"`).

    python3 analysis/distribution/stories.py build          # write stories.json
    python3 analysis/distribution/stories.py check          # fail if stories.json is stale
    python3 analysis/distribution/stories.py show [-n 20] [--pipeline sibc]
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))           # analysis/
sys.path.insert(0, str(HERE / "x"))
from core.paths import ROOT                    # noqa: E402
from signals import is_news                    # noqa: E402
from signals.dominance import DOMINANCE_SHARE, MATERIAL_MOM_PCT  # noqa: E402
import topics                                   # noqa: E402

POOL = ROOT / "analysis/distribution/stories.json"
X_BATCHES = ROOT / "analysis/distribution/x/batches"

W = {"record": is_news.W_RECORD, "flip": is_news.W_FLIP, "magnitude": is_news.W_MAGNITUDE,
     "real_twist": 2.0, "tilt": 2.0, "gap": 1.0, "far_gap": 1.0}
FLOOR = is_news.READ_FLOOR
MAGNITUDE_MULT = is_news.MAGNITUDE_MULT
GAP_MULT = 2.0
FAR_GAP_MULT = 4.0         # a gap this far is a strong factor by itself (gap + far_gap = 2)
REAL_SHARE = 0.5           # real growth under half of nominal: prices ate most of it
TILT_MIN_SHARE = 10.0      # % of the table a row must hold for its tilt to count
TILT_RATIO = 1.5           # share of the new ≥ 1.5× (or ≤ 1/1.5) its share of the table
BASE_MULT = 3.0            # DECISIONS: a move is > 3× the line's typical change
SHARE_STEP_PP = 2.0        # §17.5
USED_DAYS = 30             # §16.1 no-repeat window

MONTHS = {m: i for i, m in enumerate(
    ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}


def month_index(label: str) -> int | None:
    """'Oct 26' → a month count; anything else (·Q labels, blanks) → None."""
    try:
        m, y = label.split()[:2]
        return (2000 + int(y)) * 12 + MONTHS[m]
    except (ValueError, KeyError):
        return None


def _num(series):
    return [v for v in series if v is not None]


# ── one row ───────────────────────────────────────────────────────────────────────────────────

def growth_reading(row: dict, periods: list[str]):
    """(series, labels) of the row's growth, or None when the row has no current growth."""
    g = row.get("growth")
    if not g or g.get("sort") is None or not g.get("series"):
        return None
    s = g["series"]
    labels = periods[-len(s):] if len(periods) >= len(s) else [None] * (len(s) - len(periods)) + periods
    return s, labels


def factors(row: dict, cut: dict, market_growth: float | None, typical_gap: float | None) -> tuple[dict, list]:
    """The scoring factors and the traps of one row."""
    f = {k: False for k in W}
    traps = []
    s, labels = growth_reading(row, cut["periods"]["growth"])
    vals = _num(s)
    if len(vals) >= 3:
        f["record"], kind = is_news._extreme(vals)
        if f["record"]:
            f["record_kind"] = kind
    # Flip and magnitude compare the last two readings, which must be adjacent.
    a, b = month_index(labels[-2] or ""), month_index(labels[-1] or "")
    steps = [y - x for x, y in zip(map(month_index, labels), map(month_index, labels[1:]))
             if x is not None and y is not None]
    cadence = statistics.median(steps) if steps else None
    if s[-2] is None or a is None or b is None or cadence is None or b - a != cadence:
        traps.append({"trap": "history_gap", "why": "the last two growth readings are not adjacent, "
                      "so flip and magnitude are not read"})
    else:
        f["flip"] = (s[-2] > 0) != (s[-1] > 0) and s[-2] != 0 and s[-1] != 0
        move = is_news.proximity.typical_move(vals)
        f["magnitude"] = bool(move and abs(s[-1] - s[-2]) > MAGNITUDE_MULT * move)
        # A swing that undoes the last one (both outsized, opposite signs) is usually timing — a
        # festive month landing in a different month than a year ago — not a change of trend.
        if move and len(s) >= 3 and s[-3] is not None:
            d1, d2 = s[-2] - s[-3], s[-1] - s[-2]
            if d1 * d2 < 0 and min(abs(d1), abs(d2)) > MAGNITUDE_MULT * move:
                traps.append({"trap": "whipsaw", "why": "this reading undoes an outsized move the "
                              "reading before: usually timing (a festive month shifting), not trend"})
    if market_growth is not None and typical_gap:
        far = abs(row["growth"]["sort"] - market_growth)
        f["gap"] = far > GAP_MULT * typical_gap
        f["far_gap"] = far > FAR_GAP_MULT * typical_gap
    # Prices ate most of the growth, or turned it: the "net of prices" twist (DECISIONS: a
    # real-credit number names its deflator, which the cell's note carries).
    real = (row.get("real_credit") or {}).get("sort")
    nominal = row["growth"]["sort"]
    if real is not None and nominal:
        f["real_twist"] = (real * nominal < 0) or (nominal > 0 and real < REAL_SHARE * nominal)
    # The row's slice of the new money is far from its slice of the table: it is gaining or losing
    # weight. Only for a row that is a material slice, so a sliver's swing never ranks.
    new_share, of_cut = (row.get("new") or {}).get("sort"), (row.get("of_cut") or {}).get("sort")
    if new_share is not None and of_cut and of_cut >= TILT_MIN_SHARE:
        ratio = new_share / of_cut
        f["tilt"] = ratio >= TILT_RATIO or ratio <= 1 / TILT_RATIO

    # Trap: the base month (a year back) was itself an outlier move in size.
    size = (row.get("size") or {}).get("series") or []
    size_labels = cut["periods"].get("size") or []
    if len(size) >= 3 and cadence and len(size_labels) >= len(size):
        size_labels = size_labels[-len(size):]
        idx = {month_index(l): i for i, l in enumerate(size_labels)}
        back = idx.get((month_index(size_labels[-1]) or 0) - 12)
        pct = [100 * (y / x - 1) for x, y in zip(size, size[1:]) if x and y is not None]
        typical = statistics.median([abs(p) for p in pct if p]) if any(pct) else None
        if back is not None and back >= 1 and typical and size[back - 1] and size[back] is not None:
            step = abs(100 * (size[back] / size[back - 1] - 1))
            if step > BASE_MULT * typical:
                traps.append({"trap": "base", "why": f"the reading a year back ({size_labels[back]}) "
                              f"was itself an outlier move, so this year's growth is partly its echo"})
    sh = (row.get("of_cut") or {}).get("series") or []
    if len(sh) >= 2 and sh[-1] is not None and sh[-2] is not None and abs(sh[-1] - sh[-2]) >= SHARE_STEP_PP:
        traps.append({"trap": "share_step", "why": "its share of the table moved by 2 points or more "
                      "in one reading: check for a reclassification before leaning on it"})
    return f, traps


def score(f: dict) -> float:
    return sum(W[k] for k in W if f.get(k))


# ── one bank dominating the market ───────────────────────────────────────────────────────────

def one_bank(bank_file: dict) -> dict | None:
    """The bank that is ≥ DOMINANCE_SHARE of the market's change (month or year), else None.
    Same thresholds as signals/dominance.py, read from the per-bank file's size series."""
    total = bank_file["total"]["size"]["series"]
    parts = [p for p in bank_file["parts"] if p.get("size") and p["size"].get("series")]
    n = len(total)
    for window, back in (("month", 1), ("year", 12)):
        if n <= back or not total[-1 - back]:
            continue
        pct = 100 * (total[-1] / total[-1 - back] - 1)
        move = total[-1] - total[-1 - back]
        if abs(pct) < MATERIAL_MOM_PCT or not move:
            continue
        deltas = {}
        for p in parts:
            s = p["size"]["series"]
            if len(s) == n and s[-1] is not None and s[-1 - back] is not None:
                deltas[p["entity"]] = s[-1] - s[-1 - back]
        if not deltas:
            continue
        top = max(deltas, key=lambda e: abs(deltas[e]))
        if abs(deltas[top] / move) >= DOMINANCE_SHARE:
            return {"trap": "one_bank", "bank": top, "window": window,
                    "why": f"{top} is most of the market's change over the {window}: "
                           "a bank's story, not the market's"}
    return None


# ── the pool ──────────────────────────────────────────────────────────────────────────────────

def cells(row: dict) -> dict:
    """Every current display string of the row, with notes (a real-credit number's deflator)."""
    out = {}
    for col, c in row.items():
        if isinstance(c, dict) and c.get("display") not in (None, "—", ""):
            out[col] = c["display"]
            if c.get("note"):
                out[col + "_note"] = c["note"]
    g = row.get("growth") or {}
    sd = g.get("series_display") or []
    if len(sd) >= 2 and sd[-2] is not None:
        out["growth_prior"] = sd[-2]
    return out


def weight(st: dict) -> float:
    """The row's slice of its book (% of bank credit, else % of its table); a total is the whole."""
    if st["entity"] == "TOTAL":
        return 100.0
    for k in ("of_book", "of_cut"):
        try:
            return float(st["cells"][k].rstrip("%"))
        except (KeyError, ValueError):
            continue
    return 0.0


def rank_key(st: dict) -> float:
    return st["score"] * (1 + weight(st) / 10)


def _topic_index() -> dict[str, str]:
    idx = {}
    for tid, t in topics.derive().items():
        for r in t["rows"]:
            idx.setdefault(r, tid)
    return idx


def truncate(obj, n: int):
    """The sidecar as it read n readings ago: every series loses its last n values and a cell's
    display becomes its series' last; a cell with no series has no past, so it goes blank. Used to
    replay the pool on a past month against the stories the editor picked then (measure)."""
    if n == 0:
        return obj
    if isinstance(obj, list):
        return [truncate(x, n) for x in obj]
    if not isinstance(obj, dict):
        return obj
    if "display" in obj and "sort" in obj:
        c = dict(obj)
        sr, sd = obj.get("series"), obj.get("series_display")
        if sr and len(sr) > n:
            c["series"], c["sort"] = sr[:-n], sr[-n - 1]
            c["series_display"] = sd[:-n] if sd else sd
            c["display"] = sd[-n - 1] if sd else None
        else:
            c.update(display=None, sort=None, series=None, series_display=None)
        return c
    out = {}
    for k, v in obj.items():
        if k in ("periods", "parent_periods") and isinstance(v, dict):
            out[k] = {kk: (vv[:-n] if isinstance(vv, list) and len(vv) > n else vv) for kk, vv in v.items()}
        else:
            out[k] = truncate(v, n)
    return out


def _sidecar(p: str, back: int) -> dict:
    return truncate(topics.load_sidecar(p), back)


def tables(back: int = 0):
    """(pipeline, file label, cut dict, bank file for the same metric or None, level) for the population."""
    for p in topics.PIPELINES:
        side = _sidecar(p, back)
        by_metric = {}
        for metric, info in side.get("_banks", {}).items():
            by_metric[metric] = truncate(json.loads((topics.DATA / info["file"]).read_text()), back)
        for cut_id, cut in side["cuts"].items():
            yield p, side["_meta"]["period"], cut_id, cut, by_metric.get(cut.get("metric")), "table"
        for metric, info in side.get("_banks", {}).items():
            yield p, side["_meta"]["period"], info["file"], by_metric[metric], by_metric[metric], "bank"


def build(back: int = 0, keep_all: bool = False) -> dict:
    """The pool; `back` replays it n readings ago (measure), `keep_all` adds every scored row."""
    topic_of = _topic_index()
    stories, left = [], {"remainder": 0, "small_base": 0, "no_current_growth": 0}
    for p, period, label, cut, bank_file, level in tables(back):
        total = cut.get("total") or {}
        market = (total.get("growth") or {}).get("sort")
        market_label = (cut.get("col_labels") or {}).get("of_cut", "").removeprefix("% of ") or None
        g_periods = cut["periods"].get("growth") or []
        latest = g_periods[-1] if g_periods else None
        rows = []
        for row in cut["parts"]:
            ent = row.get("entity")
            if not ent:
                continue
            if topics.is_remainder(ent):
                left["remainder"] += 1
                continue
            if row.get("small_base"):
                left["small_base"] += 1
                continue
            if not growth_reading(row, g_periods):
                left["no_current_growth"] += 1
                continue
            rows.append(row)
        gaps = [abs(r["growth"]["sort"] - market) for r in rows if market is not None]
        typical_gap = statistics.median(gaps) if gaps else None
        dom = one_bank(bank_file) if bank_file else None
        candidates = [(r, market, typical_gap) for r in rows]
        if level == "table" and growth_reading(total, g_periods):
            candidates.append((total, None, None))           # the market itself is a story
        for row, mkt, tg in candidates:
            f, traps = factors(row, cut, mkt, tg)
            if dom and not (level == "bank" and row.get("entity") == dom["bank"]):
                traps.append(dom)
            s = score(f)
            rid = topics.row_id(p, label, row.get("entity"))
            stories.append({
                "id": rid, "pipeline": p, "period": period, "as_of": latest, "level": level,
                "entity": row.get("entity") or "TOTAL", "topic": topic_of.get(rid),
                "market": market_label if row.get("entity") else None,
                "cells": cells(row),
                "market_cells": cells(total) if row.get("entity") and total else {},
                "factors": {k: v for k, v in f.items() if v}, "score": s,
                "traps": traps,
            })
    # Rank within a pipeline (a channel mixes pipelines, §16.4): score weighted by the row's slice
    # of its book, so a big line outranks a sliver at the same score; then a clean story before a
    # trapped one. Measured against the editor's September picks (measure_stories.py): this order
    # put 14 of 30 in their pipeline's top 20, against 10 for ordering by gap to market.
    stories.sort(key=lambda st: (st["pipeline"], -rank_key(st), bool(st["traps"]), st["id"]))
    pool = [st for st in stories if st["score"] >= FLOOR]
    for p in {st["pipeline"] for st in pool}:
        for i, st in enumerate([st for st in pool if st["pipeline"] == p], 1):
            st["rank"] = i
    below = sum(1 for st in stories if st["score"] < FLOOR)
    doc = {
        "_meta": {
            "purpose": "The story pool (DISTRIBUTION_SPEC §19.3): one row of one Layer-1 table against its "
                       "market, ranked by the is_news factors on its growth series plus gap to market. "
                       "Every value is a sidecar display string. Built by stories.py; read by /x-posts "
                       "and /li-post.",
            "periods": {p: topics.load_sidecar(p)["_meta"]["period"] for p in topics.PIPELINES},
            "back": back,
            "floor": FLOOR, "weights": W,
            "counts": {"rows_read": len(stories), "in_pool": len(pool), "below_floor": below,
                       "left_out": left,
                       "trapped_in_pool": sum(1 for s in pool if s["traps"])},
        },
        "stories": pool,
    }
    if keep_all:
        doc["all"] = stories
    return doc


def mark_used(pool: list[dict], today: date | None = None) -> None:
    """Mark stories a channel posted in the last USED_DAYS days (by the story id it recorded)."""
    today = today or date.today()
    since = today - timedelta(days=USED_DAYS)
    by_id = {s["id"]: s for s in pool}
    for s in pool:
        s["used"] = []
    for f in sorted(X_BATCHES.glob("*.json")):
        for post in json.loads(f.read_text()).get("posts", []):
            sid, d = post.get("story"), post.get("date")
            if sid in by_id and d and datetime.strptime(d, "%Y-%m-%d").date() >= since:
                by_id[sid]["used"].append({"channel": "x", "date": d})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["build", "check", "show"])
    ap.add_argument("-n", type=int, default=20)
    ap.add_argument("--pipeline")
    a = ap.parse_args()

    if a.command == "show":
        if not POOL.exists():
            print(f"✗ {POOL.relative_to(ROOT)} does not exist: run stories.py build")
            return 1
        doc = json.loads(POOL.read_text())
        mark = doc["stories"]
        mark_used(mark)
        for s in [s for s in mark if not a.pipeline or s["pipeline"] == a.pipeline][:a.n]:
            fs = ",".join(k for k in s["factors"] if k != "record_kind")
            mk = f" vs {s['market']} {s['market_cells'].get('growth', '')}" if s["market"] else ""
            tr = (" ⚠ " + ",".join(t["trap"] for t in s["traps"])) if s["traps"] else ""
            used = " · used on x " + ",".join(u["date"] for u in s["used"]) if s["used"] else ""
            print(f"{s['score']:.0f} {s['as_of']:<7} {s['id'][:70]:<70} {s['cells'].get('growth', ''):>8}{mk}"
                  f"  [{fs}]{tr}{used}")
        print(f"\n{doc['_meta']['counts']}")
        return 0

    doc = build()
    if a.command == "build":
        POOL.write_text(json.dumps(doc, indent=2, ensure_ascii=False))
        c = doc["_meta"]["counts"]
        print(f"✓ {POOL.relative_to(ROOT)}: {c['in_pool']} stories of {c['rows_read']} rows read "
              f"({c['trapped_in_pool']} with a trap); left out {c['left_out']}")
        return 0

    # check
    if not POOL.exists():
        print(f"✗ {POOL.relative_to(ROOT)} does not exist: run stories.py build")
        return 1
    if json.loads(POOL.read_text()) != doc:
        print(f"✗ {POOL.relative_to(ROOT)} is stale vs the sidecars: run stories.py build")
        return 1
    print(f"✓ story pool matches the sidecars ({len(doc['stories'])} stories)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
