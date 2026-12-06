# PLAN: the one living plan

> Rewritten in place, never appended. Finished items are **deleted** (git keeps them). Hard cap
> 120 lines, enforced by `reconcile.py`. Standing rules live in `DECISIONS.md`; how to run a
> workflow lives in its skill (`.claude/skills/`). Last rewritten 2026-12-06.

## Now: make the credit system explainable (user, 2026-10-11)

The aim: explain why each line moves through the system's own drivers, so what remains is honestly
"not explained by them". Method: the explainability loop (SYSTEM_MODEL_SPEC v3.2 §16 Step 6c, built
2026-10-11/12): coverage count (6a, incl. base effect) → driver register (`rbi_sibc/driver_hypotheses.json`)
→ completeness grid (`rbi_sibc/explainability_grid.md`, `core/explainability.py report`) → generic
driver test, each line's delay found on earlier months and confirmed on later ones (`... test`).
**Target: every column of the grid complete** (user). Two shares, both printed by `coverage.py --history`
(11-12): SIBC **accounted for 43.1%** of 299 moves (arithmetic included), **explained by causes 24.8%** of 226.
- **History is the binding constraint:** 25 usable monthly changes; the first driver run read 46 of 47
  `too_short` (one lead: petroleum credit vs fuel prices, delay 3, opposite sign, 13 months).
- Steps 4 (admission: a `driver` explanation in 6a, `prices_activity` handed over) and 5 (cycles on
  new data) wait until something is supported. **Review later (user): vehicles and durables input prices.**
- **Four phases (user, 11-20):** 1 fix the model's arrows ✅ 11-22 (11 of 12 line arrows fit their sign; card
  concentration retired; re-test of all 22 relationships on Sep data: **nothing admitted**, card spend → card
  outstanding fell to r 0.36, p 0.135). **2 next: test what data we hold**: the driver test on every `○` grid cell,
  and pooled verdicts in the grid (pooled test built 11-10, §16 Step 6d: all 6 SIBC families too_short). 3 new data
  for the biggest gaps: rules & dates (144 moves), demand (143), other finance (ECB, item 1). 4 the plain write-up.
- **Each bank's credit (user, 11-14): `rbi_bankwise`**, spec v0.2 reviewed and decided (`analysis/BANKWISE_SPEC.md`).
  Phases 4–5 built 11-17; the five view gaps (§8b) and the first FOUNDATION pass (6 sourced forces) built 11-20.
  **Next:** a series break for the two bank groups at IDBI's move (Jan 2019: group growth to Dec 2019 still carries it);
  source the four unsourced mergers as forces. Payments onto the roster: separate (user).
- **Buyer first** (STRATEGY v3.1 §5): log who engages with X/LinkedIn, ask the 3 questions; a source is
  chosen by a buyer conversation and by the grid column it completes.

## Next, in order

1. **Price of credit: built 10-26** (`analysis/signals/README.md` §"RBI lending and deposit rates"; pipeline
   `rbi_rates`, reference). Grid column 0 → 68/83; 9 supported (placebo 4% vs 13%); 7 admitted 10-26 and credited by
   the coverage count (`driver`): shares unchanged (price explains small pushes, not the big moves).
   RBI's Sep file due ~31 Oct (`rbi_rates/fetch.py --xlsx`, then its gate). Other finance probed 10-26
   (`analysis/sources/README.md`): only ECB registrations (Bulletin 38) are by sector, monthly from 2019 in two
   overlapping formats. **Next: the user exports ECB (+ CP) from DBIE, then spec, reviewers, build; then a
   pause: a plain-language write-up of what the model says about the credit system (user, 10-26).** After that
   the rest of input prices and a quarterly test for NAS (7 lines).
2. **Releases due (November data; October done 12-05):** SIBC ~end Dec, payments and NBFC ~early Jan
   (`/ingest-period`, `/model-pass`, `/s4-source`). MoSPI: CPI Nov ~12 Dec, WPI Nov by 19 Dec (CPI from the PDF in
   MoSPI's product feed; automating that fetch is a small next step). RBI ECB list for Oct ~mid Dec: re-check
   S4 #2 (petrochemicals; OPaL prepaid bank debt 20 Nov) and #6 (power) in `s4_proposals/2026-11-30.json`.
3. **X revamp (DISTRIBUTION_SPEC §18, user 12-06):** you start each run (`/x-replies`) and approve each reply.
   Engine and skill built, 98 topics approved. **Next:** the first `/x-replies` run, then `/x-posts` to 3 a week.
   **LinkedIn (§19, 12-06):** weekly insight post, Tue 08:30; story pool built (`stories.py`); next the check, `/li-post`, `/li-engage`.
4. **NBFC after its first FOUNDATION (12-05, GST-cut force):** gold rules (#17, RBI 12859) held, mixed
   direction; S4 widened to market sources for the residual. Force check stays off (its window check would read
   the GST force faded). Card concentration returns with a stored top-5 issuer share.
5. **NBFC post-ingest count** (NBFC plan §6): how many files did pipeline #3 touch that were not its
   own? Record it in `ARCHITECTURE.md` §"Adding a pipeline"; it decides the generic card path fork.
6. **MoSPI open decisions (user):** textiles vs apparel (SIBC 2.4 ↔ nic:13 or 13+14); WPI weights for the
   6 combined deflators (eaindustry.nic.in); petroleum deflated by WPI mineral oils (§24.2). Candidate
   gate: the IIP weights rebuild (0.046 pt) as a standing 1d check.
7. **Sources, order by buyer and grid** (catalogue: `analysis/sources/README.md`): Lending & Deposit Rates
   (probed 10-10, paused; fills "price of credit", 83 lines), DBIE flow of resources/CP/ECB ("other
   finance", 52), per-bank quarterly (buyer-led), arc 3 regulatory watch (`archive/docs/PLAN_2026-09-09.md`;
   re-run the allowlist census first), BSR-1 (three measures per entity; occupation ≠ SIBC sectors).

## Open decisions and known debts (not scheduled)

- **Spend per card and average ticket, by bank (user, 11-06):** add both as stored signals (card value ÷ cards in force; value ÷
  swipes), computed in the engine for every period and bank, so the private bank scorecard (DISTRIBUTION_SPEC §17) and others can
  quote them. Until then they stay out: a derived number no gate grounds. Needs a spec, a measured gate, a re-append of every period.
- **Seasonal moves read unexplained in 6a** (12-05): Food Credit's kharif step and the Sep → Oct festive shift
  were triaged by hand; a calendar reason in coverage is a gate change, measure first.
- **Bank-group lines carry no `lender` tag**, so the two PSB channels reach no line (fc595d9). **Fertiliser force**
  rests on CareEdge (report tier): upgrade to an official source; it predicts a fall at the FY27 year-end.
- **Gate order:** pytest (T) runs before 5.9a re-stamps planes, so the first SIBC gate after new narration fails
  `test_planes` and a re-run passes. Run T after the stamps.
- **Agentic layer:** `add-signal-family` and `measure-gate` skills ⬜, each written while doing its real task
  (the story-readings and driver-test builds of 10-10/12 were candidates; not yet written).
- **The merger gap is unexplained on screen** (10-10): growth cells absent for `merger_break` (Jan–Jun 2024)
  draw blank with no reason; "Every reading" skips them. A `/dashboard-change`.
- **12 S4 proposals unsearched** (`analysis/s4_proposals/2026-09-30.json`); 20 more from 2026-08-31.
- **Stage 5.7 checks the declared cut, not the drawn series** (found 2026-10-05). Payments cards
  naming a bank category were drawn over the top-5 banks, so the chart showed only Total, and 5.7
  was green. Fixed in the renderer (`AtmReadMode.tsx` picks by_type / individual from the highlight);
  the gate still cannot see it. Bank-named cards draw `individual`, so a bank outside the top 5 is safe.
  A guard needs a rendered-series check (measure first, per DECISIONS).
- **Share bar charts flatten real moves**: small shares (Small Finance Banks +0.97 pp at 2.0%) read
  as a sliver, and a 0–80% axis makes Large 71 → 66.5 look flat; at 375px the bars are 2px because
  the Y axis takes 96px of 255. A line of the share itself would show the move. Presentation; §22.3.
- **SIBC sub-cut totals** (found 2026-10-08): 7 sub-industry tables (Basic Metal, Chemicals,
  Engineering, Food Processing, NBFCs, Textiles, Trade) draw "—" for the total's growth while the
  band quotes it from the parent table's ROW. `table_rows` reads a parent rate only as a whole-cut
  aggregate; teach it a (signal, entity) parent, then delete `KNOWN_TOTAL_GAPS` in test_cut_table.
- **"Hover a — for why it is empty"** (`core/real_cells.footnote()`) is redundant under "Notes on this table"; remove at the next rebuild.
- **Heading hints don't work on touch** (hover/keyboard focus only); tapping a heading sorts.
- **Table-cell tolerance:** the six original columns are checked with the prose tolerance (±0.5%),
  which let 6/57 moved 1f cells pass before 1f went exact. Same fix for them, measured first.
- **Card/band dedup, option B**: every card records entity/metric ids in the band's vocabulary,
  so arbitration is a set intersection. Do it when entity naming is touched anyway. Option A (a
  test pinning which cards are superseded) is the cheap stopgap.
- **PSL `weight` / `weight_now`** divide by the sum of non-additive parts. Changing it rewrites
  PSL's Layer 2 mix state, so it needs a decision, not a side effect.
- **Generic card path vs table-as-the-L1-surface** (ARCHITECTURE item 3): decide from the count in Next #2.
- **NBFC phases 7–8** (cross-source concepts, links, construct, channel UI) are deferred by the
  user until L1 is reviewed (NBFC plan D5).
- **27 hand-written SIBC annotations** in `rbi_sibc.ts` (unchanged since 2026-06-12) render nowhere
  since Explore went charts-only (user, 2026-10-05); IDs stay. The March FOUNDATION decides:
  rewrite them for Read, or leave them retired.
- **Subject-plane cards** (50 SIBC, 26 payments) are generated and narrated (paid) though nothing shows them; stop? Open.
- **Prompt v1.13 fix list** (paid; bundle with the next evaluate run): 3 eval-authored 5.8 warnings
  (`through FY26`, `watch for`, `on track to`).
- **SIBC still ships its raw CSV** for client parsing (payments ships a compact series); move it before relocating CSVs.
- **ai_pm_register** lacks arcs 1–2 and NBFC; their commit messages' injection numbers are loggable (topic #1).

## Parked (a trigger, not a date)

- **Distribution**: LinkedIn company page for India Credit Lens (publisher only; personal profile stays
  the voice); decide after checking the employer's social media policy. Substack paused.
- **PDF extraction** as a general capability: 11 of 21 remaining RBI sources are PDF-only. Start
  it when a PDF source is next in line, not before.
- **Future data bets**: longer history → forecasting; bank results → per-bank analytics.
- **Research bets** (from the retired RESEARCH_BACKLOG): open-source a financial-analysis eval set
  built from our deterministic ground truth; LLM reasoning over the causal graph, not only signals.
- Strategy, revenue and the content ladder: `STRATEGY_PLANNER.md`.
