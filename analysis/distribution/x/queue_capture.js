// Read X's scheduled queue as [send, fingerprint] pairs, for `schedule.py check --queue`.
//
// Run in the editor's Chrome on https://x.com/compose/post/unsent/scheduled (skill `x-posts`),
// pasted whole into the javascript tool. It scrolls the list (X renders it lazily), and returns
// JSON short enough for one read: full post texts for a month are not.
//
// The fingerprint MUST stay identical to schedule.py `fingerprint()`: minus sign → hyphen, any run
// of whitespace → one space, trim, SHA-256, first 12 hex. `probe` lets the caller confirm it:
// schedule.py's fingerprint of "a  −b\n c" is ae44c7bb0bde.
const fp = async (t) => {
  const n = t.replace(/−/g, "-").replace(/\s+/g, " ").trim();
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(n));
  return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("").slice(0, 12);
};
const seen = new Map();
const items = () => [...document.querySelectorAll('[role="button"], button')]
  .filter((b) => /^Will send on/.test((b.innerText || "").trim()));
const grab = () => items().forEach((b) => {
  const t = b.innerText.trim();
  const m = t.match(/^Will send on ([^\n]+)/);
  seen.set(t, { send: m[1], text: t.slice(m[0].length).trim() });
});
let box = items()[0];
while (box && !(box.scrollHeight > box.clientHeight + 20 && /auto|scroll/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
if (box) { box.scrollTop = 0; await new Promise((r) => setTimeout(r, 400)); }
grab();
for (let i = 0; i < 80 && box; i++) {
  const before = box.scrollTop;
  box.scrollTop += 300;
  await new Promise((r) => setTimeout(r, 350));
  grab();
  if (box.scrollTop === before) break;
}
const queue = [];
for (const q of seen.values()) queue.push([q.send, await fp(q.text)]);
JSON.stringify({ probe: await fp("a  −b\n c"), n: queue.length, queue });
