// The rules every chart on every page follows, as pure functions (DASHBOARD_SPEC §22.3).
//
// One trend chart and one share chart draw for SIBC, payments and the table-row chart. What
// differs between them is data and units, so those come in as arguments; how a line is drawn,
// where it breaks and where it carries a dot is decided here, once.

/** One period on a chart: its label, its time, and one value per series. */
export interface SeriesPoint {
  date: string;                 // the label as the pipeline wrote it ("Oct 2026", "Oct 26")
  _ts?: number;                 // ms at the period; absent → the chart falls back to a category axis
  _sourceDate?: string;         // SIBC: a release published after its period ("Published: …")
  _gap?: true;                  // inserted by breakAtGaps; never a reading
  [series: string]: string | number | null | undefined | true;
}

/** A value as the chart plots it: a number, or nothing. */
export function valueOf(p: SeriesPoint, name: string): number | null {
  const v = p[name];
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

/** True when every point carries a time, so the x-axis can be a real time scale. */
export function hasTimeAxis(points: SeriesPoint[]): boolean {
  return points.length > 0 && points.every((p) => typeof p._ts === "number" && p._ts > 0);
}

/**
 * A growth view has no reading for its first year (nothing to compare with), so the axis would
 * open on an empty stretch. Leading periods where no drawn series has a value are dropped.
 */
export function trimLeading(points: SeriesPoint[], names: string[]): SeriesPoint[] {
  const first = points.findIndex((p) => names.some((n) => valueOf(p, n) !== null));
  return first <= 0 ? (first === -1 ? [] : points) : points.slice(first);
}

/**
 * A missing period breaks the line instead of being bridged. Where two consecutive readings sit
 * more than 1.5× the usual step apart (the median step, so monthly and quarterly series both
 * work), a row with no values is placed between them. A straight segment across months nobody
 * measured would draw a confident shape that is not in the data.
 */
export function breakAtGaps(points: SeriesPoint[], names: string[]): SeriesPoint[] {
  if (!hasTimeAxis(points) || points.length < 3) return points;
  const steps = points.slice(1).map((p, i) => (p._ts as number) - (points[i]._ts as number));
  const median = [...steps].sort((a, b) => a - b)[Math.floor(steps.length / 2)];
  if (!(median > 0)) return points;
  const out: SeriesPoint[] = [points[0]];
  points.slice(1).forEach((p, i) => {
    if (steps[i] > median * 1.5) {
      const gap: SeriesPoint = { date: "", _ts: (points[i]._ts as number) + steps[i] / 2, _gap: true };
      names.forEach((n) => { gap[n] = null; });
      out.push(gap);
    }
    out.push(p);
  });
  return out;
}

/**
 * Where a line carries a dot: its latest reading, and any reading with no neighbour on either
 * side (a lone reading between two gaps draws nothing as a line, so without a dot it vanishes).
 * Every other reading is the line itself, with no bead on it.
 */
export function dotIndexes(points: SeriesPoint[], name: string): Set<number> {
  const has = points.map((p) => valueOf(p, name) !== null);
  const out = new Set<number>();
  has.forEach((h, i) => { if (h && !has[i - 1] && !has[i + 1]) out.add(i); });
  const last = has.lastIndexOf(true);
  if (last >= 0) out.add(last);
  return out;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "Oct 21", "Oct 2021" (and either with a suffix such as "·Q1") → ms at that month, UTC; else null. */
export function monthLabelTs(label: string): number | null {
  const m = /^([A-Z][a-z]{2})\s+(\d{2}|\d{4})\b/.exec(label.trim());
  if (!m) return null;
  const month = MONTHS.indexOf(m[1]);
  if (month < 0) return null;
  const year = m[2].length === 2 ? 2000 + Number(m[2]) : Number(m[2]);
  return Date.UTC(year, month, 1);
}

/** A time-axis tick: "Oct 2026". */
export function monthTick(ts: number): string {
  return new Date(ts).toLocaleDateString("en-IN", { month: "short", year: "numeric", timeZone: "UTC" });
}

/** A rate, signed: "+24.3%", "−" stays the minus the number carries. */
export function signedPct(v: number | null): string {
  if (v === null || !Number.isFinite(v)) return "—";
  return `${v > 0 ? "+" : ""}${v.toFixed(1)}%`;
}

/**
 * The y-axis is as wide as its longest label, not a fixed width: a fixed 96px took over a third
 * of a 375px chart for "28.0M". Measured on the largest magnitude the drawn series reach.
 */
export function axisWidth(points: SeriesPoint[], names: string[], format: (v: number) => string): number {
  let lo = 0, hi = 0;
  for (const p of points) for (const n of names) {
    const v = valueOf(p, n);
    if (v !== null) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
  }
  const longest = Math.max(format(hi).length, format(lo).length);
  // ~7.5px a character at the axis size, plus the gap recharts leaves before the tick text.
  // One character of headroom: a rounded tick can carry a digit more than the data (95 → 100).
  return Math.min(100, Math.max(40, Math.ceil((longest + 1) * 7.5) + 14));
}

/**
 * What a share is a share of: the series named "Total" when the chart carries one (the parts
 * would double-count it), otherwise the sum of the parts.
 */
export function shareDenominator(p: SeriesPoint, names: string[]): number {
  if (names.includes("Total")) return valueOf(p, "Total") ?? 0;
  return names.reduce((s, n) => s + (valueOf(p, n) ?? 0), 0);
}
