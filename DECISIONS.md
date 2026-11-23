# DECISIONS: standing rules made during the work

> One entry per decision, with its reason and the event that would reopen it. When a revisit
> trigger fires, decide again and **edit or delete the entry**; do not add a second one. Hard cap
> 150 lines, enforced by `reconcile.py`. Non-negotiable project rules (API spend, git, ASCII-first,
> date normalisation) live in `CLAUDE.md`, not here. Harvested 2026-09-24 from ~50 session logs.

## Numbers and signals

- **An LLM never decides a number.** Compute is deterministic; the LLM narrates only, and every published number must trace to signals.db. *Revisit: never.*
- **Never publish a number no gate can ground.** Coherence and tilt are derived, so prose quotes their stored operands ("took 14.0% of the growth while holding 9.2%") instead. *Why:* invented 0.73 and 0.31 both passed Check 4f. *Revisit: if the value becomes a stored row.*
- **Coherence routes, never gates.** Momentum, acceleration and contribution always publish; coherence only picks the sentence (aligned ≥0.90 / contested / handover <0.50). *Why:* the lowest-coherence windows are the best stories. *Revisit: never.* (2026-08-19)
- **Registry stays Layer-1-computed-only.** Layer 2 lives on the system model and `mix_states`, never as registry entries. *Revisit: never.* (2026-06)
- **A share divides by the total it is actually a share of.** `weight_now` sits beside `weight`; the parent's published row and the sum of its parts differ (4.9% on main sectors). *Revisit: never.*
- **A share of a NET move can exceed 100%.** Check 2e asserts `|share| ≤ 100/coherence`, not ≤100. "₹137 of every ₹100" is a prose problem for the card layer, not a data error. (2026-09-12)
- **Pairing rule.** A share is never published without that entity's speed and acceleration, and a speed never without its size. *Why:* alone, each reads as its opposite.
- **Attribute, don't suppress.** A move dominated by one entity keeps the raw number and names the entity ("but it's ICICI Bank, not the market"); only a ratio corrupted by a dominated denominator is zeroed. (`signals/dominance.py`)
- **Absences stay visible.** Where a reading cannot exist, the row carries its declared reason; a row that vanishes reads as broken.
- **A remainder is not a sector.** RBI's "Others" residual is never headlined.
- **Cadence = how often the VALUE can change**, not how often the source publishes. Declared on every signal; Check 2e fails a missing one.
- **Windows are declared per signal** (`window: 12`), never defaulted in code, so a title's "12 months" grounds.
- **PSL has no share-of-parent**: its parts are non-additive, so no invented denominator. (The `weight`/`weight_now` question is open; see PLAN.)
- **A real-economy (1f) cell holds its own period's reading or a reason** (user, 2026-10-03): a period before MoSPI's base reaches reads `reference_history_gap`; a quarterly value is stored at quarter-ends only and shown labelled (·Q1), never repeated into months. *Why:* nothing carries forward, and absences stay visible. *Revisit:* if MoSPI back-casts its current base.
- **A real-credit number always names its deflator and that deflator's change** (user, 2026-10-04). *Why:* petroleum −17.1% real (Aug 2026) was a 38.5% fuel-price jump and reads as a collapse without it. *Revisit: never.*
- **SIBC has no pair signals**: one measure (outstanding) per entity, so there is nothing to pair. *Revisit: a source with a second measure per entity.*

## Guards and storage

- **The signal store is committed compressed** (user, 2026-10-19; signals/README "How the store is committed"): `signals.db.gz` (deterministic, ~11 MB) + `signals.db.sha256`; `signals.db` is the local working copy, packed by the pre-commit hook and unpacked by post-merge/checkout. The committed store is still what freshness verifies (2f refuses unless in sync); never rebuild it from CSV (it also caches paid narration). *Why:* past 80 MB at ~13 commits a month, Git LFS would store ~1 GB a month. *Revisit:* if the .gz passes ~50 MB.
- **Freshness is NOT input-fingerprinted.** Skipping on unchanged inputs would stop catching a hand-edited DB. Its population is `timeline.json`, never the DB it checks.
- **A check's population is a design decision.** Every new guard states what set it iterates and where that set comes from; a derived set beats a hand-written list.
- **Make the unknown case loud.** A failure must never return the same value as a legitimate null (outage vs "found nothing", refusal vs cache hit, empty ingest vs success).
- **No gate changes without a measured catch rate AND false-rejection rate**, by enumeration not sampling, with one known-good and one known-bad control through the harness first. *Why:* 4 probe bugs produced false findings in 3 days. Log it in `ai_pm_register.json`.
- **Sentences are rendered in Python and shipped as strings.** A browser that formats numbers is a publishing surface no validator can see.
- **Units are lakh/crore, converted deterministically** at eval write time, not by prompt.
- **Card/band dedup stays as-is, weakness known**: stable under recompute, not under rewording. Fix = option B in PLAN. (user, 2026-09-15)

## Sourcing and Layer 2

- **Layer 2 = signals mapped onto the model.** Real-world causes enter only as sourced forces (URL + verbatim excerpt verified on the page + effective date in force for the window); nothing is auto-promoted.
- **Every current-period ingest runs a model pass + S4 sourcing** (skills `model-pass`, `s4-source`). An honest null is recorded, never fabricated.
- **Chrome is the primary sourcing channel**; the API source hunt is opt-in. *Why:* many allowlisted hosts block crawlers. PIB and RBI are open; NPCI is genuinely blocked.
- **A hypothesis with no source beats one with a decorative citation.** An excerpt that restates our own series is the effect, not a cause.
- **Allowlist tiers:** nabard.org T1 (statutory); sidbi.in T2 (research, never a rung-1 official source).
- **A cause that predates the window is sourced, not promoted** (user, 2026-10-03). S4's temporal rule cannot see a lagged or slow-building cause, so such a proposal gets its official excerpt recorded (`--resolve` without `--in-force`) and waits. *Why:* Aug 2026's two clean sources (ATM fees, TReDS) fit the movement only through a lag. *Revisit:* forces now carry delay/fade fields (v3.1), but S4's `--in-force` still checks the window only; decide again with the S4 redesign.
- **A force is judged against its group, inside its window** (user, 2026-10-08; SYSTEM_MODEL_SPEC §16 Step 3). Delay and fade come from a rule per kind of force (`timing_rule`), not per force. A standing force explains a steady gap, never a sudden move. Switched per pipeline in its manifest (`force_check`). *Why:* the old check could not fail (237 of 325 SIBC force-readings "active"; the Nov 2023 risk weights read `reversed` on cards growing 3.6% vs 16.9%). Payments switched on 2026-10-10 once its group totals carried a YoY signal; its card-lifecycle force reads contradicted only because "cards in force" is ~90% debit (accepted misfit, fixed in the next model pass). *Revisit:* when a force's claim is a step change, not a steady gap.
- **A move is a change > 3× the line's typical month-to-month change, one data month apart** (2026-10-08, Step 6a). *Why:* at 1× half of all readings "move" by construction (47% SIBC); across a hole in the history (Aug–Nov 2025) one reading showed 32 false moves. Re-measured after each backfill: 10% (2026-10-10, Jan 2023 →), 8.5% (2026-10-19, Jan 2022 →), 8.1% (2026-10-20, Oct 2021 →: 286 of 3,527), unchanged. *Revisit:* after the next backfill.
- **Relationships between parts are proposed with a reason, then admitted by a test, never discovered** (2026-10-08, Step 6b). Reason and sign are declared first; a driver's delay is **found on one window of months and confirmed on every month outside it**, earlier or later; the window and delay are frozen at first discovery and re-confirmed as months arrive or history is backfilled (user, 2026-10-12, widened 2026-10-25 so backfilled months count: construction is not consumer durables; searching every delay on all data finds coincidences, as paper r 0.81 → 0.17 showed; Chemicals ← output read r 0.66 on 11 months and 0.29 on 19); a change comparing any month of Mar–Dec 2020 is left out (user, 2026-10-21); the shared tide (root growth) is removed; several declared together share one bar (Bonferroni); nulls are recorded. *Why:* 86 cross-group SIBC pairs co-move at |r| > 0.6 and a shuffled control gives 48; HFC vs housing looked linked (p 0.03) only through the bank-credit tide (p 0.43 once removed). *Revisit:* with ≥ 60 monthly changes, discovery may be reconsidered.
- **An authored arrow is a hypothesis until its test admits it** (user, 2026-10-10). Arrow states, loops, coverage and line-driven opportunities read the arrow's latest relationship test; untested reads dormant. A line with no group to compare with makes its opportunity `unassessable`, never `closed`. *Why:* the 12 arrows already in the models were judged against zero and all 12 failed their test; payments' card-penetration loop read active on that basis. *Revisit:* never.
- **The explainability target is completeness, not a share** (user, 2026-10-11; SYSTEM_MODEL_SPEC §16 Step 6c). Every kind of reason (10, closed taxonomy) is tested for every line it applies to; "does not apply" needs a reason and the user's approval. A source's verdict is the grid column it completes; the change in explained share is recorded, never a bar. *Why:* a share depends on history length and luck; a tested null column is a finding. *Revisit:* never.
- **A comparison across a declared series break is absent with its reason** (user, 2026-10-10; signals/README "Series breaks"). The 2023 HDFC merger: on the 11 lines RBI marks, any reading whose window spans Jul 2023 is `merger_break`, never growth; unmarked lines read as published. *Why:* housing YoY to Jan 2024 read 36.9% published vs 16.6% ex-merger. *Revisit:* if RBI publishes a merger-adjusted series to splice.
- **A comparison across a restated basis is absent with its reason** (user, 2026-11-04; signals/README "Restated basis"). When RBI reprints a line on a new classification for only some months, a month-on-month comparison between bases is `restated_basis`; year-on-year on one basis stays, and equals RBI's printed rate. Which lines is a measured rule (every reprint the same way, each over 3× typical); which months comes from the CSV. *Why:* Transport Operators read −14.6% in a month from relabelling alone. *Revisit:* when RBI has reprinted every month of the window, or if it publishes a back-series.
- **A null relationship test with short history means "too weak to see", not "absent"** (2026-10-08). With 15 monthly changes only |r| ≥ 0.51 can pass (0.63 as one of four); 60 changes would show 0.25. At 23 (after the 2026-10-10 backfill) the bar is ~0.41 and all five tested links stay below it (|r| ≤ 0.31); at 33 (2026-10-25, Oct 2021 →) it is 0.34, and 23 driver cells read tested-no-link. *Revisit:* each time the usable history grows.
- **A proposal raised by a pipeline whose ingest is pending waits for that ingest** (user, 2026-10-03), recorded as a `deferred` attempt, so one verified force can attach to every pipeline it explains.
- **Triage never promotes.** A `duplicate` ruling must name the force it duplicates; ruled-out proposals are reported with counts, never silently dropped.

## Dashboard

- **Layer 1 surface = one table per dimension + the state band**, both derived; cards are the news layer. `DEEP_ENABLED = false` while L1 is being got right.
- **SIBC nests, payments filters** (an accepted inconsistency). Insights sit below the table; sorting is by clicking a column header; Explore never goes away. (user, 2026-09-13)
- **Read is the authoritative surface for insights; Explore is charts only** (user, 2026-10-05). *Why:* every card Read hides is a cell of its table, so Explore's cards were repeats, and the 27 hand-written annotations were stale since June. *Revisit:* if a card type appears whose content has no cell or band line.
- **NBFC v1 = table + band, no card generator.** *Revisit: ~12 releases* (D2). Cross-source UI waits until L1 is reviewed (D5).
- **Type and radius scale live in `web/lib/tokens.ts`**, and a test fails any literal outside it. Colours stay CSS custom properties.
- **One information hierarchy on every surface** (user, 2026-10-05): five `TEXT` levels, claim → evidence → reference, one chart frame, captions triaged (DASHBOARD_SPEC §22). *Why:* tiles, rail and row chart each picked their own and read as three products. *Revisit: never; extend §22 instead.*
- **Explore mode stays per-pipeline.** *Revisit: when several more pipelines exist.*

## Distribution

- **The user writes the words.** Claude drafts when asked (post text + a source row per number + traps + ASCII layout); the user rewrites it and decides what is posted. Every number is a stored dashboard value, a real-credit number names its deflator, and causes we have not sourced are framed as questions. Machine "so what" lines are observations, never advice or forecasts. (user, 2026-10-08, Aug 2026 carousels) *Revisit:* if the user stops rewriting drafts.
- **Scheduling on X is part of generating X posts** (user, 2026-11-22; skill `x-posts`). Once the user approves the final texts, Claude schedules each post in X's composer through the editor's Chrome (Schedule, never Post) and the batch is done only when `x/schedule.py check` finds the queue matches it. *Why:* a built folder the user must hand-schedule left gaps and a post on the wrong day (24 Nov's post sat on 22 Nov). *Revisit:* with the X API auto-post (§16.4 v2).
- **Substack is paused, not deleted**; the generators stay. *Revisit: after the user has read a few cycles.*
- **Reads are ranked by the machine and picked by the editor.** The same pattern applies to deep-read spines.
- **Reply desk retired.** X needs its own design.

## Sources and roadmap

- **Two purposes, two orders** (user, 2026-10-25): the platform is also the user's own way to understand the credit system, so sources that complete the model (the explainability grid's columns: price of credit, other finance, input prices) are pursued now, deterministic data first. Buyer conversations continue alongside and decide what is packaged and sold, not what is learned. *Why:* the 11 Oct rule (buyer first) left the model with empty columns the user needs to read the system. *Revisit:* when a buyer conversation names a need the grid order does not cover.
- **MoSPI is pulled by hand until two clean cycles, then scheduled.** *Why:* no provisional/final flag and revisions overwrite silently, so revision behaviour must be seen before it is automated. *Revisit: after two clean cycles.* (user, 2026-09-26)
- **A bank ranks by growth only off a base of ≥ 0.25% of the total a year earlier** (user, 2026-11-20; one rule for bank-wise and payments). Below it the growth still shows, marked small base, and sorts last; the rule selects, it is not a signal. *Why:* measured on every by-bank table, it removes every absurd leader (Bandhan cards +523,500%, Unity SFB card credit +3,047%) and still ranks 30–36 banks on the big tables; 1% leaves ~19 and drops real stories (Kotak agriculture +133%). *Revisit:* if a ranked leader is again a base effect.
- **Every bank carries its pace, as a generic signal family** (user, 2026-11-20): one per-bank acceleration method for bank-wise and payments, honouring merger breaks and the minimum base. *Why:* the pairing rule; bank tables showed share without pace. *Revisit: never.*
- **Each bank's credit, from official RBI records only** (user, 2026-11-14): the DBIE bank-wise quarterly table (2002 →, every SCB; sectors, retail split into housing/vehicle/card/education, ~60 infrastructure lines, NPAs, capital, margins) becomes pipeline `rbi_bankwise`, all eight sheets from Mar 2015 (user, 2026-11-15: was Mar 2002; SIBC history stops there too and older sector columns differ), surfaced inside the SIBC page (`analysis/BANKWISE_SPEC.md`). One bank roster for every pipeline (payments moves onto it); one minimum-base rule for growth rankings, shared with payments. Bank presentations and investor documents are separate work: unstructured, layouts change. *Revisit:* if a buyer needs depth below RBI's splits (then Pillar 3 first).
- **A compute module is a shape, not a pipeline**, and a pipeline declares itself in its manifest. A new SIBC-shaped source is a manifest entry.
- **Every data source is its own pipeline in the engine; only lending data gets a dashboard page** (user, 2026-10-10). Context data (MoSPI prices/output, and next RBI rates, bond/CP flows, FCI, CGA) is `kind: reference`: own fetch, gate and cadence, no page, cards or paid narration; it reaches the reader inside credit tables and as tested L2 connections. The price of credit (RBI lending/deposit rates) is decided when onboarded. *Why:* isolated failures and one mechanism at N sources; a raw context page competes with DBIE/eSankhyiki, where they are the official source and our edge is explaining credit. Structured context data feeds L2; S4 keeps the residual, searched in official and market sources. *Revisit:* if a reference source's own story becomes the reader's question.

## Working model

- **One living `PLAN.md`, no journal, no dated plans.** git log is the history. `PLAN.md`, `DECISIONS.md` and `CLAUDE.local.md` are capped. (user, 2026-09-24)
- **The agentic layer sits on the engine, never in it.** A skill runs engine commands and is done only when a named gate passes. Claude may start `measure-gate`, `dashboard-change` and `add-signal-family` on its own; ingest, spend, source and commit stay user-invoked. (user, 2026-09-24)
- **Solo on `main`, no branches or worktrees; never auto-push.**
- **Backdated periods are backfill-only** (no costly LLM authoring) unless the user asks otherwise.
