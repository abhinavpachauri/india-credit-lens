#!/usr/bin/env python3
"""
states.py — one identity for every Indian state and union territory, across every source
────────────────────────────────────────────────────────────────────────────────────────
STATEWISE_SPEC.md §3. RBI spells the same state differently in two tables of one publication
("Tamil Nadu" in BSR-1 Table 3.6, "TAMIL NADU" in 3.9; "Delhi" and "NCT OF DELHI"; "Dadra & Nagar
Haveli and Daman & Diu" and "DADRA AND NAGAR HAVELI AND DAMAN AND DIU"). The roster
(`analysis/ontology/states.json`) gives each an ISO 3166-2:IN id, the window in which its series can
exist (Telangana from Dec 2014; Ladakh from Dec 2019; the two western UTs to Dec 2019, merged from
Mar 2020) and its declared series breaks. A name no entry claims raises: a missing alias must never
read as "this source does not cover the state".
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / ".git").is_dir()) / "analysis"))
from core.paths import ROOT  # noqa: E402

ROSTER = ROOT / "analysis/ontology/states.json"


class UnknownState(KeyError):
    """A name no roster entry claims."""


def normalise(name: str) -> str:
    """How two spellings compare: case and spacing ignored, 'and' read as '&'."""
    s = " ".join(str(name).upper().split())
    return re.sub(r"\bAND\b", "&", s)


def load(path: Path = ROSTER) -> list[dict]:
    return json.loads(path.read_text())["states"]


def validate(states: list[dict]) -> list[str]:
    """Roster integrity: unique ids, no name claimed twice, windows that are dates in order."""
    errs, seen_id, seen_name = [], set(), {}
    for s in states:
        if s["id"] in seen_id:
            errs.append(f"duplicate id {s['id']}")
        seen_id.add(s["id"])
        for n in [s["name"], *s.get("aliases", [])]:
            k = normalise(n)
            if k in seen_name and seen_name[k] != s["id"]:
                errs.append(f"{n!r} claimed by {seen_name[k]} and {s['id']}")
            seen_name[k] = s["id"]
        if s.get("from") and s.get("until") and s["from"] > s["until"]:
            errs.append(f"{s['id']}: from {s['from']} after until {s['until']}")
    return errs


class Resolver:
    def __init__(self, states: list[dict] | None = None):
        self.states = {s["id"]: s for s in (states if states is not None else load())}
        errs = validate(list(self.states.values()))
        if errs:
            raise ValueError("state roster: " + "; ".join(errs))
        self._by = {normalise(n): s["id"] for s in self.states.values()
                    for n in [s["name"], *s.get("aliases", [])]}

    def id(self, name: str) -> str:
        try:
            return self._by[normalise(name)]
        except KeyError:
            raise UnknownState(f"no roster entry (analysis/ontology/states.json) claims the state {name!r}") from None

    def exists(self, state_id: str, quarter: str) -> bool:
        """Whether the state's series can hold a value at this quarter-end."""
        s = self.states[state_id]
        return s.get("from", "0000") <= quarter <= s.get("until", "9999")

    def region(self, state_id: str) -> str | None:
        return self.states[state_id].get("region")

    def name(self, state_id: str) -> str:
        return self.states[state_id]["name"]
