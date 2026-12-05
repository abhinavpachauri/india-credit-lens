# LinkedIn carousels: index

One folder per set: `{data month}/{n}_{topic}/`. The folder is named by the month the **data**
covers, not the day it was built. Each set holds `post.md` (the post text), `slide_N.png`,
`{file}_carousel_{N}slides.pdf` (the upload), `slides.html` and `shots/`. September-data sets are
built from `analysis/distribution/carousel/sets/2026-11_*.json` with
`node analysis/distribution/carousel/build_set.mjs {spec}`. August's were built by the older
`carousel/capture_set{1,2,3}.mjs`.

Before planning a cycle, read `analysis/distribution/ENGAGEMENT_LEARNINGS.md` (what reaches people, what is being tested).

**Update the Status column when a set is posted.** It is how next month's sets avoid repeating
this month's.

| Data month | Set | Topic | Slides | Status |
|---|---|---|---|---|
| Aug 2026 | `2026-08/1_credit-and-cards` | Big firms slow, services and NBFCs take the new credit; more card swipes, smaller bills | 7 | posted ~Oct 2026 as a carousel (710 impressions by 23 Nov) |
| Aug 2026 | `2026-08/2_market-share` | Card issuers by share; UPI QR concentration; homes to gold; FD loans | 7 | posted ~Oct 2026 as a carousel (345 impressions) |
| Aug 2026 | `2026-08/3_net-of-prices` | Credit net of prices (WPI, CPI) and against output (IIP, national accounts) | 7 | not posted (not in LinkedIn activity, 23 Nov) |
| Sep 2026 | `2026-09/1_lenders` | The new money goes to lenders: services, NBFCs, PFIs, NBFC retail and gold | 6 | not posted (not in LinkedIn activity, 23 Nov) |
| Sep 2026 | `2026-09/2_payments-beyond-cards` | Debit cards fading, fewer ATM trips, private banks build ATMs, Bharat QR shrinking | 6 | built 2026-11-22 · ready |
| Sep 2026 | `2026-09/3_credit-vs-output` | Credit running ahead of output; petroleum the other way; gold net of CPI and of the gold price | text + 1 image | **posted 2026-11-22 as text + 1 image**: `post_text_only.md` + `linkedin_image.png`; the 7-slide carousel stays as built |
| Sep 2026 | `2026-09/private-banks-cards` | Private banks' card spending at shops, bank by bank; public banks take the growth | 7 | posted ~9 Nov as a carousel (243 impressions, 141 reached) |
| Sep 2026 | `2026-09/_retired/2_cards` | Cards: public banks take the rupees | 6 | **retired 2026-11-22**: repeats the private banks set; replaced by `2_payments-beyond-cards` |

## Overlap with X

The X queue quotes some of the same cells. Set 2's debit, ATM and Bharat QR numbers run on X on
24 Nov, 27 Nov and 4 Dec; set 3's chemicals and electronics lines run on 23 Nov and 2 Dec. A
carousel ties them into one story, so post it after its X days or treat the X posts as trailers.

## Elsewhere in `output/`

- `x/`: X batches (skill `/x-posts`).
- `plans/`: monthly distribution plans, story drafts and reviews.
- `slots/`: August's slot posts from `generate_slot.py`.
