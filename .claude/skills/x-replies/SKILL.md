---
name: x-replies
description: Find live X threads on the approved search topics, rank them, draft up to three checked replies with one stored dashboard number each, show the inbox, and post only the replies the user approves, then log them. Use when the user types /x-replies, asks for today's X replies, or asks to post or read the replies.
disable-model-invocation: true
---

# X replies: find → rank → draft → check → inbox → ⏸ yes → post → log

Spec: DISTRIBUTION_SPEC §18. **The user starts every run and approves every reply** (user,
2026-12-06); Claude does the work in between. **Done when** each reply the user approved is on X and
`replies.py log` has recorded it, or the user has said "none". A run with nothing worth a reply ends
with the inbox saying so and the counts of what was ranked out, never with a forced draft.

Posting a reply **sends a message on the user's account**: only after the user's "post N" in this
conversation, given after they have read that reply's final text. A yes covers that one reply.

```bash
python3 analysis/distribution/x/topics.py check
python3 analysis/distribution/x/replies.py queries
```
`check` fails when a gate has added topics since the last review: run
`python3 analysis/distribution/x/topics.py propose`, then `... review`, and tell the user what is
waiting. New topics stay `proposed` (never searched) until the user approves them, so the run goes on.

## 1. Find (Chrome, free)

Load the Chrome tools in one ToolSearch (`tabs_context_mcp, tabs_create_mcp, tabs_close_mcp,
navigate, computer, find, get_page_text, javascript_tool`). Work in a new tab, signed in as
@indiacreditlens (check the account name at the bottom left once).

For each line `queries` printed, numbered 01, 02, …:
1. Navigate to `https://x.com/search?q={the line, URL-encoded}&src=typed_query&f=live`, wait ~4 s.
2. Run the whole of `analysis/distribution/x/thread_capture.js` with the javascript tool. It
   writes its result into the page and returns a one-line summary.
3. `get_page_text`, and save its output whole as `{scratchpad}/xr_{date}/cap_{NN}.txt` (`rank`
   reads the JSON between `ICL_CAPTURE_BEGIN` and `ICL_CAPTURE_END`). The javascript tool cannot
   carry the posts back itself: it returns ~1,000 characters and withholds query strings.

`n: 0` without `empty: true` is a failed read: screenshot, reload once, capture again. A page
asking to sign in or showing a rate limit stops the run; tell the user.

## 2. Rank

```bash
python3 analysis/distribution/x/replies.py rank --candidates {scratchpad}/xr_{date}/cap_*.txt
```
It keeps the top 3 (under 24 h, approved topic, Indian context, not an author answered in 7 days,
no excluded term) and prints every drop by reason. Exit 1 = nothing kept: report the counts, stop.

## 3. Draft and check

For each kept thread: open it, read the post and its top replies (`get_page_text`), and write one
reply that adds what the thread does not have.
- One stored number, as the dashboard shows it, plus at most the market it is set against. A
  real-credit number brings its deflator's change. `rank` lists each thread's rows; the cells are
  `replies.py check`'s pool. Cite the **fewest rows** the reply quotes (check refuses a cited row
  none of whose numbers appear).
- Plain, conversational, ≤ 280 by X's count. No link, hashtag or @mention. An untested cause is a
  question, never a claim. No advice, no forecast, no comment on the user's employer.
- Read the traps first: base effects, a share step (`signals/dominance.py`), a restated basis, a
  merger break. A number a trap undercuts is not quoted.

```bash
python3 analysis/distribution/x/replies.py check --text "…" --row "sibc | sibc-pl | Loans against gold jewellery"
```
Fix or drop a draft that fails. Then write `{scratchpad}/xr_{date}/drafts.json`, a list of
`{url, author, age_h, likes, thread_text, text, rows}` taken from the ranked file
(`analysis/distribution/output/x/replies/{date}_ranked.json`), and:

```bash
python3 analysis/distribution/x/replies.py inbox --drafts {scratchpad}/xr_{date}/drafts.json --found {threads read}
```

## 4. ⏸ The user's yes

Show the inbox exactly as printed. Wait. "post 2", "post 1 with: …", "none". An edited text is
checked again before it is posted; a failure goes back to the user with the reason.

## 5. Post (one at a time)

For each approved reply, the first now and any others when the user says "next" (spacing replies
apart reads as a person, not a batch):
1. Navigate to the thread URL, wait ~4 s; `find` the "Post your reply" text box of the main post.
2. Click it; `type` the approved text exactly.
3. Screenshot: the text and the thread must match the inbox item.
4. `find` the "Reply" button of that box and click it. Never "Repost" or "Quote".

## 6. Log

Navigate to `https://x.com/indiacreditlens/with_replies`, wait ~4 s, run `thread_capture.js`,
`get_page_text`, save it as `{scratchpad}/xr_{date}/mine.txt`, then:

```bash
python3 analysis/distribution/x/replies.py reply-url --capture {scratchpad}/xr_{date}/mine.txt --text "…"
python3 analysis/distribution/x/replies.py log --thread {thread url} --author {@handle} --reply-url {url} --text "…" --row "…"
```
`log` re-runs check and refuses a thread already answered. Close the tabs you opened.

## Weekly readings

When the newest reading in `analysis/distribution/x/reply_log.json` is over 7 days old (or there is
none and replies exist), capture `with_replies` as above and run
`python3 analysis/distribution/x/replies.py readings --capture {mine.txt}`. Add the week's line to
`analysis/distribution/ENGAGEMENT_LEARNINGS.md` (X): replies posted, median views per reply against
the post baseline of 15, replies that got a response, followers. The 4-week test is in §18.5.

Tell the user what was posted, what was logged, and that `reply_log.json` and the run's output
are uncommitted.
