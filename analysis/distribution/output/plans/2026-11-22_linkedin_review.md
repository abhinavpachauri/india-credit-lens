# LinkedIn sets, September data: review, set 2 revision, set 3 explainer

> **Approved 2026-11-22 (all four) and done:** folders moved (`output/linkedin/README.md` is the
> index), set 2 replaced by `2026-09/2_payments-beyond-cards`, set 3 rebuilt with the "How to read
> this" slide, new opening and corrected WPI attribution. Text below is the review as approved.

> Drafted 2026-11-22 by Claude. The user rewrites and decides (DECISIONS, "The user writes the words").
> Every number is a dashboard cell as displayed, September 2026 unless marked. Nothing is rebuilt
> or moved until the layout and texts below are approved.

## 1. What overlaps

The September cards story has already been told once, in the private banks carousel. Set 2 repeats
most of it:

| Set 2 point | Already in |
|---|---|
| Public banks 22.6% of value at shops, 71.0% of its growth (51.0% in Aug) | Private banks carousel ("Now the twist") |
| Private banks 72.7%, grew 1.4% | Private banks carousel, opening |
| HDFC −6.7% after 0.9% in Aug, base 36.1% | Private banks carousel, point 1 |
| SBI +25.2% | Private banks carousel, closing |
| Swipes +23.4% vs value +7.2% | August set 1, point 2 (same finding, one month on); X 15 Nov |
| Small finance banks 2.1% of cards, 12.3% of new | X 1 Dec |

Only the closing question (private swipes +21.6% / value +1.4% vs public swipes +13.6% / value
+26.6%) is new. **Recommendation:** retire set 2 as built and replace it with the payments set in
§3, which uses tables none of the LinkedIn sets has touched.

## 2. Folder layout

Today `analysis/distribution/output/` mixes four kinds of things in one flat list: LinkedIn sets
named by build date (`2026-10-08_linkedin_set1`, `2026-11-06_linkedin_set2`,
`2026-11-10_linkedin_set1`, so two "set 1"s a month apart and a set 1 built after set 2), August's
slot posts (`2026-08-04_1st_C1` …), plans and drafts (`.md`), and the X queue (`x/`). Nothing says
which data month a set covers or whether it was posted.

Proposed:

```
analysis/distribution/output/
├── linkedin/
│   ├── README.md                       ← one index: set · data month · topic · status · posted on
│   ├── 2026-08/                        ← folder = DATA month, not build date
│   │   ├── 1_credit-and-cards/
│   │   ├── 2_market-share/
│   │   └── 3_net-of-prices/
│   └── 2026-09/
│       ├── 1_lenders/                  (was 2026-11-10_linkedin_set1)
│       ├── 2_payments-beyond-cards/    (replaces 2026-11-06_linkedin_set2, which goes to _retired/)
│       ├── 3_credit-vs-output/         (was 2026-11-06_linkedin_set3)
│       ├── private-banks-cards/        (was 2026-11-06_linkedin_private_banks)
│       └── _retired/2_cards/
├── x/                                  (unchanged: batch folders)
├── plans/                              ← 2026-11-07_to_12-06_plan.md, story drafts, this review
└── slots_2026-08/                      ← the four August slot posts (2026-08-04_1st_C1 …)
```

Each set folder keeps what it has now (`post.md`, `slides.html`, `slide_N.png`, the PDF, `shots/`).
The move is a rename plus `out_dir` in `carousel/sets/2026-11_*.json` (and the August set specs);
`carousel/build_set.mjs` already reads `out_dir`. The README's status column is what tells you,
next month, what was actually posted. **I need that from you**: which of the five September-data
sets have you posted, and on which day?

## 3. Set 2, revised: "Payments beyond credit cards"

Source: RBI ATM, POS and card statistics, Sep 2026 (`atm_pos_table.json`). Each point carries its
Aug → Sep change (standing LinkedIn practice). The X queue quotes three of these on 24 Nov, 27 Nov
and 4 Dec; the carousel ties them into one story, so it can post after 4 Dec or the X posts can be
read as its trailers.

**Draft post:**

> September's RBI payments data, away from credit cards: debit cards, cash and QR codes.
>
> 1. Debit cards: still issued, less used.
> 103.97 crore debit cards are in force, up 1.5% in a year. But their value at shops fell 9.1%,
> and the number of debit card payments at shops fell 9.0%.
>
> 2. Cash: fewer trips to the ATM.
> Debit card cash withdrawals fell 8.9% in number but only 4.6% in value. People are going to the
> ATM less often, not taking out much less each time.
>
> 3. The ATM network is still growing, and private banks are building it.
> On-site ATMs grew 3.8% to 1.37 lakh. Private banks grew theirs 7.6% (−1.5% a year earlier) and
> added 69.4% of the new ones. Public banks grew 1.6% and still run 61.0%.
>
> 4. Bharat QR is shrinking.
> Bharat QR codes fell 12.0% to 53.40 lakh. Private banks hold 60.3% and their codes fell 16.2%.
>
> The question: if debit cards and Bharat QR are fading at the counter, what is replacing them? UPI
> is the obvious answer, but RBI's QR count is a count of codes, not of payments, so this data can't
> show it. If you work in payments, what are you seeing?
>
> #DigitalPayments #DebitCards #ATM
>
> Data: RBI ATM, POS and card statistics, Sep 2026 · indiacreditlens.com

| Point | Sep | Aug → Sep | Source cell (payments) |
|---|---|---|---|
| Debit cards in force | 103.97 crore, +1.5% | growth 1.8% → 1.5% | `dc-category` total |
| Debit value at shops | ₹20,704 Cr, −9.1% | −7.4% → −9.1% | `dc-pos-txn-val-category` total |
| Debit payments at shops (count) | 7.07 crore, −9.0% | −9.8% → −9.0% | `dc-pos-txn-vol-category` total |
| ATM withdrawals, value | ₹2.19L Cr, −4.6% | −6.3% → −4.6% | `dc-atm-withdrawal-val-category` total |
| ATM withdrawals, count | 39.83 crore, −8.9% | −10.5% → −8.9% | `dc-atm-withdrawal-vol-category` total |
| On-site ATMs | 1.37 lakh, +3.8% | 4.4% → 3.8% | `atm-onsite-category` total |
| Private banks, on-site ATMs | +7.6%, 69.4% of new | growth 5.5% → 7.6%; new 44.6% → 69.4% | `atm-onsite-category` › Private |
| Public banks, on-site ATMs | +1.6%, 61.0% share | growth 3.6% → 1.6% | `atm-onsite-category` › Public |
| Bharat QR codes | 53.40 lakh, −12.0% | −18.9% → −12.0% | `bharat-qr-category` total |
| Private banks, Bharat QR | 60.3%, −16.2% | −17.8% → −16.2% | `bharat-qr-category` › Private |

**Traps:**
- "Fewer trips, not much less each time" compares two stored growth rates. It does **not** quote
  an average withdrawal: that would be a derived number no gate grounds (DECISIONS).
- The ATM table's total row is labelled "ATMs (On-site + Off-site)" on the site but counts on-site
  only. Slide 4 shows the bank rows without that total row (as the 4 Dec X card does), and the text
  says "on-site".
- UPI QR is left out: most of September's addition is Axis's one-month step (13.05 → 19.37 crore),
  the same reason the X posts don't quote it.

**Slides (same frame as the other sets):**

| Slide | Claim | Evidence |
|---|---|---|
| 1 | Cover: payments beyond credit cards | 1 Debit cards fading · 2 Fewer ATM trips · 3 Private banks build ATMs · 4 Bharat QR shrinks |
| 2 | Still issued, less used | from +1.5% cards in force → to −9.1% value at shops |
| 3 | Fewer trips to the ATM | count −8.9% beside value −4.6% |
| 4 | Private banks are building the ATMs | table: Public / Private, SIZE · % OF ALL BANKS · GROWTH · NEW (no total row) |
| 5 | Bharat QR is shrinking | table: Private / Public, SIZE · % OF ALL BANKS · GROWTH |
| 6 | The question | what is replacing them at the counter? |

## 4. Set 3: explaining MoSPI and real-economy data to readers

### What a reader needs to know (plain language)

- **MoSPI** is the Ministry of Statistics and Programme Implementation, the Government of India's
  statistics ministry. Its National Statistics Office publishes the country's official measures of
  output and prices: GDP, the **Index of Industrial Production (IIP)** and the **Consumer Price
  Index (CPI)**.
- **WPI**, the Wholesale Price Index, is not MoSPI's own: it is compiled by the Office of the
  Economic Adviser in the Commerce and Industry Ministry. We read it through MoSPI's data portal
  (eSankhyiki), which carries it too. **The current set 3 says "MoSPI WPI" in three places; that
  should be fixed** (cover footer, the post's opening line, and the Data line).
- **RBI** tells us how much banks have lent to each industry. **IIP** tells us how much that
  industry actually produced. **WPI and CPI** tell us how much its prices moved.
- **Why put them together:** a loan book can grow because a business is making more, because its
  prices went up (the same goods cost more rupees to finance), or because it is borrowing more for
  each rupee it produces. RBI's number alone can't tell these apart. Taking out the price change
  gives **real credit**; setting it beside output shows whether lending is moving with production
  or ahead of it.
- **Which prices:** each industry is deflated by its own wholesale prices (WPI mineral oils for
  petroleum, electricity for power); loans to people, like gold loans, by consumer prices (CPI).
- **How the windows differ:** credit growth compares this September with last September. Output
  (IIP) compares the last 12 months with the 12 before, because a single factory month is noisy.
  They are not the same window, and the slides say so.
- **What it does not prove:** credit is a stock (what is owed today); output is a flow (what was
  made in a year). Credit running ahead of output for a while is normal when capacity is being
  built. It becomes a concern only if output never catches up. We have not tested which of these
  it is, so the set asks rather than tells.

### Draft additions to set 3

**Post: a new opening** (replaces "September's RBI credit data against MoSPI's output and prices:
credit is running ahead."):

> RBI tells us how much banks lend to each industry. It doesn't tell us whether that industry is
> making more, or just paying more. For that I put RBI's credit data next to India's official
> output and price data: production from MoSPI (IIP), wholesale prices (WPI) and consumer prices
> (CPI).
>
> Taking out price changes gives "real" credit. Setting it beside output shows whether lending is
> moving with production or running ahead of it. In September, it is mostly running ahead.

**Post: Data line** (replaces the current one):

> Data: RBI, sector-wise bank credit; MoSPI, IIP and CPI; Office of the Economic Adviser, WPI ·
> Sep 2026 · indiacreditlens.com

**Carousel: a new slide 2, "How to read this"** (the set goes from 6 to 7 slides; the cover
footer changes to "RBI credit · IIP, WPI, CPI · 7 slides"):

```
┌─────────────────────────────────────┐
│ INDIA CREDIT LENS · HOW TO READ THIS │  kicker
│                                     │
│ Three numbers for each industry     │  claim
│                                     │
│ CREDIT       How much banks lent     │
│              RBI · this Sep vs last  │
│ REAL CREDIT  The same, with that     │  evidence: three labelled rows
│              industry's price change │
│              taken out · WPI or CPI  │
│ OUTPUT 12M   How much it produced    │
│              MoSPI IIP · last 12     │
│              months vs the 12 before │
│                                     │
│ Credit ahead of output can be new    │  reference
│ capacity, or more debt per rupee of  │
│ output. We haven't tested which.     │
└─────────────────────────────────────┘
```

## 5. Decisions for you

1. Folder layout in §2: approve as drawn, or change names.
2. Which September sets you have already posted, and when (for the README index).
3. Set 2: replace it with §3 (recommended), keep it as built, or drop it.
4. Set 3: the new opening, the Data line fix and the "How to read this" slide. All three, or which.

After approval: move the folders, rewrite the set specs, build set 2 and set 3 with
`carousel/build_set.mjs`, and check every slide at phone width before you post.
