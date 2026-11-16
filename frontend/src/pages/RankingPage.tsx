import React, { useEffect, useMemo, useRef, useState } from "react";
import ReactECharts from "echarts-for-react";
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  Database,
  Info,
  Layers,
  Play,
  Search,
  Trophy,
  X,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { useTheme } from "../context/ThemeContext";
import { api } from "../lib/api";
import { chartAxisColor, chartGridColor, chartLabelStyle, wrapChartLabel } from "../lib/utils";
import {
  CriterionDef,
  DatasetRankedRow,
  DatasetScope,
  DatasetSolveResponse,
  DatasetWeightSource,
  RankedAlternative,
} from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { MathSym } from "../components/MathSym";
import { MatrixStatusBar } from "../components/MatrixManager";

type SolverMethod = "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR";
type RankingSourceMode = "dataset" | "workspace";
type SortColumn = "rank" | "id" | "year" | "industry" | "score";
type SortDirection = "asc" | "desc";

// The score chart stays readable up to this many bars; the table lists every row
const BAR_CHART_LIMIT = 15;
const RADAR_CHIP_LIMIT = 12;
const DEFAULT_YEARS = [2023, 2022, 2021, 2020, 2019, 2018];
const DEFAULT_INDUSTRIES = [
  "FMCG",
  "Automotive",
  "Industrial Manufacturing",
  "Pharmaceutical",
  "Food & Beverage",
  "Consumer Goods",
  "Packaging",
];

interface NormalizedDisplayRow {
  rowKey: string;
  id: string;
  rank: number;
  score: number;
  year?: number;
  industry?: string;
  context?: string;
  country?: string | null;
  companySize?: string | null;
  rawScores?: Record<string, any> | null;
  intermediates?: Record<string, any> | null;
}

interface HoverInspectionState {
  id: string;
  rank: number;
  score: number;
  year?: number;
  industry?: string;
  context?: string;
  country?: string | null;
  companySize?: string | null;
  rawScores?: Record<string, any> | null;
  intermediates?: Record<string, any> | null;
  x: number;
  y: number;
}

export const RankingPage: React.FC = () => {
  const {
    role,
    dataSource,
    criteria,
    weights,
    alternatives,
    activeSeed,
    loadedYear,
    tfnDelta,
    generatorSizes,
    expertPanel,
  } = useMCDM();
  const { theme } = useTheme();
  const axisColor = chartAxisColor(theme);
  const gridColor = chartGridColor(theme);

  const isSupplier = role === "supplier";
  const isCustomOrTextbook = useMemo(
    () => dataSource === "custom" || criteria.some((c) => c.name === "Price"),
    [dataSource, criteria]
  );

  // Source mode: Full multi-year/industry dataset vs single workspace matrix
  const [sourceMode, setSourceMode] = useState<RankingSourceMode>(() =>
    isCustomOrTextbook ? "workspace" : "dataset"
  );

  // Common solver selection
  const [selectedMethod, setSelectedMethod] = useState<SolverMethod>("TOPSIS");
  const [vikorV, setVikorV] = useState(0.5);

  // Dataset filter controls
  const [selectedYear, setSelectedYear] = useState<number | null>(() => loadedYear ?? 2023);
  // A loaded scenario is one industry: its experts' weights rank that industry's companies
  const [selectedIndustry, setSelectedIndustry] = useState<string | null>(() => expertPanel?.industry ?? null);
  const [datasetScope, setDatasetScope] = useState<DatasetScope>("pool_wide");
  const [weightSource, setWeightSource] = useState<DatasetWeightSource>("fuzzy_ahp");
  const [searchQuery, setSearchQuery] = useState("");
  const [sortCol, setSortCol] = useState<SortColumn>("rank");
  const [sortDir, setSortDir] = useState<SortDirection>("asc");
  const [selectedChartContext, setSelectedChartContext] = useState<string>("");

  // Execution state
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [workspaceResults, setWorkspaceResults] = useState<RankedAlternative[]>([]);
  const [datasetResponse, setDatasetResponse] = useState<DatasetSolveResponse | null>(null);

  // Radar selection (stores unique rowKey in dataset mode or id in workspace mode)
  const [selectedRadarKeys, setSelectedRadarKeys] = useState<string[]>([]);

  // Hovered item for criteria & intermediate inspection popup
  const [hoveredAltData, setHoveredAltData] = useState<HoverInspectionState | null>(null);

  const latestRun = useRef(0);

  // Switch cleanly when user loads a custom CSV or Methods.tex textbook case
  useEffect(() => {
    if (isCustomOrTextbook) {
      setSourceMode("workspace");
    }
  }, [isCustomOrTextbook]);

  // Sync year if user just loaded a specific year from Data Generation
  useEffect(() => {
    if (loadedYear !== null) {
      setSelectedYear(loadedYear);
      setSourceMode("dataset");
    }
  }, [loadedYear]);

  // ...and its industry, so the ranking uses the same experts and companies as the loaded scenario
  useEffect(() => {
    if (expertPanel) {
      setSelectedIndustry(expertPanel.industry);
      setSelectedYear(expertPanel.year);
      setSourceMode("dataset");
    }
  }, [expertPanel]);

  const handleRunDatasetSolve = async () => {
    const run = ++latestRun.current;
    setErrorMsg(null);
    setLoading(true);
    setHoveredAltData(null);

    try {
      const res = await api.solveDataset({
        method: selectedMethod,
        entity_type: role,
        seed: activeSeed ?? 42,
        tfn_delta: tfnDelta > 0 ? tfnDelta : 1.0,
        n_suppliers: generatorSizes.suppliers,
        n_buyers: generatorSizes.buyers,
        year: selectedYear,
        industry: selectedIndustry,
        scope: selectedIndustry ? "per_industry" : datasetScope,
        weight_source: weightSource,
        vikor_v: vikorV,
      });
      if (run !== latestRun.current) return;

      setDatasetResponse(res);

      // Determine default chart context and default top-3 radar selection
      const firstContext = res.rankings[0]?.context ?? "";
      setSelectedChartContext((prev) =>
        prev && res.rankings.some((r) => r.context === prev) ? prev : firstContext
      );
      const topRows = res.rankings.filter((r) => !firstContext || r.context === firstContext).slice(0, 3);
      setSelectedRadarKeys(topRows.map((r) => `${r.year}|${r.context}|${r.id}`));
    } catch (err: any) {
      if (run === latestRun.current) {
        setErrorMsg(err?.message || "Failed to execute dataset ranking.");
      }
    } finally {
      if (run === latestRun.current) setLoading(false);
    }
  };

  const handleRunWorkspaceSolve = async () => {
    const run = ++latestRun.current;
    if (alternatives.length === 0 || criteria.length === 0) {
      setWorkspaceResults([]);
      setErrorMsg(
        "No companies to rank. Add or import some with Manage Decision Matrix & Entities, or load a scenario from Data Generation."
      );
      return;
    }
    if (alternatives.length < 2) {
      setWorkspaceResults([]);
      setErrorMsg("MCDM ranking requires at least 2 alternatives to evaluate.");
      return;
    }
    if (criteria.length < 2) {
      setWorkspaceResults([]);
      setErrorMsg("MCDM ranking requires at least 2 criteria.");
      return;
    }
    if (Object.keys(weights).length === 0) {
      setErrorMsg("System criteria weights are empty. Please configure and verify weights in Criteria Weights page.");
      return;
    }

    setErrorMsg(null);
    setLoading(true);
    setHoveredAltData(null);

    try {
      const res = await api.solve({
        method: selectedMethod,
        criteria,
        weights,
        alternatives,
        vikor_v: vikorV,
      });
      if (run !== latestRun.current) return;

      setWorkspaceResults(res.rankings);
      if (res.rankings.length > 0) {
        setSelectedRadarKeys(res.rankings.slice(0, 3).map((r) => r.id));
      }
    } catch (err: any) {
      if (run === latestRun.current) {
        setErrorMsg(err?.message || "Failed to execute solver.");
      }
    } finally {
      if (run === latestRun.current) setLoading(false);
    }
  };

  const handleRunActiveSolve = () => {
    if (sourceMode === "dataset") {
      void handleRunDatasetSolve();
    } else {
      void handleRunWorkspaceSolve();
    }
  };

  // Auto-run dataset solver cleanly whenever filters, method, role, or workbook config change
  useEffect(() => {
    if (sourceMode !== "dataset") return;
    const timer = setTimeout(() => {
      void handleRunDatasetSolve();
    }, 150);
    return () => clearTimeout(timer);
  }, [
    sourceMode,
    role,
    selectedMethod,
    vikorV,
    selectedYear,
    selectedIndustry,
    datasetScope,
    weightSource,
    activeSeed,
    tfnDelta,
    generatorSizes.suppliers,
    generatorSizes.buyers,
  ]);

  // Auto-run workspace solver cleanly whenever matrix inputs or method change
  useEffect(() => {
    if (sourceMode !== "workspace") return;
    setErrorMsg(null);
    setSelectedRadarKeys(alternatives.slice(0, 3).map((a) => a.id));
    if (alternatives.length > 0 && criteria.length > 0) {
      const timer = setTimeout(() => {
        void handleRunWorkspaceSolve();
      }, 200);
      return () => clearTimeout(timer);
    }
    latestRun.current += 1;
    setWorkspaceResults([]);
  }, [sourceMode, role, criteria, alternatives, weights, selectedMethod, vikorV]);

  // Determine whether current dataset view contains multiple independent ranking pools
  const isMultiContextView =
    sourceMode === "dataset" &&
    (selectedYear === null || (selectedIndustry === null && datasetScope === "per_industry"));

  // Convert active response into normalized rows
  const allRows: NormalizedDisplayRow[] = useMemo(() => {
    if (sourceMode === "workspace") {
      return workspaceResults.map((r) => ({
        rowKey: r.id,
        id: r.id,
        rank: r.rank,
        score: r.score,
        rawScores: r.raw_scores ?? alternatives.find((a) => a.id === r.id)?.scores ?? null,
        intermediates: r.intermediates ?? null,
      }));
    }

    if (!datasetResponse) return [];
    return datasetResponse.rankings.map((r: DatasetRankedRow) => ({
      rowKey: `${r.year}|${r.context}|${r.id}`,
      id: r.id,
      rank: r.rank,
      score: r.score,
      year: r.year,
      industry: r.industry,
      context: r.context,
      country: r.country,
      companySize: r.company_size,
      rawScores: r.raw_scores ?? null,
      intermediates: r.intermediates ?? null,
    }));
  }, [sourceMode, workspaceResults, alternatives, datasetResponse]);

  // Search filter
  const searchedRows = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q || sourceMode !== "dataset") return allRows;
    return allRows.filter(
      (r) =>
        r.id.toLowerCase().includes(q) ||
        (r.industry ?? "").toLowerCase().includes(q) ||
        (r.country ?? "").toLowerCase().includes(q) ||
        (r.year !== undefined && String(r.year).includes(q)) ||
        (r.companySize ?? "").toLowerCase().includes(q)
    );
  }, [allRows, searchQuery, sourceMode]);

  // Sorted table rows
  const displayedRows = useMemo(() => {
    const rows = [...searchedRows];
    const dir = sortDir === "asc" ? 1 : -1;
    rows.sort((a, b) => {
      if (sortCol === "rank") {
        if (a.rank !== b.rank) return (a.rank - b.rank) * dir;
        if ((a.year ?? 0) !== (b.year ?? 0)) return ((b.year ?? 0) - (a.year ?? 0));
        return a.id.localeCompare(b.id);
      }
      if (sortCol === "score") {
        if (a.score !== b.score) return (a.score - b.score) * dir;
        return a.rank - b.rank;
      }
      if (sortCol === "year") {
        if ((a.year ?? 0) !== (b.year ?? 0)) return ((a.year ?? 0) - (b.year ?? 0)) * dir;
        return a.rank - b.rank;
      }
      if (sortCol === "industry") {
        const cmp = (a.industry ?? "").localeCompare(b.industry ?? "");
        if (cmp !== 0) return cmp * dir;
        return a.rank - b.rank;
      }
      return a.id.localeCompare(b.id) * dir;
    });
    return rows;
  }, [searchedRows, sortCol, sortDir]);

  const handleToggleSort = (col: SortColumn) => {
    if (sortCol === col) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortCol(col);
      setSortDir(col === "score" || col === "year" ? "desc" : "asc");
    }
  };

  // Distinct contexts available in dataset mode (used by multi-context leaders & chart selector)
  const availableContexts = useMemo(() => {
    if (sourceMode !== "dataset") return [];
    const seen: string[] = [];
    allRows.forEach((r) => {
      if (r.context && !seen.includes(r.context)) seen.push(r.context);
    });
    return seen;
  }, [allRows, sourceMode]);

  const activeChartContext =
    selectedChartContext && availableContexts.includes(selectedChartContext)
      ? selectedChartContext
      : availableContexts[0] ?? "";

  // Context winners (#1 of each year/industry context for multi-context view)
  const contextLeaders = useMemo(() => {
    if (!isMultiContextView) return [];
    const map = new Map<string, { leader: NormalizedDisplayRow; poolSize: number }>();
    allRows.forEach((r) => {
      const key = r.context ?? "All";
      const existing = map.get(key);
      if (!existing) {
        map.set(key, { leader: r, poolSize: 1 });
      } else {
        existing.poolSize += 1;
        if (r.rank < existing.leader.rank) {
          existing.leader = r;
        }
      }
    });
    return Array.from(map.entries()).map(([context, info]) => ({ context, ...info }));
  }, [allRows, isMultiContextView]);

  // Rows feeding the Bar Chart (always within one context so bar heights compare fairly)
  const chartSourceRows = useMemo(() => {
    if (sourceMode === "workspace") return allRows;
    const pool = activeChartContext ? allRows.filter((r) => r.context === activeChartContext) : allRows;
    return [...pool].sort((a, b) => a.rank - b.rank || a.id.localeCompare(b.id));
  }, [sourceMode, allRows, activeChartContext]);

  const sortedForBar = chartSourceRows.slice(0, BAR_CHART_LIMIT).reverse();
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

  // Active criteria & weights for Radar & Hover Card
  const activeCriteria: CriterionDef[] =
    sourceMode === "dataset" ? datasetResponse?.criteria ?? criteria : criteria;

  const radarCandidateRows = useMemo(() => {
    if (sourceMode === "workspace") return allRows;
    const pool = chartSourceRows.length > 0 ? chartSourceRows : allRows;
    const topPool = pool.slice(0, RADAR_CHIP_LIMIT);
    const extras = allRows.filter(
      (r) => selectedRadarKeys.includes(r.rowKey) && !topPool.some((p) => p.rowKey === r.rowKey)
    );
    return [...topPool, ...extras];
  }, [sourceMode, allRows, chartSourceRows, selectedRadarKeys]);

  const activeRadarRows = useMemo(() => {
    const matched = allRows.filter((r) => selectedRadarKeys.includes(r.rowKey));
    if (matched.length > 0) return matched;
    return chartSourceRows.slice(0, 3);
  }, [allRows, selectedRadarKeys, chartSourceRows]);

  const radarIndicators = activeCriteria.map((c) => {
    const vals = (sourceMode === "dataset" ? chartSourceRows : allRows)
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
    const label =
      sourceMode === "dataset" && row.year && isMultiContextView
        ? `${row.id} (${row.year})`
        : row.id;
    return {
      value: activeCriteria.map((c) => Number(row.rawScores?.[c.name] ?? 0)),
      name: label,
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

  const openHoverForRow = (r: NormalizedDisplayRow, e: React.MouseEvent) => {
    setHoveredAltData({
      id: r.id,
      rank: r.rank,
      score: r.score,
      year: r.year,
      industry: r.industry,
      context: r.context,
      country: r.country,
      companySize: r.companySize,
      rawScores: r.rawScores,
      intermediates: r.intermediates,
      x: e.clientX,
      y: e.clientY,
    });
  };

  const yearOptions = datasetResponse?.available_years
    ? [...datasetResponse.available_years].sort((a, b) => b - a)
    : DEFAULT_YEARS;
  const industryOptions = datasetResponse?.available_industries ?? DEFAULT_INDUSTRIES;

  const activeWeightsSummary = datasetResponse?.weights_used ?? {};
  const sortedWeightEntries = Object.entries(activeWeightsSummary).sort(([, a], [, b]) => b - a);

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page Header */}
      <PageHeader
        title={`MCDM Evaluation & Ranking (${isSupplier ? "Suppliers Evaluation" : "Buyers Evaluation"})`}
        description={
          sourceMode === "dataset" ? (
            <>
              Rank all Stage-1 qualified {role}s across years and industries using{" "}
              <span className="font-semibold text-slate-700 dark:text-slate-200">
                {selectedMethod.replace("_", " ")}
              </span>{" "}
              with strict per-year temporal isolation.
            </>
          ) : (
            <>
              Execute VIKOR compromise ranking and TOPSIS distance to ideal across active workspace {role} entities, using the applied criteria weights.
            </>
          )
        }
        actions={
          <button
            onClick={handleRunActiveSolve}
            disabled={loading || (sourceMode === "workspace" && alternatives.length === 0)}
            className="flex items-center gap-2 px-6 py-2.5 text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl transition-all shadow-md shadow-emerald-600/30 disabled:opacity-50"
          >
            <Play className="w-4 h-4 fill-current" />
            <span>{loading ? "Computing..." : `Run ${selectedMethod.replace("_", " ")}`}</span>
          </button>
        }
      />

      {/* Evaluation Source Switcher + Workspace Matrix Status */}
      <div className="p-3 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="inline-flex p-1 bg-slate-100 dark:bg-slate-800 rounded-xl gap-1">
          <button
            onClick={() => setSourceMode("dataset")}
            className={`flex items-center gap-2 px-4 py-2 text-xs font-bold rounded-lg transition-all ${
              sourceMode === "dataset"
                ? isSupplier
                  ? "bg-[#0f4662] text-white shadow-sm"
                  : "bg-[#39466c] text-white shadow-sm"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
            }`}
          >
            <Database className="w-3.5 h-3.5" />
            <span>All {isSupplier ? "Suppliers" : "Buyers"} (Years &amp; Industry)</span>
          </button>
          <button
            onClick={() => setSourceMode("workspace")}
            className={`flex items-center gap-2 px-4 py-2 text-xs font-bold rounded-lg transition-all ${
              sourceMode === "workspace"
                ? isSupplier
                  ? "bg-[#0f4662] text-white shadow-sm"
                  : "bg-[#39466c] text-white shadow-sm"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
            <span>Workspace Matrix ({alternatives.length})</span>
          </button>
        </div>

        {sourceMode === "dataset" ? (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 font-mono text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700">
              Seed #{activeSeed ?? 42} · Δ={(tfnDelta > 0 ? tfnDelta : 1).toFixed(1)} ·{" "}
              {isSupplier ? `${generatorSizes.suppliers} Suppliers` : `${generatorSizes.buyers} Buyers`}
            </span>
            {datasetResponse && (
              <>
                <span className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 font-semibold">
                  {datasetResponse.total_qualified_rows} qualified ranked
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-slate-50 text-slate-600 dark:bg-slate-800/70 dark:text-slate-300 border border-slate-200 dark:border-slate-700">
                  {datasetResponse.excluded_unqualified_count} gate-excluded
                </span>
              </>
            )}
          </div>
        ) : null}
      </div>

      {sourceMode === "workspace" && <MatrixStatusBar />}

      {errorMsg && (
        <div className="p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          {errorMsg}
        </div>
      )}

      {/* Method Selection & Dataset Filters Card */}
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

          {selectedMethod === "VIKOR" && (
            <div className="flex flex-wrap items-center justify-center gap-4 px-4 py-2 bg-slate-50 border border-slate-200 rounded-xl dark:bg-slate-800/40 dark:border-slate-800 text-xs">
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
          )}
        </div>

        {/* Year, Industry, Scope, Weight Source & Search Filters (Dataset Mode) */}
        {sourceMode === "dataset" && (
          <div className="pt-3 border-t border-slate-100 dark:border-slate-800 space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
              {/* Year Filter */}
              <div className="space-y-1">
                <label
                  htmlFor="ranking-year-filter"
                  className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400"
                >
                  Evaluation Year
                </label>
                <select
                  id="ranking-year-filter"
                  value={selectedYear === null ? "ALL" : String(selectedYear)}
                  onChange={(e) => setSelectedYear(e.target.value === "ALL" ? null : Number(e.target.value))}
                  className="w-full px-3 py-2 text-xs font-semibold rounded-xl border border-slate-200 bg-slate-50 text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/40 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-100"
                >
                  <option value="ALL">All Years (2018–2023)</option>
                  {yearOptions.map((y) => (
                    <option key={y} value={String(y)}>
                      {y}
                    </option>
                  ))}
                </select>
              </div>

              {/* Industry Filter */}
              <div className="space-y-1">
                <label
                  htmlFor="ranking-industry-filter"
                  className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400"
                >
                  Industry Sector
                </label>
                <select
                  id="ranking-industry-filter"
                  value={selectedIndustry ?? "ALL"}
                  onChange={(e) => setSelectedIndustry(e.target.value === "ALL" ? null : e.target.value)}
                  className="w-full px-3 py-2 text-xs font-semibold rounded-xl border border-slate-200 bg-slate-50 text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/40 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-100"
                >
                  <option value="ALL">All Industries</option>
                  {industryOptions.map((ind) => (
                    <option key={ind} value={ind}>
                      {ind}
                    </option>
                  ))}
                </select>
              </div>

              {/* Evaluation Scope */}
              <div className="space-y-1">
                <span className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Comparison Pool
                </span>
                <div className="grid grid-cols-2 p-0.5 rounded-xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 h-[34px]">
                  <button
                    type="button"
                    disabled={selectedIndustry !== null}
                    onClick={() => setDatasetScope("pool_wide")}
                    title="Rank all qualified entities in the year together"
                    className={`text-[11px] font-bold rounded-lg transition-all truncate px-1.5 ${
                      selectedIndustry === null && datasetScope === "pool_wide"
                        ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                        : "text-slate-500 hover:text-slate-800 dark:text-slate-400 disabled:opacity-40"
                    }`}
                  >
                    Combined
                  </button>
                  <button
                    type="button"
                    disabled={selectedIndustry !== null}
                    onClick={() => setDatasetScope("per_industry")}
                    title="Rank strictly within each industry separately"
                    className={`text-[11px] font-bold rounded-lg transition-all truncate px-1.5 ${
                      selectedIndustry !== null || datasetScope === "per_industry"
                        ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                        : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                    }`}
                  >
                    By Industry
                  </button>
                </div>
              </div>

              {/* Weight Source */}
              <div className="space-y-1">
                <label
                  htmlFor="ranking-weight-source"
                  className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400"
                >
                  Criteria Weights
                </label>
                <select
                  id="ranking-weight-source"
                  value={weightSource}
                  onChange={(e) => setWeightSource(e.target.value as DatasetWeightSource)}
                  className="w-full px-3 py-2 text-xs font-semibold rounded-xl border border-slate-200 bg-slate-50 text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/40 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-100"
                >
                  <option value="fuzzy_ahp">Expert Fuzzy AHP</option>
                  <option value="crisp_ahp">Expert Crisp AHP</option>
                </select>
              </div>

              {/* Quick Filter / Search */}
              <div className="space-y-1">
                <label
                  htmlFor="ranking-search"
                  className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400"
                >
                  Search Entities
                </label>
                <div className="relative">
                  <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    id="ranking-search"
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder={`ID, country, industry...`}
                    className="w-full pl-8 pr-7 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 text-slate-800 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-brand-500/40 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-100"
                  />
                  {searchQuery && (
                    <button
                      type="button"
                      onClick={() => setSearchQuery("")}
                      aria-label="Clear search"
                      className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </div>
            </div>

            {/* Active Weights Summary Strip */}
            {sortedWeightEntries.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] pt-1">
                <span className="font-bold uppercase tracking-wider text-slate-400 mr-1">
                  {Object.keys(datasetResponse?.weights_by_context ?? {}).length > 1
                    ? "Mean Weights:"
                    : "Active Weights:"}
                </span>
                {sortedWeightEntries.map(([crit, w]) => (
                  <span
                    key={crit}
                    className="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-mono border border-slate-200/80 dark:border-slate-700"
                  >
                    {crit}: <strong className="text-slate-900 dark:text-white">{(w * 100).toFixed(1)}%</strong>
                  </span>
                ))}
              </div>
            )}

            {/* Skipped Contexts Notice (e.g. Buyer industry with <2 qualified entities) */}
            {datasetResponse && datasetResponse.skipped_contexts.length > 0 && (
              <div className="flex items-start gap-2 px-3 py-2 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 dark:bg-amber-950/40 dark:border-amber-800 dark:text-amber-300 text-xs">
                <AlertTriangle className="w-4 h-4 flex-shrink-0 mt-0.5" />
                <div>
                  <span className="font-semibold">
                    {datasetResponse.skipped_contexts.length} context(s) omitted (&lt; 2 qualified {role}s):
                  </span>{" "}
                  {datasetResponse.skipped_contexts
                    .slice(0, 6)
                    .map((s) => `${s.context} (${s.qualified_count})`)
                    .join(", ")}
                  {datasetResponse.skipped_contexts.length > 6 &&
                    ` +${datasetResponse.skipped_contexts.length - 6} more`}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Results View */}
      {allRows.length > 0 && (
        <div className="space-y-6">
          {/* Podium (Single Context) or Context Winners Strip (Multi-Context) */}
          {!isMultiContextView ? (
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
                      <h4 className="text-base font-bold text-slate-900 dark:text-white truncate">{r.id}</h4>
                      {sourceMode === "dataset" && (
                        <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                          {r.industry}
                          {r.country ? ` · ${r.country}` : ""}
                          {r.year ? ` · ${r.year}` : ""}
                        </p>
                      )}
                      <p className="text-xs font-mono font-bold text-brand-700 dark:text-brand-300">
                        Score: {r.score.toFixed(4)}
                      </p>
                    </div>
                    <div className="flex items-center justify-center w-10 h-10 rounded-full bg-white dark:bg-slate-800 shadow-md flex-shrink-0">
                      <Trophy
                        className={`w-5 h-5 ${
                          idx === 0 ? "text-amber-500" : idx === 1 ? "text-slate-400" : "text-amber-700"
                        }`}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            contextLeaders.length > 0 && (
              <div className="p-4 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                    Rank #1 Leaders by Context ({contextLeaders.length} contexts)
                  </h3>
                  <span className="text-[11px] text-slate-500">
                    Click any card to focus filters on that context
                  </span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3 max-h-[250px] overflow-y-auto pr-1">
                  {contextLeaders.map(({ context, leader, poolSize }) => (
                    <button
                      key={context}
                      type="button"
                      onClick={() => {
                        if (leader.year !== undefined) setSelectedYear(leader.year);
                        if (datasetScope === "per_industry" && leader.industry) {
                          setSelectedIndustry(leader.industry);
                        }
                      }}
                      onMouseEnter={(e) => openHoverForRow(leader, e)}
                      onMouseMove={(e) =>
                        setHoveredAltData((prev) => (prev ? { ...prev, x: e.clientX, y: e.clientY } : null))
                      }
                      onMouseLeave={() => setHoveredAltData(null)}
                      className="text-left p-3 rounded-xl border border-amber-200/80 bg-amber-50/40 hover:bg-amber-50 dark:bg-amber-950/20 dark:border-amber-800/60 dark:hover:bg-amber-950/40 transition-all space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[10px] font-bold uppercase tracking-wider text-amber-800 dark:text-amber-300 truncate">
                          {context}
                        </span>
                        <span className="text-[10px] font-mono text-slate-500">n={poolSize}</span>
                      </div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-slate-900 dark:text-white truncate">
                          #1 {leader.id}
                        </span>
                        <span className="text-xs font-mono font-bold text-brand-700 dark:text-brand-300">
                          {leader.score.toFixed(4)}
                        </span>
                      </div>
                      <p className="text-[10px] text-slate-500 truncate">
                        {leader.industry}
                        {leader.country ? ` · ${leader.country}` : ""}
                      </p>
                    </button>
                  ))}
                </div>
              </div>
            )
          )}

          {/* Grid: Full Ranked Table & Score Bar Chart */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Table (7 cols in dataset mode to fit Year & Industry comfortably, 6 cols in workspace mode) */}
            <div
              className={`${
                sourceMode === "dataset" ? "lg:col-span-7" : "lg:col-span-6"
              } p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4`}
            >
              <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
                <div className="space-y-0.5">
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    {sourceMode === "dataset"
                      ? `Ranked ${isSupplier ? "Suppliers" : "Buyers"}`
                      : "Ranked Alternatives"}
                  </h3>
                  <p className="text-[11px] text-slate-500 flex items-center gap-1">
                    <Info className="w-3 h-3 text-brand-500 inline" /> Hover over any row to inspect full scores &amp; metrics
                  </p>
                </div>
                <span className="text-xs font-medium px-2.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                  {searchQuery.trim()
                    ? `${displayedRows.length} of ${allRows.length}`
                    : `${displayedRows.length} total`}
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
                          {sourceMode === "dataset" ? (isSupplier ? "Supplier" : "Buyer") : "Alternative"}
                          {renderSortIcon("id")}
                        </button>
                      </th>
                      {sourceMode === "dataset" && (
                        <>
                          <th className="p-3 font-bold text-slate-700 dark:text-slate-300">
                            <button
                              type="button"
                              onClick={() => handleToggleSort("year")}
                              className="inline-flex items-center hover:text-brand-600"
                            >
                              Year{renderSortIcon("year")}
                            </button>
                          </th>
                          <th className="p-3 font-bold text-slate-700 dark:text-slate-300">
                            <button
                              type="button"
                              onClick={() => handleToggleSort("industry")}
                              className="inline-flex items-center hover:text-brand-600"
                            >
                              Industry{renderSortIcon("industry")}
                            </button>
                          </th>
                        </>
                      )}
                      <th className="p-3 text-right font-bold text-slate-700 dark:text-slate-300">
                        <button
                          type="button"
                          onClick={() => handleToggleSort("score")}
                          className="inline-flex items-center justify-end hover:text-brand-600"
                        >
                          Score{renderSortIcon("score")}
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
                          {sourceMode === "dataset" && (r.country || r.companySize) && (
                            <div className="text-[10px] text-slate-400">
                              {[r.country, r.companySize].filter(Boolean).join(" · ")}
                            </div>
                          )}
                        </td>
                        {sourceMode === "dataset" && (
                          <>
                            <td className="p-3 font-mono text-slate-600 dark:text-slate-300">{r.year}</td>
                            <td className="p-3">
                              <span className="inline-block px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 text-[11px] font-medium whitespace-nowrap">
                                {r.industry}
                              </span>
                            </td>
                          </>
                        )}
                        <td className="p-3 font-mono font-bold text-right text-brand-700 dark:text-brand-300">
                          {r.score.toFixed(4)}
                        </td>
                        <td className="p-3 text-[11px] text-right font-mono text-slate-500 whitespace-nowrap">
                          {r.intermediates
                            ? Object.entries(r.intermediates)
                                .map(
                                  ([k, v]) =>
                                    `${k === "d_plus" ? "d⁺" : k === "d_minus" ? "d⁻" : k}: ${Number(v).toFixed(3)}`
                                )
                                .join(" | ")
                            : "-"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Score Bar Chart */}
            <div
              className={`${
                sourceMode === "dataset" ? "lg:col-span-5" : "lg:col-span-6"
              } p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Score Hierarchy
                  {chartSourceRows.length > BAR_CHART_LIMIT && ` (Top ${BAR_CHART_LIMIT} of ${chartSourceRows.length})`}
                </h3>
                {sourceMode === "dataset" && availableContexts.length > 1 && (
                  <select
                    aria-label="Chart context"
                    value={activeChartContext}
                    onChange={(e) => setSelectedChartContext(e.target.value)}
                    className="px-2.5 py-1 text-[11px] font-semibold rounded-lg border border-slate-200 bg-slate-50 text-slate-700 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-200"
                  >
                    {availableContexts.map((ctx) => (
                      <option key={ctx} value={ctx}>
                        {ctx}
                      </option>
                    ))}
                  </select>
                )}
              </div>
              <div className="h-[440px]">
                <ReactECharts
                  option={barChartOption}
                  notMerge={true}
                  lazyUpdate={true}
                  style={{ height: "100%", width: "100%" }}
                />
              </div>
            </div>
          </div>

          {/* Interactive Radar Comparison Chart */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Multi-Criteria Performance Radar
                </h3>
                <p className="text-xs text-slate-500">
                  Select from top ranked {isSupplier ? "suppliers" : "buyers"}
                  {activeChartContext ? ` (${activeChartContext})` : ""} to compare across all {activeCriteria.length}{" "}
                  criteria.
                </p>
              </div>

              {/* Alternative Toggles */}
              <div className="flex flex-wrap items-center gap-2">
                {radarCandidateRows.map((a) => {
                  const isChecked = selectedRadarKeys.includes(a.rowKey);
                  return (
                    <button
                      key={a.rowKey}
                      onClick={() =>
                        setSelectedRadarKeys((prev) =>
                          isChecked ? prev.filter((id) => id !== a.rowKey) : [...prev, a.rowKey]
                        )
                      }
                      className={`text-xs px-2.5 py-1 rounded-lg border font-medium transition-all ${
                        isChecked
                          ? "bg-brand-600 text-white border-brand-600 shadow-sm"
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
        const hoverCriteria = activeCriteria;
        const hoverWeights =
          sourceMode === "dataset" && hoveredAltData.context
            ? datasetResponse?.weights_by_context?.[hoveredAltData.context] ??
              datasetResponse?.weights_used ??
              {}
            : weights;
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
                    {selectedMethod.replace("_", " ")}
                  </span>
                  {hoveredAltData.year && (
                    <span className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[10px] font-mono text-slate-600 dark:text-slate-300">
                      {hoveredAltData.year}
                    </span>
                  )}
                  {hoveredAltData.industry && (
                    <span className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[10px] font-semibold text-slate-600 dark:text-slate-300">
                      {hoveredAltData.industry}
                    </span>
                  )}
                </div>
                <h4 className="text-sm font-bold text-slate-900 dark:text-white mt-1 break-words">
                  {hoveredAltData.id}
                </h4>
                {(hoveredAltData.country || hoveredAltData.companySize) && (
                  <p className="text-[10px] text-slate-500">
                    {[hoveredAltData.country, hoveredAltData.companySize].filter(Boolean).join(" · ")}
                  </p>
                )}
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
