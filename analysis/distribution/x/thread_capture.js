// Read the posts on an X page as candidates for `replies.py rank`, or as readings for
// `replies.py readings` (DISTRIBUTION_SPEC §18).
//
// Run in the editor's Chrome, pasted whole into the javascript tool, on:
//   * an X search, Latest tab: https://x.com/search?q={query}&f=live   (skill `x-replies`, FIND)
//   * the account's replies:   https://x.com/indiacreditlens/with_replies (READINGS, reply URLs)
// It scrolls (X renders lazily) and produces JSON: {page, n, empty, skipped, posts}. Counts come from each
// post's action bar label ("4 replies, 12 reposts, 40 likes, 3 bookmarks, 2345 views"). A post
// whose bar cannot be read is SKIPPED with its URL, never given zero counts: a failed read must not
// look like a post nobody engaged with. n = 0 is a failed read unless X shows its "No results"
// panel (`empty: true`).
const posts = new Map();
const skipped = [];
const count = (label, word) => {
  const m = label.match(new RegExp("([\\d,.]+)\\s*([KM]?)\\s+" + word, "i"));
  if (!m) return 0;                       // X leaves a zero count out of the label
  const n = parseFloat(m[1].replace(/,/g, ""));
  return Math.round(n * ({ K: 1e3, M: 1e6 }[m[2].toUpperCase()] || 1));
};
const grab = () => document.querySelectorAll('article[data-testid="tweet"]').forEach((a) => {
  const time = a.querySelector("time[datetime]");
  const link = time && time.closest('a[href*="/status/"]');
  if (!link) return;                                            // promoted posts carry no timestamp link
  const url = "https://x.com" + link.getAttribute("href").replace(/\/(analytics|photo|video)\/.*$/, "");
  if (posts.has(url)) return;
  const bar = a.querySelector('[role="group"][aria-label]');
  if (!bar) { if (!skipped.includes(url)) skipped.push(url); return; }
  const label = bar.getAttribute("aria-label");
  const textEl = a.querySelector('[data-testid="tweetText"]');
  posts.set(url, {
    url,
    author: "@" + url.split("/")[3],
    text: textEl ? textEl.innerText : "",
    posted_at: time.getAttribute("datetime"),
    replies: count(label, "repl"),
    reposts: count(label, "repost"),
    likes: count(label, "like"),
    views: count(label, "view"),
  });
});
grab();
for (let i = 0; i < 12; i++) {
  const before = posts.size;
  window.scrollBy(0, 1600);
  await new Promise((r) => setTimeout(r, 900));
  grab();
  if (posts.size === before && i > 2) break;
}
window.scrollTo(0, 0);
// X's own "No results" panel is the one legitimate empty: it is reported as `empty`, so that a
// page that failed to load (n = 0, no panel) stays a failure.
const empty = posts.size === 0 && !!document.querySelector('[data-testid="emptyState"]');
// The result is written INTO the page, which is then read with get_page_text: the javascript tool
// returns only ~1,000 characters (measured 2026-12-06) and withholds any text with a query string,
// so a search's posts cannot come back through it. The page's own content is replaced; navigating
// to the next search restores X. The tool's return value is a one-line summary.
const out = JSON.stringify({ page: location.pathname, n: posts.size, empty, skipped, posts: [...posts.values()] });
document.body.innerHTML = "";
const pre = document.createElement("pre");
pre.textContent = "ICL_CAPTURE_BEGIN" + out + "ICL_CAPTURE_END";
document.body.appendChild(pre);
`captured ${posts.size} posts${empty ? " (X: no results)" : ""}, ${skipped.length} unreadable; read with get_page_text`;
