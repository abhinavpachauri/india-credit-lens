#!/usr/bin/env python3
"""The X reply engine (DISTRIBUTION_SPEC §18): what to search, which threads to answer, and the
check every reply passes before the user sees it.

The user starts a run (`/x-replies`) and approves every reply. Between those, the browser steps
(searching X, reading threads, posting) are the skill's; everything that decides something is here,
deterministic and tested:

    queries   X search strings for the APPROVED topics in search_queries.json (nothing else)
    rank      captured threads → the top few worth a reply, every drop with its reason
    check     a draft reply: every number verbatim from the rows it cites, SEBI wording, X length,
              no link, tag or mention
    inbox     drafts → the inbox the user reads; a draft that fails check is dropped, never shown
    log       record a posted reply (re-checks the text; refuses a thread already answered)
    readings  views and replies of posted replies, captured from X, against the post baseline
    reply-url the URL of a reply just posted, found by its text (it goes into the log)

    python3 analysis/distribution/x/replies.py queries [--since YYYY-MM-DD]
    python3 analysis/distribution/x/replies.py rank --candidates {capture_01.json} … [--top 3]
    python3 analysis/distribution/x/replies.py check --text "…" --row "sibc | sibc-pl | Loans against gold jewellery"
    python3 analysis/distribution/x/replies.py inbox --drafts {drafts.json}
    python3 analysis/distribution/x/replies.py log --thread URL --author @h --reply-url URL --text "…" --row "…" [--row …]
    python3 analysis/distribution/x/replies.py readings --capture {with_replies.json}
    python3 analysis/distribution/x/replies.py reply-url --capture {with_replies.json} --text "…"
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

for _p in Path(__file__).resolve().parents:
    if (_p / ".git").is_dir():
        sys.path.insert(0, str(_p / "analysis"))
        break
from core.paths import ROOT  # noqa: E402
from distribution.slot_render import lint_compliance  # noqa: E402

X_DIR = ROOT / "analysis/distribution/x"
QUERIES = X_DIR / "search_queries.json"
ACCOUNTS = X_DIR / "accounts.md"
LOG = X_DIR / "reply_log.json"
OUT = ROOT / "analysis/distribution/output/x/replies"
DATA = ROOT / "web/public/data"
IST = timezone(timedelta(hours=5, minutes=30))
SEP = " | "

MAX_AGE_H = 24          # a thread older than a day has had its conversation
MAX_NUMBERS = 3         # one stored number and the market it is set against; a real-credit
                        # number brings its deflator's change as the third (DECISIONS)
AUTHOR_COOLDOWN_D = 7   # never the same author twice in a week
MAX_QUERY_CHARS = 450   # X search accepts ~500; leave room for the operators
POST_MEDIAN_VIEWS = 15  # ENGAGEMENT_LEARNINGS, X baseline 2026-11-23

# A bank's name alone draws service complaints and share-price talk. A bank topic counts only in
# a thread that also speaks of credit or payments, and its searches carry the same words.
CREDIT_CONTEXT = ["credit", "loan", "loans", "lending", "card", "cards", "UPI", "ATM", "NPA", "deposits"]
_CONTEXT = re.compile(r"(?i)(?<!\w)(?:" + "|".join(re.escape(w) for w in CREDIT_CONTEXT) + r")(?!\w)")

INDIA = re.compile(r"(?i)\b(india|indian|rbi|inr|rs\.?|crore|lakh|nbfcs?|upi|npci|sebi|nifty|sensex)\b|₹")


# ── numbers ───────────────────────────────────────────────────────────────────────────────────
# A reply quotes a cell as the dashboard displays it. The check compares number AND unit as
# written, so 19% does not pass for 19.1%, and 1.3 pp does not pass for 1.3%. Sign is not
# compared: "fell 1.32 pp" quotes "-1.32 pp".
_UNIT = {"l cr": "L Cr", "lakh crore": "L Cr", "lakh cr": "L Cr", "crore": "Cr", "cr": "Cr",
         "lakh": "lakh", "pp": "pp", "%": "%", "x": "x"}
_NUM = re.compile(
    r"(?<![\w.])(?P<rupee>₹\s?)?[+\-−]?(?P<rupee2>₹\s?)?(?P<int>\d{1,3}(?:,\d{2,3})+|\d+)(?:\.(?P<dec>\d+))?"
    r"(?:\s?(?P<unit>L\s?Cr|lakh crore|lakh cr|crore|Cr|lakh|pp|%|x)(?![A-Za-z]))?", re.I)
_STRUCTURAL = [
    re.compile(r"\b20\d\d-\d\d-\d\d\b"),                                            # ISO dates
    re.compile(r"(?i)\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?,?\s+(?:19|20)\d\d\b"),
    re.compile(r"(?i)\bFY\s?\d{2,4}(?:\s?[-/–]\s?\d{2,4})?\b"),                    # FY27, FY2026-27
    re.compile(r"(?i)\bQ[1-4]\b"),
]


def tokens(text: str) -> list[tuple[str, str]]:
    """The numbers a text states, as (digits, unit). Dates, fiscal years, quarters and bare
    calendar years are structure, not claims; a bare single digit with no unit ("top 5", "3
    months") is a count of things, not a data point."""
    t = text
    for rx in _STRUCTURAL:
        t = rx.sub(" ", t)
    out = []
    for m in _NUM.finditer(t):
        digits = m.group("int").replace(",", "") + (f".{m.group('dec')}" if m.group("dec") else "")
        unit = _UNIT[re.sub(r"\s+", " ", m.group("unit").lower()).replace("l cr", "l cr")] if m.group("unit") else ""
        if unit == "" and re.sub(r"\s", "", (m.group("unit") or "")).lower() == "lcr":
            unit = "L Cr"
        rupee = bool(m.group("rupee") or m.group("rupee2"))
        if not unit and not rupee and not m.group("dec"):
            n = int(m.group("int").replace(",", ""))
            if 1900 <= n <= 2099 or n < 10:
                continue
        out.append((digits, unit))
    return out


def x_length(text: str) -> int:
    """X's weighted length: most Latin text weighs 1, everything else (₹, emoji, CJK) 2."""
    light = ((0, 4351), (8192, 8205), (8208, 8223), (8242, 8247))
    return sum(1 if any(a <= ord(c) <= b for a, b in light) else 2 for c in text)


# ── rows and cells ────────────────────────────────────────────────────────────────────────────

_FILES: dict[Path, tuple[float, dict]] = {}


def _read(path: Path) -> dict:
    """A sidecar file, re-read whenever it changes on disk (one run reads hundreds of rows)."""
    mtime = path.stat().st_mtime
    hit = _FILES.get(path)
    if not hit or hit[0] != mtime:
        _FILES[path] = (mtime, json.loads(path.read_text()))
    return _FILES[path][1]


def _sidecar(pipeline: str, cache: dict) -> dict:
    return _read(DATA / f"{pipeline}_table.json")


def _row_cells(row: dict | None) -> list[dict]:
    if not row:
        return []
    out = []
    for col, v in row.items():
        if isinstance(v, dict) and v.get("display"):
            out.append({"col": col, "display": v["display"], "note": v.get("note")})
    return out


def cells(row: str, cache: dict | None = None) -> dict:
    """A row id → its own cells, its table's total cells and the data period. Unknown raises: a
    row that cannot be found must never look like a row with nothing to quote."""
    cache = {} if cache is None else cache
    pipeline, cut, entity = row.split(SEP)
    side = _sidecar(pipeline, cache)
    if cut.endswith(".json"):
        table = _read(DATA / cut)
    else:
        table = side["cuts"].get(cut) or (_ for _ in ()).throw(KeyError(f"{row}: no cut {cut!r}"))
    if entity == "TOTAL":
        own = table.get("total")
    else:
        own = next((p for p in table["parts"] if p["entity"] == entity), None)
        if own is None:
            raise KeyError(f"{row}: no part {entity!r} in {cut}")
    return {"row": row, "period": side["_meta"]["period"], "cells": _row_cells(own),
            "total": _row_cells(table.get("total")) if entity != "TOTAL" else []}


def pool(rows: list[str]) -> set[tuple[str, str]]:
    """Every (digits, unit) a reply citing these rows may state: their cells, their tables'
    totals (the market a line is set against) and the numbers in those cells' notes (a real-credit
    cell names its deflator's change)."""
    cache: dict = {}
    out: set[tuple[str, str]] = set()
    for r in rows:
        c = cells(r, cache)
        for cell in c["cells"] + c["total"]:
            out.update(tokens(cell["display"]))
            if cell.get("note"):
                out.update(tokens(cell["note"]))
    return out


# ── check ─────────────────────────────────────────────────────────────────────────────────────

def check(text: str, rows: list[str]) -> list[str]:
    """Reasons the draft may not be posted; empty means it passes."""
    errs = []
    if not rows:
        return ["no rows cited: a reply's numbers must come from named dashboard rows"]
    if x_length(text) > 280:
        errs.append(f"too long for X: {x_length(text)} of 280")
    if re.search(r"(?i)https?://|www\.|\b[a-z0-9-]+\.(?:com|in|org|net)\b", text):
        errs.append("contains a link: replies carry none (the profile does the linking)")
    if re.search(r"(?<!\w)@\w", text):
        errs.append("mentions an account: X adds the thread's author itself")
    if re.search(r"(?<!\w)#\w", text):
        errs.append("contains a hashtag: replies carry none")
    errs += lint_compliance(text)
    found = tokens(text)
    if not found:
        errs.append("states no number: a reply adds one stored number the thread lacks")
    if len(found) > MAX_NUMBERS:
        errs.append(f"states {len(found)} numbers; at most {MAX_NUMBERS}")
    allowed = pool(rows)
    for digits, unit in found:
        if (digits, unit) not in allowed:
            errs.append(f"number {digits}{(' ' + unit) if unit else ''} is not a displayed value of the cited rows")
    for r in rows:
        if not pool([r]) & set(found):
            errs.append(f"cites {r} but quotes none of its numbers: cite only the rows quoted "
                        f"(a wider scope lets a wrong number match some other cell)")
    errs += _deflator_named(found, rows)
    return errs


def _deflator_named(found: list, rows: list[str]) -> list[str]:
    """DECISIONS: a real-credit number always names its deflator and that deflator's change. A
    draft quoting a value only a real-credit cell displays must also quote the change its note
    gives ("Net of CPI …, +6.1% over the year")."""
    real, other = {}, set()
    for r in rows:
        c = cells(r)
        for cell in c["cells"] + c["total"]:
            for tok in tokens(cell["display"]):
                if cell["col"] == "real_credit":
                    real.setdefault(tok, []).append(cell)
                else:
                    other.add(tok)
    errs = []
    for tok in found:
        if tok in real and tok not in other:
            needs = {t for cell in real[tok] for t in tokens(cell.get("note") or "")}
            if needs and not needs & set(found):
                change = " or ".join(sorted(f"{d}{u}" for d, u in needs))
                errs.append(f"real credit {tok[0]}{tok[1]} without its deflator's change ({change})")
    return errs


# ── topics and queries ───────────────────────────────────────────────────────────────────────

def load_queries() -> dict:
    if not QUERIES.exists():
        raise SystemExit(f"✗ {QUERIES.relative_to(ROOT)} is missing: run topics.py propose")
    return json.loads(QUERIES.read_text())


def approved(doc: dict) -> list[dict]:
    return [t for t in doc["topics"] if t.get("status") == "approved" and not t.get("orphaned")]


def excluded_terms(doc: dict) -> list[str]:
    ex = doc.get("exclude", {})
    return ex.get("terms", []) if ex.get("status") == "approved" else []


def _phrase(term: str) -> str:
    return f'"{term}"' if " " in term else term


def queries(doc: dict, since: str, min_faves: int = 10) -> list[str]:
    """Approved terms packed into as few X searches as fit, each with the same filters. Bank names
    are searched apart, each search requiring a credit or payments word (CREDIT_CONTEXT)."""
    tail = f" lang:en min_faves:{min_faves} since:{since} -filter:replies " + \
           " ".join(f"-{_phrase(e)}" for e in excluded_terms(doc))
    out = []
    for is_bank in (False, True):
        terms = sorted({_phrase(term) for t in approved(doc) if (t["kind"] == "bank") == is_bank
                        for term in t["terms"]})
        extra = f" ({' OR '.join(CREDIT_CONTEXT)})" if is_bank else ""
        cur: list[str] = []
        for term in terms:
            if cur and len(" OR ".join(cur + [term])) + len(tail) + len(extra) + 2 > MAX_QUERY_CHARS:
                out.append(f"({' OR '.join(cur)}){extra}{tail}".strip())
                cur = []
            cur.append(term)
        if cur:
            out.append(f"({' OR '.join(cur)}){extra}{tail}".strip())
    return out


def _spans(text: str, phrase: str) -> list[tuple[int, int]]:
    return [m.span() for m in re.finditer(r"(?<!\w)" + re.escape(phrase) + r"s?(?!\w)", text, re.I)]


def _has(text: str, phrase: str) -> bool:
    return bool(_spans(text, phrase))


def match_topics(text: str, doc: dict) -> list[dict]:
    """Approved topics a thread speaks of. The longest name wins where names nest: "State Bank of
    India" is not also "Bank of India". A bank needs a credit or payments word beside it."""
    hits = [(span, t) for t in approved(doc) for term in t["terms"] for span in _spans(text, term)]
    kept = []
    for (a, b), t in hits:
        inside = any(a2 <= a and b <= b2 and (b2 - a2) > (b - a) for (a2, b2), _ in hits)
        if not inside and t not in kept:
            kept.append(t)
    if not _CONTEXT.search(text):
        kept = [t for t in kept if t["kind"] != "bank"]
    return kept


# ── rank ──────────────────────────────────────────────────────────────────────────────────────

def account_tiers(path: Path = ACCOUNTS) -> dict[str, int]:
    """@handle → 1 or 2, from the Tier 1 / Tier 2 sections of accounts.md."""
    tiers, tier = {}, None
    for line in path.read_text().splitlines():
        m = re.match(r"##\s+Tier\s+(\d)", line)
        if m:
            tier = int(m.group(1))
        elif line.startswith("## "):
            tier = None
        elif tier:
            for h in re.findall(r"`@(\w+)`", line):
                tiers[h.lower()] = tier
    return tiers


def load_log() -> dict:
    if not LOG.exists():
        raise SystemExit(f"✗ {LOG.relative_to(ROOT)} is missing: it is the only record of what the "
                         f"account has said, so a missing log is never read as 'no replies yet'")
    return json.loads(LOG.read_text())


REQUIRED = ("url", "author", "text", "posted_at", "likes", "replies")


def rank(cands: list[dict], doc: dict, log: dict, now: datetime, top: int = 3) -> tuple[list, list]:
    """(kept, dropped). Kept are scored and cut to `top`; every drop carries its reason."""
    tiers = account_tiers()
    answered = {r["thread"] for r in log["replies"]}
    recent = {r["author"].lower().lstrip("@") for r in log["replies"]
              if now - datetime.fromisoformat(r["posted_at"]) < timedelta(days=AUTHOR_COOLDOWN_D)}
    excl = excluded_terms(doc)
    kept, dropped, seen = [], [], set()
    for c in cands:
        missing = [f for f in REQUIRED if f not in c]
        if missing:
            raise SystemExit(f"✗ candidate {c.get('url', '?')} lacks {missing}: the capture drifted")
        author = c["author"].lower().lstrip("@")
        age_h = (now - datetime.fromisoformat(c["posted_at"])).total_seconds() / 3600
        topics = match_topics(c["text"], doc)
        reason = None
        if c["url"] in seen:
            reason = "duplicate in capture"
        elif c["url"] in answered:
            reason = "already answered"
        elif author == "indiacreditlens":
            reason = "our own post"
        elif age_h > MAX_AGE_H:
            reason = f"{age_h:.0f} h old"
        elif any(_has(c["text"], e) for e in excl):
            reason = "excluded term (" + next(e for e in excl if _has(c["text"], e)) + ")"
        elif not topics:
            reason = "no approved topic in the text"
        elif author in recent:
            reason = f"replied to @{author} within {AUTHOR_COOLDOWN_D} days"
        elif not (author in tiers or INDIA.search(c["text"]) or any(t["kind"] == "bank" for t in topics)):
            reason = "no Indian context"
        seen.add(c["url"])
        if reason:
            dropped.append({"url": c["url"], "author": c["author"], "reason": reason})
            continue
        engagement = c["likes"] + 3 * c["replies"] + 2 * c.get("reposts", 0)
        score = math.log1p(engagement) + {1: 2.0, 2: 1.0}.get(tiers.get(author), 0) - age_h / 24
        kept.append({**c, "score": round(score, 3), "age_h": round(age_h, 1), "tier": tiers.get(author),
                     "topics": [t["id"] for t in topics],
                     "rows": sorted({r for t in topics for r in t["rows"]})})
    kept.sort(key=lambda k: -k["score"])
    for k in kept[top:]:
        dropped.append({"url": k["url"], "author": k["author"], "reason": f"ranked below the top {top}"})
    return kept[:top], dropped


# ── inbox ─────────────────────────────────────────────────────────────────────────────────────

def inbox(drafts: list[dict], date: str, found: int) -> tuple[str, list]:
    """The page the user reads. Each draft: {url, author, age_h, likes, thread_text, text, rows}."""
    shown, failed = [], []
    for d in drafts:
        errs = check(d["text"], d["rows"])
        (failed if errs else shown).append({**d, "errors": errs})
    lines = [f"X replies · {date} · {len(shown)} drafts ({found} threads found)",
             "─" * 65]
    log = load_log()
    for i, d in enumerate(shown, 1):
        last = max((r["posted_at"][:10] for r in log["replies"]
                    if r["author"].lower() == d["author"].lower()), default="never")
        excerpt = " ".join(d["thread_text"].split())[:110]
        lines += [f"{i}  {d['author']} · {d['age_h']:.0f}h · {d['likes']} likes · \"{excerpt}\"",
                  f"   {d['url']}",
                  f"   DRAFT  {d['text']}"]
        for r in d["rows"]:
            c = cells(r)
            lines.append(f"   SOURCE {r} · {c['period']} · " +
                         ", ".join(f"{x['col']} {x['display']}" for x in c["cells"][:5]))
        lines += [f"   ✓ check · {x_length(d['text'])}/280 · last reply to this author: {last}", "─" * 65]
    lines.append("Reply: post 1 · post 2 with \"…\" · none")
    for d in failed:
        lines.append(f"(dropped, failed check: {d['author']}: {'; '.join(d['errors'])})")
    return "\n".join(lines), shown


# ── CLI ───────────────────────────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("queries")
    q.add_argument("--since")
    q.add_argument("--min-faves", type=int, default=10)
    r = sub.add_parser("rank")
    r.add_argument("--candidates", required=True, nargs="+", help="one thread_capture.js result per search")
    r.add_argument("--top", type=int, default=3)
    c = sub.add_parser("check")
    c.add_argument("--text", required=True)
    c.add_argument("--row", action="append", default=[])
    i = sub.add_parser("inbox")
    i.add_argument("--drafts", required=True)
    i.add_argument("--found", type=int, default=0)
    lg = sub.add_parser("log")
    for f in ("--thread", "--author", "--reply-url", "--text"):
        lg.add_argument(f, required=True)
    lg.add_argument("--row", action="append", default=[])
    rd = sub.add_parser("readings")
    rd.add_argument("--capture", required=True)
    u = sub.add_parser("reply-url", help="our reply's URL, found by its text on the with_replies page")
    u.add_argument("--capture", required=True)
    u.add_argument("--text", required=True)
    a = ap.parse_args()
    now = datetime.now(IST)
    today = now.date().isoformat()

    if a.cmd == "queries":
        doc = load_queries()
        if not approved(doc):
            print("✗ no approved topics in search_queries.json: nothing may be searched "
                  "(review with topics.py review)")
            return 1
        if doc.get("exclude", {}).get("status") != "approved":
            print("! exclude list is not approved: searching without exclusions")
        for line in queries(doc, a.since or (now - timedelta(days=1)).date().isoformat(), a.min_faves):
            print(line)
        return 0

    if a.cmd == "rank":
        cands = []
        for f in a.candidates:
            cap = read_capture(f)
            if cap is None:
                return 2
            cands += cap
        if not cands:
            print("✗ every search came back empty: check one by hand before trusting that")
            return 2
        kept, dropped = rank(cands, load_queries(), load_log(), now, a.top)
        OUT.mkdir(parents=True, exist_ok=True)
        dest = OUT / f"{today}_ranked.json"
        dest.write_text(json.dumps({"date": today, "found": len(cands), "kept": kept, "dropped": dropped},
                                   indent=2, ensure_ascii=False))
        print(f"{len(cands)} threads → {len(kept)} kept · {dest.relative_to(ROOT)}")
        for k in kept:
            print(f"  {k['score']:>6} {k['author']:<20} {k['age_h']:>4}h {k['likes']:>5}♥ "
                  f"{', '.join(k['topics'])} · {k['url']}")
        reasons: dict[str, int] = {}
        for d in dropped:
            key = re.sub(r"\d+ h old", "older than a day", d["reason"])
            reasons[key] = reasons.get(key, 0) + 1
        for k, n in sorted(reasons.items(), key=lambda kv: -kv[1]):
            print(f"  dropped {n:>3} · {k}")
        return 0 if kept else 1

    if a.cmd == "check":
        errs = check(a.text, a.row)
        for e in errs:
            print(f"✗ {e}")
        if not errs:
            print(f"✓ passes · {x_length(a.text)}/280 · numbers {tokens(a.text)}")
        return 1 if errs else 0

    if a.cmd == "inbox":
        drafts = json.loads(Path(a.drafts).read_text())
        page, shown = inbox(drafts, today, a.found)
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{today}.md").write_text(page + "\n")
        print(page)
        return 0 if shown else 1

    if a.cmd == "log":
        errs = check(a.text, a.row)
        if errs:
            print("✗ refused, the posted text fails check: " + "; ".join(errs))
            return 1
        log = load_log()
        if any(r["thread"] == a.thread for r in log["replies"]):
            print(f"✗ {a.thread} is already in the log")
            return 1
        log["replies"].append({"thread": a.thread, "author": a.author, "reply_url": a.reply_url,
                               "text": a.text, "rows": a.row, "posted_at": now.isoformat(timespec="seconds"),
                               "readings": []})
        LOG.write_text(json.dumps(log, indent=2, ensure_ascii=False))
        print(f"✓ logged · {len(log['replies'])} replies in all")
        return 0

    if a.cmd == "readings":
        posts = read_capture(a.capture)
        if posts is None:
            return 2
        cap = {x["url"]: x for x in posts}
        log = load_log()
        hit = 0
        for r in log["replies"]:
            x = cap.get(r["reply_url"])
            if x:
                r["readings"].append({"date": today, **{k: x.get(k) for k in ("views", "likes", "replies", "reposts")}})
                hit += 1
        LOG.write_text(json.dumps(log, indent=2, ensure_ascii=False))
        views = [r["readings"][-1]["views"] for r in log["replies"] if r["readings"] and r["readings"][-1].get("views") is not None]
        missing = len(log["replies"]) - hit
        print(f"✓ {hit} replies read{f', {missing} not in the capture' if missing else ''}")
        if views:
            print(f"  median views per reply {statistics.median(views)} vs posts {POST_MEDIAN_VIEWS} (baseline 2026-11-23)")
        return 0
    if a.cmd == "reply-url":
        posts = read_capture(a.capture)
        if posts is None:
            return 2
        want = _norm(a.text)
        hits = [p["url"] for p in posts if p["author"].lower() == "@indiacreditlens" and _norm(p["text"]) == want]
        if len(hits) != 1:
            print(f"✗ {len(hits)} of our posts on that page carry this text; expected exactly 1")
            return 1
        print(hits[0])
        return 0
    return 1


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("−", "-")).strip()


def read_capture(path: str) -> list | None:
    """Posts from one thread_capture.js result: the JSON, or the get_page_text output that holds
    it between ICL_CAPTURE_BEGIN and ICL_CAPTURE_END. A capture of 0 posts is a failed read, never
    "nothing found"; posts X would not let us read are named."""
    raw = Path(path).read_text()
    m = re.search(r"ICL_CAPTURE_BEGIN(.*)ICL_CAPTURE_END", raw, re.S)   # get_page_text, saved whole
    cap = json.loads(m.group(1) if m else raw)
    posts = cap["posts"] if isinstance(cap, dict) else cap
    if not posts and isinstance(cap, dict) and cap.get("empty"):
        print(f"· {path}: X shows no results for this search")
        return []
    if not posts:
        print(f"✗ {path}: 0 posts read from {cap.get('page', '?') if isinstance(cap, dict) else '?'}: "
              f"a failed read, never 'no thread worth a reply'")
        return None
    if isinstance(cap, dict) and cap.get("skipped"):
        print(f"! {path}: {len(cap['skipped'])} posts unreadable (no action bar), left out")
    return posts


if __name__ == "__main__":
    sys.exit(main())
