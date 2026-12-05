---
name: s4-source
description: S4 sourcing loop — generate hypotheses for what the causal model does not explain, triage them, source the worthwhile ones through the user's logged-in Chrome, and promote only verified forces. Use during /model-pass or when the user asks to work the S4 worklist.
disable-model-invocation: true
---

# S4: propose → triage → source → promote

**Done when:** every proposal in `analysis/s4_proposals/{period}.json` is either promoted into
the model, triaged with a verdict, or has an `attempts[]` record saying what was searched. After
that, `python3 analysis/guards/audit_force_sources.py` reports **NOT ON PAGE = 0**. S4 converts at
roughly 1 in 40, and most proposals are meant to die. The queue must shrink by **decision**, never
by omission.

## 1. Generate: ⏸ PAID

```bash
python3 analysis/core/run_inference.py            # detection + LLM proposals, all pipelines
python3 analysis/core/run_inference.py --no-llm   # detection only (free)
```
Proposal generation is a paid call: ⏸ give the user its estimate and wait for a yes, then run
with `ICL_LLM_OK=1` prefixed. `--verify-api` (the API source hunt) is also paid and is opt-in
because most allowlisted hosts block crawlers.

## 2. Triage what does not need a browser

```bash
python3 analysis/core/run_inference.py --worklist analysis/s4_proposals/{period}.json
python3 analysis/core/run_inference.py --triage FILE --index N --as {duplicate|expired|not_a_force|unsourceable} --note "why"
```
A `duplicate` must name the force it duplicates. `expired`: the instrument's effective date puts
it outside the window. `not_a_force`: a statistic, or our own series. Triage never promotes.

## 3. Source, one proposal at a time (the user's ritual)

For each surviving proposal, state these before searching:
1. **What must be true in the world** for this to explain the movement, including the effective
   date that would put it in force for the window.
2. **Ranked sources**: official first (rbi.org.in, pib.gov.in, then the rest of the T1 tier in
   `analysis/distribution/bank_sourcing.py` `ALLOWLIST`), then reports (T2), then press (T3).
3. **Search phrases, broad first.** Over-constrained queries return nothing; headline-shaped
   queries worked where `site:` queries failed.
4. Search and filter in the **user's logged-in Chrome** (the primary channel). Search by **what
   changed in the window**, not by the proposal's named target: one RBI document (PSL Directions
   2025) settled three forces that were each named something else.
5. ⏸ **The user decides.** Present the verbatim excerpt, URL, effective date and what it attaches to.

## 3b. Evidence from RBI's ECB borrower lists (free; added 2026-11-13)

A firm that borrows abroad instead of from its bank shows up as a fall in its SIBC line. RBI lists
every ECB registration each month, by borrower, NIC sector and purpose. Not a driver (no better
than chance as a timing series, `analysis/sources/README.md` "ECB borrower lists"), but a deal that
**refinances rupee loans** in a falling line's sector is an official, verbatim candidate cause.

```bash
python3 analysis/core/ecb_evidence.py discover            # months RBI lists vs saved; prints what to download
# ⏸ download the listed XLSX in the editor's Chrome (rbidocs drops scripts; ask first), then:
python3 analysis/core/ecb_evidence.py save --xlsx ~/Downloads/ECB*.XLSX
python3 analysis/core/ecb_evidence.py evidence --pipeline sibc --period {period}
```
A row worth using becomes a proposal (`proposed_by: ecb_evidence`) and is recorded like any other
(step 4), with the XLSX URL and the sheet's text as `--page-file`. A new sector label stops `save`:
add an alias in `analysis/sources/ecb/nic2008_divisions.json` after checking it. ⏸ The user decides.

## 4. Record: the same gate whichever way the text was obtained

```bash
python3 analysis/core/run_inference.py --resolve FILE --index N --url URL \
  --excerpt "verbatim text" --page-file {saved page text} --in-force
```
`--in-force` is required to promote. The excerpt must literally appear on the page
(`bank_sourcing.excerpt_on_page`), from an allowlisted host. Then add the force to the model
(`/model-pass`) and re-run `validate_system_model.py`.

## Recording what is not a verdict (added 2026-10-03)

- **Sourced but not promoted:** `--resolve` WITHOUT `--in-force` keeps the excerpt work as
  `excerpt_verified_temporal_unchecked` (the CLI then prints "✗ not recorded": it means *not
  promoted*). Use it for a real, official cause that predates the window (DECISIONS: held until the
  lag rule). Add the reasoning as `editor_note` on that attempt.
- **Deferred / searched-not-found:** there is no CLI for these; append an `attempts[]` entry with
  `verdict: "deferred"` or `"not_found"`, `retryable: true` and a note saying why and what was
  searched. Never a triage verdict: triage takes a proposal off the queue for good.
- **Check `from_pipeline` first.** S4 proposes for every pipeline from its latest data, including
  one whose current ingest is still pending (NBFC on 2026-10-03); those wait for that ingest.
- **RBI pages are machine-readable; PIB release bodies load in a frame.** Fetch
  `PressReleseDetailm.aspx?PRID=…` for the text; the main PIB page's text is the menu.

## Traps (each cost a day)

- **Read the line's level before searching** (2026-12-05). A YoY move is often a seasonal step in last
  year's base, not a new cause: Food Credit "−50.7 pp" had RISEN 28% to a record (last October's kharif
  step was bigger), and five payments e-commerce moves were the festive peak moving Sep → Oct (Sep+Oct
  together grew at the underlying pace). Print 14 months of levels and the same months a year earlier;
  a seasonal or calendar move is triaged `not_a_force`, saving the Chrome search.
- **Check the date of every press hit.** "₹5,500 crore SBA for fertiliser" ranked as news in Dec 2026 and
  was a 2013 story republished.
- **A search for one proposal can find the real cause of its line** under another instrument (the GST cut
  on vehicles, found while sourcing an EV-scheme proposal). Promote it as its own force and say so in the
  proposal's triage note.
- **Chrome's PDF viewer has no text**: fetch the same URL with `core.source_fetch.fetch_text` and save it as
  the `--page-file`.

- **Check the checker.** `core.source_fetch.fetch_text` returns a **tuple** `(text, verdict)`;
  `len()` on it reported every host as "blocked". Before believing any probe, run one known-good
  URL (a Wikipedia page) and one known-bad one through it.
- An **outage is not a finding.** A credit/API error must be `check_error` (retryable), never
  `no_url`; 93 of 103 attempts once looked like "found nothing".
- **Blocked is real for some hosts** (NPCI, Business Standard): source those through Chrome.
  PIB and RBI article pages are machine-readable.
- An allowlist widening does not create evidence. A host on the list still needs a page that
  carries the quote, dated inside the window.
