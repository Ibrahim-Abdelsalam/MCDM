import React, { useRef, useState, useEffect } from "react";
import ReactECharts from "echarts-for-react";
import {
  BarChart3,
  Play,
  RefreshCw,
  Check,
  TrendingUp,
  ArrowUp,
  ArrowDown,
  ArrowUpDown,
  Layers,
  Scale,
  Activity,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { useTheme } from "../context/ThemeContext";
import { api } from "../lib/api";
import { chartAxisColor, chartGridColor, escapeHtml } from "../lib/utils";
import { MatrixStatusBar } from "../components/MatrixManager";
import { CompareResponse, CompareWeightsResponse } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { JudgeSelector } from "../components/JudgeSelector";
import { MathSym } from "../components/MathSym";

type MethodOption = "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR";

type SortState = { key: string; direction: "asc" | "desc" };

const DIRECTION_LABELS = { asc: "low to high", desc: "high to low" };

interface SortableHeaderProps {
  label: string;
  sortKey: string;
  sort: SortState | null;
  onSort: (key: string) => void;
  className?: string;
  buttonClassName?: string;
}

const SortableHeader: React.FC<SortableHeaderProps> = ({ label, sortKey, sort, onSort, className = "", buttonClassName = "" }) => {
  const direction = sort?.key === sortKey ? sort.direction : null;
  const Icon = direction === "asc" ? ArrowUp : direction === "desc" ? ArrowDown : ArrowUpDown;

  return (
    <th className={className} aria-sort={direction === "asc" ? "ascending" : direction === "desc" ? "descending" : "none"}>
      <button
        type="button"
        onClick={() => onSort(sortKey)}
        title={`Sort ${DIRECTION_LABELS[direction === "asc" ? "desc" : "asc"]}`}
        className={`inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white transition-colors ${
          direction ? "text-brand-600 dark:text-brand-400" : ""
        } ${buttonClassName}`}
      >
        <span>{label}</span>
        <Icon className={`w-3 h-3 flex-shrink-0 ${direction ? "" : "opacity-50"}`} />
      </button>
    </th>
  );
};

// One line per alternative stays readable, each with its own color, up to this many
const TRAJECTORY_LIMIT = 8;
// Checked for colorblind separation against the card surface of each theme
const TRAJECTORY_COLORS = {
  light: ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"],
  dark: ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"],
};

export const ComparePage: React.FC = () => {
  const { role, criteria, weights, crispWeights, fuzzyAhpWeights, alternatives, scenario } = useMCDM();
  const { theme } = useTheme();
  const axisColor = chartAxisColor(theme);
  const trajectoryColorSlots = useRef(new Map<string, number>());

  const [selectedMethods, setSelectedMethods] = useState<MethodOption[]>([
    "TOPSIS",
    "VIKOR",
  ]);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [compareResult, setCompareResult] = useState<CompareResponse | null>(null);
  const [weightComparison, setWeightComparison] = useState<CompareWeightsResponse | null>(null);
  const [activeMetricTab, setActiveMetricTab] = useState<"all" | "spearman" | "kendall" | "shifts">("all");
  const [tableSort, setTableSort] = useState<SortState | null>(null);

  // Only the latest run may show its result, since edits can start a new run while one is in progress
  const latestRun = useRef(0);

  const resolvedAhpWeights =
    Object.keys(crispWeights).length > 0 ? crispWeights : weights;
  const resolvedFuzzyWeights =
    Object.keys(fuzzyAhpWeights).length > 0 ? fuzzyAhpWeights : weights;

  useEffect(() => {
    setErrorMsg(null);
    if (alternatives.length > 0 && criteria.length >= 2 && selectedMethods.length >= 2) {
      const timer = setTimeout(handleRunCompare, 250);
      return () => clearTimeout(timer);
    }
    latestRun.current += 1;
    setCompareResult(null);
    setWeightComparison(null);
  }, [role, criteria, alternatives, crispWeights, fuzzyAhpWeights, weights, scenario]);

  const isSupplier = role === "supplier";

  const toggleMethod = (m: MethodOption) => {
    if (selectedMethods.includes(m)) {
      if (selectedMethods.length <= 2) return; // Keep at least 2 methods to compare
      setSelectedMethods(selectedMethods.filter((x) => x !== m));
    } else {
      setSelectedMethods([...selectedMethods, m]);
    }
  };

  const handleRunCompare = async () => {
    const run = ++latestRun.current;
    if (selectedMethods.length < 2) {
      setErrorMsg("Please select at least 2 methods for comparative analysis.");
      return;
    }
    if (alternatives.length < 2) {
      setCompareResult(null);
      setWeightComparison(null);
      setErrorMsg("Comparative ranking requires at least 2 alternatives to evaluate.");
      return;
    }
    if (criteria.length < 2) {
      setErrorMsg("Comparative ranking requires at least 2 criteria.");
      return;
    }
    if (Object.keys(weights).length === 0) {
      setErrorMsg("System criteria weights are empty. Please configure and verify weights in Criteria Weights page.");
      return;
    }

    setErrorMsg(null);
    setLoading(true);

    try {
      const [res, wComp] = await Promise.all([
        api.compare({
          methods: selectedMethods,
          criteria,
          weights,
          alternatives,
          vikor_v: 0.5,
          ...(scenario && { scenario }),
        }),
        Object.keys(resolvedAhpWeights).length > 0 &&
        Object.keys(resolvedFuzzyWeights).length > 0
          ? api.compareWeights({
              criteria,
              alternatives,
              weights_ahp: resolvedAhpWeights,
              weights_fuzzy: resolvedFuzzyWeights,
            })
          : Promise.resolve(null),
      ]);
      if (run !== latestRun.current) return;

      setCompareResult(res);
      setWeightComparison(wComp);
    } catch (err: any) {
      if (run === latestRun.current) setErrorMsg(err.message || "Failed to execute multi-method comparison.");
    } finally {
      if (run === latestRun.current) setLoading(false);
    }
  };

  const handleTableSort = (key: string) => {
    setTableSort((prev) => ({
      key,
      direction: prev?.key === key && prev.direction === "asc" ? "desc" : "asc",
    }));
  };

  // A sort on a method that has since been deselected no longer applies
  const activeSort =
    tableSort && (tableSort.key === "Alternative" || selectedMethods.some((m) => tableSort.key.startsWith(`${m}_`)))
      ? tableSort
      : null;

  const sortedRows = [...(compareResult?.comparison_table ?? [])];
  if (activeSort) {
    const sign = activeSort.direction === "asc" ? 1 : -1;
    const cellValue = (row: (typeof sortedRows)[number]) =>
      activeSort.key === "Alternative" ? row.Alternative || row.id || "" : row[activeSort.key];

    sortedRows.sort((a, b) => {
      const va = cellValue(a);
      const vb = cellValue(b);
      // Rows without a value stay at the bottom in both directions
      if (va === undefined || va === null) return vb === undefined || vb === null ? 0 : 1;
      if (vb === undefined || vb === null) return -1;
      if (typeof va === "number" && typeof vb === "number") return sign * (va - vb);
      return sign * String(va).localeCompare(String(vb), undefined, { numeric: true });
    });
  }

  const activeSortLabel = activeSort
    ? `Sorted by ${activeSort.key.replace(/_(Rank|Score)$/, " $1").replace(/_/g, " ")}, ${DIRECTION_LABELS[activeSort.direction]}`
    : null;

  // One rank per selected method for each alternative
  const trajectories = (compareResult?.alternatives ?? []).map((altId) => {
    const ranks = selectedMethods.map((m) => {
      const found = (compareResult?.method_results[m] || []).find((r) => r.id === altId);
      return found ? found.rank : null;
    });
    const known = ranks.filter((rank): rank is number => rank !== null);
    const averageRank = known.length > 0 ? known.reduce((sum, rank) => sum + rank, 0) / known.length : Infinity;
    return { altId, ranks, averageRank, lowestPosition: Math.max(1, ...known) };
  });
  const isTrajectoryLimited = trajectories.length > TRAJECTORY_LIMIT;
  const shownTrajectories = isTrajectoryLimited
    ? [...trajectories].sort((a, b) => a.averageRank - b.averageRank).slice(0, TRAJECTORY_LIMIT)
    : trajectories;
  const lowestShownPosition = Math.max(1, ...shownTrajectories.map((t) => t.lowestPosition));

  // An alternative that stays in the chart keeps its color when the selected methods change the group
  const colorSlots = new Map<string, number>();
  shownTrajectories.forEach(({ altId }) => {
    const slot = trajectoryColorSlots.current.get(altId);
    if (slot !== undefined) colorSlots.set(altId, slot);
  });
  const usedSlots = Array.from(colorSlots.values());
  const freeSlots = TRAJECTORY_COLORS[theme].map((_, slot) => slot).filter((slot) => !usedSlots.includes(slot));
  shownTrajectories.forEach(({ altId }) => {
    if (!colorSlots.has(altId)) colorSlots.set(altId, freeSlots.shift() as number);
  });
  trajectoryColorSlots.current = colorSlots;

  // ECharts Bump / Slope Rank Trajectory Chart
  const bumpChartOption = compareResult
    ? {
        tooltip: {
          trigger: "item",
          formatter: (params: any) => {
            return `<b>${escapeHtml(params.seriesName)}</b><br/>${escapeHtml(params.name)}: Rank #${params.value}`;
          },
        },
        legend: isTrajectoryLimited
          ? {
              data: shownTrajectories.map((t) => t.altId),
              orient: "vertical",
              right: 0,
              top: "middle",
              textStyle: { color: axisColor, width: 110, overflow: "truncate" },
            }
          : {
              data: compareResult.alternatives,
              bottom: 0,
              textStyle: { color: axisColor },
            },
        grid: {
          left: "5%",
          right: isTrajectoryLimited ? 150 : "6%",
          bottom: isTrajectoryLimited ? "3%" : "14%",
          top: "12%",
          containLabel: true,
        },
        xAxis: {
          type: "category",
          data: selectedMethods.map((m) => m.replace("_", " ")),
          boundaryGap: false,
          axisLine: { lineStyle: { color: chartGridColor(theme) } },
          axisLabel: {
            color: axisColor,
            fontSize: 11,
            fontWeight: 600,
            margin: 12,
          },
        },
        yAxis: {
          type: "value",
          inverse: true, // Rank 1 at top
          min: 1,
          max: isTrajectoryLimited ? lowestShownPosition : compareResult.alternatives.length,
          interval: isTrajectoryLimited && lowestShownPosition > 20 ? undefined : 1,
          minInterval: 1,
          name: "Rank",
          nameLocation: "start", // Position at top above Rank #1 (prevents collision with x-axis tick label at bottom)
          nameGap: 16,
          nameTextStyle: {
            color: axisColor,
            fontSize: 11,
            fontWeight: 600,
          },
          axisLabel: {
            formatter: "#{value}",
            color: axisColor,
            fontSize: 11,
          },
          splitLine: { lineStyle: { color: theme === "dark" ? "#1e293b" : "#f1f5f9" } },
        },
        series: shownTrajectories.map(({ altId, ranks }) => {
          const color = TRAJECTORY_COLORS[theme][colorSlots.get(altId) as number];
          return {
            name: altId,
            type: "line",
            data: ranks,
            smooth: true,
            symbolSize: 10,
            itemStyle: { color },
            lineStyle: { width: 2, color },
            emphasis: { focus: "series" },
          };
        }),
      }
    : {};

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Page Header */}
      <PageHeader
        title={`Multi-Method Robustness Audit (${isSupplier ? "Suppliers Evaluation" : "Buyers Evaluation"})`}
        description={
          <>
            Examine ranking stability, visualize trajectory rank shifts across algorithms, and calculate pairwise Spearman rank correlation (<MathSym>r<sub>s</sub></MathSym>) to ensure neutral, robust decision support.
          </>
        }
        actions={
          <button
            onClick={handleRunCompare}
            disabled={loading || selectedMethods.length < 2 || alternatives.length === 0}
            className="flex items-center gap-2 px-6 py-2.5 text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl transition-all shadow-md shadow-emerald-600/30 disabled:opacity-50"
          >
            {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4 fill-current" />}
            <span>Run Comparison ({selectedMethods.length} Methods)</span>
          </button>
        }
      />

      <MatrixStatusBar />
      <JudgeSelector />

      {errorMsg && (
        <div className="p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          {errorMsg}
        </div>
      )}

      {/* Method Checkboxes */}
      <div className="p-4 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
        <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
          Select Methods to Compare
        </h3>
        <div className="flex flex-wrap items-center gap-2.5">
          {(["TOPSIS", "FUZZY_TOPSIS", "VIKOR"] as const).map((m) => {
            const isSelected = selectedMethods.includes(m);
            return (
              <button
                key={m}
                onClick={() => toggleMethod(m)}
                className={`flex items-center gap-2 px-3.5 py-2 text-xs font-bold rounded-xl border transition-all ${
                  isSelected
                    ? isSupplier
                      ? "bg-[#0f4662] text-white border-[#0f4662] shadow-sm shadow-[#0f4662]/25"
                      : "bg-[#39466c] text-white border-[#39466c] shadow-sm shadow-[#39466c]/25"
                    : "bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-300"
                }`}
              >
                <div
                  className={`w-3.5 h-3.5 rounded flex items-center justify-center ${
                    isSelected ? "bg-white text-slate-900" : "border border-slate-400"
                  }`}
                >
                  {isSelected && <Check className="w-3 h-3 stroke-[3]" />}
                </div>
                <span>{m.replace("_", " ")}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* TOPSIS Weighting Comparison Table (1. Traditional AHP vs 2. Fuzzy AHP) */}
      {weightComparison && (
        <div className="p-6 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-5">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-100 dark:border-slate-800 pb-4">
            <div className="space-y-1">
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Layers className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
                <span>TOPSIS Weighting Comparison: 1. Traditional AHP vs. 2. Fuzzy AHP Criteria Weights</span>
              </h3>
              <p className="text-xs text-slate-500">
                Direct comparison of TOPSIS relative closeness scores (<MathSym>P_i</MathSym>) and rankings computed using Traditional AHP vs. Fuzzy AHP weights.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 font-mono font-semibold text-slate-700 dark:text-slate-300">
                Spearman <MathSym>\rho</MathSym>: {weightComparison.spearman_rho.toFixed(4)}
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 font-mono font-semibold text-slate-700 dark:text-slate-300">
                Kendall <MathSym>\tau</MathSym>: {weightComparison.kendall_tau.toFixed(4)}
              </span>
              <span
                className={`px-2.5 py-1 rounded-lg font-bold ${
                  weightComparison.same_top1
                    ? "bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
                    : "bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800"
                }`}
              >
                Top-1 Winner: {weightComparison.same_top1 ? "Identical" : "Shifted"}
              </span>
            </div>
          </div>

          {/* Criteria Weights Comparison Summary Strip */}
          <div className="flex flex-wrap items-center justify-center gap-1.5 text-[11px] p-2.5 bg-slate-50 border border-slate-200 rounded-xl dark:bg-slate-800/40 dark:border-slate-800">
            <span className="font-bold text-slate-500 dark:text-slate-400 mr-1 flex items-center gap-1">
              <Scale className="w-3 h-3 text-brand-600 inline" />
              <span>Criteria Weights (1. Traditional AHP vs. 2. Fuzzy AHP · Difference):</span>
            </span>
            {criteria.map((c) => {
              const wAhp = resolvedAhpWeights[c.name] ?? 0;
              const wFuzzy = resolvedFuzzyWeights[c.name] ?? 0;
              const diff = wAhp - wFuzzy;
              return (
                <span
                  key={c.name}
                  className="px-2 py-0.5 rounded-md bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 font-mono border border-slate-200 dark:border-slate-700 shadow-xs"
                >
                  {c.name}:{" "}
                  <span className="text-blue-700 dark:text-blue-300 font-semibold">{wAhp.toFixed(4)}</span> vs{" "}
                  <span className="text-emerald-700 dark:text-emerald-300 font-semibold">{wFuzzy.toFixed(4)}</span>{" "}
                  <span className={`font-bold ${Math.abs(diff) < 1e-4 ? "text-slate-400" : diff > 0 ? "text-blue-600 dark:text-blue-400" : "text-amber-600 dark:text-amber-400"}`}>
                    (Δ {diff >= 0 ? `+${diff.toFixed(4)}` : diff.toFixed(4)})
                  </span>
                </span>
              );
            })}
          </div>

          <div className="border border-slate-200 rounded-xl overflow-x-auto max-h-[540px] overflow-y-auto dark:border-slate-800">
            <table className="w-full text-left border-collapse text-xs">
              <thead className="sticky top-0 z-10 bg-slate-100 dark:bg-slate-800">
                <tr className="border-b border-slate-200 dark:border-slate-700">
                  <th
                    rowSpan={2}
                    className="p-3 font-bold text-slate-800 dark:text-slate-200 border-r border-slate-200 dark:border-slate-700"
                  >
                    Alternative ({isSupplier ? "Supplier" : "Buyer"})
                  </th>
                  <th
                    colSpan={2}
                    className="p-2.5 text-center font-bold text-blue-800 bg-blue-50/80 dark:bg-blue-950/40 dark:text-blue-300 border-r border-slate-200 dark:border-slate-700"
                  >
                    1. Traditional AHP Criteria Weights
                  </th>
                  <th
                    colSpan={2}
                    className="p-2.5 text-center font-bold text-emerald-800 bg-emerald-50/80 dark:bg-emerald-950/40 dark:text-emerald-300 border-r border-slate-200 dark:border-slate-700"
                  >
                    2. Fuzzy AHP Criteria Weights
                  </th>
                  <th
                    rowSpan={2}
                    className="p-3 text-center font-bold text-slate-700 dark:text-slate-300"
                  >
                    Absolute Score Shift (<MathSym>|Δ|</MathSym> Score)
                  </th>
                </tr>
                <tr className="border-b border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/90">
                  <th className="p-2.5 text-right font-bold text-slate-700 dark:text-slate-300">
                    TOPSIS Score
                  </th>
                  <th className="p-2.5 text-center font-bold text-slate-700 dark:text-slate-300 border-r border-slate-200 dark:border-slate-700">
                    Rank
                  </th>
                  <th className="p-2.5 text-right font-bold text-slate-700 dark:text-slate-300">
                    TOPSIS Score
                  </th>
                  <th className="p-2.5 text-center font-bold text-slate-700 dark:text-slate-300 border-r border-slate-200 dark:border-slate-700">
                    Rank
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {weightComparison.comparisons.map((row) => {
                  const scoreDiff =
                    row.score_diff !== undefined
                      ? row.score_diff
                      : row.score_ahp - row.score_fuzzy;
                  const absDiff = Math.abs(scoreDiff);

                  return (
                    <tr
                      key={row.id}
                      className="hover:bg-slate-50 dark:hover:bg-slate-800/60 transition-colors"
                    >
                      <td className="p-3 font-bold text-slate-900 dark:text-slate-100 border-r border-slate-100 dark:border-slate-800">
                        {row.id}
                      </td>
                      <td className="p-3 text-right font-mono font-bold text-blue-700 dark:text-blue-300">
                        {row.score_ahp.toFixed(4)}
                      </td>
                      <td className="p-3 text-center border-r border-slate-100 dark:border-slate-800">
                        <span
                          className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-[11px] font-bold ${
                            row.rank_ahp === 1
                              ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300"
                              : row.rank_ahp <= 3
                              ? "bg-blue-100 text-blue-900 dark:bg-blue-950 dark:text-blue-300"
                              : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                          }`}
                        >
                          #{row.rank_ahp}
                        </span>
                      </td>
                      <td className="p-3 text-right font-mono font-bold text-emerald-700 dark:text-emerald-300">
                        {row.score_fuzzy.toFixed(4)}
                      </td>
                      <td className="p-3 text-center border-r border-slate-100 dark:border-slate-800">
                        <span
                          className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-[11px] font-bold ${
                            row.rank_fuzzy === 1
                              ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300"
                            : row.rank_fuzzy <= 3
                            ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-300"
                            : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                          }`}
                        >
                          #{row.rank_fuzzy}
                        </span>
                      </td>
                      <td className="p-3 text-center font-mono">
                        <div className="inline-flex flex-col items-center justify-center">
                          <span
                            className={`font-bold text-xs ${
                              absDiff < 1e-6
                                ? "text-slate-400"
                                : "text-emerald-700 dark:text-emerald-300"
                            }`}
                          >
                            {absDiff.toFixed(4)}
                          </span>
                          <span className="text-[10px] text-slate-400 dark:text-slate-500 font-mono">
                            |{row.score_ahp.toFixed(4)} − {row.score_fuzzy.toFixed(4)}|
                          </span>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Comparison Results */}
      {compareResult && (
        <div className="space-y-6">
          {/* Multi-Method Ranking Stability & Correlation Analytics */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <Activity className="w-4 h-4 text-brand-600" />
                  <span>Ranking Concordance & Stability Analytics</span>
                </h3>
                <p className="text-xs text-slate-500">
                  Evaluates ranking robustness across solvers using non-parametric correlations (Spearman <MathSym>r<sub>s</sub></MathSym>, Kendall <MathSym>τ<sub>b</sub></MathSym>) and rank inversion dynamics.
                </p>
              </div>

              {/* View filter tabs */}
              <div className="flex items-center gap-1 p-0.5 bg-slate-100 dark:bg-slate-800 rounded-lg text-xs font-semibold self-start sm:self-auto">
                <button
                  onClick={() => setActiveMetricTab("all")}
                  className={`px-2.5 py-1 rounded-md transition-all ${
                    activeMetricTab === "all"
                      ? "bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white"
                      : "text-slate-500 hover:text-slate-900 dark:text-slate-400"
                  }`}
                >
                  Overview
                </button>
                <button
                  onClick={() => setActiveMetricTab("spearman")}
                  className={`px-2.5 py-1 rounded-md transition-all ${
                    activeMetricTab === "spearman"
                      ? "bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white"
                      : "text-slate-500 hover:text-slate-900 dark:text-slate-400"
                  }`}
                >
                  Spearman (ρ)
                </button>
                <button
                  onClick={() => setActiveMetricTab("kendall")}
                  className={`px-2.5 py-1 rounded-md transition-all ${
                    activeMetricTab === "kendall"
                      ? "bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white"
                      : "text-slate-500 hover:text-slate-900 dark:text-slate-400"
                  }`}
                >
                  Kendall (τ)
                </button>
                <button
                  onClick={() => setActiveMetricTab("shifts")}
                  className={`px-2.5 py-1 rounded-md transition-all ${
                    activeMetricTab === "shifts"
                      ? "bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white"
                      : "text-slate-500 hover:text-slate-900 dark:text-slate-400"
                  }`}
                >
                  Rank Shifts (Δ)
                </button>
              </div>
            </div>

            {/* Pairwise Metric Cards */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
              {Object.keys(compareResult.spearman_correlations).map((pair) => {
                const spearmanVal = compareResult.spearman_correlations[pair] ?? 1.0;
                const kendallVal = compareResult.kendall_correlations?.[pair] ?? spearmanVal;
                const shiftData = compareResult.rank_shift_metrics?.[pair] ?? {
                  mean_abs_shift: 0,
                  max_shift: 0,
                  rank_reversals: 0,
                };

                const isHigh = spearmanVal >= 0.8 && kendallVal >= 0.7;
                const isModerate = spearmanVal >= 0.5;

                return (
                  <div
                    key={pair}
                    className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 dark:bg-slate-800/40 dark:border-slate-700 flex flex-col justify-between gap-3"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-800 dark:text-slate-200">
                        {pair.replace("_vs_", " ↔ ").replace(/_/g, " ")}
                      </span>
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                          isHigh
                            ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                            : isModerate
                            ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                            : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"
                        }`}
                      >
                        {isHigh ? "Strong Agreement" : isModerate ? "Moderate Agreement" : "Sensitive / Divergent"}
                      </span>
                    </div>

                    <div className="grid grid-cols-2 gap-2 text-xs pt-1 border-t border-slate-200/60 dark:border-slate-700/60">
                      {(activeMetricTab === "all" || activeMetricTab === "spearman") && (
                        <div className="bg-white dark:bg-slate-800 p-2 rounded-lg border border-slate-100 dark:border-slate-700">
                          <span className="text-[10px] text-slate-500 dark:text-slate-400 block font-medium">
                            Spearman (<MathSym>r<sub>s</sub></MathSym>)
                          </span>
                          <span className="text-base font-bold font-mono text-slate-900 dark:text-white">
                            {spearmanVal.toFixed(4)}
                          </span>
                        </div>
                      )}

                      {(activeMetricTab === "all" || activeMetricTab === "kendall") && (
                        <div className="bg-white dark:bg-slate-800 p-2 rounded-lg border border-slate-100 dark:border-slate-700">
                          <span className="text-[10px] text-slate-500 dark:text-slate-400 block font-medium">
                            Kendall (<MathSym>τ<sub>b</sub></MathSym>)
                          </span>
                          <span className="text-base font-bold font-mono text-slate-900 dark:text-white">
                            {kendallVal.toFixed(4)}
                          </span>
                        </div>
                      )}

                      {(activeMetricTab === "all" || activeMetricTab === "shifts") && (
                        <>
                          <div className="bg-white dark:bg-slate-800 p-2 rounded-lg border border-slate-100 dark:border-slate-700">
                            <span className="text-[10px] text-slate-500 dark:text-slate-400 block font-medium">
                              Mean Shift (<MathSym>Δ<sub>mean</sub></MathSym>)
                            </span>
                            <span className="text-base font-bold font-mono text-slate-900 dark:text-white">
                              {shiftData.mean_abs_shift.toFixed(2)} pos
                            </span>
                          </div>

                          <div className="bg-white dark:bg-slate-800 p-2 rounded-lg border border-slate-100 dark:border-slate-700">
                            <span className="text-[10px] text-slate-500 dark:text-slate-400 block font-medium">
                              Inversions / Max Δ
                            </span>
                            <span className="text-base font-bold font-mono text-brand-600 dark:text-brand-400">
                              {shiftData.rank_reversals} rev / ±{shiftData.max_shift}
                            </span>
                          </div>
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Bump / Rank Trajectory Chart */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <div className="flex items-center justify-between gap-4 border-b border-slate-100 dark:border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <TrendingUp className="w-5 h-5 text-brand-600" />
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Rank Trajectory (Bump Chart{isTrajectoryLimited && `, Top ${TRAJECTORY_LIMIT} of ${trajectories.length}`})
                </h3>
              </div>
              <span className="text-xs text-slate-500">
                {isTrajectoryLimited
                  ? "Best average rank across the selected methods. The table lists everyone."
                  : "Lines show rank transitions across solvers"}
              </span>
            </div>
            <div className="h-96">
              <ReactECharts
                option={bumpChartOption}
                notMerge={true}
                lazyUpdate={true}
                style={{ height: "100%", width: "100%" }}
              />
            </div>
          </div>

          {/* Consolidated Rankings Table */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Consolidated Method Comparison Table
              </h3>
              <span className="text-xs text-slate-500">
                {activeSortLabel && <>{activeSortLabel} · </>}
                {compareResult.alternatives.length} alternatives
              </span>
            </div>

            <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                    <SortableHeader
                      label="Alternative"
                      sortKey="Alternative"
                      sort={activeSort}
                      onSort={handleTableSort}
                      className="p-3 font-bold text-slate-700 dark:text-slate-300 min-w-[140px]"
                    />
                    {selectedMethods.map((m) => (
                      <th
                        key={m}
                        colSpan={2}
                        className="p-3 font-bold text-center border-l border-slate-200 dark:border-slate-700"
                      >
                        {m.replace("_", " ")}
                      </th>
                    ))}
                  </tr>
                  <tr className="bg-slate-50 text-[10px] uppercase tracking-wider text-slate-500 border-b border-slate-200 dark:bg-slate-800/40 dark:border-slate-700">
                    <th className="p-2"></th>
                    {selectedMethods.map((m) => (
                      <React.Fragment key={`${m}-sub`}>
                        <SortableHeader
                          label="Rank"
                          sortKey={`${m}_Rank`}
                          sort={activeSort}
                          onSort={handleTableSort}
                          className="p-2 text-center border-l border-slate-200 dark:border-slate-700"
                          buttonClassName="uppercase tracking-wider"
                        />
                        <SortableHeader
                          label="Score"
                          sortKey={`${m}_Score`}
                          sort={activeSort}
                          onSort={handleTableSort}
                          className="p-2 text-right"
                          buttonClassName="uppercase tracking-wider"
                        />
                      </React.Fragment>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {sortedRows.map((row) => {
                    const altId = row.Alternative || row.id || "";
                    return (
                      <tr key={altId} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                        <td className="p-3 font-semibold text-slate-800 dark:text-slate-200">
                          {altId}
                        </td>
                        {selectedMethods.map((m) => {
                          const rk = row[`${m}_Rank`];
                          const sc = row[`${m}_Score`];
                          return (
                            <React.Fragment key={`${altId}-${m}`}>
                              <td className="p-2 text-center border-l border-slate-100 dark:border-slate-800">
                                <span
                                  className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-[11px] font-bold ${
                                    rk === 1
                                      ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300"
                                      : rk === 2
                                      ? "bg-slate-200 text-slate-800 dark:bg-slate-800 dark:text-slate-300"
                                      : rk === 3
                                      ? "bg-amber-50 text-amber-900 dark:bg-amber-950/60 dark:text-amber-400"
                                      : "text-slate-600 dark:text-slate-400"
                                  }`}
                                >
                                  {rk}
                                </span>
                              </td>
                              <td className="p-2 text-right font-mono text-slate-700 dark:text-slate-300">
                                {typeof sc === "number" ? sc.toFixed(4) : sc}
                              </td>
                            </React.Fragment>
                          );
                        })}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
