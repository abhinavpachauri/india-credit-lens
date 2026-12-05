# Engagement learnings: what reaches people, and what to test next

> Read before planning a distribution cycle (skill `x-posts`, LinkedIn sets). Rewritten in place
> when a test reports; the dated readings stay as the baseline. These are patterns in a small
> sample, not proven causes: neither platform publishes how it ranks posts.

## LinkedIn (personal profile, 1,484 followers) · read 2026-11-23

**Baseline, last 20 posts:**

| Period | Impressions | Reactions | Comments |
|---|---|---|---|
| 5–8 months ago | ~1,500–2,400 | 18–32 | 0–5 |
| 1–2 months ago | 345–710 | 3–14 | 0–1 |
| Latest two | ~245 | 1–3 | 0–2 |

The private banks carousel (2 weeks old) reached **141 members**, 69% in-network. The largest
groups were Kotak colleagues (23%), software development (20%) and product managers (9%).
3 link visits.

**What the best posts had:**
- **One surprising fact as the opening line:** "₹204 lakh crore…" (2,367), "Gold loans grew +128%…
  credit cards stalled at +1.5%" (1,939), "RBI published bank credit data for 80+ sectors" (61
  words, 1,867).
- **Short:** 60–180 words.
- **Building posts travel as far as data posts:** Lesson #1 (1,489), AI PMs (1,028).

**What the weak ones share:**
1. **Report announcements:** "August's RBI data, part 2", "Jul RBI credit deployment update",
   "The June report is out". The same format every month.
2. **Dense:** 225–330 words with 15–25 figures in numbered lists. This is the "slop" feel: true,
   but uniform.
3. **No conversation:** 0–1 comments on nearly every post. Closing questions were too broad
   ("what am I missing?").
4. **Audience mismatch:** the network is colleagues and tech/product people, not bank credit
   leaders.
5. **Infrequent:** a post every 2–4 weeks, so each starts cold.
6. **Smaller:** nine banks @-tagged on one post; a link in every post body; 5–6 hashtags.

**Tests for the next cycle** (compare against the baseline above):
- One idea per post, the surprising fact first, under 150 words, one dashboard image (no
  carousel by default).
- Weekly, on a fixed day.
- A specific closing question someone can answer in a line; reply in the first hour.
- Every other week a "building it" post for the network that is actually there.
- Link in the first comment, not the body (one post with, one without, to see).
- No company @-tags. At most three hashtags.

## X (@indiacreditlens, joined Jul 2026) · read 2026-11-23

**Baseline:** 1 follower, following 32. 33 posts from 10 Oct to 22 Nov. Views 4–56 per post
(median ~15), 0 likes, 1 reply in all. The best were 56 (petroleum net of fuel prices, 16 Nov),
43 (Axis UPI QR jump, 17 Nov) and 40 (HDFC card spend, petroleum real credit, 12–13 Oct).

**What this says:**
1. **Nobody follows the account, so nobody is shown its posts.** On X, a new account with no
   followers and no replies to others has almost no distribution. Daily posting into an empty
   room does not build one. The content is not the problem yet; reach is.
2. **The account does not take part.** The reply desk was retired (DECISIONS) and nothing replaced
   it, so the handle never appears in anyone else's conversation.
3. **Within that, bank names and "net of prices" twists did best:** petroleum, Axis, HDFC.
4. **18–21 Nov never went out** (bank credit to NBFCs, infrastructure is power, card spend leads
   balances, FD loans). They were outside the 23 Nov – 6 Dec scheduling run and were never
   scheduled. `schedule.py check --from` the batch start would have caught it.

**Tests for the next cycle:**
- Grow the room first. Each day, a few substantive replies with a number to credit, banking and
  fintech posts by people who are read. The user writes or approves every reply (X needs its own
  design: DECISIONS "Reply desk retired").
- Pin one best-of post. Repost from the user's personal account where it fits.
- Keep a post a day only if replies are happening. Otherwise fewer, stronger posts.
- Run the queue check from the batch's first date, not today's, so missed days show.

## Channel roles and the next cycle (user, 2026-11-23)

**What each channel is for, and its limits:**

| Channel | Role | Constraint |
|---|---|---|
| LinkedIn, personal profile | The user's own voice; builds the user's standing (CPO, consulting) | The network is colleagues and tech/PM people, not credit leaders; posts compare banks by name while the user works at a bank |
| LinkedIn, company page (not created) | Possible publisher for releases and charts; the user reshares | Pages reach far fewer people than profiles; a second personal profile is not allowed |
| X, @indiacreditlens | The independent brand; no cost to the user's own name | 1 follower: nobody is shown its posts until it takes part in conversations |

**Agreed for the next cycle:**
- **LinkedIn:** insight mode (DECISIONS), weekly, on the personal profile. Not a separate handle.
  Before any company page, check the employer's social media and outside-activity policy. Until
  then: market-level observations, no comment on the employer, bank names only as RBI publishes
  them, views marked as the user's own.
- **X:** the daily scheduled post continues. Add **one reply a day** on a live thread found by
  topic search, in any area the dashboard covers. Search words come from the dashboard tables, so
  a new table adds topics automatically. Fresh threads (under 24 hours), real engagement, Indian
  context, and a stored number that adds to the thread. No stock tips, IPOs or politics. The user
  approves each reply, and each is logged. `x/accounts.md` raises an account's rank; it does not
  limit the search. To be built as `/x-replies`.
- **Measure weekly here:** X followers, profile visits and reply views; LinkedIn impressions and
  comments per post.

**Post ideas raised 2026-11-23** (one fact each; pick one to write up):
1. ₹5.77L Cr of gold loans (+82.6% to Sep) while gold falls: are borrowers being asked to top up?
2. Banks lending to lenders: bank credit to NBFCs +41.8%, NBFCs took 46.4% of new services credit.
3. Same headline, two stories: steel +22.6% is 8.7% after prices; cement +18.2% is 15.6%.
4. 104 crore debit cards, used less every month: value at shops −9.1%, ATM trips −8.9%.
5. Medium-sized firms' fastest credit year: +33.2% vs large firms +16.0%.
6. Building: "I tested 22 cause-and-effect links in India's credit data. None passed."
7. Building: the bug no test caught (a table titled "On-site + Off-site" showing on-site only).
8. After the October data: did gold loans slow?

## Both

- **The surprising fact beats the report.** Lead with the one number that contradicts what a
  reader assumes, and explain the why (DECISIONS "why over what").
- **Measure each cycle.** Record impressions, reactions, comments and link visits per post here
  after 7 days, against these baselines.
