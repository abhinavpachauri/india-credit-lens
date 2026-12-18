"use client";

// SIBC adapter — maps the credit Report + planes sidecar onto the shared RMModel, and renders the
// SIBC chart (TrendChart / DistributionChart). Dimension = section; subject = effect.highlight[0].

import { useMemo } from "react";
import type { Report, Annotation, ReportSection } from "@/lib/types";
import { organizeReadMode, type PlanesMap } from "@/lib/planes";
import type { StateMap } from "@/lib/state";
import { hasDeepReading } from "@/lib/opportunities";
import DeepReading from "./DeepReading";
import { SEC_COLORS } from "@/lib/theme";
import SectionCard from "@/components/SectionCard";
import TimeSeriesChart from "@/components/charts/TimeSeriesChart";
import ShareChart from "@/components/charts/ShareChart";
import ReadModeShell, { type CutRef } from "./ReadModeShell";
import type { CutTables, BankIndex } from "@/lib/table";
import { EYEBROW, type RMModel, type RMCard, type RMDimension } from "./parts";
import { FS } from "@/lib/tokens";
import { formatCr, sibcTrendView } from "@/lib/data";

/** The last non-null value of one series in a ChartPoint[]. */
/** Which Layer 1 cut each credit dimension owns (§17, one table per dimension after §20).
 *
 *  ONE each. A credit dimension is one measure over a hierarchy, so its depth comes from a
 *  row opening into its own cut (§19) — infrastructure's sub-types used to be listed here as
 *  a second table and are now reached by expanding the Infrastructure row, which is where a
 *  reader looks for them and where the parent's 31.5% stays on screen beside them.
 *
 *  Bank Credit owns none: it IS the top level, so there is nothing to decompose and the
 *  chart stays. Declared, never inferred from a label.
 */
const SIBC_CUTS: Record<string, CutRef[]> = {
  // No table, and the reason is DECLARED — a pane that simply has none reads as broken, the
  // same argument §16 makes for the state band's absent rows.
  bankCredit: [{
    stem: "sibc-bank-credit", title: "Bank credit",
    // Deliberately does NOT restate the band's own no-mix sentence directly above it: two
    // near-identical sentences stacked read as a stutter, not as emphasis.
    noTableNote: "So there is nothing here to decompose — this dimension shows the series "
      + "itself, and the sectors are one level down, in Main Sectors.",
  }],
  mainSectors: [{
    stem: "sibc-main", title: "Main sectors",
    // The four sectors do not add up to non-food credit, and RBI attributes the difference
    // to nothing. Stated rather than hidden — the alternative is a column that silently
    // fails to sum to 100.
    // The COVERAGE number is derived and rendered by CutTable from the stored row; this is
    // only the part no computation supplies — that RBI attributes the gap to nothing at all.
    footer: "The remainder is credit RBI attributes to no sector.",
  }],
  industryBySize:  [{ stem: "sibc-ind-size", title: "Industry" }],
  industryByType:  [{ stem: "sibc-industry-type", title: "Industry" }],
  services:        [{ stem: "sibc-services", title: "Services" }],
  personalLoans:   [{ stem: "sibc-pl", title: "Personal loans" }],
  prioritySector:  [{ stem: "sibc-psl", title: "Priority sector" }],
};
const sibcCutsFor = (dimId: string): CutRef[] => SIBC_CUTS[dimId] ?? [];

/** Each bank's credit (BANKWISE_SPEC phase 5): a second source shown as one more dimension of the
 *  credit page, on its own quarterly calendar. Its tables, band and bank breakouts come from the
 *  bank-wise sidecars; the measures and their order are declared there, in Python. */
export interface BanksView {
  tables: CutTables;
  state: StateMap;
  bankIndex: BankIndex;
  order: string[];
  asOf: string;            // "Jun 2026", rendered in Python
}
const BANKS_DIM = "banks";
const banksCutsFor = (b: BanksView) => (): CutRef[] =>
  b.order.filter((stem) => b.tables[stem]).map((stem) => ({
    stem,
    title: b.tables[stem].title ?? stem,
    measure: b.tables[stem].title ?? stem,
    metricKey: b.tables[stem].metric,
  }));

function lastValue(points: { date: string; [k: string]: string | number | null }[], name: string): number | null {
  for (let i = points.length - 1; i >= 0; i--) {
    const v = points[i]?.[name];
    if (typeof v === "number" && Number.isFinite(v)) return v;
  }
  return null;
}

/**
 * The parent's own numbers, kept — §15.6(a). Charting the sub-cut answers the card, but the
 * figures the reader had before (the parent's share of its section, and its growth) are real
 * and were the only thing on screen until now. They belong underneath as context, not gone.
 */
function ParentContext(
  { section, sub, color }: { section: ReportSection; sub: ReportSection; color: string },
) {
  const name = sub.parentLabel ?? "";
  const share = lastValue(section.absoluteData, name);
  // Out of the section's OWN total — the same denominator the chart above it uses, which
  // for a section built from childrenOf() is the sum of its children, not a separate row.
  const total = section.seriesNames.reduce(
    (t, n) => t + (n === "Total" ? 0 : (lastValue(section.absoluteData, n) ?? 0)), 0);
  const yoy = lastValue(section.growthData, name);
  if (share == null || !total) return null;
  return (
    <div className="mt-2" style={{ fontSize: FS.note, color: "var(--font-muted)" }}>
      <span style={{ color }}>{name}</span>{" is "}
      <strong>{((share / total) * 100).toFixed(1)}%</strong>{" of "}
      {section.pctLabel.replace(/^%\s*(of\s*)?/i, "") || section.title}
      {yoy != null && <>{", growing "}<strong>{yoy.toFixed(1)}%</strong>{" YoY"}</>}
      {" — the level above this chart."}
    </div>
  );
}

const modeLabel = (pm?: string | null) =>
  pm === "share" ? "Share" : pm === "yoy" ? "YoY" : pm === "fy" ? "FY" : "Absolute";

export default function SibcReadMode(
  { report, planes, state, tables, banks }:
    { report: Report; planes: PlanesMap; state: StateMap; tables: CutTables; banks?: BanksView },
) {
  const { model, annById, sectionById } = useMemo(() => {
    const org = organizeReadMode(report, planes);
    const readIds = new Set(org.reads.map((r) => r.card.id));
    const movedByDim = new Map<string, number>();
    for (const r of org.reads) movedByDim.set(r.section.id, (movedByDim.get(r.section.id) ?? 0) + 1);

    const annById = new Map<string, Annotation>();
    const sectionById = new Map<string, ReportSection>();

    const toCard = (a: Annotation, dimId: string): RMCard => {
      annById.set(a.id, a);
      return { id: a.id, title: a.title, body: a.body, implication: a.implication, chain: a.basis?.inferences, dimId, isRead: readIds.has(a.id) };
    };
    const dimensions: RMDimension[] = org.sections.map((sv) => {
      sectionById.set(sv.section.id, sv.section);
      return {
        id: sv.section.id, title: sv.section.title, icon: sv.section.icon,
        color: SEC_COLORS[sv.section.accentIndex] ?? "#4e8ef7",
        cardCount: sv.cardCount, moved: movedByDim.get(sv.section.id) ?? 0,
        subjects: sv.subjects.map((s) => ({ name: s.name, cards: s.cards.map((a) => toCard(a, sv.section.id)) })),
        compositionTitles: sv.compositionCards.map((c) => c.title),
      };
    });
    const reads = org.reads.map((r) => ({
      id: r.card.id, title: r.card.title, dimId: r.section.id, dimTitle: r.section.title,
      color: SEC_COLORS[r.section.accentIndex] ?? "#4e8ef7", reason: r.reason, direction: r.direction,
      mode: modeLabel(r.card.preferredMode),
    }));
    // The Banks tile only when its sidecars arrived: a tile that opens onto nothing reads as broken.
    if (banks && Object.keys(banks.tables).length) {
      dimensions.push({
        id: BANKS_DIM, title: "Banks", icon: "🏦", color: "#8c6bd6",
        cardCount: 0, moved: 0, subjects: [], compositionTitles: [],
        asOf: `${banks.asOf} · quarterly`, noNews: true,
      });
    }
    const model: RMModel = { reads, dimensions };
    return { model, annById, sectionById };
  }, [report, planes, banks]);

  const allTables = useMemo(() => (banks ? { ...tables, ...banks.tables } : tables), [tables, banks]);
  const allState = useMemo(
    () => (banks ? { ...state, [BANKS_DIM]: banks.state[BANKS_DIM] ?? [] } : state), [state, banks]);
  const cutsFor = useMemo(() => {
    const forBanks = banks ? banksCutsFor(banks) : () => [];
    return (dimId: string) => (dimId === BANKS_DIM ? forBanks() : sibcCutsFor(dimId));
  }, [banks]);

  /**
   * The chart for one card — DASHBOARD_SPEC §15.6(a).
   *
   * A card computed over a sub-cut (the children of one industry, one service line) is charted
   * on that cut, not on its parent's level. The parent's own figures move to a footer line, so
   * the number the reader sees today is kept as context instead of being replaced by a rival.
   */
  function renderChart(card: RMCard, dim: RMDimension) {
    const ann = annById.get(card.id);
    const section = sectionById.get(dim.id);
    if (!section) return null;

    // §15.5: resolve, or render the section as it is. Never quietly substitute an ancestor
    // and present it as the card's evidence — that silent fallback is the whole defect.
    const cut = ann?.effect?.cut;
    const sub = cut?.parent_code ? section.subCuts?.[cut.parent_code] : undefined;
    const chart = sub ?? section;

    const pm = ann?.preferredMode ?? null;
    const isDist = pm === "share";
    const trendMode: "absolute" | "yoy" | "fy" = pm === "yoy" || pm === "fy" ? pm : "absolute";
    const denom = sub ? `% of ${sub.parentLabel}` : "% share";
    const label = isDist ? `📊 Distribution · ${denom}`
      : `📈 Trend · ${trendMode === "yoy" ? "YoY %" : trendMode === "fy" ? "FY cumulative" : "₹ absolute"}`;

    // On a sub-cut the card names its own children, not the parent the generator had to
    // fall back to while no chart could draw them (§15.4).
    const effect = sub ? { ...(ann?.effect ?? {}), highlight: undefined } : (ann?.effect ?? null);
    const view = sibcTrendView(chart, trendMode);

    return (
      <>
        <div className="mb-3 flex flex-wrap items-baseline gap-x-3 gap-y-1"
             style={{ fontSize: FS.note, fontWeight: 600, color: "var(--font-muted)" }}>
          <span>{label}</span>
          {sub && (
            <span style={{ fontWeight: 500, color: dim.color }}>
              {sub.parentLabel} · {sub.seriesNames.length - 1} sub-types
            </span>
          )}
        </div>
        <SectionCard accentColor={dim.color} bare>
          {/*
            Keyed by the chart's own id: a sub-cut is a different set of series, and
            the chart seeds its hidden-series state once via useState, so without a
            remount the sub-cut inherits whichever toggles the parent chart was left
            in — which is how its "Total" line came back after being defaulted off.
            Same id within a section, so switching cards still keeps the reader's own
            legend toggles.
          */}
          {isDist ? (
            <ShareChart key={chart.id} points={chart.absoluteData} mode="pct" format={(v) => formatCr(v)}
              seriesNames={chart.distributionSeriesNames ?? chart.seriesNames}
              valueLabel="Outstanding" legend="chips" emphasis={effect} />
          ) : (
            <TimeSeriesChart key={chart.id} points={view.points} seriesNames={chart.seriesNames}
              axisFormat={view.axis} tipFormat={view.tip} legend="chips"
              initialHidden={chart.defaultHiddenSeries} emphasis={effect} />
          )}
        </SectionCard>
        {sub && <ParentContext section={section} sub={sub} color={dim.color} />}
      </>
    );
  }

  const dimTitle = (dimId: string) => model.dimensions.find((d) => d.id === dimId)?.title ?? "";
  const hasDeep = (dimId: string) => hasDeepReading("sibc", dimId, dimTitle(dimId));
  function renderDeep(dimId: string, color: string) {
    return (
      <DeepReading pipeline="sibc" sectionId={dimId} sectionTitle={dimTitle(dimId)}
                   color={color} otherLabel="payments" />
    );
  }

  const period = report.latestDate?.split(" ")[0] ?? "period";
  return (
    <ReadModeShell model={model} homeLabel="Credit dashboard" period={period} state={allState}
                   tables={allTables} cutsFor={cutsFor} bankIndex={banks?.bankIndex}
                   renderChart={renderChart} hasDeep={hasDeep} renderDeep={renderDeep} />
  );
}
