#!/usr/bin/env python3
"""Schedule a built X batch, and prove the schedule on X matches it (DISTRIBUTION_SPEC §16.4).

X posts are scheduled in X's own composer through the editor's logged-in Chrome (skill `x-posts`).
The browser steps are judgment; what gets scheduled and whether it landed are not. This script
holds both ends:

    worklist  what to schedule: every built, passing post from a date on, with its exact text,
              card and send time. Refuses a post that is unbuilt, failed its build, or whose
              post.txt has drifted from the batch.
    check     what X actually holds: reads the scheduled queue captured from x.com (JSON) and
              fails on any post missing, duplicated, at the wrong time, or with different text.

    python3 analysis/distribution/x/schedule.py worklist --batch analysis/distribution/x/batches/{batch}.json [--from YYYY-MM-DD] [--time HH:MM]
    python3 analysis/distribution/x/schedule.py check    --batch analysis/distribution/x/batches/{batch}.json --queue {queue.json} [--from YYYY-MM-DD] [--time HH:MM]

The send time is a post's own `time`, else the batch's `post_time`, else --time, else 09:00 IST
(user, 2026-11-22).
The population of both commands is the batch's posts dated on or after --from (default today, IST),
never what happens to be in the output folder or on X.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT_TIME = "09:00"


def norm(text: str) -> str:
    """Compare texts as X shows them: one space for any run of whitespace, unified minus signs."""
    return re.sub(r"\s+", " ", text.replace("−", "-")).strip()


def fingerprint(text: str) -> str:
    """First 12 hex of SHA-256 over norm(text). The x-posts skill's browser snippet computes the same,
    so a queue capture fits in one read: a full month of post texts does not."""
    return hashlib.sha256(norm(text).encode()).hexdigest()[:12]


def load(batch_path: str):
    batch = json.loads(Path(batch_path).read_text())
    out = ROOT / batch["out_dir"]
    report_file = out / "build_report.json"
    report = {r["post"]: r for r in json.loads(report_file.read_text())} if report_file.exists() else {}
    return batch, out, report


def in_window(batch, start: str):
    return sorted((p for p in batch["posts"] if p["date"] >= start), key=lambda p: p["date"])


def worklist(args) -> int:
    batch, out, report = load(args.batch)
    when = batch.get("post_time") or args.time
    posts = in_window(batch, args.start)
    items, problems = [], []
    for p in posts:
        key = f'{p["date"]}_{p["slug"]}'
        folder = out / key
        card, txt = folder / "card.png", folder / "post.txt"
        r = report.get(key)
        if not card.exists() or not txt.exists():
            problems.append(f"{key}: not built (no card.png or post.txt)")
            continue
        if not r or not r.get("ok"):
            problems.append(f"{key}: build did not pass: {(r or {}).get('problems', 'no report line')}")
            continue
        if txt.read_text().rstrip("\n") != p["text"]:
            problems.append(f"{key}: post.txt differs from the batch text; rebuild with --only {p['slug']}")
            continue
        body, _, link = p["text"].rpartition("\n")
        items.append({"date": p["date"], "time": p.get("time") or when, "slug": p["slug"], "card": str(card),
                      "text": p["text"],
                      # X's composer: type `body` + a space (closes the hashtag suggestion), press Return, type `link`.
                      "type_body": body + " ", "type_link": link})
    days = {p["date"] for p in posts}
    gaps = []
    if posts:
        d = datetime.strptime(args.start, "%Y-%m-%d")
        end = datetime.strptime(posts[-1]["date"], "%Y-%m-%d")
        while d <= end:
            if d.strftime("%Y-%m-%d") not in days:
                gaps.append(d.strftime("%Y-%m-%d"))
            d += timedelta(days=1)
    print(json.dumps({"batch": batch["batch"], "from": args.start, "time_ist": when,
                      "items": items, "gaps": gaps, "problems": problems}, indent=1, ensure_ascii=False))
    for msg in problems:
        print(f"✗ {msg}", file=sys.stderr)
    if not posts:
        print(f"✗ no posts in {args.batch} on or after {args.start}", file=sys.stderr)
    return 1 if problems or not posts else 0


def parse_send(s: str) -> str:
    """'Will send on Tue, Nov 24, 2026 at 9:00 AM' -> '2026-11-24 09:00'."""
    m = re.search(r"(\w{3}) (\d{1,2}), (\d{4}) at (\d{1,2}):(\d{2}) ([AP]M)", s)
    if not m:
        raise ValueError(f"unreadable send time: {s!r}")
    dt = datetime.strptime(f"{m[1]} {m[2]} {m[3]} {m[4]}:{m[5]} {m[6]}", "%b %d %Y %I:%M %p")
    return dt.strftime("%Y-%m-%d %H:%M")


def check(args) -> int:
    batch, _, _ = load(args.batch)
    when = batch.get("post_time") or args.time
    queue = json.loads(Path(args.queue).read_text())
    if not queue:
        # An empty capture is a failed read until proven otherwise, never "nothing scheduled".
        print("✗ the queue capture is empty: re-read x.com/compose/post/unsent/scheduled", file=sys.stderr)
        return 1
    # A capture item is [send, fingerprint] (the skill's snippet) or {"send", "text"} (a manual read).
    held = [{"at": parse_send(q[0]), "fp": q[1], "head": ""} if isinstance(q, list)
            else {"at": parse_send(q["send"]), "fp": fingerprint(q["text"]), "head": norm(q["text"])[:70]}
            for q in queue]
    bad, ok = [], 0
    for p in in_window(batch, args.start):
        want_at, want = f'{p["date"]} {p.get("time") or when}', fingerprint(p["text"])
        same_text = [h for h in held if h["fp"] == want]
        if not same_text:
            near = [h["at"] for h in held if h["at"].startswith(p["date"])]
            bad.append(f'{p["date"]} {p["slug"]}: NOT SCHEDULED' + (f" (that day holds other text at {', '.join(near)})" if near else ""))
        elif len(same_text) > 1:
            bad.append(f'{p["date"]} {p["slug"]}: DUPLICATE, scheduled {len(same_text)} times at {", ".join(h["at"] for h in same_text)}')
        elif same_text[0]["at"] != want_at:
            bad.append(f'{p["date"]} {p["slug"]}: WRONG TIME, {same_text[0]["at"]} (want {want_at})')
        else:
            ok += 1
    batch_fps = {fingerprint(p["text"]) for p in batch["posts"]}
    foreign = [h for h in held if h["fp"] not in batch_fps and h["at"][:10] >= args.start]
    print(f"{ok} of {len(in_window(batch, args.start))} posts from {args.start} scheduled as built (default {when} IST; a post may set its own time).")
    for h in foreign:
        print(f"  · not from this batch: {h['at']} {h['head'] or 'text ' + h['fp']}")
    for msg in bad:
        print(f"✗ {msg}")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    today = datetime.now(IST).strftime("%Y-%m-%d")
    for name in ("worklist", "check"):
        s = sub.add_parser(name)
        s.add_argument("--batch", required=True)
        s.add_argument("--from", dest="start", default=today)
        s.add_argument("--time", default=DEFAULT_TIME, help="send time, HH:MM IST, if the batch sets no post_time")
        if name == "check":
            s.add_argument("--queue", required=True, help="JSON list read from X's scheduled list: [send, fingerprint] pairs (skill snippet) or {send, text}")
    args = ap.parse_args()
    return worklist(args) if args.cmd == "worklist" else check(args)


if __name__ == "__main__":
    sys.exit(main())
