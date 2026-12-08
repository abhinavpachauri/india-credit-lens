# State-wise credit pipeline (`rbi_bsr1`): specification

> v0.2, 2026-12-08: user approved §9 ("ok with everything") and moved textiles into v1. Probe done
> in the editor's Chrome on DBIE (data.rbi.org.in). Skill: `/onboard-source`.

## 1. Why

No pipeline has a state dimension. On 2026-12-08 `/x-replies` ranked a Tamil Nadu textiles thread
and the only number we could quote was all-India textile credit. State stories recur on X and
LinkedIn (state budgets, MSME clusters, farm distress, a state's housing boom), and the user decided
to ingest state-wise credit. Decision Filter: yes to 1 and 2 (regional heads at banks and NBFCs plan
by state; nobody explains state credit monthly-to-quarterly), and a by-state view is a sellable cut.

## 2. What RBI publishes by state (probe, 2026-12-08)

All on **DBIE › Publications › Time-Series Publications**, served by the same SAP BusinessObjects
viewer as the bank-wise table (export from Chrome; DBIE cannot be scripted). rbi.org.in itself
returned "Unauthorised Access" to Chrome and HTTP 418 to curl the whole session, so DBIE is the
channel (this corrects `sources/README.md`, which said BSR-1 is not on DBIE).

| Source | Table | By state × | Measures | Unit | Freq · from | Coverage |
|---|---|---|---|---|---|---|
| **Quarterly BSR-1** | 1.3 | total | accounts, limit, amount (+ reporting offices) | ₹ crore | Q · Mar 2014 | SCBs ex-RRB |
| | 2.2 | population group (rural/semi-urban/urban/metro) | same, + small borrowal (≤ ₹2 lakh) | | Q · Mar 2014 | |
| | 2.3 | bank group (PSB, private, foreign, SFB) | same | | Q · Jun 2017 | |
| | **3.6** | **occupation, 24 lines** (below) | accounts, limit, amount | ₹ crore | Q · Mar 2014 | |
| | 3.6a | occupation, small borrowal accounts only | same | | Q · Mar 2014 | |
| | 3.8 | population group × bank group × occupation | same | | Q · Jun 2017 | |
| | **3.9** | **district × detailed occupation** (sector → sub-sector → detailed sector → activity) | amount only | ₹ thousand | Q · Mar 2014 | |
| | 1.10 | district × gender, individuals | | | Q · Mar 2014 (new Mar 2026) | |
| Quarterly spatial (BSR-7) | St. 3A, 3B, 4A | total credit, deposits by type; district | offices, deposits, credit | | Q · Mar 2023 (ex-RRB); older tables 2004–2017 and 2017–2022 incl. RRBs | coverage break |
| Annual BSR-1 | DBIE statistics | district × bank group × population group × occupation | | | A · 2010–2026 | incl. RRBs |
| Handbook of States | annual compilation | | | | A | a reprint of the above |

**Table 3.6's 24 lines** (read for Chhattisgarh and Madhya Pradesh, Sep 2026): I Agriculture (Direct,
Indirect); II Industry (Mining & quarrying, Manufacturing & processing, Electricity gas & water,
Construction); III Transport operators; IV Professional & other services; V Personal loans (Housing,
Consumer durables, Vehicles, Education, Credit cards, Other personal); VI Trade (Wholesale, Retail);
VII Finance; VIII All others; Total credit. Rows carry Region (Central, …) and State.

**Table 3.9** is what the Tamil Nadu case needed: under II Industry its sub-sectors follow SIBC's
industry list ("4. Textiles → (a) Cotton Textiles → Preparation and spinning of cotton fibre",
"14. Engineering", "15. Vehicles…", "18. Construction"), per district. Summed to states, it gives
**state × SIBC-like industry group**. It is large: ~750 districts × ~150 activities × 51 quarters, and
its prompts take one quarter and one major head at a time.

## 3. What BSR-1 is (RBI's Notes on Tables, read 2026-12-08)

- Census of every SCB office except RRBs; each loan account reports occupation, organisation, type,
  rate, limit and outstanding. Gross bank credit, NPAs included, written-off and securitised loans
  excluded. RBI: totals are "a fairly close estimate", may differ from other sources.
- **State = place of sanction** (the branch that sanctioned or disbursed), not where the money is
  used. A Mumbai branch lending to a Gujarat plant books it in Maharashtra. Metros' shares are
  overstated for corporate credit; personal loans and agriculture sit close to the borrower.
- Breaks RBI itself names: bank groups regrouped from Jun 2017 (SBI associates + nationalised →
  PSBs; SFBs added); IDBI → private from Jan 2019 (same break as bank-wise); Lakshmi Vilas → DBS
  (Nov 2020); Coastal Local Area Bank in private from Sep 2026; population groups on Census 2001 to
  Jun 2016, Census 2011 from Sep 2016; interest-rate bands changed Mar 2021.
- Breaks RBI does not name, which the state roster must carry: Telangana (formed Jun 2014: Mar 2014
  is undivided Andhra Pradesh), J&K / Ladakh (Oct 2019), Dadra & Nagar Haveli + Daman & Diu merged
  (Jan 2020). Each is a declared series break (DECISIONS "comparison across a declared series break").
- "–" means nil or negligible; blank cells appear in 3.9 (read as absent, reason to be classified).

## 4. Cadence, lag, saving and revisions

- Value cadence: **quarterly** (a stock at quarter-end).
- Lag: Sep 2026 was on DBIE by 8 Dec 2026 ("What's New"), ≤ 69 days. Ceiling proposed 120 days
  until two clean cycles are measured.
- Saving: one release per quarter, as `rbi_bankwise` does (`releases/{quarter}/{saved}.json.gz`);
  every export re-reads the last 8 saved quarters and a changed value is refused unless accepted.
  Revision behaviour is unknown until the first two cycles.

## 5. Proposed scope

**v1 (the build):** Tables **3.6** (state × 24 lines) and **2.3** (state × bank group), Mar 2014 →
Sep 2026, 51 quarters. ~36 states × 24 lines × 3 measures ≈ 130k values; one export each with
"Time Month: All values". Amount is the stored measure; accounts and limit are kept in the release.

**v1, second step (user, 2026-12-08):** Table 3.9 summed to **state × industry sub-sector** (textiles, engineering,
chemicals…), Industry head only. This is what answers "Tamil Nadu textiles", but it needs ~51
quarter-by-quarter exports and a sub-sector concordance to SIBC (`ontology/concordance/sibc__rbi_bsr1.json`).

Not now: BSR-7 deposits and credit-deposit ratio (its own pipeline later; current format only from
Mar 2023), district pages, gender table.

## 6. The gate

Same stages as `rbi_bankwise`: consolidate from saved releases; integrity (one unit, no gaps, unique
keys, every state × line present); calendar (newest quarter due); plus two free ground truths, since
BSR-1 prints no growth rates:
- **Additivity:** each state's 24 lines sum to its printed Total; sub-lines sum to their head (±
  rounding, Note 11); the states sum to the all-India total of Table 1.3/1.4.
- **Cross-table:** Table 3.6 state totals equal Table 1.3 and Table 2.3's bank groups sum to them.
Measured by injection before trusting (one value shifted in every state).

Not a check: BSR-1 all-India vs SIBC. Different surveys (SIBC is ~41 banks' monthly return); the gap
is printed as context, never gated.

## 7. Signals and where it shows

- Kind: **primary** (lending data), surfaced **inside the SIBC page** like bank-wise, no page of its
  own in v1 (DECISIONS: only lending data gets a page; one SIBC page with dimensions).
- Signals per (state, line): YoY growth of amount (4 quarters back), share of the line's all-India
  total, pace (acceleration), with the pairing rule. Ranking uses the minimum-base rule (≥ 0.25% of the
  all-India line a year earlier; DECISIONS). Series breaks above are `series_break` absences.
- Distribution: a state reply can then quote "Tamil Nadu's bank credit to industry, Sep 2026" from a
  stored value (v1) and, after v2, its textiles credit.
- Dashboard: ASCII with live numbers first (`/dashboard-change`), after v1 data is gated.

## 8. What it does not measure

Where credit is used (place of sanction); RRBs (quarterly); NBFC and co-operative lending; credit
flows (stocks only); SIBC's exact sectors at state level (v1 is BSR occupation; v2 sub-sectors are
close to SIBC's industry list but not identical).

## 9. Decisions (user approved all five, 2026-12-08; textiles moved into v1)

1. **Pipeline id:** `rbi_bsr1` (the source; BSR-7 deposits would be its own pipeline later) or
   `rbi_statewise` (the dimension, as `rbi_bankwise` is). Proposed: `rbi_bsr1`.
2. **v1 scope:** 3.6 + 2.3 from Mar 2014 (proposed), or also 3.9 now for state × textiles.
3. **Kind and surface:** primary, inside the SIBC page (proposed), or reference (no signals/cards).
4. **State roster breaks:** Telangana / J&K–Ladakh / DNH–DD as declared series breaks (proposed), or
   splice to the post-split states.
5. **Export:** you download the 2 exports in Chrome (like bank-wise), or I drive the DBIE export.

## As built

**Exports, 2026-12-08** (downloaded by Claude in the editor's Chrome; kept outside the repo in
`~/Downloads/rbi_bsr1_exports/`, read as untrusted files):

| File | Table | Content |
|---|---|---|
| `t3_6.xlsx` (1.1 MB) | 3.6 | 38 states/UTs + All India × 23 lines (plus an empty "of which:" row) × accounts/limit/amount; **49 quarters**: Mar 2014, Dec 2014, then every quarter Mar 2015 → Sep 2026 (RBI prints no Jun or Sep 2014). Values carry full decimals (₹ crore), not the rounded display. Empty cells: the "of which:" row, and states before they exist (Telangana, Ladakh, DNH-DD merged) or after they end (DNH, Daman & Diu separately) |
| `t2_3.xlsx` (0.2 MB) | 2.3 | 5 bank groups (PSB, private, foreign, SFB, all SCBs) × states, Jun 2017 → Sep 2026 (38 quarters); accounts and amount, total and small borrowal. No credit limit in this table |
| `t3_9_industry_2026Q1-2026Q3.xlsx` (5.4 MB) | 3.9, II Industry | 37 states, 789 districts, Dec 2025 → Sep 2026 (4 quarters), ₹ thousand. 18 sub-sectors with SIBC's industry names and numbering (1. Mining … 18. Construction). Tamil Nadu textiles: ₹64,195 crore Sep 2026, ₹60,450 crore Mar 2026; all-state textiles ₹3.51 lakh crore |

Found while downloading:
- **3.9 state names differ from 3.6** ("TAMIL NADU", "NCT OF DELHI", "DADRA AND NAGAR HAVELI AND DAMAN
  AND DIU" vs "Tamil Nadu", "Delhi", "Dadra & Nagar Haveli and Daman & Diu"): one state roster maps both.
- **DBIE's workbooks declare one column fewer than they write.** A read-only openpyxl read trusts the
  declared size and silently drops the last column: Mar 2014's Amount in 3.6, and the whole Dec 2025
  quarter in 3.9 (which first looked like a missing quarter). The reader resets the dimension and pads
  rows; a test pins it.
- **Throttling:** after ~8 viewer sessions DBIE reset connections to the viewer's logon
  (`ERR_CONNECTION_RESET`), while the DBIE portal still answered. rbi.org.in blocked all session.
  The remaining 46 quarters of 3.9 need ~4 exports of ~12 quarters each (~16 MB per file), spaced out.
  Each 3.9 quarter saves as ~0.5 MB of compressed releases, so the full history is ~25 MB in git.

**Checks, measured 2026-12-08** (`validate_bsr1.py --measure`, every stored value, no sampling):
151,994 values, 39,922 exact equations (E1–E6: lines sum to parents, states to All India, regions,
bank groups to all SCBs, 3.6 total = 2.3 all banks, 3.9 industry detail = 3.6 industry) plus roster
presence (W). Tolerance 1e-6 + 1e-9 × whole: RBI's tables agree to float precision.

| Control | Result |
|---|---|
| Known-good (as published) | 0 unrecorded failures; 16 RBI inconsistencies recorded with exact Δ in `analysis/rbi_bsr1/inconsistencies.json` (Table 2.3 small-borrower account counts: groups exceed all SCBs by 1–17) |
| Delete any one value | 151,991 / 151,991 caught |
| Shift any one value +1% | 151,977 / 151,991 caught; 14 missed, all values where 1% is below the tolerance |

A recorded inconsistency that RBI later corrects also fails, so the record cannot go stale.
Gate: `python3 analysis/core/gate.py --pipeline rbi_bsr1`, all stages green 2026-12-08.

**Next:** back-fill 3.9 Industry (Mar 2014 → Sep 2025, spaced exports), then set
`history_required.t3_9_industry` to true; then the signals phase (pipeline turns primary) and the
dashboard (ASCII first).
