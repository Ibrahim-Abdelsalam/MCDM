import React, { useState } from "react";
import ReactECharts from "echarts-for-react";
import { BarChart3, Play, RefreshCw, Check, ArrowRightLeft } from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { CompareResponse } from "../types/api";

export const ComparePage: React.FC = () => {
  const { criteria, alternatives, weights } = useMCDM();

  const [selectedMethods, setSelectedMethods] = useState<
    Array<"AHP" | "FUZZY_AHP" | "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR">
  >(["AHP", "TOPSIS", "VIKOR"]);

  const [compareResult, setCompareResult] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const toggleMethod = (m: "AHP" | "FUZZY_AHP" | "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR") => {
    setSelectedMethods((prev) =>
      prev.includes(m) ? prev.filter((item) => item !== m) : [...prev, m]
    );
  };

  const handleRunCompare = async () => {
    if (selectedMethods.length === 0 || alternatives.length === 0) return;
    setLoading(true);
    setErrorMsg(null);

    try {
      const res = await api.compare({
        methods: selectedMethods,
        criteria,
        weights,
        alternatives,
      });
      setCompareResult(res);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to run comparison analysis.");
    } finally {
      setLoading(false);
    }
  };

  // Bump / Slope Chart (Rank shifts across methods)
  const bumpChartOption = compareResult
    ? {
        tooltip: {
          trigger: "item",
          formatter: (params: any) => {
            return `<b>${params.seriesName}</b><br/>${params.name}: Rank #${params.value}`;
          },
        },
        legend: {
          data: compareResult.alternatives,
          bottom: 0,
          textStyle: { color: "#64748b" },
        },
        grid: { left: "5%", right: "8%", bottom: "14%", top: "8%", containLabel: true },
        xAxis: {
          type: "category",
          data: selectedMethods.map((m) => m.replace("_", " ")),
          boundaryGap: false,
        },
        yAxis: {
          type: "value",
          inverse: true,
          min: 1,
          max: compareResult.alternatives.length,
          interval: 1,
          name: "Rank (1 = Best)",
        },
        series: compareResult.alternatives.map((altId) => {
          const ranks = selectedMethods.map((m) => {
            const row = compareResult.method_results[m]?.find((r) => r.id === altId);
            return row ? row.rank : null;
          });
          return {
            name: altId,
            type: "line",
            data: ranks,
            smooth: false,
            symbolSize: 10,
            lineStyle: { width: 3 },
          };
        }),
      }
    : {};

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 bg-gradient-to-r from-slate-900 via-brand-900 to-brand-800 rounded-2xl text-white shadow-lg">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Multi-Method Comparative Synthesis</h2>
          <p className="text-sm text-slate-300 mt-1">
            Examine ranking stability, visualize rank shifts, and calculate pairwise Spearman rank correlation ($r_s$).
          </p>
        </div>
        <button
          onClick={handleRunCompare}
          disabled={loading || selectedMethods.length < 2 || alternatives.length === 0}
          className="flex items-center gap-2 px-6 py-2.5 text-xs font-bold bg-emerald-600 hover:bg-emerald-500 rounded-xl transition-all shadow-md shadow-emerald-600/30 disabled:opacity-50"
        >
          {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4 fill-current" />}
          <span>Run Comparison ({selectedMethods.length} Methods)</span>
        </button>
      </div>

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
          {(["AHP", "FUZZY_AHP", "TOPSIS", "FUZZY_TOPSIS", "VIKOR"] as const).map((m) => {
            const isSelected = selectedMethods.includes(m);
            return (
              <button
                key={m}
                onClick={() => toggleMethod(m)}
                className={`flex items-center gap-2 px-3.5 py-2 text-xs font-bold rounded-xl border transition-all ${
                  isSelected
                    ? "bg-brand-600 text-white border-brand-600 shadow-sm shadow-brand-600/25"
                    : "bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-300"
                }`}
              >
                <div
                  className={`w-3.5 h-3.5 rounded flex items-center justify-center ${
                    isSelected ? "bg-white text-brand-600" : "border border-slate-400"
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

      {/* Comparison Results */}
      {compareResult && (
        <div className="space-y-6">
          {/* Spearman Correlation Cards */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Spearman Rank Correlation Matrix ($r_s$)
              </h3>
              <p className="text-xs text-slate-500">
                Measures rank agreement between methods ($1.0$ = perfect identical ranking, $0.0$ = no correlation, $-1.0$ = inverse).
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
              {Object.entries(compareResult.spearman_correlations).map(([pair, corr]) => (
                <div
                  key={pair}
                  className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/70 dark:bg-slate-800/40 dark:border-slate-800 space-y-1"
                >
                  <span className="text-[11px] font-semibold text-slate-500 dark:text-slate-400">
                    {pair.replace(/_/g, " ")}
                  </span>
                  <div className="flex items-center justify-between">
                    <span className="text-xl font-black font-mono text-brand-700 dark:text-brand-300">
                      {corr.toFixed(4)}
                    </span>
                    <span
                      className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                        corr >= 0.8
                          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                          : corr >= 0.5
                          ? "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300"
                          : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                      }`}
                    >
                      {corr >= 0.8 ? "Strong" : corr >= 0.5 ? "Moderate" : "Weak"}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Bump Chart (Rank shifts) */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Alternative Ranking Trajectories Across Methods
            </h3>
            <div className="h-80">
              <ReactECharts option={bumpChartOption} style={{ height: "100%", width: "100%" }} />
            </div>
          </div>

          {/* Multi-Method Comparison Table */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Side-by-Side Method Rankings & Scores
            </h3>
            <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                    <th className="p-3 font-bold text-slate-700 dark:text-slate-300">Alternative</th>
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
                  <tr className="bg-slate-50 border-b border-slate-200 dark:bg-slate-800/40 dark:border-slate-700 text-[11px] text-slate-500">
                    <th className="p-2"></th>
                    {selectedMethods.map((m) => (
                      <React.Fragment key={m}>
                        <th className="p-2 text-center border-l border-slate-200 dark:border-slate-700">Rank</th>
                        <th className="p-2 text-right">Score</th>
                      </React.Fragment>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {compareResult.comparison_table.map((row) => (
                    <tr key={row.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="p-3 font-semibold text-slate-800 dark:text-slate-200">{row.id}</td>
                      {selectedMethods.map((m) => {
                        const rk = row[`${m}_Rank`];
                        const sc = row[`${m}_Score`];
                        return (
                          <React.Fragment key={m}>
                            <td className="p-2.5 text-center font-bold border-l border-slate-200 dark:border-slate-700">
                              <span
                                className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-[11px] font-bold ${
                                  rk === 1
                                    ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                                    : rk === 2
                                    ? "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300"
                                    : "text-slate-600 dark:text-slate-400"
                                }`}
                              >
                                {rk}
                              </span>
                            </td>
                            <td className="p-2.5 text-right font-mono text-slate-600 dark:text-slate-300">
                              {Number(sc).toFixed(4)}
                            </td>
                          </React.Fragment>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
