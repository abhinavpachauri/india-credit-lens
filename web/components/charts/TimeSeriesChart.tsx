"use client";

// The one trend chart (DASHBOARD_SPEC §22.3). SIBC, payments and the table-row chart all draw
// through it, in Read and in Explore. A page passes its points, its series and how to write a
// value in its own units; how a line looks, where it breaks and where it carries a dot are the
// rules in lib/chart_series.ts, the same on every page.
import { useMemo, useState } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine,
} from "recharts";
import ChartLegend from "@/components/ChartLegend";
import { pickColor } from "@/lib/theme";
import type { AnnotationEffect } from "@/lib/types";
import {
  axisWidth, breakAtGaps, dotIndexes, hasTimeAxis, monthTick, trimLeading, valueOf,
  type SeriesPoint,
} from "@/lib/chart_series";
import { FS, R } from "@/lib/tokens";

export const CHART_HEIGHT = 280;

export interface TimeSeriesChartProps {
  points:      SeriesPoint[];
  seriesNames: string[];
  /** A value in the page's units, for the axis. */
  axisFormat:  (v: number) => string;
  /** A value for the tooltip; defaults to axisFormat. The row chart places Python's strings. */
  tipFormat?:  (v: number, name: string, point: SeriesPoint) => string;
  colorOf?:    (name: string, index: number) => string;
  /**
   * chips: clickable chips inside the frame (the reader toggles lines);
   * key:   the same chips, locked — names the colours when the page's own controls toggle;
   * none:  the page draws its own legend.
   */
  legend?:        "chips" | "key" | "none";
  initialHidden?: string[];
  /** Hidden by the page's own controls (payments' group toggles). */
  hidden?:        Set<string>;
  /** A card's emphasis: highlighted lines alone are drawn; dimmed fade; dashed dash. */
  emphasis?:      AnnotationEffect | null;
  /** The line the chart is about, drawn heavier than the ones compared with it. */
  primary?:       string;
  /** Vertical rules at a period, by its label (a merger). */
  markers?:       { at: string }[];
}

export default function TimeSeriesChart({
  points, seriesNames, axisFormat, tipFormat, colorOf = pickColor,
  legend = "none", initialHidden, hidden: pageHidden, emphasis, primary, markers = [],
}: TimeSeriesChartProps) {
  const [ownHidden, setOwnHidden] = useState<Set<string>>(() => new Set(initialHidden ?? []));

  const highlight = emphasis?.highlight ?? [];
  const focused = highlight.length > 0;
  // A card's highlight decides what is drawn; otherwise the reader's toggles and the page's do.
  const drawn = seriesNames.filter((n) =>
    focused ? highlight.includes(n) : !ownHidden.has(n) && !pageHidden?.has(n));

  const data = useMemo(
    () => breakAtGaps(trimLeading(points, drawn), drawn),
    // drawn is derived from props and state already listed
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [points, drawn.join("\u0000")],
  );
  const timeAxis = hasTimeAxis(data);
  const ticks = useMemo(() => data.filter((p) => !p._gap).map((p) => p._ts as number), [data]);
  const yWidth = axisWidth(data, drawn, axisFormat);
  const colour = (n: string) => colorOf(n, seriesNames.indexOf(n));

  const toggle = (name: string) =>
    setOwnHidden((prev) => {
      const next = new Set(prev);
      next.has(name) ? next.delete(name) : next.add(name);
      return next;
    });
  const legendItems = seriesNames
    .filter((n) => !pageHidden?.has(n))
    .map((n) => ({ label: n, color: colour(n), active: drawn.includes(n) }));

  const markerX = (at: string) => timeAxis ? data.find((p) => p.date === at)?._ts : at;

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const Tip = ({ active, payload }: any) => {
    if (!active || !payload?.length) return null;
    const point = payload[0].payload as SeriesPoint;
    if (point._gap) return null;
    return (
      <div style={{ background: "var(--bg-card)", border: "1px solid var(--border-card)", borderRadius: R.md,
                    fontSize: FS.note, color: "var(--font)", padding: "10px 14px",
                    // A long series name wraps instead of pushing the box off a 375px chart.
                    // On a phone a chart inside a pane is ~240px wide: half the screen leaves room.
                    maxWidth: "min(240px, 50vw)", whiteSpace: "normal" }}>
        <p style={{ marginBottom: 4, fontWeight: 600 }}>
          {point.date || (point._ts ? monthTick(point._ts) : "")}
        </p>
        {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
        {payload.map((item: any) => {
          const name = String(item.dataKey);
          const v = valueOf(point, name);
          return (
            <p key={name} style={{ color: item.color, margin: "2px 0" }}>
              {name}: {v === null ? "—" : (tipFormat ?? axisFormat)(v, name, point)}
            </p>
          );
        })}
        {point._sourceDate && (
          <p style={{ color: "var(--font-muted)", fontSize: FS.meta, marginTop: 6, fontStyle: "italic",
                      borderTop: "1px solid var(--border-card)", paddingTop: 4 }}>
            Published: {point._sourceDate}
          </p>
        )}
      </div>
    );
  };

  return (
    <div style={{ minWidth: 0 }}>
      {legend !== "none" && (
        <ChartLegend items={legendItems} onToggle={legend === "chips" && !focused ? toggle : undefined} />
      )}
      <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--grid)" />
          {timeAxis ? (
            <XAxis dataKey="_ts" type="number" scale="time" domain={["dataMin", "dataMax"]} ticks={ticks}
                   tickFormatter={monthTick} interval="preserveStartEnd" minTickGap={24}
                   tick={{ fontSize: FS.label, fill: "var(--font-muted)" }} tickLine={false} />
          ) : (
            <XAxis dataKey="date" interval="preserveStartEnd" minTickGap={24}
                   tick={{ fontSize: FS.label, fill: "var(--font-muted)" }} tickLine={false} />
          )}
          <YAxis tickFormatter={axisFormat} width={yWidth}
                 tick={{ fontSize: FS.label, fill: "var(--font-muted)" }} tickLine={false} axisLine={false} />
          <Tooltip content={<Tip />} />
          {markers.map((m) => {
            const x = markerX(m.at);
            return x === undefined ? null
              : <ReferenceLine key={m.at} x={x} stroke="var(--font-muted)" strokeDasharray="3 3" />;
          })}
          {drawn.map((name) => {
            const dots = dotIndexes(data, name);
            const dim = emphasis?.dim?.includes(name) ?? false;
            const width = primary ? (name === primary ? 2.5 : 1.5) : focused ? 2.5 : 2;
            return (
              <Line key={name} type="linear" dataKey={name} stroke={colour(name)} strokeWidth={width}
                    strokeDasharray={emphasis?.dash?.includes(name) ? "5 5" : undefined}
                    strokeOpacity={dim ? 0.15 : 1}
                    // eslint-disable-next-line @typescript-eslint/no-explicit-any
                    dot={(props: any) => dots.has(props.index)
                      ? <circle key={props.index} cx={props.cx} cy={props.cy} r={3.5} fill={colour(name)} stroke="var(--bg-card)" strokeWidth={1} />
                      : <g key={props.index} />}
                    activeDot={{ r: 5 }} connectNulls={false} isAnimationActive={false} />
            );
          })}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
