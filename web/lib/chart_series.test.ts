import { describe, it, expect } from "vitest";
import {
  breakAtGaps, dotIndexes, trimLeading, monthLabelTs, hasTimeAxis, axisWidth, shareDenominator,
  signedPct, type SeriesPoint,
} from "./chart_series";

const month = (y: number, m: number, v: number | null): SeriesPoint =>
  ({ date: `${y}-${m}`, _ts: Date.UTC(y, m, 1), A: v });

describe("breakAtGaps", () => {
  it("leaves an unbroken monthly run alone", () => {
    const pts = [month(2025, 0, 1), month(2025, 1, 2), month(2025, 2, 3), month(2025, 3, 4)];
    expect(breakAtGaps(pts, ["A"])).toHaveLength(4);
  });

  it("puts one empty row in a hole of missing months (SIBC Aug–Nov 2025)", () => {
    const pts = [month(2025, 5, 1), month(2025, 6, 2), month(2025, 11, 3), month(2026, 0, 4)];
    const out = breakAtGaps(pts, ["A"]);
    expect(out).toHaveLength(5);
    expect(out[2]._gap).toBe(true);
    expect(out[2].A).toBeNull();
  });

  it("does not break a quarterly series at every step (median step, not a month)", () => {
    const pts = [month(2025, 2, 1), month(2025, 5, 2), month(2025, 8, 3), month(2025, 11, 4)];
    expect(breakAtGaps(pts, ["A"])).toHaveLength(4);
  });

  it("does nothing without a time axis", () => {
    const pts: SeriesPoint[] = [{ date: "a", A: 1 }, { date: "b", A: 2 }, { date: "c", A: 3 }];
    expect(breakAtGaps(pts, ["A"])).toBe(pts);
  });
});

describe("dotIndexes", () => {
  it("dots the latest reading only, on an unbroken line", () => {
    const pts = [month(2025, 0, 1), month(2025, 1, 2), month(2025, 2, 3)];
    expect([...dotIndexes(pts, "A")]).toEqual([2]);
  });

  it("dots a lone reading between gaps, which would otherwise draw nothing", () => {
    const pts = [month(2025, 0, 1), month(2025, 1, null), month(2025, 2, 5), month(2025, 3, null), month(2025, 4, 2)];
    expect([...dotIndexes(pts, "A")].sort()).toEqual([0, 2, 4]);
  });

  it("dots the last reading even when trailing periods are empty", () => {
    const pts = [month(2025, 0, 1), month(2025, 1, 2), month(2025, 2, null)];
    expect(dotIndexes(pts, "A").has(1)).toBe(true);
  });
});

describe("trimLeading", () => {
  it("drops the first year of a growth view, where nothing has a value", () => {
    const pts = [month(2025, 0, null), month(2025, 1, null), month(2025, 2, 4.1)];
    expect(trimLeading(pts, ["A"])).toHaveLength(1);
  });
  it("returns nothing when no series has a value", () => {
    expect(trimLeading([month(2025, 0, null)], ["A"])).toEqual([]);
  });
});

describe("monthLabelTs", () => {
  it("reads both label styles the pipelines write", () => {
    expect(monthLabelTs("Oct 21")).toBe(Date.UTC(2021, 9, 1));
    expect(monthLabelTs("Oct 2026")).toBe(Date.UTC(2026, 9, 1));
    expect(monthLabelTs("Jun 26 ·Q1")).toBe(Date.UTC(2026, 5, 1));
  });
  it("refuses what is not a month, so the chart falls back to a category axis", () => {
    expect(monthLabelTs("FY26")).toBeNull();
    const pts: SeriesPoint[] = [{ date: "FY25", _ts: monthLabelTs("FY25") ?? undefined }];
    expect(hasTimeAxis(pts)).toBe(false);
  });
});

describe("axisWidth", () => {
  it("fits the label, not a fixed 96px", () => {
    const pts = [month(2025, 0, 28_000_000)];
    const short = axisWidth(pts, ["A"], (v) => `${(v / 1e6).toFixed(1)}M`);
    const long = axisWidth(pts, ["A"], () => "₹80.0 L Cr");
    expect(short).toBeLessThan(long);
    expect(short).toBeGreaterThanOrEqual(40);
    expect(long).toBeLessThanOrEqual(100);
  });
});

describe("shareDenominator", () => {
  it("is Total when the chart carries one, so the parts are not counted twice", () => {
    const p: SeriesPoint = { date: "x", Total: 100, A: 60, B: 40 };
    expect(shareDenominator(p, ["Total", "A", "B"])).toBe(100);
    expect(shareDenominator(p, ["A", "B"])).toBe(100);
  });
});

describe("signedPct", () => {
  it("signs growth the same on axis and tooltip", () => {
    expect(signedPct(24.31)).toBe("+24.3%");
    expect(signedPct(-3)).toBe("-3.0%");
    expect(signedPct(null)).toBe("—");
  });
});
