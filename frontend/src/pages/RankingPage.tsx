import React, { useRef, useState, useEffect } from "react";
import ReactECharts from "echarts-for-react";
import {
  Award,
  Play,
  Trophy,
  SlidersHorizontal,
  Info,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { useTheme } from "../context/ThemeContext";
import { api } from "../lib/api";
import { chartAxisColor, chartGridColor, chartLabelStyle, wrapChartLabel } from "../lib/utils";
import { RankedAlternative } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { MathSym } from "../components/MathSym";
import { MatrixStatusBar } from "../components/MatrixManager";

type SolverMethod = "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR";

// The score chart stays readable up to this many bars; the table lists every alternative
const BAR_CHART_LIMIT = 15;

export const RankingPage: React.FC = () => {
  const { role, criteria, weights, alternatives } = useMCDM();
  const { theme } = useTheme();
  const axisColor = chartAxisColor(theme);
  const gridColor = chartGridColor(theme);

  const [selectedMethod, setSelectedMethod] = useState<SolverMethod>("TOPSIS");
  const [vikorV, setVikorV] = useState(0.5);

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [results, setResults] = useState<RankedAlternative[]>([]);

  // Radar multi-alternative selection (defaults to top 3 or first 3)
  const [selectedRadarAlts, setSelectedRadarAlts] = useState<string[]>(
    alternatives.slice(0, 3).map((a) => a.id)
  );

  // Hovered supplier for comprehensive criteria & score inspection popup
  const [hoveredAltData, setHoveredAltData] = useState<{
    id: string;
    rank: number;
    score: number;
    intermediates?: Record<string, any>;
    x: number;
    y: number;
  } | null>(null);

  // Only the latest run may show its result, since edits can start a new run while one is in progress
  const latestRun = useRef(0);

  useEffect(() => {
    setErrorMsg(null);
    setSelectedRadarAlts(alternatives.slice(0, 3).map((a) => a.id));
    if (alternatives.length > 0 && criteria.length > 0) {
      const timer = setTimeout(handleRunSolve, 250);
      return () => clearTimeout(timer);
    }
    latestRun.current += 1;
    setResults([]);
  }, [role, criteria, alternatives]);

  const isSupplier = role === "supplier";

  const handleRunSolve = async () => {
    const run = ++latestRun.current;
    if (alternatives.length === 0 || criteria.length === 0) {
      setResults([]);
      setErrorMsg("No companies to rank. Add or import some with Manage Decision Matrix & Entities, or load a scenario from Data Generation.");
      return;
    }
    if (alternatives.length < 2) {
      setResults([]);
      setErrorMsg("MCDM ranking requires at least 2 alternatives to evaluate.");
      return;
    }
    if (criteria.length < 2) {
      setResults([]);
      setErrorMsg("MCDM ranking requires at least 2 criteria.");
      return;
    }
    if (Object.keys(weights).length === 0) {
      setErrorMsg("System criteria weights are empty. Please configure and verify weights in Criteria Weights page.");
      return;
    }
    setErrorMsg(null);
    setLoading(true);

    try {
      const res = await api.solve({
        method: selectedMethod,
        criteria,
        weights,
        alternatives,
        vikor_v: vikorV,
      });
      if (run !== latestRun.current) return;

      setResults(res.rankings);

      // Select top 3 in radar by default
      if (res.rankings.length > 0) {
        setSelectedRadarAlts(res.rankings.slice(0, 3).map((r) => r.id));
      }
    } catch (err: any) {
      if (run === latestRun.current) setErrorMsg(err.message || "Failed to execute solver.");
    } finally {
      if (run === latestRun.current) setLoading(false);
    }
  };

  // ECharts: Horizontal Score Bar Chart
  const sortedForBar = results.slice(0, BAR_CHART_LIMIT).reverse();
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

  // ECharts: Radar Comparison Chart
  const radarIndicators = criteria.map((c) => ({
    name: c.name,
    max: Math.max(...alternatives.map((a) => Number(a.scores[c.name]) || 10)) * 1.1,
  }));

  const radarSeriesData = alternatives
    .filter((a) => selectedRadarAlts.includes(a.id))
    .map((alt, idx) => {
      const colors = ["#0f4662", "#2e7d5e", "#9a7c52", "#675584", "#39466c"];
      return {
        value: criteria.map((c) => Number(alt.scores[c.name]) || 0),
        name: alt.id,
        lineStyle: { width: 2.5 },
        itemStyle: { color: colors[idx % colors.length] },
      };
    });

  const radarChartOption = {
    tooltip: { trigger: "item" },
    legend: {
      data: selectedRadarAlts,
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

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Page Header */}
      <PageHeader
        title={`MCDM Evaluation & Ranking (${isSupplier ? "Suppliers Evaluation" : "Buyers Evaluation"})`}
        description={
          <>
            Execute VIKOR compromise ranking and TOPSIS distance to ideal neutrally across active {role} entities, using the applied criteria weights.
          </>
        }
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

      <MatrixStatusBar />

      {errorMsg && (
        <div className="p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          {errorMsg}
        </div>
      )}

      {/* Method Selection Bar */}
      <div className="p-4 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 flex flex-col items-center justify-center space-y-3">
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

        {/* Method-Specific Controls */}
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
              <MathSym>v</MathSym> = 0.5 (Balanced Compromise), <MathSym>v</MathSym> &gt; 0.5 (Group Utility <MathSym>S</MathSym>), <MathSym>v</MathSym> &lt; 0.5 (Individual Regret <MathSym>R</MathSym>)
            </span>
          </div>
        )}
      </div>

      {/* Results View */}
      {results.length > 0 && (
        <div className="space-y-6">
          {/* Top-3 Podium */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {results.slice(0, 3).map((r, idx) => {
              const medals = [
                { title: "Rank #1 Winner", color: "from-amber-400 to-amber-600", bg: "bg-amber-500/10 border-amber-300 dark:border-amber-700" },
                { title: "Rank #2 Runner-Up", color: "from-slate-300 to-slate-500", bg: "bg-slate-500/10 border-slate-300 dark:border-slate-700" },
                { title: "Rank #3 Finalist", color: "from-amber-700 to-amber-900", bg: "bg-amber-900/10 border-amber-800 dark:border-amber-800" },
              ][idx];

              return (
                <div
                  key={r.id}
                  onMouseEnter={(e) =>
                    setHoveredAltData({
                      id: r.id,
                      rank: r.rank,
                      score: r.score,
                      intermediates: r.intermediates,
                      x: e.clientX,
                      y: e.clientY,
                    })
                  }
                  onMouseMove={(e) => {
                    setHoveredAltData((prev) => (prev ? { ...prev, x: e.clientX, y: e.clientY } : null));
                  }}
                  onMouseLeave={() => setHoveredAltData(null)}
                  className={`p-5 rounded-2xl border flex items-center justify-between shadow-sm cursor-pointer transition-all duration-200 hover:shadow-lg hover:scale-[1.01] hover:ring-2 hover:ring-brand-500/40 ${medals.bg}`}
                >
                  <div className="space-y-1">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                      {medals.title}
                    </span>
                    <h4 className="text-base font-bold text-slate-900 dark:text-white truncate max-w-[180px]">
                      {r.id}
                    </h4>
                    <p className="text-xs font-mono font-bold text-brand-700 dark:text-brand-300">
                      Score: {r.score.toFixed(4)}
                    </p>
                  </div>
                  <div className="flex items-center justify-center w-10 h-10 rounded-full bg-white dark:bg-slate-800 shadow-md">
                    <Trophy
                      className={`w-5 h-5 ${
                        idx === 0
                          ? "text-amber-500"
                          : idx === 1
                          ? "text-slate-400"
                          : "text-amber-700"
                      }`}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          {/* Grid: Ranked Table & Score Bar Chart */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Table */}
            <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
                <div className="space-y-0.5">
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">Ranked Alternatives</h3>
                  <p className="text-[11px] text-slate-500 flex items-center gap-1">
                    <Info className="w-3 h-3 text-brand-500 inline" /> Hover over any row to inspect full scores & metrics
                  </p>
                </div>
                <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                  {results.length} total
                </span>
              </div>

              <div className="border border-slate-200 rounded-xl overflow-x-auto max-h-[512px] overflow-y-auto dark:border-slate-800">
                <table className="w-full text-left border-collapse text-xs">
                  <thead className="sticky top-0 z-10 bg-slate-100 dark:bg-slate-800">
                    <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                      <th className="p-3 w-16 text-center font-bold text-slate-700 dark:text-slate-300">Rank</th>
                      <th className="p-3 font-bold text-slate-700 dark:text-slate-300">Alternative</th>
                      <th className="p-3 text-right font-bold text-slate-700 dark:text-slate-300">Score</th>
                      <th className="p-3 text-right font-bold text-slate-700 dark:text-slate-300">Intermediates</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {results.map((r) => (
                      <tr
                        key={r.id}
                        onMouseEnter={(e) =>
                          setHoveredAltData({
                            id: r.id,
                            rank: r.rank,
                            score: r.score,
                            intermediates: r.intermediates,
                            x: e.clientX,
                            y: e.clientY,
                          })
                        }
                        onMouseMove={(e) => {
                          setHoveredAltData((prev) => (prev ? { ...prev, x: e.clientX, y: e.clientY } : null));
                        }}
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
                        <td className="p-3 font-semibold text-slate-800 dark:text-slate-200">{r.id}</td>
                        <td className="p-3 font-mono font-bold text-right text-brand-700 dark:text-brand-300">
                          {r.score.toFixed(4)}
                        </td>
                        <td className="p-3 text-[11px] text-right font-mono text-slate-500">
                          {r.intermediates
                            ? Object.entries(r.intermediates)
                                .map(([k, v]) => `${k === "d_plus" ? "d⁺" : k === "d_minus" ? "d⁻" : k}: ${Number(v).toFixed(3)}`)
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
            <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Score Hierarchy
                {results.length > BAR_CHART_LIMIT && ` (Top ${BAR_CHART_LIMIT} of ${results.length})`}
              </h3>
              <div className="h-80">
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
                  Select alternatives to compare their performance envelope across all {criteria.length} criteria.
                </p>
              </div>

              {/* Alternative Toggles */}
              <div className="flex flex-wrap items-center gap-2">
                {alternatives.map((a) => {
                  const isChecked = selectedRadarAlts.includes(a.id);
                  return (
                    <button
                      key={a.id}
                      onClick={() =>
                        setSelectedRadarAlts((prev) =>
                          isChecked ? prev.filter((id) => id !== a.id) : [...prev, a.id]
                        )
                      }
                      className={`text-xs px-2.5 py-1 rounded-lg border font-medium transition-all ${
                        isChecked
                          ? "bg-brand-600 text-white border-brand-600 shadow-sm"
                          : "bg-slate-50 text-slate-600 border-slate-200 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-300"
                      }`}
                    >
                      {a.id}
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
        const alt = alternatives.find((a) => a.id === hoveredAltData.id);
        const isMultiCol = criteria.length > 4;
        const cardWidth = isMultiCol ? 560 : 380;
        let posX = hoveredAltData.x + 18;
        let posY = hoveredAltData.y + 18;

        const rowCount = isMultiCol ? Math.ceil(criteria.length / 2) : criteria.length;
        const estimatedHeight = 110 + (hoveredAltData.intermediates ? 55 : 0) + rowCount * 32 + 30;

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
                <div className="flex items-center gap-1.5">
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-brand-50 text-brand-700 border border-brand-200 dark:bg-brand-950 dark:text-brand-300 dark:border-brand-800">
                    Rank #{hoveredAltData.rank}
                  </span>
                  <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">
                    {selectedMethod.replace("_", " ")}
                  </span>
                </div>
                <h4 className="text-sm font-bold text-slate-900 dark:text-white mt-1 break-words">
                  {hoveredAltData.id}
                </h4>
              </div>
              <div className="text-right">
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

            {/* Criteria Scores Grid - All Scores Shown Without Scrolling */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-[10px] font-bold text-slate-500 uppercase tracking-wider">
                <span>Criteria Evaluation ({criteria.length} criteria)</span>
                <span>Raw Score & Weight</span>
              </div>

              <div className={`grid ${isMultiCol ? "grid-cols-2 gap-1.5" : "grid-cols-1 gap-1"}`}>
                {criteria.map((c) => {
                  const rawVal = alt?.scores?.[c.name];
                  const w = weights[c.name] ?? 0;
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
                        <span className="text-slate-900 dark:text-slate-100 font-bold">
                          {valStr}
                        </span>
                        <span className="text-[10px] text-slate-400">
                          ({(w * 100).toFixed(0)}%)
                        </span>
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
