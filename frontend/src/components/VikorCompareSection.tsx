import React, { useMemo, useState } from "react";
import ReactECharts from "echarts-for-react";
import {
  Activity,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  CheckCircle2,
  GitCompare,
  Info,
  Scale,
  ShieldAlert,
  Trophy,
} from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { chartAxisColor, chartGridColor, chartLabelStyle, escapeHtml, wrapChartLabel } from "../lib/utils";
import { VikorCompareSummary, VikorCompareWeightRow, VikorContextCompareMetric } from "../types/api";
import { MathSym } from "./MathSym";

export interface NormalizedVikorRow {
  rowKey: string;
  id: string;
  rank: number;
  score: number;
  rawScores: Record<string, number | number[]> | null;
  intermediates: Record<string, number | string> | null;
}

export type VikorSortColumn = "rank" | "id" | "score";
export type SortDirection = "asc" | "desc";
export type VikorViewTab = "crisp_ahp" | "fuzzy_ahp" | "comparison";

type CompareSortCol =
  | "id"
  | "rank_ahp"
  | "score_ahp"
  | "rank_fahp"
  | "score_fahp"
  | "rank_diff"
  | "score_diff";

const BAR_CHART_LIMIT = 15;

// The same views serve VIKOR and TOPSIS; only the score, its intermediates and VIKOR's compromise check differ
export type RankingMethod = "VIKOR" | "TOPSIS";

interface MethodText {
  scoreName: string;
  scoreSymbol: string;
  scoreHeader: string;
  metricHeader: string;
  metricKeys: string[];
  weightNote: (vikorV: number) => string;
  comparisonMeasures: string;
}

const METHOD_TEXT: Record<RankingMethod, MethodText> = {
  VIKOR: {
    scoreName: "VIKOR Score",
    scoreSymbol: "1−Q",
    scoreHeader: "Score (1−Q)",
    metricHeader: "S | R | Q",
    metricKeys: ["S", "R", "Q"],
    weightNote: (vikorV) => `Compromise v = ${vikorV.toFixed(2)}`,
    comparisonMeasures: "top-k overlap, compromise acceptance sets (C1 & C2), and rank shift",
  },
  TOPSIS: {
    scoreName: "TOPSIS Score",
    scoreSymbol: "Closeness",
    scoreHeader: "Closeness",
    metricHeader: "d⁺ | d⁻",
    metricKeys: ["d_plus", "d_minus"],
    weightNote: () => "Relative closeness to the ideal solution",
    comparisonMeasures: "top-k overlap, and rank shift",
  },
};

const formatIntermediates = (intermediates: Record<string, number | string> | null | undefined, keys: string[]) =>
  intermediates ? keys.map((k) => Number(intermediates[k] ?? 0).toFixed(3)).join(" | ") : "-";

// The fields both methods' comparison rows share
export interface ComparisonRowLike {
  id: string;
  context: string;
  score_ahp: number;
  rank_ahp: number;
  score_fahp: number;
  rank_fahp: number;
  rank_diff: number;
  score_diff: number;
}

interface CompromiseCardProps {
  title: string;
  contextLabel?: string;
  data?: Record<string, any> | null;
  isAhp: boolean;
}

const VikorCompromiseCard: React.FC<CompromiseCardProps> = ({ title, contextLabel, data, isAhp }) => {
  if (!data) return null;
  const c1 = Boolean(data.condition_1);
  const c2 = Boolean(data.condition_2);
  const group: string[] = Array.isArray(data.group) ? data.group : [];
  const status = String(data.status ?? "unique");

  return (
    <div
      className={`p-3.5 rounded-xl border ${
        isAhp
          ? "bg-blue-50/40 border-blue-200/80 dark:bg-blue-950/20 dark:border-blue-900/60"
          : "bg-emerald-50/40 border-emerald-200/80 dark:bg-emerald-950/20 dark:border-emerald-900/60"
      } space-y-2 text-xs`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-bold text-slate-800 dark:text-slate-100">{title}</span>
        <span className="shrink-0 whitespace-nowrap text-[10px] font-mono px-2 py-0.5 rounded bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300">
          {contextLabel ? `${contextLabel} · ` : ""}
          {status}
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-3 text-[11px]">
        <span className="inline-flex items-center gap-1">
          {c1 ? (
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
          ) : (
            <ShieldAlert className="w-3.5 h-3.5 text-amber-600" />
          )}
          <span>
            C1 Advantage: <strong>{c1 ? "Met" : "Not Met"}</strong>
          </span>
        </span>
        <span className="inline-flex items-center gap-1">
          {c2 ? (
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
          ) : (
            <ShieldAlert className="w-3.5 h-3.5 text-amber-600" />
          )}
          <span>
            C2 Stability: <strong>{c2 ? "Met" : "Not Met"}</strong>
          </span>
        </span>
        {typeof data.dq === "number" && (
          <span className="font-mono text-slate-500">DQ={data.dq.toFixed(4)}</span>
        )}
      </div>
      <div className="text-[11px] text-slate-600 dark:text-slate-300">
        <span className="font-semibold">Compromise Set:</span>{" "}
        {group.length > 0 ? group.join(", ") : "-"}
      </div>
    </div>
  );
};

const renderRankBadge = (rank: number) => (
  <span
    className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-[11px] font-bold ${
      rank === 1
        ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300"
        : rank === 2
        ? "bg-slate-200 text-slate-800 dark:bg-slate-800 dark:text-slate-300"
        : rank === 3
        ? "bg-amber-50 text-amber-900 dark:bg-amber-950/60 dark:text-amber-400"
        : "text-slate-600 dark:text-slate-400"
    }`}
  >
    {rank}
  </span>
);

const sortVikorRows = (rows: NormalizedVikorRow[], sortCol: VikorSortColumn, sortDir: SortDirection) => {
  const dir = sortDir === "asc" ? 1 : -1;
  return [...rows].sort((a, b) => {
    if (sortCol === "rank") {
      if (a.rank !== b.rank) return (a.rank - b.rank) * dir;
      return a.id.localeCompare(b.id);
    }
    if (sortCol === "score") {
      if (a.score !== b.score) return (a.score - b.score) * dir;
      return a.rank - b.rank;
    }
    return a.id.localeCompare(b.id) * dir;
  });
};

interface PanelProps {
  method: RankingMethod;
  variant: "ahp" | "fahp";
  rows: NormalizedVikorRow[];
  weightsMap: Record<string, number>;
  weightOriginLabel: string;
  compromiseData?: Record<string, any> | null;
  compromiseContextLabel?: string;
  isSupplier: boolean;
  vikorV: number;
  sortCol: VikorSortColumn;
  sortDir: SortDirection;
  onToggleSort: (col: VikorSortColumn) => void;
  onHoverRow: (row: NormalizedVikorRow, e: React.MouseEvent, methodLabel: string, wMap: Record<string, number>) => void;
  onMoveHover: (e: React.MouseEvent) => void;
  onLeaveHover: () => void;
}

const VikorSinglePanel: React.FC<PanelProps> = ({
  method,
  variant,
  rows,
  weightsMap,
  weightOriginLabel,
  compromiseData,
  compromiseContextLabel,
  isSupplier,
  vikorV,
  sortCol,
  sortDir,
  onToggleSort,
  onHoverRow,
  onMoveHover,
  onLeaveHover,
}) => {
  const { theme } = useTheme();
  const axisColor = chartAxisColor(theme);
  const gridColor = chartGridColor(theme);

  const isAhp = variant === "ahp";
  const text = METHOD_TEXT[method];
  const methodLabel = isAhp ? `${method} · Crisp AHP` : `${method} · Fuzzy AHP`;

  const displayedRows = useMemo(() => sortVikorRows(rows, sortCol, sortDir), [rows, sortCol, sortDir]);
  const podiumRows = useMemo(
    () => [...rows].sort((a, b) => a.rank - b.rank || a.id.localeCompare(b.id)).slice(0, 3),
    [rows]
  );
  const sortedForBar = useMemo(
    () => [...rows].sort((a, b) => a.rank - b.rank || a.id.localeCompare(b.id)).slice(0, BAR_CHART_LIMIT).reverse(),
    [rows]
  );

  const barChartOption = {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: { left: "3%", right: "18%", bottom: "4%", top: "4%", containLabel: true },
    xAxis: {
      type: "value",
      min: 0,
      max: 1,
      splitNumber: 3,
      axisLabel: { color: axisColor, hideOverlap: true },
      splitLine: { lineStyle: { color: gridColor } },
    },
    yAxis: {
      type: "category",
      data: sortedForBar.map((r) => r.id),
      axisLabel: { formatter: (name: string) => wrapChartLabel(name), interval: 0, color: axisColor, fontSize: 10 },
    },
    series: [
      {
        name: isAhp ? `${text.scoreName} (Crisp AHP)` : `${text.scoreName} (Fuzzy AHP)`,
        type: "bar",
        data: sortedForBar.map((r) => r.score),
        itemStyle: {
          color: isAhp ? "#2563eb" : "#059669",
          borderRadius: [0, 4, 4, 0],
        },
        label: {
          show: true,
          position: "right",
          formatter: (p: any) => Number(p.value).toFixed(4),
          fontSize: 10,
          fontWeight: "bold",
          ...chartLabelStyle(theme),
        },
      },
    ],
  };

  const renderSortIcon = (col: VikorSortColumn) => {
    if (sortCol !== col) return <ArrowUpDown className="w-3 h-3 opacity-40 inline ml-1" />;
    return sortDir === "asc" ? (
      <ArrowUp className="w-3 h-3 text-brand-600 dark:text-brand-400 inline ml-1" />
    ) : (
      <ArrowDown className="w-3 h-3 text-brand-600 dark:text-brand-400 inline ml-1" />
    );
  };

  return (
    <div
      className={`p-5 bg-white border-2 ${
        isAhp
          ? "border-blue-200/80 dark:border-blue-900/60"
          : "border-emerald-200/80 dark:border-emerald-900/60"
      } rounded-2xl shadow-sm dark:bg-slate-900 space-y-4`}
    >
      {/* Panel Header */}
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-100 dark:border-slate-800 pb-3">
        <div>
          <span
            className={`px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded ${
              isAhp
                ? "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300"
                : "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
            }`}
          >
            {isAhp ? "Traditional Crisp AHP Weights" : "Fuzzy AHP Weights"}
          </span>
          <h3 className="text-base font-bold text-slate-900 dark:text-white mt-1">
            {isAhp ? `${method} Ranking with Crisp AHP` : `${method} Ranking with Fuzzy AHP`}
          </h3>
          <p className="text-[11px] text-slate-500">
            {isAhp
              ? `Principal eigenvector criteria weights · ${text.weightNote(vikorV)}`
              : `Buckley TFN centroid defuzzified weights · ${text.weightNote(vikorV)}`}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 font-medium">
            {weightOriginLabel}
          </span>
          <span className="font-mono px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
            {rows.length} rows
          </span>
        </div>
      </div>

      {/* Top 3 Podium */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        {podiumRows.map((r, idx) => (
          <div
            key={r.rowKey}
            onMouseEnter={(e) => onHoverRow(r, e, methodLabel, weightsMap)}
            onMouseMove={onMoveHover}
            onMouseLeave={onLeaveHover}
            className={`p-3 rounded-xl border cursor-pointer transition-all hover:shadow-md ${
              idx === 0
                ? isAhp
                  ? "bg-blue-50/70 border-blue-200 dark:bg-blue-950/30 dark:border-blue-800"
                  : "bg-emerald-50/70 border-emerald-200 dark:bg-emerald-950/30 dark:border-emerald-800"
                : "bg-slate-50/70 border-slate-200 dark:bg-slate-800/40 dark:border-slate-700"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                #{r.rank} {idx === 0 ? "Winner" : idx === 1 ? "Runner-Up" : "Finalist"}
              </span>
              <Trophy
                className={`w-3.5 h-3.5 ${
                  idx === 0 ? "text-amber-500" : idx === 1 ? "text-slate-400" : "text-amber-700"
                }`}
              />
            </div>
            <div className="text-xs font-bold text-slate-900 dark:text-white truncate mt-0.5">{r.id}</div>
            <div
              className={`text-xs font-mono font-bold mt-0.5 ${
                isAhp ? "text-blue-700 dark:text-blue-300" : "text-emerald-700 dark:text-emerald-300"
              }`}
            >
              {text.scoreSymbol}: {r.score.toFixed(4)}
            </div>
          </div>
        ))}
      </div>

      {/* Ranked Table & Score Hierarchy Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-7 border border-slate-200 rounded-xl overflow-x-auto max-h-[460px] overflow-y-auto dark:border-slate-800">
          <table className="w-full text-left border-collapse text-xs">
            <thead className="sticky top-0 z-10 bg-slate-100 dark:bg-slate-800">
              <tr className="border-b border-slate-200 dark:border-slate-700 text-[11px]">
                <th className="p-2.5 w-14 text-center font-bold text-slate-700 dark:text-slate-300">
                  <button type="button" onClick={() => onToggleSort("rank")} className="inline-flex items-center">
                    Rank{renderSortIcon("rank")}
                  </button>
                </th>
                <th className="p-2.5 font-bold text-slate-700 dark:text-slate-300">
                  <button type="button" onClick={() => onToggleSort("id")} className="inline-flex items-center">
                    {isSupplier ? "Supplier" : "Alternative"}
                    {renderSortIcon("id")}
                  </button>
                </th>
                <th className="p-2.5 text-right font-bold text-slate-700 dark:text-slate-300">
                  <button
                    type="button"
                    onClick={() => onToggleSort("score")}
                    className="inline-flex items-center justify-end"
                  >
                    {text.scoreHeader}{renderSortIcon("score")}
                  </button>
                </th>
                <th className="p-2.5 text-right font-bold text-slate-700 dark:text-slate-300">{text.metricHeader}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {displayedRows.map((r) => (
                <tr
                  key={r.rowKey}
                  onMouseEnter={(e) => onHoverRow(r, e, methodLabel, weightsMap)}
                  onMouseMove={onMoveHover}
                  onMouseLeave={onLeaveHover}
                  className="hover:bg-slate-50/90 dark:hover:bg-slate-800/70 cursor-pointer transition-colors"
                >
                  <td className="p-2.5 text-center">{renderRankBadge(r.rank)}</td>
                  <td className="p-2.5">
                    <div className="font-semibold text-slate-800 dark:text-slate-200">{r.id}</div>
                  </td>
                  <td
                    className={`p-2.5 font-mono font-bold text-right ${
                      isAhp ? "text-blue-700 dark:text-blue-300" : "text-emerald-700 dark:text-emerald-300"
                    }`}
                  >
                    {r.score.toFixed(4)}
                  </td>
                  <td className="p-2.5 text-[10px] text-right font-mono text-slate-500 whitespace-nowrap">
                    {formatIntermediates(r.intermediates, text.metricKeys)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Score Hierarchy Bar Chart */}
        <div className="lg:col-span-5 p-4 border border-slate-200 rounded-xl dark:border-slate-800 space-y-3">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Score Hierarchy{rows.length > BAR_CHART_LIMIT ? ` (Top ${BAR_CHART_LIMIT})` : ""}
          </h4>
          <div className="h-[390px]">
            <ReactECharts
              option={barChartOption}
              notMerge={true}
              lazyUpdate={true}
              style={{ height: "100%", width: "100%" }}
            />
          </div>
        </div>
      </div>

      {/* Compromise Acceptance Check (C1 & C2), VIKOR only */}
      {method === "VIKOR" && (
      <VikorCompromiseCard
        title={isAhp ? "Crisp AHP Compromise Check (C1 & C2)" : "Fuzzy AHP Compromise Check (C1 & C2)"}
        contextLabel={compromiseContextLabel}
        data={compromiseData}
        isAhp={isAhp}
      />
      )}
    </div>
  );
};

export interface VikorCompareSectionProps {
  method?: RankingMethod;
  viewTab: VikorViewTab;
  isSupplier: boolean;
  vikorV: number;
  weightOriginLabel: string;
  ahpRows: NormalizedVikorRow[];
  fahpRows: NormalizedVikorRow[];
  weightsAhp: Record<string, number>;
  weightsFahp: Record<string, number>;
  weightComparison: VikorCompareWeightRow[];
  comparisonRows: ComparisonRowLike[];
  contextMetrics: VikorContextCompareMetric[];
  summary: VikorCompareSummary;
  sortCol: VikorSortColumn;
  sortDir: SortDirection;
  onToggleSort: (col: VikorSortColumn) => void;
  onHoverRow: (row: NormalizedVikorRow, e: React.MouseEvent, methodLabel: string, wMap: Record<string, number>) => void;
  onMoveHover: (e: React.MouseEvent) => void;
  onLeaveHover: () => void;
}

export const VikorCompareSection: React.FC<VikorCompareSectionProps> = ({
  method = "VIKOR",
  viewTab,
  isSupplier,
  vikorV,
  weightOriginLabel,
  ahpRows,
  fahpRows,
  weightsAhp,
  weightsFahp,
  weightComparison,
  comparisonRows,
  contextMetrics,
  summary,
  sortCol,
  sortDir,
  onToggleSort,
  onHoverRow,
  onMoveHover,
  onLeaveHover,
}) => {
  const { theme } = useTheme();
  const axisColor = chartAxisColor(theme);
  const gridColor = chartGridColor(theme);

  const text = METHOD_TEXT[method];
  // Each row's own intermediates (S, R, Q or d+, d-), looked up by alternative
  const ahpById = useMemo(() => new Map(ahpRows.map((r) => [r.id, r])), [ahpRows]);
  const fahpById = useMemo(() => new Map(fahpRows.map((r) => [r.id, r])), [fahpRows]);
  const [cmpSortCol, setCmpSortCol] = useState<CompareSortCol>("rank_fahp");
  const [cmpSortDir, setCmpSortDir] = useState<SortDirection>("asc");

  const handleToggleCmpSort = (col: CompareSortCol) => {
    if (cmpSortCol === col) {
      setCmpSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setCmpSortCol(col);
      setCmpSortDir(
        col === "score_ahp" || col === "score_fahp" || col === "score_diff" || col === "rank_diff"
          ? "desc"
          : "asc"
      );
    }
  };

  const renderCmpSortIcon = (col: CompareSortCol) => {
    if (cmpSortCol !== col) return <ArrowUpDown className="w-3 h-3 opacity-40 inline ml-1" />;
    return cmpSortDir === "asc" ? (
      <ArrowUp className="w-3 h-3 text-brand-600 dark:text-brand-400 inline ml-1" />
    ) : (
      <ArrowDown className="w-3 h-3 text-brand-600 dark:text-brand-400 inline ml-1" />
    );
  };

  const sortedCompRows = useMemo(() => {
    const dir = cmpSortDir === "asc" ? 1 : -1;
    return [...comparisonRows].sort((a, b) => {
      if (cmpSortCol === "id") return a.id.localeCompare(b.id) * dir;
      if (cmpSortCol === "rank_ahp") return (a.rank_ahp - b.rank_ahp) * dir || a.id.localeCompare(b.id);
      if (cmpSortCol === "score_ahp") return (a.score_ahp - b.score_ahp) * dir;
      if (cmpSortCol === "rank_fahp") return (a.rank_fahp - b.rank_fahp) * dir || a.id.localeCompare(b.id);
      if (cmpSortCol === "score_fahp") return (a.score_fahp - b.score_fahp) * dir;
      if (cmpSortCol === "rank_diff") return (a.rank_diff - b.rank_diff) * dir;
      return (a.score_diff - b.score_diff) * dir;
    });
  }, [comparisonRows, cmpSortCol, cmpSortDir]);

  const topChartRows = useMemo(
    () => [...comparisonRows].sort((a, b) => a.rank_fahp - b.rank_fahp || a.id.localeCompare(b.id)).slice(0, 12),
    [comparisonRows]
  );

  const pairedChartOption = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (params: any) => {
        if (!Array.isArray(params) || params.length === 0) return "";
        const id = params[0].name;
        const row = topChartRows.find((r) => r.id === id);
        const lines = [`<b>${escapeHtml(id)}</b>`];
        params.forEach((p: any) => {
          lines.push(`${escapeHtml(p.seriesName)}: <b>${Number(p.value).toFixed(4)}</b>`);
        });
        if (row) {
          lines.push(
            `Ranks: Crisp AHP <b>#${row.rank_ahp}</b> vs. Fuzzy AHP <b>#${row.rank_fahp}</b> (Δ=${
              row.rank_diff > 0 ? `+${row.rank_diff}` : row.rank_diff
            })`
          );
        }
        return lines.join("<br/>");
      },
    },
    legend: {
      data: [`${text.scoreName} (Crisp AHP)`, `${text.scoreName} (Fuzzy AHP)`],
      bottom: 0,
      textStyle: { color: axisColor, fontSize: 11, fontWeight: 600 },
    },
    grid: { left: "3%", right: "10%", bottom: "14%", top: "4%", containLabel: true },
    xAxis: {
      type: "value",
      min: 0,
      max: 1,
      axisLabel: { color: axisColor },
      splitLine: { lineStyle: { color: gridColor } },
    },
    yAxis: {
      type: "category",
      data: [...topChartRows].reverse().map((r) => r.id),
      axisLabel: {
        formatter: (name: string) => wrapChartLabel(name),
        interval: 0,
        color: axisColor,
        fontSize: 10,
      },
    },
    series: [
      {
        name: `${text.scoreName} (Crisp AHP)`,
        type: "bar",
        data: [...topChartRows].reverse().map((r) => r.score_ahp),
        itemStyle: { color: "#3b82f6", borderRadius: [0, 3, 3, 0] },
      },
      {
        name: `${text.scoreName} (Fuzzy AHP)`,
        type: "bar",
        data: [...topChartRows].reverse().map((r) => r.score_fahp),
        itemStyle: { color: "#10b981", borderRadius: [0, 3, 3, 0] },
      },
    ],
  };

  const activeMetric = contextMetrics[0] ?? null;
  const isStrongAgreement = summary.mean_spearman_rho >= 0.8 && summary.mean_kendall_tau >= 0.7;
  const isModerateAgreement = summary.mean_spearman_rho >= 0.5;

  if (viewTab === "crisp_ahp") {
    return (
      <VikorSinglePanel
        method={method}
        variant="ahp"
        rows={ahpRows}
        weightsMap={weightsAhp}
        weightOriginLabel={weightOriginLabel}
        compromiseData={activeMetric?.compromise_ahp}
        compromiseContextLabel={activeMetric?.context}
        isSupplier={isSupplier}
        vikorV={vikorV}
        sortCol={sortCol}
        sortDir={sortDir}
        onToggleSort={onToggleSort}
        onHoverRow={onHoverRow}
        onMoveHover={onMoveHover}
        onLeaveHover={onLeaveHover}
      />
    );
  }

  if (viewTab === "fuzzy_ahp") {
    return (
      <VikorSinglePanel
        method={method}
        variant="fahp"
        rows={fahpRows}
        weightsMap={weightsFahp}
        weightOriginLabel={weightOriginLabel}
        compromiseData={activeMetric?.compromise_fahp}
        compromiseContextLabel={activeMetric?.context}
        isSupplier={isSupplier}
        vikorV={vikorV}
        sortCol={sortCol}
        sortDir={sortDir}
        onToggleSort={onToggleSort}
        onHoverRow={onHoverRow}
        onMoveHover={onMoveHover}
        onLeaveHover={onLeaveHover}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <GitCompare className="w-5 h-5 text-brand-600" />
              <span>Combined Comparison: {method} (Crisp AHP) vs. {method} (Fuzzy AHP)</span>
            </h3>
            <p className="text-xs text-slate-500">
              Compares identical alternatives under Crisp AHP weights vs. Fuzzy AHP weights using Spearman{" "}
              <MathSym>ρ</MathSym>, Kendall <MathSym>τ</MathSym>, {text.comparisonMeasures} <MathSym>Δ</MathSym>.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 font-medium">
              {weightOriginLabel}
            </span>
            <span
              className={`text-[11px] font-bold px-2.5 py-1 rounded-full ${
                isStrongAgreement
                  ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                  : isModerateAgreement
                  ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                  : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"
              }`}
            >
              {isStrongAgreement
                ? "Strong Agreement"
                : isModerateAgreement
                ? "Moderate Agreement"
                : "Sensitive to Fuzzification"}
            </span>
          </div>
        </div>

        {/* Summary KPI Strip */}
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 dark:bg-slate-800/40 dark:border-slate-700">
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block">
              Spearman Corr (<MathSym>ρ</MathSym>)
            </span>
            <span className="text-lg font-mono font-bold text-slate-900 dark:text-white">
              {summary.mean_spearman_rho.toFixed(4)}
            </span>
            <span className="block text-[10px] text-slate-400">Rank correlation</span>
          </div>

          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 dark:bg-slate-800/40 dark:border-slate-700">
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block">
              Kendall Tau (<MathSym>τ</MathSym>)
            </span>
            <span className="text-lg font-mono font-bold text-slate-900 dark:text-white">
              {summary.mean_kendall_tau.toFixed(4)}
            </span>
            <span className="block text-[10px] text-slate-400">Pairwise concordance</span>
          </div>

          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 dark:bg-slate-800/40 dark:border-slate-700">
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block">
              Same Top-1 Winner
            </span>
            <span className="text-lg font-mono font-bold text-emerald-700 dark:text-emerald-400">
              {(summary.same_top1_rate * 100).toFixed(0)}%
            </span>
            <span className="block text-[10px] text-slate-400 truncate">
              {activeMetric
                ? activeMetric.same_top1
                  ? `Both: ${activeMetric.top1_ahp.join(", ")}`
                  : `${activeMetric.top1_ahp[0]} vs ${activeMetric.top1_fahp[0]}`
                : "Top winner check"}
            </span>
          </div>

          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 dark:bg-slate-800/40 dark:border-slate-700">
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block">
              Top-3 / Top-5 Overlap
            </span>
            <span className="text-lg font-mono font-bold text-brand-700 dark:text-brand-300">
              {(summary.mean_top3_overlap * 100).toFixed(0)}% / {(summary.mean_top5_overlap * 100).toFixed(0)}%
            </span>
            <span className="block text-[10px] text-slate-400">Shortlist stability</span>
          </div>

          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 dark:bg-slate-800/40 dark:border-slate-700">
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block">
              Rank Shifts
            </span>
            <span className="text-lg font-mono font-bold text-amber-700 dark:text-amber-400">
              {summary.rank_changes_count}{" "}
              <span className="text-xs font-normal text-slate-500">/ {summary.total_rows}</span>
            </span>
            <span className="block text-[10px] text-slate-400">
              Rows where Rank_AHP ≠ Rank_FAHP
            </span>
          </div>
        </div>

        {/* Criteria Weights Diff + Side-by-Side Score Bar Chart */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-5 space-y-2.5">
            <div className="flex items-center gap-2 text-xs font-bold text-slate-800 dark:text-slate-200">
              <Scale className="w-4 h-4 text-brand-600" />
              <span>Criteria Weight Inputs (Crisp AHP vs. Fuzzy AHP)</span>
            </div>
            <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-100 border-b border-slate-200 dark:bg-slate-800 dark:border-slate-700 text-[11px]">
                    <th className="p-2.5 text-left font-bold text-slate-700 dark:text-slate-300">Criterion</th>
                    <th className="p-2.5 text-right font-bold text-blue-700 dark:text-blue-300">Crisp AHP</th>
                    <th className="p-2.5 text-right font-bold text-emerald-700 dark:text-emerald-300">Fuzzy AHP</th>
                    <th className="p-2.5 text-right font-bold text-slate-700 dark:text-slate-300">Δw</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {weightComparison.map((wRow) => (
                    <tr key={wRow.criterion} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                      <td className="p-2 font-medium text-slate-800 dark:text-slate-200">{wRow.criterion}</td>
                      <td className="p-2 text-right font-mono text-blue-700 dark:text-blue-300">
                        {(wRow.w_ahp * 100).toFixed(2)}%
                      </td>
                      <td className="p-2 text-right font-mono text-emerald-700 dark:text-emerald-300">
                        {(wRow.w_fahp * 100).toFixed(2)}%
                      </td>
                      <td
                        className={`p-2 text-right font-mono font-semibold ${
                          Math.abs(wRow.diff) > 0.003
                            ? "text-amber-700 dark:text-amber-400"
                            : "text-slate-500 dark:text-slate-400"
                        }`}
                      >
                        {wRow.diff >= 0 ? "+" : ""}
                        {(wRow.diff * 100).toFixed(2)}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="lg:col-span-7 space-y-2.5">
            <div className="flex items-center gap-2 text-xs font-bold text-slate-800 dark:text-slate-200">
              <Activity className="w-4 h-4 text-brand-600" />
              <span>
                Side-by-Side {text.scoreName} ({text.scoreSymbol})
              </span>
            </div>
            <div className="h-[310px] border border-slate-100 dark:border-slate-800 rounded-xl p-2">
              <ReactECharts
                option={pairedChartOption}
                notMerge={true}
                lazyUpdate={true}
                style={{ height: "100%", width: "100%" }}
              />
            </div>
          </div>
        </div>

        {/* Compromise Check (C1 & C2) Side by Side, VIKOR only */}
        {method === "VIKOR" && activeMetric && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <VikorCompromiseCard
              title="Crisp AHP Compromise Check (C1 & C2)"
              contextLabel={activeMetric.context}
              data={activeMetric.compromise_ahp}
              isAhp={true}
            />
            <VikorCompromiseCard
              title="Fuzzy AHP Compromise Check (C1 & C2)"
              contextLabel={activeMetric.context}
              data={activeMetric.compromise_fahp}
              isAhp={false}
            />
          </div>
        )}

        {/* Consolidated Comparison Table */}
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                Side-by-Side {method} Comparison Table (Crisp AHP vs. Fuzzy AHP)
              </h4>
              <p className="text-[11px] text-slate-500 flex items-center gap-1">
                <Info className="w-3 h-3 text-brand-500 inline" /> Positive Rank Δ (Rank_AHP − Rank_FAHP &gt; 0) means Fuzzy AHP moved the entity higher.
              </p>
            </div>
            <span className="text-xs font-medium px-2.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
              {sortedCompRows.length} rows
            </span>
          </div>

          <div className="border border-slate-200 rounded-xl overflow-x-auto max-h-[500px] overflow-y-auto dark:border-slate-800">
            <table className="w-full text-left border-collapse text-xs">
              <thead className="sticky top-0 z-10 bg-slate-100 dark:bg-slate-800">
                <tr className="border-b border-slate-200 dark:border-slate-700 text-[10px] uppercase tracking-wider">
                  <th rowSpan={2} className="p-2.5 font-bold text-slate-700 dark:text-slate-300">
                    <button type="button" onClick={() => handleToggleCmpSort("id")} className="inline-flex items-center">
                      {isSupplier ? "Supplier" : "Alternative"}
                      {renderCmpSortIcon("id")}
                    </button>
                  </th>
                  <th
                    colSpan={3}
                    className="p-2 text-center font-bold text-blue-800 bg-blue-50/80 border-l border-slate-200 dark:bg-blue-950/40 dark:text-blue-300 dark:border-slate-700"
                  >
                    {method} · Crisp AHP
                  </th>
                  <th
                    colSpan={3}
                    className="p-2 text-center font-bold text-emerald-800 bg-emerald-50/80 border-l border-slate-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-slate-700"
                  >
                    {method} · Fuzzy AHP
                  </th>
                  <th
                    colSpan={2}
                    className="p-2 text-center font-bold text-slate-700 bg-slate-100 border-l border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700"
                  >
                    Difference (AHP vs. FAHP)
                  </th>
                </tr>
                <tr className="bg-slate-50 dark:bg-slate-800/70 border-b border-slate-200 dark:border-slate-700 text-[10px] text-slate-600 dark:text-slate-300">
                  <th className="p-2 text-center border-l border-slate-200 dark:border-slate-700">
                    <button type="button" onClick={() => handleToggleCmpSort("rank_ahp")} className="inline-flex items-center">
                      Rank{renderCmpSortIcon("rank_ahp")}
                    </button>
                  </th>
                  <th className="p-2 text-right">
                    <button type="button" onClick={() => handleToggleCmpSort("score_ahp")} className="inline-flex items-center">
                      Score{renderCmpSortIcon("score_ahp")}
                    </button>
                  </th>
                  <th className="p-2 text-right">{text.metricHeader}</th>

                  <th className="p-2 text-center border-l border-slate-200 dark:border-slate-700">
                    <button type="button" onClick={() => handleToggleCmpSort("rank_fahp")} className="inline-flex items-center">
                      Rank{renderCmpSortIcon("rank_fahp")}
                    </button>
                  </th>
                  <th className="p-2 text-right">
                    <button type="button" onClick={() => handleToggleCmpSort("score_fahp")} className="inline-flex items-center">
                      Score{renderCmpSortIcon("score_fahp")}
                    </button>
                  </th>
                  <th className="p-2 text-right">{text.metricHeader}</th>

                  <th className="p-2 text-center border-l border-slate-200 dark:border-slate-700">
                    <button type="button" onClick={() => handleToggleCmpSort("rank_diff")} className="inline-flex items-center">
                      Rank Δ{renderCmpSortIcon("rank_diff")}
                    </button>
                  </th>
                  <th className="p-2 text-right">
                    <button type="button" onClick={() => handleToggleCmpSort("score_diff")} className="inline-flex items-center">
                      Score Δ{renderCmpSortIcon("score_diff")}
                    </button>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {sortedCompRows.map((row) => (
                  <tr
                    key={`${row.context}-${row.id}`}
                    className="hover:bg-slate-50/80 dark:hover:bg-slate-800/50 transition-colors"
                  >
                    <td className="p-2 font-semibold text-slate-800 dark:text-slate-200 whitespace-nowrap">
                      {row.id}
                    </td>
                    <td className="p-2 text-center border-l border-slate-100 dark:border-slate-800">
                      {renderRankBadge(row.rank_ahp)}
                    </td>
                    <td className="p-2 text-right font-mono font-bold text-blue-700 dark:text-blue-300">
                      {row.score_ahp.toFixed(4)}
                    </td>
                    <td className="p-2 text-right font-mono text-[10px] text-slate-500 whitespace-nowrap">
                      {formatIntermediates(ahpById.get(row.id)?.intermediates, text.metricKeys)}
                    </td>

                    <td className="p-2 text-center border-l border-slate-100 dark:border-slate-800">
                      {renderRankBadge(row.rank_fahp)}
                    </td>
                    <td className="p-2 text-right font-mono font-bold text-emerald-700 dark:text-emerald-300">
                      {row.score_fahp.toFixed(4)}
                    </td>
                    <td className="p-2 text-right font-mono text-[10px] text-slate-500 whitespace-nowrap">
                      {formatIntermediates(fahpById.get(row.id)?.intermediates, text.metricKeys)}
                    </td>

                    <td className="p-2 text-center border-l border-slate-100 dark:border-slate-800">
                      {row.rank_diff === 0 ? (
                        <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-500 font-mono text-[11px]">
                          0
                        </span>
                      ) : row.rank_diff > 0 ? (
                        <span className="px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 font-mono font-bold text-[11px]">
                          +{row.rank_diff}
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300 font-mono font-bold text-[11px]">
                          {row.rank_diff}
                        </span>
                      )}
                    </td>
                    <td
                      className={`p-2 text-right font-mono font-semibold ${
                        Math.abs(row.score_diff) > 0.01
                          ? "text-amber-700 dark:text-amber-400"
                          : "text-slate-500 dark:text-slate-400"
                      }`}
                    >
                      {row.score_diff >= 0 ? "+" : ""}
                      {row.score_diff.toFixed(4)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
