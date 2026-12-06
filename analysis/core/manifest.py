#!/usr/bin/env python3
"""
core/manifest.py — the pipeline manifest, read once and understood in one place
------------------------------------------------------------------------------
A pipeline declares its gate as data (`pipelines/{id}/pipeline.json`). Two callers need
to understand that data:

  * `core/gate.py`      — runs every stage, in order, and reports a verdict.
  * `guards/check_derived_fresh.py` — re-runs only the stages that *regenerate committed
                          artifacts*, then checks nothing drifted.

Before this module the second caller kept its own hand-written copy of both lists — which
script to run, and which artifacts to watch. That copy silently fell behind: the dashboard
`planes` sidecars were added to it, but `sibc_l1_annotations.json` and `atm_pos_insights.json`
— the two largest artifacts the gate writes — never were, so nothing guarded their freshness.

The fix is structural rather than a longer list. A stage that writes committed artifacts
declares them itself:

    { "id": "insights", "pipeline": "insights", "derived": ["web/public/data/…json"] }

`derived` means two things at once, which is the point: *this stage regenerates those paths*,
and *those paths must be fresh at commit time*. Add a pipeline, declare its stages once, and
both the gate and the freshness guard learn about it together. Nothing here inspects a
pipeline id.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from core.paths import ROOT, ANALYSIS

# Logical core-engine name → (script relative to ANALYSIS, default args, cwd).
# The manifests name engines logically; this is the only place those names meet a path,
# so relocating an engine is a one-line change here.
CORE_MAP = {
    "validate_timeline":        ("core/validate_timeline.py", ["--path", "$TIMELINE"], "ANALYSIS"),
    "validate_signal_history":  ("guards/validate_signal_history.py", [], "ROOT"),
    "check_signal_freshness":   ("guards/check_signal_freshness.py", ["--pipeline", "$ID"], "ROOT"),
    "skeleton":                 ("core/generate_skeleton.py", ["--pipeline", "$ID"], "ROOT"),
    "validate_system_model":    ("core/validate_system_model.py", ["--pipeline", "$ID"], "ANALYSIS"),
    "system_state":             ("core/generate_system_state.py", ["--pipeline", "$ID", "--period", "$LATEST"], "ROOT"),
    "derive_opportunities":     ("core/derive_opportunities.py", ["--pipeline", "$ID", "--period", "$LATEST"], "ROOT"),
    "validate_composition":     ("cross/validate_composition.py", [], "ROOT"),
    "compose_ecosystem":        ("cross/compose_ecosystem.py", [], "ROOT"),
    "derive_cross_links":       ("cross/derive_cross_links.py", [], "ROOT"),
    "opportunities_feed":       ("cross/generate_opportunities_feed.py", [], "ROOT"),
    "opportunity_traceability": ("core/validate_opportunity_traceability.py", ["--strict"], "ROOT"),
    "chart_series":             ("core/generate_chart_series.py", ["--pipeline", "$ID"], "ROOT"),
    "stamp_planes":             ("signals/stamp_planes.py", ["--pipeline", "$ID"], "ROOT"),
    "stamp_state":              ("signals/stamp_state.py", ["--pipeline", "$ID"], "ROOT"),
    "state_band":               ("guards/validate_state_band.py", ["--pipeline", "$ID"], "ROOT"),
    "stamp_table":              ("signals/stamp_table.py", ["--pipeline", "$ID"], "ROOT"),
    "cut_table":                ("guards/validate_cut_table.py", ["--pipeline", "$ID"], "ROOT"),
    "x_topics":                 ("distribution/x/topics.py", ["propose"], "ROOT"),
    "story_pool":               ("distribution/stories.py", ["build"], "ROOT"),
    "card_cuts":                ("guards/validate_card_cuts.py", ["--pipeline", "$ID", "--strict"], "ROOT"),
    "card_prose":               ("guards/validate_card_prose.py", ["--pipeline", "$ID", "--strict"], "ROOT"),
    "architecture_discover":    ("architecture/discover.py", ["--quiet"], "ROOT"),
    "architecture_render":      ("architecture/render.py", [], "ROOT"),
    "reconcile":                ("architecture/reconcile.py", ["--strict"], "ROOT"),
    "validate_concordance":     ("cross/validate_concordance.py", [], "ROOT"),
    "dependents_fresh":         ("guards/check_signal_freshness.py", ["--dependents-of", "$ID"], "ROOT"),
}

def discover_pipeline_ids() -> tuple[str, ...]:
    """Every pipeline that declares a manifest, in declared order.

    This was a literal — `("sibc", "atm_pos")` — sitting four lines under a docstring that
    says nothing here inspects a pipeline id. It was also the smaller half of the problem:
    the same pair is spelled out in argparse `choices`, sidecar dict comprehensions and
    guard loops across the codebase, so adding a source meant finding all of them. A
    pipeline already declares itself by having a `pipeline.json`; that is the fact, and this
    reads it.

    Order is DECLARED (`order` in the manifest), not alphabetical. It decides the sequence
    `check_derived_fresh` replays stages in, and both pipelines write the shared
    `opportunities_feed.json` — so sorting by name would quietly reorder who writes last.
    A pipeline with no `order` sorts after the declared ones, by name.
    """
    ids = []
    for d in (ANALYSIS / "pipelines").iterdir():
        if (d / "pipeline.json").is_file():
            try:
                order = json.loads((d / "pipeline.json").read_text()).get("order")
            except (json.JSONDecodeError, OSError):
                order = None
            ids.append((order if order is not None else float("inf"), d.name))
    return tuple(name for _, name in sorted(ids))


#: Computed at import, because callers use it as a parametrize argument and a loop bound.
PIPELINE_IDS = discover_pipeline_ids()


def pipelines_with_stage(stage_id: str) -> tuple[str, ...]:
    """Every pipeline whose gate declares `stage_id`, in pipeline order.

    The population a guard or a test should walk is usually not "all pipelines" — it is
    "all pipelines that produce this artifact", and the manifest already says which those
    are. Walking PIPELINE_IDS instead demands a sidecar from a source that legitimately
    never makes one; hardcoding the pair silently stops covering the next source. Both are
    the same defect, and it is the one this project keeps paying for: a check's population
    is a design decision, and nothing measures it.
    """
    out = []
    for pid in PIPELINE_IDS:
        try:
            gate = load(pid).get("gate", [])
        except (json.JSONDecodeError, OSError):
            continue
        if any(s.get("id") == stage_id for s in gate):
            out.append(pid)
    return tuple(out)


def load(pipeline: str) -> dict:
    """The manifest for one pipeline."""
    return json.loads((ANALYSIS / "pipelines" / pipeline / "pipeline.json").read_text())


# ── What a pipeline IS, and the populations that follow from it ────────────────
# Until MoSPI every pipeline was the same kind of thing: a source that computes signals, has a
# system model and ships a page. So "every pipeline" and "every pipeline that stores signals"
# were the same set, and a dozen loops used the first to mean the second. A reference pipeline
# (MoSPI: saved releases, a CSV and a gate, and nothing else) makes the two differ, and every
# one of those loops would either break on it or silently check nothing for it.
#
# The fix is not an `if kind == "reference"` in each loop. A loop names the CAPABILITY it
# needs, and the population is read off the manifests that declare that capability. `kind`
# is the declaration of intent, and a test holds the declared kind and the declared
# capabilities to each other, so neither can drift.

#: Every manifest declares one. `primary`: computes signals, has a system model, ships a page.
#: `reference`: data other pipelines measure against; no signals, model or page of its own.
KINDS = ("primary", "reference")


def kind(pipeline: str) -> str:
    """The declared kind. Missing or unknown raises: a guess here picks a loop's population."""
    k = load(pipeline).get("kind")
    if k not in KINDS:
        raise KeyError(f"{pipeline}: manifest declares kind={k!r}; expected one of {KINDS}")
    return k


def signal_pipelines() -> tuple[str, ...]:
    """Pipelines that store signals: those declaring a `compute_module`, in pipeline order."""
    return tuple(p for p in PIPELINE_IDS if load(p).get("compute_module"))


def reference_pipelines() -> tuple[str, ...]:
    """Pipelines other pipelines measure against: kind `reference`, read through their
    consolidated CSV (MoSPI, RBI rates), in pipeline order."""
    return tuple(p for p in PIPELINE_IDS if kind(p) == "reference")


def model_pipelines() -> tuple[str, ...]:
    """Pipelines with a system model: those declaring `paths.system_model`, in pipeline order."""
    return tuple(p for p in PIPELINE_IDS if "system_model" in load(p).get("paths", {}))


#: Which rule judges this pipeline's forces (SYSTEM_MODEL_SPEC §16 Step 3). `v3.0`: a force is
#: active when any evidence signal moves, its edges judged against zero. `v3.1`: judged against
#: a baseline, with timing (core/force_check). Switched per pipeline because a pipeline whose
#: lines have no baseline reading yet (payments: no YoY on its group totals) would turn every
#: force dormant rather than judged.
FORCE_CHECKS = ("v3.0", "v3.1")


def force_check(pipeline: str) -> str:
    """The declared force rule; `v3.0` when undeclared. An unknown value raises."""
    v = load(pipeline).get("force_check", "v3.0")
    if v not in FORCE_CHECKS:
        raise KeyError(f"{pipeline}: manifest declares force_check={v!r}; expected one of {FORCE_CHECKS}")
    return v


def depends_on(pipeline: str) -> tuple[str, ...]:
    """The reference pipelines whose CSV this pipeline's signals read (signals/README §1f)."""
    return tuple(load(pipeline).get("depends_on", []))


def dependents(reference: str) -> tuple[str, ...]:
    """Every pipeline that declares `depends_on: [reference]`, in pipeline order.

    Read off the dependents' manifests, never listed on the reference's: the edge is declared
    once, by the pipeline that reads the data, so adding NBFC ↔ NAS touches NBFC's file only.
    """
    return tuple(p for p in PIPELINE_IDS if reference in depends_on(p))


def subst(args, vars_):
    """Replace every $VAR in an argument list. Manifests are data, so they carry
    placeholders rather than resolved paths."""
    out = []
    for a in args:
        for k, v in vars_.items():
            a = a.replace(k, str(v))
        out.append(a)
    return out


def resolve(stage, manifest, vars_, flags=None):
    """Return (cmd_list, cwd) for a script-backed stage, or (None, None) for a builtin.

    A stage may carry mode-variant args: `args_merged` is used in merged mode (when present),
    else `args`. This lets one manifest entry serve both the merged and per-period gates
    (e.g. SIBC sections: merged validates sections_merged.json --merged; per-period validates
    {period}/sections.json) without the gate inspecting the pipeline id.
    """
    flags = flags or {}
    raw_args = stage["args_merged"] if (flags.get("merged") and "args_merged" in stage) \
        else stage.get("args", [])
    extra = subst(raw_args, vars_)
    if "core" in stage:
        script, dargs, cwdname = CORE_MAP[stage["core"]]
        cwd = ANALYSIS if cwdname == "ANALYSIS" else ROOT
        return [sys.executable, str(ANALYSIS / script)] + subst(dargs, vars_) + extra, cwd
    if "pipeline" in stage:
        script = manifest["modules"][stage["pipeline"]]
        return [sys.executable, str(ANALYSIS / script)] + extra, ROOT
    return None, None  # builtin


def path(pipeline: str, key: str) -> Path:
    """A declared path for a pipeline, absolute.

    The manifest has always carried these — `consolidated_csv`, `timeline`, `system_model` — and
    almost nobody read them. Six live modules hardcoded the consolidated CSV instead, which meant
    the declaration was decorative and moving the file was a six-file edit. Read it from here and
    the manifest becomes the single place a path is decided.
    """
    return ROOT / load(pipeline)["paths"][key]


def consolidated_csv(pipeline: str) -> Path:
    """The pipeline's consolidated CSV — the source every Layer-1 signal is computed from."""
    return path(pipeline, "consolidated_csv")


def regenerating_stages(manifest) -> list[dict]:
    """The stages that rewrite committed artifacts — those declaring `derived`.

    Manifest order is preserved because it is dependency order: a skeleton precedes the
    state computed from it, which precedes the opportunities derived from that.
    """
    return [s for s in manifest["gate"] if s.get("derived")]


def derived_globs(pipeline: str | None = None) -> list[str]:
    """Every committed artifact declared by a stage, across all pipelines (or one).

    Repo-relative globs, de-duplicated with order preserved — the cross-source artifacts
    are declared by both pipelines because both regenerate them.
    """
    seen: dict[str, None] = {}
    for pid in ([pipeline] if pipeline else PIPELINE_IDS):
        for stage in regenerating_stages(load(pid)):
            for g in stage["derived"]:
                seen.setdefault(g, None)
    return list(seen)
