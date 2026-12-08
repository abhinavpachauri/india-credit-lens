#!/usr/bin/env python3
"""
validate_calendar.py — is each table's newest quarter saved, and how much of its history is?
──────────────────────────────────────────────────────────────────────────────────────────────
STATEWISE_SPEC.md §4. For every table declared in `tables.json` (the population; a declared table
with nothing saved fails): the newest quarter older than the lag ceiling must be saved, or the gate
fails as overdue (an outage never reads as "not released yet"). Every quarter from the table's
first quarter to that one must be saved, except the quarters RBI never published
(`calendar.not_published`); each missing one is named. A table whose backfill is not yet declared
done (`history_required: false`) prints its gap without failing, and the line says so.
"""
from __future__ import annotations

import calendar
import datetime
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(next(p for p in HERE.parents if (p / ".git").is_dir()) / "analysis"))
from core import manifest  # noqa: E402

PIPELINE = "rbi_bsr1"


def _own(name: str, file: Path):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, file)
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


def quarter_ends(first: str, last: str) -> list[str]:
    y, m, out = int(first[:4]), int(first[5:7]), []
    while f"{y}-{m:02d}" <= last[:7]:
        out.append(datetime.date(y, m, calendar.monthrange(y, m)[1]).isoformat())
        y, m = (y + 1, m - 9) if m > 9 else (y, m + 3)
    return out


def latest_due(today: datetime.date, lag_days: int) -> str:
    """The newest quarter-end at least `lag_days` before today."""
    cut = today - datetime.timedelta(days=lag_days)
    y, m = cut.year, (cut.month - 1) // 3 * 3 + 3
    end = datetime.date(y, m, calendar.monthrange(y, m)[1])
    if end > cut:
        y, m = (y - 1, 12) if m == 3 else (y, m - 3)
        end = datetime.date(y, m, calendar.monthrange(y, m)[1])
    return end.isoformat()


def check(saved: dict[str, set[str]], tables: dict, cal: dict,
          today: datetime.date | None = None) -> tuple[bool, list[str]]:
    today = today or datetime.date.today()
    due = latest_due(today, cal["lag_ceiling_days"])
    skip = set(cal.get("not_published", []))
    ok, lines = True, []
    for t, spec in tables.items():
        have = saved.get(t, set())
        if not have:
            ok = False
            lines.append(f"✗ {t}: declared, nothing saved")
            continue
        if max(have) < due:
            ok = False
            lines.append(f"✗ {t}: OVERDUE — {due} is past the {cal['lag_ceiling_days']}-day ceiling, newest saved {max(have)}")
        else:
            lines.append(f"✓ {t}: current — newest saved {max(have)}, latest due {due}")
        want = [q for q in quarter_ends(spec["first_quarter"], max(due, max(have))) if q not in skip]
        missing = [q for q in want if q not in have]
        required = cal["history_required"][t]
        if missing:
            head = ", ".join(missing[:3]) + (" …" if len(missing) > 3 else "")
            lines.append(f"  {'✗' if required else '·'} history {len(want) - len(missing)} of {len(want)} "
                         f"from {spec['first_quarter']}; missing {len(missing)} ({head})"
                         + ("" if required else " — backfill pending, not yet required"))
            ok = ok and not required
        else:
            lines.append(f"  ✓ history: all {len(want)} quarters from {spec['first_quarter']}")
        unpublished = sorted(have & skip)
        if unpublished:
            ok = False
            lines.append(f"  ✗ saved {unpublished}, declared not published: correct the manifest")
    return ok, lines


def main() -> int:
    reader = _own("rbi_bsr1_reader", HERE / "reader.py")
    fetch = _own("rbi_bsr1_fetch", HERE / "fetch.py")
    saved = {t: set(qs) for t, qs in fetch.saved().items()}
    ok, lines = check(saved, reader.declared(), manifest.load(PIPELINE)["calendar"])
    for line in lines:
        print("  " + line)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
