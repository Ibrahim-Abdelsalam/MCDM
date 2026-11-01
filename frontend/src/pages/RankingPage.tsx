import React, { useState, useEffect } from "react";
import ReactECharts from "echarts-for-react";
import {
  Award,
  Play,
  Trophy,
  SlidersHorizontal,
  Info,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { RankedAlternative } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { MathSym } from "../components/MathSym";

type SolverMethod = "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR" | "AHP" | "FUZZY_AHP";

export const RankingPage: React.FC = () => {
  const { role, criteria, weights, alternatives } = useMCDM();

  const [selectedMethod, setSelectedMethod] = useState<SolverMethod>("TOPSIS");
  const [vikorV, setVikorV] = useState(0.5);
  const [ahpNorm, setAhpNorm] = useState<"minmax" | "sum">("minmax");

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [results, setResults] = useState<RankedAlternative[]>([]);
  const [warningNote, setWarningNote] = useState<string | null>(null);

  // Radar multi-alternative selection (defaults to top 3 or first 3)
  const [selectedRadarAlts, setSelectedRadarAlts] = useState<string[]>(
    alternatives.slice(0, 3).map((a) => a.id)
  );

  useEffect(() => {
    setErrorMsg(null);
    setSelectedRadarAlts(alternatives.slice(0, 3).map((a) => a.id));
    if (alternatives.length > 0 && criteria.length > 0) {
      handleRunSolve();
    } else {
      setResults([]);
    }
  }, [role, criteria, alternatives]);

  const isSupplier = role === "supplier";

  const handleRunSolve = async () => {
    if (alternatives.length === 0 || criteria.length === 0) {
      setErrorMsg("Please ensure criteria and alternatives are populated in Setup.");
      return;
    }
    if (alternatives.length < 2) {
      setErrorMsg("MCDM ranking requires at least 2 alternatives to evaluate.");
      return;
    }
    if (criteria.length < 2) {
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
        ahp_normalization: ahpNorm,
      });

      setResults(res.rankings);
      setWarningNote(res.warning_note ?? null);

      // Select top 3 in radar by default
      if (res.rankings.length > 0) {
        setSelectedRadarAlts(res.rankings.slice(0, 3).map((r) => r.id));
      }
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to execute solver.");
    } finally {
      setLoading(false);
    }
  };

  // ECharts: Horizontal Score Bar Chart
  const sortedForBar = [...results].reverse();
  const barChartOption = {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: { left: "3%", right: "8%", bottom: "3%", top: "4%", containLabel: true },
    xAxis: { type: "value" },
    yAxis: {
      type: "category",
      data: sortedForBar.map((r) => r.id),
      axisLabel: { width: 140, overflow: "truncate" },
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
      textStyle: { color: "#64748b" },
    },
    radar: {
      indicator: radarIndicators,
      radius: "65%",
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
            Execute VIKOR compromise ranking, TOPSIS distance to ideal, and AHP weighted scoring neutrally across active {role} entities.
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

      {errorMsg && (
        <div className="p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          {errorMsg}
        </div>
      )}

      {/* Method Selection Bar */}
      <div className="p-4 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          {(["TOPSIS", "FUZZY_TOPSIS", "VIKOR", "AHP", "FUZZY_AHP"] as const).map((m) => (
            <button
              key={m}
              onClick={() => setSelectedMethod(m)}
              className={`px-4 py-2 text-xs font-bold rounded-xl transition-all ${
                selectedMethod === m
                  ? isSupplier
                    ? "bg-[#0f4662] text-white shadow-md shadow-[#0f4662]/25"
                    : "bg-[#39466c] text-white shadow-md shadow-[#39466c]/25"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
              }`}
            >
              {m.replace("_", " ")}
            </button>
          ))}
        </div>

        {/* Method-Specific Controls */}
        {selectedMethod === "VIKOR" && (
          <div className="flex flex-wrap items-center gap-4 p-3 bg-slate-50 border border-slate-200 rounded-xl dark:bg-slate-800/40 dark:border-slate-800 text-xs">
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
              className="w-48 accent-brand-600"
            />
            <span className="text-[11px] text-slate-500">
              <MathSym>v</MathSym> = 0.5 (Balanced Compromise), <MathSym>v</MathSym> &gt; 0.5 (Group Utility <MathSym>S</MathSym>), <MathSym>v</MathSym> &lt; 0.5 (Individual Regret <MathSym>R</MathSym>)
            </span>
          </div>
        )}

        {(selectedMethod === "AHP" || selectedMethod === "FUZZY_AHP") && (
          <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl dark:bg-slate-800/40 dark:border-slate-800 space-y-2">
            <div className="flex items-center gap-3 text-xs">
              <span className="font-semibold text-slate-700 dark:text-slate-300">Alternative Normalization:</span>
              <label className="flex items-center gap-1.5 cursor-pointer">
                <input
                  type="radio"
                  name="ahp_norm"
                  checked={ahpNorm === "minmax"}
                  onChange={() => setAhpNorm("minmax")}
                  className="accent-brand-600"
                />
                <span>Min-Max Utility Scaling ([0, 1])</span>
              </label>
              <label className="flex items-center gap-1.5 cursor-pointer">
                <input
                  type="radio"
                  name="ahp_norm"
                  checked={ahpNorm === "sum"}
                  onChange={() => setAhpNorm("sum")}
                  className="accent-brand-600"
                />
                <span>Saaty Column-Sum Priority Normalization</span>
              </label>
            </div>
            {warningNote && (
              <div className="flex items-start gap-2 p-3 text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-lg dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-900">
                <Info className="w-4 h-4 flex-shrink-0 mt-0.5 text-amber-600" />
                <p className="leading-relaxed">{warningNote}</p>
              </div>
            )}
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
                  className={`p-5 rounded-2xl border flex items-center justify-between shadow-sm ${medals.bg}`}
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
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Ranked Alternatives</h3>
                <span className="text-xs text-slate-500">{results.length} total</span>
              </div>

              <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                      <th className="p-3 w-16 text-center font-bold text-slate-700 dark:text-slate-300">Rank</th>
                      <th className="p-3 font-bold text-slate-700 dark:text-slate-300">Alternative</th>
                      <th className="p-3 text-right font-bold text-slate-700 dark:text-slate-300">Score</th>
                      <th className="p-3 text-right font-bold text-slate-700 dark:text-slate-300">Intermediates</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {results.map((r) => (
                      <tr key={r.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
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
                                .map(([k, v]) => `${k}:${Number(v).toFixed(3)}`)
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
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Score Hierarchy</h3>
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
    </div>
  );
};
