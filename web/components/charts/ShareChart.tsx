"use client";

// The one distribution chart (DASHBOARD_SPEC §22.3): stacked bars per period, in the page's
// units or as a share, with the latest period's split beneath. SIBC and payments, Read and
// Explore. The share is of "Total" when the chart carries one, else of the parts' sum.
import { useMemo, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import ChartLegend from "@/components/ChartLegend";
import { pickColor } from "@/lib/theme";
import type { AnnotationEffect } from "@/lib/types";
import { axisWidth, shareDenominator, valueOf, type SeriesPoint } from "@/lib/chart_series";
import { CHART_HEIGHT } from "./TimeSeriesChart";
import { FS, R } from "@/lib/tokens";

export interface ShareChartProps {
  points:       SeriesPoint[];
  seriesNames:  string[];
  mode:         "absolute" | "pct";
  /** A value in the page's units (absolute mode, and the table beneath). */
  format:       (v: number) => string;
  /** The table's value column: "Outstanding", "Latest". */
  valueLabel?:  string;
  colorOf?:     (name: string, index: number) => string;
  legend?:      "chips" | "key" | "none";
  hidden?:      Set<string>;
  emphasis?:    AnnotationEffect | null;
}

const pct = (v: number) => `${v.toFixed(1)}%`;

export default function ShareChart({
  points, seriesNames, mode, format, valueLabel = "Latest", colorOf = pickColor,
  legend = "none", hidden: pageHidden, emphasis,
}: ShareChartProps) {
  const [ownHidden, setOwnHidden] = useState<Set<string>>(new Set());
  const highlight = emphasis?.highlight ?? [];
  const focused = highlight.length > 0;
  const drawn = seriesNames.filter((n) =>
    (focused ? highlight.includes(n) : !ownHidden.has(n)) && !pageHidden?.has(n));
  const colour = (n: string) => colorOf(n, seriesNames.indexOf(n));

  const data = useMemo(() => mode === "absolute" ? points : points.map((p) => {
    const whole = shareDenominator(p, seriesNames);
    const row: SeriesPoint = { date: p.date, _ts: p._ts };
    seriesNames.forEach((n) => { row[n] = whole > 0 ? +(((valueOf(p, n) ?? 0) / whole) * 100).toFixed(1) : 0; });
    return row;
  }), [points, seriesNames, mode]);

  const axisFormat = mode === "absolute" ? format : (v: number) => `${v}%`;
  const latest = points[points.length - 1];
  const latestWhole = latest ? shareDenominator(latest, seriesNames) : 0;

  const toggle = (name: string) =>
    setOwnHidden((prev) => {
      const next = new Set(prev);
      next.has(name) ? next.delete(name) : next.add(name);
      return next;
    });
  const legendItems = seriesNames
    .filter((n) => !pageHidden?.has(n))
    .map((n) => ({ label: n, color: colour(n), active: drawn.includes(n) }));

  const th = "py-1.5 px-2 font-semibold uppercase tracking-wide";
  return (
    <div style={{ minWidth: 0 }}>
      {legend !== "none" && (
        <ChartLegend items={legendItems} onToggle={legend === "chips" && !focused ? toggle : undefined} />
      )}
      <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
        <BarChart data={data} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--grid)" />
          <XAxis dataKey="date" interval="preserveStartEnd" minTickGap={24}
                 tick={{ fontSize: FS.label, fill: "var(--font-muted)" }} tickLine={false} />
          <YAxis tickFormatter={axisFormat} domain={mode === "pct" ? [0, 100] : undefined}
                 width={mode === "pct" ? 40 : axisWidth(points, drawn, format)}
                 tick={{ fontSize: FS.label, fill: "var(--font-muted)" }} tickLine={false} axisLine={false} />
          <Tooltip
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            formatter={(v: any, name: any): [string, string] =>
              [mode === "absolute" ? format(Number(v) || 0) : pct(Number(v) || 0), String(name ?? "")]}
            contentStyle={{ background: "var(--bg-card)", border: "1px solid var(--border-card)",
                            borderRadius: R.md, fontSize: FS.note, color: "var(--font)" }} />
          {drawn.map((name) => (
            <Bar key={name} dataKey={name} stackId="a" fill={colour(name)} isAnimationActive={false}
                 fillOpacity={emphasis?.dim?.includes(name) ? 0.15 : 1} />
          ))}
        </BarChart>
      </ResponsiveContainer>

      {/* The latest period's split: what the last bar says, as numbers. */}
      {latest && (
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr style={{ borderBottom: "1px solid var(--border-card)" }}>
                <th className={`text-left ${th}`} style={{ color: "var(--font-muted)" }}>Segment</th>
                <th className={`text-right ${th}`} style={{ color: "var(--font-muted)" }}>{valueLabel}</th>
                <th className={`text-right ${th}`} style={{ color: "var(--font-muted)" }}>Share</th>
              </tr>
            </thead>
            <tbody>
              {drawn.filter((n) => n !== "Total").map((name) => {
                const v = valueOf(latest, name) ?? 0;
                return (
                  <tr key={name} style={{ borderBottom: "1px solid var(--border-card)" }}>
                    <td className="py-1.5 px-2">
                      <div className="flex items-center gap-1.5">
                        <span className="inline-block w-2.5 h-2.5 rounded-sm flex-shrink-0" style={{ background: colour(name) }} />
                        {name}
                      </div>
                    </td>
                    <td className="py-1.5 px-2 text-right font-mono">{format(v)}</td>
                    <td className="py-1.5 px-2 text-right font-mono">{latestWhole > 0 ? pct((v / latestWhole) * 100) : "—"}</td>
                  </tr>
                );
              })}
              <tr className="font-semibold" style={{ borderTop: "2px solid var(--border-card)" }}>
                <td className="py-1.5 px-2">Total</td>
                <td className="py-1.5 px-2 text-right font-mono">{format(latestWhole)}</td>
                <td className="py-1.5 px-2 text-right">100%</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
