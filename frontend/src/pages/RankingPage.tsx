import React, { useEffect, useMemo, useRef, useState } from "react";
import ReactECharts from "echarts-for-react";
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  Info,
  Play,
  Scale,
  Trophy,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { useTheme } from "../context/ThemeContext";
import { api } from "../lib/api";
import { chartAxisColor, chartGridColor, chartLabelStyle, wrapChartLabel } from "../lib/utils";
import {
  CompareWeightsResponse,
  CriterionDef,
  RankedAlternative,
  WorkspaceVikorCompareResponse,
} from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { MathSym } from "../components/MathSym";
import { MatrixStatusBar } from "../components/MatrixManager";
import {
  NormalizedVikorRow,
  VikorCompareSection,
  VikorViewTab,
} from "../components/VikorCompareSection";

type SolverMethod = "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR";
type WeightMode = "AHP" | "FUZZY_AHP" | "COMPARE";
type SortColumn = "rank" | "id" | "score";
type SortDirection = "asc" | "desc";

const BAR_CHART_LIMIT = 15;
const RADAR_CHIP_LIMIT = 12;

interface NormalizedDisplayRow {
  rowKey: string;
  id: string;
  rank: number;
  score: number;
  rawScores: Record<string, number | number[]> | null;
  intermediates: Record<string, number | string> | null;
}

interface HoverInspectionState {
  id: string;
  rank: number;
  score: number;
  methodLabel?: string;
  weightsOverride?: Record<string, number>;
  rawScores: Record<string, number | number[]> | null;
  intermediates: Record<string, number | string> | null;
  x: number;
  y: number;
}

export const RankingPage: React.FC = () => {
  const { theme } = useTheme();
  const axisColor = chartAxisColor(theme);
  const gridColor = chartGridColor(theme);

  const {
    role,
    criteria,
    weights,
    crispWeights,
    fuzzyAhpWeights,
    pairwiseMatrix,
    tfnDelta,
    alternatives,
  } = useMCDM();

  const isSupplier = role === "supplier";

  // Solver and weighting mode selection
  const [selectedMethod, setSelectedMethod] = useState<SolverMethod>("TOPSIS");
  const [weightMode, setWeightMode] = useState<WeightMode>("AHP");
  const [vikorV, setVikorV] = useState(0.5);
  const [vikorViewTab, setVikorViewTab] = useState<VikorViewTab>("comparison");

  // Sorting
  const [sortCol, setSortCol] = useState<SortColumn>("rank");
  const [sortDir, setSortDir] = useState<SortDirection>("asc");

  // Execution state
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [workspaceResults, setWorkspaceResults] = useState<RankedAlternative[]>([]);
  const [weightComparison, setWeightComparison] = useState<CompareWeightsResponse | null>(null);
  const [vikorCompareResult, setVikorCompareResult] = useState<WorkspaceVikorCompareResponse | null>(null);

  // Resolved criteria weights
  const resolvedAhpWeights =
    Object.keys(crispWeights).length > 0 ? crispWeights : weights;
  const resolvedFuzzyWeights =
    Object.keys(fuzzyAhpWeights).length > 0 ? fuzzyAhpWeights : weights;
  const activeWorkspaceWeights =
    selectedMethod === "TOPSIS" && weightMode === "AHP"
      ? resolvedAhpWeights
      : selectedMethod === "TOPSIS" && weightMode === "FUZZY_AHP"
      ? resolvedFuzzyWeights
      : weights;

  // Radar selection
  const [selectedRadarKeys, setSelectedRadarKeys] = useState<string[]>([]);

  // Hovered item for inspection popup
  const [hoveredAltData, setHoveredAltData] = useState<HoverInspectionState | null>(null);

  const latestRun = useRef(0);

  const handleRunSolve = async () => {
    const run = ++latestRun.current;
    if (alternatives.length === 0 || criteria.length === 0) {
      setWorkspaceResults([]);
      setWeightComparison(null);
      setVikorCompareResult(null);
      setErrorMsg(
        "No companies to rank. Add or import some with Manage Decision Matrix & Entities, or load a scenario from Data Generation."
      );
      return;
    }
    if (alternatives.length < 2) {
      setWorkspaceResults([]);
      setWeightComparison(null);
      setVikorCompareResult(null);
      setErrorMsg("MCDM ranking requires at least 2 alternatives to evaluate.");
      return;
    }
    if (criteria.length < 2) {
      setWorkspaceResults([]);
      setWeightComparison(null);
      setVikorCompareResult(null);
      setErrorMsg("MCDM ranking requires at least 2 criteria.");
      return;
    }
    if (
      selectedMethod === "VIKOR"
        ? Object.keys(resolvedAhpWeights).length === 0 &&
          Object.keys(resolvedFuzzyWeights).length === 0 &&
          pairwiseMatrix.length !== criteria.length
        : Object.keys(activeWorkspaceWeights).length === 0
    ) {
      setErrorMsg("System criteria weights are empty. Please configure and verify weights in Criteria Weights page.");
      return;
    }

    setErrorMsg(null);
    setLoading(true);
    setHoveredAltData(null);

    try {
      if (selectedMethod === "VIKOR") {
        const res = await api.solveWorkspaceVikorCompare({
          criteria,
          alternatives,
          vikor_v: vikorV,
          ...(Object.keys(resolvedAhpWeights).length > 0 && { weights_ahp: resolvedAhpWeights }),
          ...(Object.keys(resolvedFuzzyWeights).length > 0 && { weights_fahp: resolvedFuzzyWeights }),
          ...(pairwiseMatrix.length === criteria.length && { pairwise_matrix: pairwiseMatrix }),
          tfn_delta: tfnDelta,
        });
        if (run !== latestRun.current) return;

        setVikorCompareResult(res);
        setWorkspaceResults(res.fahp_rankings);
        setWeightComparison(null);
        const topList = vikorViewTab === "crisp_ahp" ? res.ahp_rankings : res.fahp_rankings;
        setSelectedRadarKeys(topList.slice(0, 3).map((r) => r.id));
      } else {
        const [res, compRes] = await Promise.all([
          api.solve({
            method: selectedMethod,
            criteria,
            weights: activeWorkspaceWeights,
            alternatives,
            vikor_v: vikorV,
          }),
          selectedMethod === "TOPSIS" &&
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

        setVikorCompareResult(null);
        setWorkspaceResults(res.rankings);
        if (compRes) {
          setWeightComparison(compRes);
        }
        setSelectedRadarKeys(res.rankings.slice(0, 3).map((r) => r.id));
      }
    } catch (err: any) {
      if (run === latestRun.current) {
        setErrorMsg(err?.message || "Failed to execute MCDM ranking.");
      }
    } finally {
      if (run === latestRun.current) setLoading(false);
    }
  };

  // Auto-run solver cleanly whenever inputs, method, or weight mode change
  useEffect(() => {
    setErrorMsg(null);
    setSelectedRadarKeys(alternatives.slice(0, 3).map((a) => a.id));
    if (alternatives.length > 0 && criteria.length > 0) {
      const timer = setTimeout(() => {
        void handleRunSolve();
      }, 150);
      return () => clearTimeout(timer);
    }
    latestRun.current += 1;
    setWorkspaceResults([]);
    setWeightComparison(null);
    setVikorCompareResult(null);
  }, [
    role,
    criteria,
    alternatives,
    weights,
    crispWeights,
    fuzzyAhpWeights,
    pairwiseMatrix,
    tfnDelta,
    selectedMethod,
    weightMode,
    vikorV,
  ]);

  const toNormalizedRow = (r: RankedAlternative): NormalizedDisplayRow => ({
    rowKey: r.id,
    id: r.id,
    rank: r.rank,
    score: r.score,
    rawScores: r.raw_scores ?? alternatives.find((a) => a.id === r.id)?.scores ?? null,
    intermediates: r.intermediates ?? null,
  });

  const vikorAhpRows: NormalizedVikorRow[] = useMemo(
    () => (vikorCompareResult?.ahp_rankings ?? []).map(toNormalizedRow),
    [vikorCompareResult, alternatives]
  );

  const vikorFahpRows: NormalizedVikorRow[] = useMemo(
    () => (vikorCompareResult?.fahp_rankings ?? []).map(toNormalizedRow),
    [vikorCompareResult, alternatives]
  );

  // Normalized rows
  const allRows: NormalizedDisplayRow[] = useMemo(() => {
    if (selectedMethod === "VIKOR") {
      return vikorViewTab === "crisp_ahp" ? vikorAhpRows : vikorFahpRows;
    }
    return workspaceResults.map(toNormalizedRow);
  }, [selectedMethod, vikorViewTab, vikorAhpRows, vikorFahpRows, workspaceResults, alternatives]);

  // Sorted table rows
  const displayedRows = useMemo(() => {
    const rows = [...allRows];
    const dir = sortDir === "asc" ? 1 : -1;
    rows.sort((a, b) => {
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
    return rows;
  }, [allRows, sortCol, sortDir]);

  const handleToggleSort = (col: SortColumn) => {
    if (sortCol === col) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortCol(col);
      setSortDir(col === "score" ? "desc" : "asc");
    }
  };

  // Score Bar Chart
  const sortedForBar = allRows.slice(0, BAR_CHART_LIMIT).reverse();
  const barChartOption = {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: { left: "3%", right: "16%", bottom: "3%", top: "4%", containLabel: true },
    xAxis: {
      type: "value",
      splitNumber: 3,
      axisLabel: { color: axisColor, hideOverlap: true },
      splitLine: { lineStyle: { color: gridColor } },
    },
    yAxis: {
      type: "category",
      data: sortedForBar.map((r) => r.id),
      axisLabel: { formatter: (name: string) => wrapChartLabel(name), interval: 0, color: axisColor },
    },
    series: [
      {
        name: "Score",
        type: "bar",
        data: sortedForBar.map((r) => r.score),
        itemStyle: {
          color: isSupplier ? "#0f4662" : "#39466c",
          borderRadius: [0, 4, 4, 0],
        },
        label: {
          show: true,
          position: "right",
          formatter: (p: any) => p.value.toFixed(4),
          fontSize: 11,
          fontWeight: "bold",
          ...chartLabelStyle(theme),
        },
      },
    ],
  };

  // Radar Chart
  const radarCandidateRows = useMemo(() => {
    const topPool = allRows.slice(0, RADAR_CHIP_LIMIT);
    const extras = allRows.filter(
      (r) => selectedRadarKeys.includes(r.rowKey) && !topPool.some((p) => p.rowKey === r.rowKey)
    );
    return [...topPool, ...extras];
  }, [allRows, selectedRadarKeys]);

  const activeRadarRows = useMemo(() => {
    const matched = allRows.filter((r) => selectedRadarKeys.includes(r.rowKey));
    if (matched.length > 0) return matched;
    return allRows.slice(0, 3);
  }, [allRows, selectedRadarKeys]);

  const radarIndicators = criteria.map((c) => {
    const vals = allRows
      .map((r) => Number(r.rawScores?.[c.name] ?? 0))
      .filter((v) => Number.isFinite(v));
    const maxVal = vals.length > 0 ? Math.max(...vals, 10) : 10;
    return {
      name: c.name,
      max: maxVal * 1.1,
    };
  });

  const radarSeriesData = activeRadarRows.map((row, idx) => {
    const colors = ["#0f4662", "#2e7d5e", "#9a7c52", "#675584", "#39466c"];
    return {
      value: criteria.map((c) => Number(row.rawScores?.[c.name] ?? 0)),
      name: row.id,
      lineStyle: { width: 2.5 },
      itemStyle: { color: colors[idx % colors.length] },
    };
  });

  const radarChartOption = {
    tooltip: { trigger: "item" },
    legend: {
      data: radarSeriesData.map((d) => d.name),
      bottom: 0,
      textStyle: { color: axisColor },
    },
    radar: {
      indicator: radarIndicators,
      radius: "65%",
      axisName: { color: axisColor, formatter: (name?: string) => wrapChartLabel(name ?? "") },
      axisLine: { lineStyle: { color: gridColor } },
      splitLine: { lineStyle: { color: gridColor } },
      splitArea: {
        areaStyle: {
          color: ["rgba(250, 250, 250, 0.1)", "rgba(200, 200, 200, 0.1)"],
        },
      },
    },
    series: [
      {
        type: "radar",
        data: radarSeriesData,
      },
    ],
  };

  const renderSortIcon = (col: SortColumn) => {
    if (sortCol !== col) return <ArrowUpDown className="w-3 h-3 opacity-40 inline ml-1" />;
    return sortDir === "asc" ? (
      <ArrowUp className="w-3 h-3 text-brand-600 dark:text-brand-400 inline ml-1" />
    ) : (
      <ArrowDown className="w-3 h-3 text-brand-600 dark:text-brand-400 inline ml-1" />
    );
  };

  const openHoverForRow = (
    r: NormalizedDisplayRow,
    e: React.MouseEvent,
    methodLabel?: string,
    weightsOverride?: Record<string, number>
  ) => {
    setHoveredAltData({
      id: r.id,
      rank: r.rank,
      score: r.score,
      methodLabel,
      weightsOverride,
      rawScores: r.rawScores,
      intermediates: r.intermediates,
      x: e.clientX,
      y: e.clientY,
    });
  };

  const renderCriteriaWeightsLine = (
    mode: WeightMode,
    ahpMap: Record<string, number>,
    fuzzyMap: Record<string, number>
  ) => {
    if (criteria.length === 0) return null;

    if (mode === "AHP") {
      return (
        <div className="flex flex-wrap items-center justify-center gap-1.5 text-[11px] pt-1.5 border-t border-slate-200/60 dark:border-slate-700/60 w-full">
          <span className="font-bold text-slate-500 dark:text-slate-400 mr-1 flex items-center gap-1">
            <span>Applied Traditional AHP Weights:</span>
          </span>
          {criteria.map((c) => {
            const w = ahpMap[c.name] ?? 0;
            return (
              <span
                key={c.name}
                className="px-2 py-0.5 rounded-md bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 font-mono border border-slate-200 dark:border-slate-700 shadow-xs"
              >
                {c.name}: <strong className="text-blue-700 dark:text-blue-300">{(w * 100).toFixed(1)}%</strong>{" "}
                <span className="text-[10px] text-slate-400 font-normal">({w.toFixed(4)})</span>
              </span>
            );
          })}
        </div>
      );
    }

    if (mode === "FUZZY_AHP") {
      return (
        <div className="flex flex-wrap items-center justify-center gap-1.5 text-[11px] pt-1.5 border-t border-slate-200/60 dark:border-slate-700/60 w-full">
          <span className="font-bold text-slate-500 dark:text-slate-400 mr-1 flex items-center gap-1">
            <span>Applied Fuzzy AHP Weights:</span>
          </span>
          {criteria.map((c) => {
            const w = fuzzyMap[c.name] ?? 0;
            return (
              <span
                key={c.name}
                className="px-2 py-0.5 rounded-md bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 font-mono border border-slate-200 dark:border-slate-700 shadow-xs"
              >
                {c.name}: <strong className="text-emerald-700 dark:text-emerald-300">{(w * 100).toFixed(1)}%</strong>{" "}
                <span className="text-[10px] text-slate-400 font-normal">({w.toFixed(4)})</span>
              </span>
            );
          })}
        </div>
      );
    }

    return (
      <div className="flex flex-wrap items-center justify-center gap-1.5 text-[11px] pt-1.5 border-t border-slate-200/60 dark:border-slate-700/60 w-full">
        <span className="font-bold text-slate-500 dark:text-slate-400 mr-1 flex items-center gap-1">
          <span>Criteria Weights (1. Traditional AHP vs. 2. Fuzzy AHP · Difference):</span>
        </span>
        {criteria.map((c) => {
          const wAhp = ahpMap[c.name] ?? 0;
          const wFuzzy = fuzzyMap[c.name] ?? 0;
          const diff = wAhp - wFuzzy;
          return (
            <span
              key={c.name}
              className="px-2 py-0.5 rounded-md bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 font-mono border border-slate-200 dark:border-slate-700 shadow-xs"
            >
              {c.name}:{" "}
              <span className="text-blue-700 dark:text-blue-300 font-semibold">{wAhp.toFixed(4)}</span> vs{" "}
              <span className="text-emerald-700 dark:text-emerald-300 font-semibold">{wFuzzy.toFixed(4)}</span>{" "}
              <span
                className={`font-bold ${
                  Math.abs(diff) < 1e-4
                    ? "text-slate-400"
                    : diff > 0
                    ? "text-blue-600 dark:text-blue-400"
                    : "text-amber-600 dark:text-amber-400"
                }`}
              >
                (Δ {diff >= 0 ? `+${diff.toFixed(4)}` : diff.toFixed(4)})
              </span>
            </span>
          );
        })}
      </div>
    );
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page Header */}
      <PageHeader
        title={`MCDM Evaluation & Ranking (${isSupplier ? "Suppliers Evaluation" : "Buyers Evaluation"})`}
        description={`Execute VIKOR compromise ranking and TOPSIS distance to ideal neutrally across active ${role} entities, using the applied criteria weights.`}
        actions={
          <button
            onClick={handleRunSolve}
            disabled={loading || alternatives.length === 0}
            className="flex items-center gap-2 px-6 py-2.5 text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl transition-all shadow-md shadow-emerald-600/30 disabled:opacity-50"
          >
            <Play className="w-4 h-4 fill-current" />
            <span>{loading ? "Computing..." : `Run ${selectedMethod.replace("_", " ")}`}</span>
          </button>
        }
      />

      {/* Workspace Matrix Status Bar */}
      <MatrixStatusBar />

      {errorMsg && (
        <div className="p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          {errorMsg}
        </div>
      )}

      {/* Method Selection & Weighting Pipeline Card */}
      <div className="p-4 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
        <div className="flex flex-col items-center justify-center space-y-3">
          <div className="inline-flex items-center justify-center p-1.5 bg-slate-100/90 dark:bg-slate-800/80 rounded-2xl gap-2 shadow-inner">
            {(["TOPSIS", "FUZZY_TOPSIS", "VIKOR"] as const).map((m) => (
              <button
                key={m}
                onClick={() => setSelectedMethod(m)}
                className={`px-5 py-2 text-xs font-bold rounded-xl transition-all shadow-sm ${
                  selectedMethod === m
                    ? isSupplier
                      ? "bg-[#0f4662] text-white shadow-md shadow-[#0f4662]/30 scale-[1.02]"
                      : "bg-[#39466c] text-white shadow-md shadow-[#39466c]/30 scale-[1.02]"
                    : "bg-transparent text-slate-600 hover:text-slate-900 hover:bg-white/70 dark:text-slate-400 dark:hover:text-slate-100 dark:hover:bg-slate-700/60"
                }`}
              >
                {m.replace("_", " ")}
              </button>
            ))}
          </div>

          {/* TOPSIS Weighting Pipeline Selector */}
          {selectedMethod === "TOPSIS" && (
            <div className="flex flex-col items-center justify-center gap-2.5 px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl dark:bg-slate-800/40 dark:border-slate-800 text-xs w-full max-w-4xl">
              <div className="flex flex-wrap items-center justify-center gap-3">
                <span className="font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                  <Scale className="w-3.5 h-3.5 text-brand-600 dark:text-brand-400" />
                  <span>TOPSIS Weighting Pipeline:</span>
                </span>
                <div className="inline-flex items-center p-1 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg gap-1">
                  {(
                    [
                      { id: "AHP", label: "1. Traditional AHP Weights" },
                      { id: "FUZZY_AHP", label: "2. Fuzzy AHP Weights" },
                      { id: "COMPARE", label: "Compare Both (AHP vs. Fuzzy AHP)" },
                    ] as const
                  ).map((wm) => (
                    <button
                      key={wm.id}
                      onClick={() => setWeightMode(wm.id)}
                      className={`px-3 py-1.5 text-[11px] font-bold rounded-md transition-all ${
                        weightMode === wm.id
                          ? "bg-emerald-600 text-white shadow-sm"
                          : "text-slate-600 hover:text-slate-900 hover:bg-slate-100 dark:text-slate-400 dark:hover:text-slate-100 dark:hover:bg-slate-800"
                      }`}
                    >
                      {wm.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Criteria Weights for each page / view */}
              {renderCriteriaWeightsLine(weightMode, resolvedAhpWeights, resolvedFuzzyWeights)}
            </div>
          )}

          {selectedMethod === "VIKOR" && (
            <div className="flex flex-col items-center justify-center gap-2.5 px-4 py-3 bg-slate-50 border border-slate-200 rounded-xl dark:bg-slate-800/40 dark:border-slate-800 text-xs w-full max-w-4xl">
              <div className="flex flex-wrap items-center justify-center gap-3">
                <span className="font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                  <Scale className="w-3.5 h-3.5 text-brand-600 dark:text-brand-400" />
                  <span>VIKOR Weighting View:</span>
                </span>
                <div
                  role="tablist"
                  aria-label="VIKOR view mode"
                  className="inline-flex flex-wrap items-center justify-center p-1 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg gap-1"
                >
                  {(
                    [
                      {
                        id: "crisp_ahp",
                        label: "VIKOR (Crisp AHP)",
                        activeClass: "bg-blue-600 text-white shadow-sm",
                      },
                      {
                        id: "fuzzy_ahp",
                        label: "VIKOR (Fuzzy AHP)",
                        activeClass: "bg-emerald-600 text-white shadow-sm",
                      },
                      {
                        id: "comparison",
                        label: "Combined Comparison",
                        activeClass: isSupplier
                          ? "bg-[#0f4662] text-white shadow-sm"
                          : "bg-[#39466c] text-white shadow-sm",
                      },
                    ] as const
                  ).map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      role="tab"
                      id={`vikor-tab-${tab.id.replace("_", "-")}`}
                      aria-selected={vikorViewTab === tab.id}
                      onClick={() => setVikorViewTab(tab.id)}
                      className={`px-3 py-1.5 text-[11px] font-bold rounded-md transition-all ${
                        vikorViewTab === tab.id
                          ? tab.activeClass
                          : "text-slate-600 hover:text-slate-900 hover:bg-slate-100 dark:text-slate-400 dark:hover:text-slate-100 dark:hover:bg-slate-800"
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-center gap-4 pt-2 border-t border-slate-200/60 dark:border-slate-700/60 w-full text-xs">
                <span className="font-semibold text-slate-700 dark:text-slate-300">
                  Compromise Parameter (<MathSym>v</MathSym>): {vikorV.toFixed(2)}
                </span>
                <input
                  type="range"
                  min="0"
                  max="1"
                  step="0.05"
                  value={vikorV}
                  onChange={(e) => setVikorV(parseFloat(e.target.value))}
                  className="w-44 accent-brand-600 cursor-pointer"
                />
                <span className="text-[11px] text-slate-500">
                  <MathSym>v</MathSym> = 0.5 (Balanced Compromise), <MathSym>v</MathSym> &gt; 0.5 (Group Utility{" "}
                  <MathSym>S</MathSym>), <MathSym>v</MathSym> &lt; 0.5 (Individual Regret <MathSym>R</MathSym>)
                </span>
              </div>

              {/* Criteria Weights line — identical to TOPSIS UI */}
              {renderCriteriaWeightsLine(
                vikorViewTab === "crisp_ahp" ? "AHP" : vikorViewTab === "fuzzy_ahp" ? "FUZZY_AHP" : "COMPARE",
                vikorCompareResult?.weights_ahp ?? resolvedAhpWeights,
                vikorCompareResult?.weights_fahp ?? resolvedFuzzyWeights
              )}
            </div>
          )}
        </div>
      </div>

      {/* Side-by-Side TOPSIS Weighting Comparison Table (1. Traditional AHP vs 2. Fuzzy AHP) */}
      {selectedMethod === "TOPSIS" && weightMode === "COMPARE" && weightComparison && (
        <div className="p-6 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-5">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-100 dark:border-slate-800 pb-4">
            <div className="space-y-1">
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Scale className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
                <span>TOPSIS Ranking Comparison: Traditional AHP vs. Fuzzy AHP Criteria Weights</span>
              </h3>
              <p className="text-xs text-slate-500">
                Side-by-side comparison of TOPSIS relative closeness scores (<MathSym>P_i</MathSym>) and rankings on identical alternatives.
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

          {/* Alternatives Comparison Table */}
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

      {/* VIKOR Split View: Crisp AHP vs. Fuzzy AHP vs. Combined Comparison */}
      {selectedMethod === "VIKOR" && vikorCompareResult && (
        <VikorCompareSection
          viewTab={vikorViewTab}
          isSupplier={isSupplier}
          vikorV={vikorV}
          weightOriginLabel={
            vikorCompareResult.weight_origin === "applied_weights"
              ? "Applied Criteria Weights"
              : vikorCompareResult.weight_origin === "pairwise_matrix"
              ? "Derived from Pairwise Matrix"
              : "System Weights"
          }
          ahpRows={vikorAhpRows}
          fahpRows={vikorFahpRows}
          weightsAhp={vikorCompareResult.weights_ahp}
          weightsFahp={vikorCompareResult.weights_fahp}
          weightComparison={vikorCompareResult.weight_comparison}
          comparisonRows={vikorCompareResult.comparison_rows}
          contextMetrics={vikorCompareResult.context_metrics}
          summary={vikorCompareResult.summary}
          sortCol={sortCol}
          sortDir={sortDir}
          onToggleSort={handleToggleSort}
          onHoverRow={openHoverForRow}
          onMoveHover={(e) =>
            setHoveredAltData((prev) => (prev ? { ...prev, x: e.clientX, y: e.clientY } : null))
          }
          onLeaveHover={() => setHoveredAltData(null)}
        />
      )}

      {/* Results View: Podium + Table + Bar Chart (TOPSIS & Fuzzy TOPSIS single views; Hidden in Compare Both mode) */}
      {allRows.length > 0 && !(selectedMethod === "TOPSIS" && weightMode === "COMPARE") && (
        <div className="space-y-6">
          {selectedMethod !== "VIKOR" && (
            <>
              {/* Podium (Top 3) */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {allRows.slice(0, 3).map((r, idx) => {
              const medals = [
                {
                  title: "Rank #1 Winner",
                  bg: "bg-amber-500/10 border-amber-300 dark:border-amber-700",
                },
                {
                  title: "Rank #2 Runner-Up",
                  bg: "bg-slate-500/10 border-slate-300 dark:border-slate-700",
                },
                {
                  title: "Rank #3 Finalist",
                  bg: "bg-amber-900/10 border-amber-800 dark:border-amber-800",
                },
              ][idx];

              return (
                <div
                  key={r.rowKey}
                  onMouseEnter={(e) => openHoverForRow(r, e)}
                  onMouseMove={(e) =>
                    setHoveredAltData((prev) => (prev ? { ...prev, x: e.clientX, y: e.clientY } : null))
                  }
                  onMouseLeave={() => setHoveredAltData(null)}
                  className={`p-5 rounded-2xl border flex items-center justify-between shadow-sm cursor-pointer transition-all duration-200 hover:shadow-lg hover:scale-[1.01] hover:ring-2 hover:ring-brand-500/40 ${medals.bg}`}
                >
                  <div className="space-y-1 min-w-0">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                      {medals.title}
                    </span>
                    <h4 className="text-base font-bold text-slate-900 dark:text-white truncate">
                      {r.id}
                    </h4>
                    <p className="text-xs font-mono font-bold text-brand-600 dark:text-brand-400">
                      Score: {r.score.toFixed(4)}
                    </p>
                  </div>
                  <div className="w-10 h-10 rounded-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex items-center justify-center shadow-xs flex-shrink-0">
                    <Trophy className="w-5 h-5 text-amber-500" />
                  </div>
                </div>
              );
            })}
          </div>

          {/* Grid: Full Ranked Table & Score Bar Chart */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Table (Left column) */}
            <div className="lg:col-span-6 p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
                <div className="space-y-0.5">
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    {selectedMethod === "TOPSIS"
                      ? weightMode === "AHP"
                        ? "Ranked Alternatives (1. Traditional AHP Criteria Weights)"
                        : weightMode === "FUZZY_AHP"
                        ? "Ranked Alternatives (2. Fuzzy AHP Criteria Weights)"
                        : "Ranked Alternatives"
                      : "Ranked Alternatives"}
                  </h3>
                  <p className="text-[11px] text-slate-500 flex items-center gap-1">
                    <Info className="w-3 h-3 text-brand-500 inline" /> Hover over any row to inspect full scores &amp; metrics
                  </p>
                </div>
                <span className="text-xs font-medium px-2.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                  {displayedRows.length} total
                </span>
              </div>

              <div className="border border-slate-200 rounded-xl overflow-x-auto max-h-[540px] overflow-y-auto dark:border-slate-800">
                <table className="w-full text-left border-collapse text-xs">
                  <thead className="sticky top-0 z-10 bg-slate-100 dark:bg-slate-800">
                    <tr className="bg-slate-100/90 border-b border-slate-200 dark:bg-slate-800/80 dark:border-slate-700">
                      <th className="p-3 w-16 text-center font-bold text-slate-700 dark:text-slate-300">
                        <button
                          type="button"
                          onClick={() => handleToggleSort("rank")}
                          className="inline-flex items-center hover:text-brand-600"
                        >
                          Rank{renderSortIcon("rank")}
                        </button>
                      </th>
                      <th className="p-3 font-bold text-slate-700 dark:text-slate-300">
                        <button
                          type="button"
                          onClick={() => handleToggleSort("id")}
                          className="inline-flex items-center hover:text-brand-600"
                        >
                          {isSupplier ? "Supplier" : "Alternative"}
                          {renderSortIcon("id")}
                        </button>
                      </th>
                      <th className="p-3 text-right font-bold text-slate-700 dark:text-slate-300">
                        <button
                          type="button"
                          onClick={() => handleToggleSort("score")}
                          className="inline-flex items-center justify-end hover:text-brand-600"
                        >
                          {selectedMethod === "TOPSIS"
                            ? weightMode === "AHP"
                              ? "TOPSIS Score (AHP)"
                              : weightMode === "FUZZY_AHP"
                              ? "TOPSIS Score (Fuzzy AHP)"
                              : "Score"
                            : "Score"}
                          {renderSortIcon("score")}
                        </button>
                      </th>
                      <th className="p-3 text-right font-bold text-slate-700 dark:text-slate-300">Intermediates</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {displayedRows.map((r) => (
                      <tr
                        key={r.rowKey}
                        onMouseEnter={(e) => openHoverForRow(r, e)}
                        onMouseMove={(e) =>
                          setHoveredAltData((prev) => (prev ? { ...prev, x: e.clientX, y: e.clientY } : null))
                        }
                        onMouseLeave={() => setHoveredAltData(null)}
                        className="hover:bg-brand-50/50 dark:hover:bg-slate-800/70 cursor-pointer transition-colors"
                      >
                        <td className="p-3 text-center">
                          <span
                            className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-[11px] font-bold ${
                              r.rank === 1
                                ? "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300"
                                : r.rank === 2
                                ? "bg-slate-200 text-slate-800 dark:bg-slate-800 dark:text-slate-300"
                                : r.rank === 3
                                ? "bg-amber-50 text-amber-900 dark:bg-amber-950/60 dark:text-amber-400"
                                : "text-slate-600 dark:text-slate-400"
                            }`}
                          >
                            {r.rank}
                          </span>
                        </td>
                        <td className="p-3">
                          <div className="font-semibold text-slate-800 dark:text-slate-200">{r.id}</div>
                        </td>
                        <td className="p-3 font-mono font-bold text-right text-brand-700 dark:text-brand-300">
                          {r.score.toFixed(4)}
                        </td>
                        <td className="p-3 text-[11px] text-right font-mono text-slate-500 whitespace-nowrap">
                          {r.intermediates
                            ? Object.entries(r.intermediates)
                                .map(([k, v]) => `${k.replace("_", "")}: ${typeof v === "number" ? v.toFixed(3) : v}`)
                                .join(" | ")
                            : "-"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Score Hierarchy (Bar Chart - Right column) */}
            <div className="lg:col-span-6 p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
                <div className="space-y-0.5">
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    Score Hierarchy (Top {Math.min(BAR_CHART_LIMIT, allRows.length)} of {allRows.length})
                  </h3>
                  <p className="text-[11px] text-slate-500">
                    Highest-ranking {isSupplier ? "suppliers" : "buyers"} by relative closeness score
                  </p>
                </div>
              </div>

              <div className="h-[540px]">
                <ReactECharts
                  option={barChartOption}
                  notMerge={true}
                  lazyUpdate={true}
                  style={{ height: "100%", width: "100%" }}
                />
              </div>
            </div>
          </div>
            </>
          )}

          {/* Multi-Criteria Profile (Radar) */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Multi-Criteria Profile (Radar Analysis)
                </h3>
                <p className="text-xs text-slate-500">
                  Select up to 5 alternatives to overlay their criteria performance profiles
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-1.5 max-h-24 overflow-y-auto">
                {radarCandidateRows.map((a) => {
                  const isSel = selectedRadarKeys.includes(a.rowKey);
                  return (
                    <button
                      key={a.rowKey}
                      type="button"
                      onClick={() => {
                        setSelectedRadarKeys((prev) =>
                          isSel
                            ? prev.filter((k) => k !== a.rowKey)
                            : prev.length < 5
                            ? [...prev, a.rowKey]
                            : prev
                        );
                      }}
                      className={`px-2.5 py-1 text-xs font-semibold rounded-lg border transition-all ${
                        isSel
                          ? "bg-brand-50 border-brand-500 text-brand-700 dark:bg-brand-950 dark:border-brand-600 dark:text-brand-300 shadow-xs"
                          : "bg-slate-50 text-slate-600 border-slate-200 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-300"
                      }`}
                    >
                      #{a.rank} {a.id}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="h-96">
              <ReactECharts
                option={radarChartOption}
                notMerge={true}
                lazyUpdate={true}
                style={{ height: "100%", width: "100%" }}
              />
            </div>
          </div>
        </div>
      )}

      {/* Floating Detailed Hover Card */}
      {hoveredAltData && (() => {
        const hoverCriteria = criteria;
        const hoverWeights = hoveredAltData.weightsOverride ?? activeWorkspaceWeights;
        const rawScoresMap =
          hoveredAltData.rawScores ?? alternatives.find((a) => a.id === hoveredAltData.id)?.scores ?? {};

        const isMultiCol = hoverCriteria.length > 4;
        const cardWidth = isMultiCol ? 560 : 380;
        let posX = hoveredAltData.x + 18;
        let posY = hoveredAltData.y + 18;

        const rowCount = isMultiCol ? Math.ceil(hoverCriteria.length / 2) : hoverCriteria.length;
        const estimatedHeight = 120 + (hoveredAltData.intermediates ? 55 : 0) + rowCount * 32 + 30;

        if (typeof window !== "undefined") {
          if (posX + cardWidth > window.innerWidth - 16) {
            posX = Math.max(12, hoveredAltData.x - cardWidth - 18);
          }
          if (posY + estimatedHeight > window.innerHeight - 16) {
            posY = Math.max(12, window.innerHeight - estimatedHeight - 16);
          }
        }

        return (
          <div
            style={{
              position: "fixed",
              left: `${posX}px`,
              top: `${posY}px`,
              width: `${cardWidth}px`,
              zIndex: 9999,
              pointerEvents: "none",
            }}
            className="p-4 bg-white/95 dark:bg-slate-900/95 backdrop-blur-md rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-700 animate-in fade-in duration-150 space-y-3"
          >
            {/* Header */}
            <div className="flex items-start justify-between gap-2 border-b border-slate-100 dark:border-slate-800 pb-2.5">
              <div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-brand-50 text-brand-700 border border-brand-200 dark:bg-brand-950 dark:text-brand-300 dark:border-brand-800">
                    Rank #{hoveredAltData.rank}
                  </span>
                  <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">
                    {hoveredAltData.methodLabel ?? selectedMethod.replace("_", " ")}
                  </span>
                </div>
                <h4 className="text-sm font-bold text-slate-900 dark:text-white mt-1 break-words">
                  {hoveredAltData.id}
                </h4>
              </div>
              <div className="text-right flex-shrink-0">
                <span className="text-[10px] font-semibold text-slate-400 block uppercase">Final Score</span>
                <span className="text-sm font-mono font-bold text-brand-600 dark:text-brand-400">
                  {hoveredAltData.score.toFixed(4)}
                </span>
              </div>
            </div>

            {/* Method Intermediates */}
            {hoveredAltData.intermediates && Object.keys(hoveredAltData.intermediates).length > 0 && (
              <div className="p-2 bg-slate-50 dark:bg-slate-800/50 rounded-xl border border-slate-100 dark:border-slate-800 space-y-1">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">
                  Method Intermediates
                </span>
                <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
                  {Object.entries(hoveredAltData.intermediates).map(([k, v]) => (
                    <div
                      key={k}
                      className="flex items-center gap-1.5 px-2 py-0.5 bg-white dark:bg-slate-800 rounded-md border border-slate-100 dark:border-slate-700/60 text-[11px]"
                    >
                      <span className="text-slate-500 font-semibold inline-flex items-center">
                        {k === "d_plus" ? (
                          <>
                            <span className="italic">d</span>
                            <sup>+</sup>:
                          </>
                        ) : k === "d_minus" ? (
                          <>
                            <span className="italic">d</span>
                            <sup>−</sup>:
                          </>
                        ) : (
                          `${k}:`
                        )}
                      </span>
                      <span className="text-slate-800 dark:text-slate-200 font-bold">
                        {typeof v === "number" ? v.toFixed(4) : String(v)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Criteria Scores Grid */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-[10px] font-bold text-slate-500 uppercase tracking-wider">
                <span>Criteria Evaluation ({hoverCriteria.length} criteria)</span>
                <span>Raw Score &amp; Weight</span>
              </div>

              <div className={`grid ${isMultiCol ? "grid-cols-2 gap-1.5" : "grid-cols-1 gap-1"}`}>
                {hoverCriteria.map((c) => {
                  const rawVal = rawScoresMap?.[c.name];
                  const w = hoverWeights[c.name] ?? 0;
                  const isBenefit = c.type === "benefit";

                  let valStr = "-";
                  if (rawVal !== undefined && rawVal !== null) {
                    if (Array.isArray(rawVal)) {
                      valStr = `[${rawVal.map((x) => Number(x).toFixed(1)).join(", ")}]`;
                    } else if (typeof rawVal === "number") {
                      valStr = rawVal.toFixed(2);
                    } else {
                      valStr = String(rawVal);
                    }
                  }

                  return (
                    <div
                      key={c.name}
                      className="flex items-center justify-between px-2.5 py-1 rounded-lg bg-slate-50 dark:bg-slate-800/40 border border-slate-100 dark:border-slate-800 text-[11px]"
                    >
                      <div className="flex items-center gap-1.5 truncate max-w-[145px]" title={c.name}>
                        <span
                          className={`inline-block w-1.5 h-1.5 rounded-full flex-shrink-0 ${
                            isBenefit ? "bg-emerald-500" : "bg-rose-500"
                          }`}
                        />
                        <span className="text-slate-700 dark:text-slate-300 font-medium truncate">
                          {c.name}
                        </span>
                        <span className="text-[9px] text-slate-400 font-mono flex-shrink-0">
                          {isBenefit ? "↑" : "↓"}
                        </span>
                      </div>
                      <div className="font-mono text-right flex items-center gap-1.5 flex-shrink-0">
                        <span className="text-slate-900 dark:text-slate-100 font-bold">{valStr}</span>
                        <span className="text-[10px] text-slate-400">({(w * 100).toFixed(0)}%)</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="pt-1.5 border-t border-slate-100 dark:border-slate-800 text-[10px] text-slate-400">
              <span>Benefit (↑) / Cost (↓)</span>
            </div>
          </div>
        );
      })()}
    </div>
  );
};
