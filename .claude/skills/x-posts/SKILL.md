---
name: x-posts
description: Generate a batch of X posts and schedule them on X — plan, drafts with a source per number, the user's rewrite and approval, build the cards, then schedule each approved post in X's composer through the editor's logged-in Chrome and prove the queue matches the batch. Use when the user asks for X posts, a new X batch, a replacement post, or to schedule posts on X.
disable-model-invocation: true
---

# X posts: plan → draft → approve → build → schedule → check

**Done when** `python3 analysis/distribution/x/schedule.py check --batch {batch} --queue {capture}`
exits 0 for every approved post from today on. A post is not done when it is built; it is done
when X holds it at the right time with exactly the batch's text. Spec: DISTRIBUTION_SPEC §16.

Scheduling **publishes** on the user's account, so it runs only on the user's yes in this
conversation, given after they have seen the final text of every post (DECISIONS: the user writes
the words). A yes for one batch or one post covers that set, not the next one. Never press Post;
only Schedule.

## 1. Plan and drafts

- **Read `analysis/distribution/ENGAGEMENT_LEARNINGS.md` first.** It records what has reached people
  and what this cycle is testing. After 7 days, add the cycle's readings there.
- **Stories come from the pool** (DISTRIBUTION_SPEC §19.3), shared with LinkedIn:
  `python3 analysis/distribution/stories.py show -n 20 --pipeline {sibc|nbfc|atm_pos|rbi_bankwise}`.
  Mix pipelines (payments ~4 in 7, credit ~3). Each story lists its cells, its market and its traps;
  a trapped story is quoted only with the trap handled. A story marked "used" was posted in the last
  30 days. A post the pool does not hold (a comparison across tables, a long decline) is allowed:
  say so in the plan, so the misses are counted.
- Every number is a cell as displayed (`display` or `series_display`) in
  `web/public/data/*_table.json`. Each batch post records the story id it uses as `"story"`
  (the pool's `id`), which is how the 30-day no-repeat finds it.
- Draft each post with a source row per number, its traps (base effect, share break,
  `signals/dominance.py`, restated basis), and the card's ASCII. Untested causes are questions.
  A real-credit number names its deflator and its change.
- Show the drafts. The user rewrites or approves; their words are final.

## 2. Batch and build

Approved posts go into `analysis/distribution/x/batches/{batch}.json` (indent 2, no trailing
newline; a whole-file diff means the format slipped). Set `post_time` on the batch (default
`"09:00"`, IST); a post may carry its own `time`. Numbers not on the card are cited in `notes`
(a cell's `note`, `display`, or `index` into `series_display`).

```bash
node analysis/distribution/x/build_posts.mjs analysis/distribution/x/batches/{batch}.json             # whole batch
node analysis/distribution/x/build_posts.mjs analysis/distribution/x/batches/{batch}.json --only {slug}  # one or more posts
```
Every post must print ✓. Then **look at each `card.png`**: the build checks numbers and text size,
not meaning.

Card traps:
- `cols` match a header's start: the share column reads `% OF ALL BANKS` on payments tables and
  `% OF …` elsewhere (use `"% OF"`); `NEW`, `GROWTH`, `REAL CREDIT`, `SIZE` as printed.
- A nested table needs `"table_index": 1` and the click `"▸ {parent}"`.
- `"total": false` drops a table's first row. Use it when that row is mislabelled: the payments
  ATM table's total reads "ATMs (On-site + Off-site)" but counts on-site only.
- Table text under 9px on a phone fails: drop a column (usually SIZE).
- A parent row showing "—" for growth is the known sub-cut total gap (PLAN), not a build fault.

## 3. Worklist, then the user's yes

```bash
python3 analysis/distribution/x/schedule.py worklist --batch analysis/distribution/x/batches/{batch}.json [--from YYYY-MM-DD]
```
It refuses any post that is unbuilt, failed its build, or whose `post.txt` drifted from the batch,
and lists date `gaps`. Show the user the dates, times and texts; ⏸ wait for a yes. Read the queue
first (step 5) so nothing already scheduled is scheduled twice; a post already on X at another time
is moved (open it from the scheduled list, change the time, Update, then Schedule), never re-made.

## 4. Schedule in Chrome (one post at a time)

Load the Chrome tools in one ToolSearch (`tabs_context_mcp, tabs_create_mcp, tabs_close_mcp,
navigate, computer, find, file_upload, form_input, browser_batch, javascript_tool`). Work in a new
tab, signed in as the editor's X account (check the account name at the bottom left).

For each worklist item:
1. Navigate to `https://x.com/compose/post`, wait ~5 s, then `find` "Post text textbox, hidden
   file-input and Schedule post button inside the modal dialog". Refs change between loads, and
   the home timeline has a second composer: use the set inside the modal (confirm by screenshot).
2. `file_upload` the item's `card` to the modal's file input (never click the media button; that
   opens a native picker).
3. Click the text box; `type` the item's `type_body` (it ends in a space, which closes the hashtag
   suggestion); `key` Return; `type` `type_link`. A Return typed straight after a hashtag can pick
   a suggestion instead of a new line.
4. Screenshot: the text and card must match the item.
5. Click "Schedule post"; `find` the Month, Day, Hour, Minute comboboxes and Confirm; set them with
   `form_input` (hour `09`, minute `00`; month by name); zoom on the "Will send on …" line to read
   it back; Confirm.
6. Click the composer's **Schedule** button (`find` "Schedule button in the composer toolbar";
   never "Post").

## 5. Prove the queue

Navigate to `https://x.com/compose/post/unsent/scheduled`, wait ~5 s, and run the whole of
`analysis/distribution/x/queue_capture.js` with the javascript tool. Check that `probe` is
`ae44c7bb0bde` (else the fingerprint drifted from `schedule.py`; stop), save `queue` to a JSON file
in the scratchpad, then:

```bash
python3 analysis/distribution/x/schedule.py check --batch analysis/distribution/x/batches/{batch}.json --queue {capture.json} [--from YYYY-MM-DD]
```
NOT SCHEDULED / DUPLICATE / WRONG TIME → fix on X and capture again. An empty capture is a failed
read, never "nothing scheduled". Posts "not from this batch" are listed for the user, not touched.
Close the tabs you opened. Tell the user what is scheduled, any gaps, and that the batch file and
new post folders are uncommitted.

## After a release

Posts scheduled before a release quote the older month. Say which ones in the hand-off; refreshing
them is a rebuild (`--only`), then on X open each from the scheduled list, replace text and card,
Update, and re-run the check.
