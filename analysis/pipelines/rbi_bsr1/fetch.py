#!/usr/bin/env python3
"""
fetch.py — save DBIE Quarterly BSR-1 exports as one release per table per quarter
──────────────────────────────────────────────────────────────────────────────────
STATEWISE_SPEC.md §4. DBIE serves BSR-1 through a viewer that cannot be scripted, so the editor's
Chrome downloads the export and this reads it (`reader.py`) and saves each quarter of each table
as `releases/{table}/{quarter}/{saved-date}.json.gz` (deterministic gzip: the same content is the
same bytes). DBIE prints no publication date, so a release is keyed by quarter.

Every quarter in an export is reported NEW, UNCHANGED or REVISED, and outcomes that would
otherwise look like a clean run fail instead (the rules `rbi_bankwise/fetch.py` proved):
  * nothing to write (no new quarter, no accepted revision) — unless `--no-new-quarter-expected`;
  * a saved quarter differs from the export — the changes are listed and nothing is written,
    unless `--accept-revision {table}:{quarter}` (the old release stays beside the new one);
  * two files given at once disagree about one quarter;
  * an export that adds a newer quarter than any saved for its table but does not re-read that
    table's latest saved quarters (up to 8): a revision check that compared nothing would read as
    "no revisions".

    python3 analysis/pipelines/rbi_bsr1/fetch.py --xlsx FILE [FILE …] [--no-new-quarter-expected]
        [--accept-revision t3_6:2026-06-30] [--dry-run]
"""
from __future__ import annotations

import argparse
import datetime
import gzip
import hashlib
import importlib.util
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(next(p for p in HERE.parents if (p / ".git").is_dir()) / "analysis"))
from core import manifest  # noqa: E402

PIPELINE = "rbi_bsr1"
RECHECK = 8


def _own(name: str, file: Path):
    """Load a module of THIS pipeline under its own name (`reader` exists in other pipelines)."""
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, file)
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


reader = _own("rbi_bsr1_reader", HERE / "reader.py")


class SaveRefused(SystemExit):
    pass


def releases_root() -> Path:
    return manifest.path(PIPELINE, "releases")


def dump(doc: dict) -> bytes:
    raw = json.dumps(doc, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0, compresslevel=9) as g:
        g.write(raw)
    return buf.getvalue()


def load(path: Path) -> dict:
    return json.loads(gzip.decompress(path.read_bytes()))


def saved(root: Path | None = None) -> dict[str, dict[str, Path]]:
    """table → quarter → its latest saved release (files sort by saved date)."""
    root = root or releases_root()
    out: dict[str, dict[str, Path]] = {}
    if root.exists():
        for t in sorted(p for p in root.iterdir() if p.is_dir()):
            for q in sorted(p for p in t.iterdir() if p.is_dir()):
                files = sorted(q.glob("*.json.gz"))
                if files:
                    out.setdefault(t.name, {})[q.name] = files[-1]
    return out


def diff(old, new, path: str = "") -> list[str]:
    """Every value added, removed or changed, as 'state/line/measure: old → new'."""
    if isinstance(old, dict) and isinstance(new, dict):
        out = []
        for k in sorted(set(old) | set(new)):
            if k not in new:
                out.append(f"removed {path}{k}")
            elif k not in old:
                out.append(f"added {path}{k}")
            else:
                out += diff(old[k], new[k], f"{path}{k}/")
        return out
    return [] if old == new else [f"changed {path.rstrip('/')}: {old} → {new}"]


def save(paths: list[Path], no_new_expected: bool = False, accept: set[str] = frozenset(),
         dry_run: bool = False, root: Path | None = None, today: str | None = None) -> list[str]:
    root = root or releases_root()
    today = today or datetime.date.today().isoformat()
    have = saved(root)
    tables = reader.declared()
    report, writes, revised, seen = [], [], [], {}
    for p in paths:
        got = reader.read(p)
        table, sha = got["table"], hashlib.sha256(p.read_bytes()).hexdigest()
        start = tables[table]["first_quarter"]
        for quarter, body in sorted(got["quarters"].items()):
            if quarter < start:
                raise SaveRefused(f"✗ {table} {quarter} is before the declared first quarter {start}")
            k = (table, quarter)
            if k in seen and seen[k] != body:
                raise SaveRefused(f"✗ {table} {quarter} differs between two of the files given; export once and retry")
            if k in seen:
                continue
            seen[k] = body
            doc = {"table": table, "quarter": quarter, "source_file": p.name, "sha256": sha,
                   "saved": today, "values": body}
            prior = have.get(table, {}).get(quarter)
            if prior is None:
                report.append(f"NEW        {table} {quarter}: {len(body)} states")
                writes.append(doc)
                continue
            changes = diff(load(prior)["values"], body)
            if not changes:
                report.append(f"UNCHANGED  {table} {quarter}")
            elif f"{table}:{quarter}" in accept:
                report.append(f"REVISED    {table} {quarter}: {len(changes)} change(s), accepted; previous release kept")
                writes.append(doc)
            else:
                revised.append((f"{table}:{quarter}", changes))
    rechecked = [k for k in seen if k[1] in have.get(k[0], {})]
    report.append(f"revisions checked: {len(rechecked)} saved quarter(s) re-read, {len(revised)} changed"
                  if rechecked else "revisions checked: none (no saved quarter re-read)")
    if revised:
        raise SaveRefused("\n".join(report + [
            f"✗ {k} was revised ({len(c)} change(s)); nothing written. Decide, then re-run with "
            f"--accept-revision {k}:\n    " + "\n    ".join(c[:12]) + ("\n    …" if len(c) > 12 else "")
            for k, c in revised]))
    new = [k for k in seen if k[1] not in have.get(k[0], {})]
    if not writes and not no_new_expected:
        raise SaveRefused("\n".join(report + ["✗ no quarter in these exports is new (stale prompts, or the "
                                              "quarter is not on DBIE yet); pass --no-new-quarter-expected "
                                              "if that is intended"]))
    for table in {t for t, _ in new}:
        mine = have.get(table, {})
        newest = max(q for t, q in new if t == table)
        if mine and newest > max(mine):
            missing = [q for q in sorted(mine)[-RECHECK:] if (table, q) not in seen]
            if missing:
                raise SaveRefused("\n".join(report + [f"✗ {table}: adds {newest} but does not re-read the "
                                                      f"latest saved quarter(s) {missing}; export them with it"]))
    if not dry_run:
        for doc in writes:
            target = root / doc["table"] / doc["quarter"] / f"{today}.json.gz"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(dump(doc))
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Save DBIE BSR-1 exports, one release per table and quarter")
    ap.add_argument("--xlsx", nargs="+", type=Path, required=True)
    ap.add_argument("--no-new-quarter-expected", action="store_true")
    ap.add_argument("--accept-revision", nargs="*", default=[])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    try:
        for line in save(a.xlsx, a.no_new_quarter_expected, set(a.accept_revision), a.dry_run):
            print("  " + line)
    except SaveRefused as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
