import React, { useState } from "react";
import ReactECharts from "echarts-for-react";
import {
  BarChart3,
  Play,
  RefreshCw,
  Check,
  TrendingUp,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { CompareResponse } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { MathSym } from "../components/MathSym";

type MethodOption = "AHP" | "FUZZY_AHP" | "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR";

export const ComparePage: React.FC = () => {
  const { role, criteria, weights, alternatives } = useMCDM();

  const [selectedMethods, setSelectedMethods] = useState<MethodOption[]>([
    "AHP",
    "TOPSIS",
    "VIKOR",
  ]);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [compareResult, setCompareResult] = useState<CompareResponse | null>(null);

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
    if (selectedMethods.length < 2) {
      setErrorMsg("Please select at least 2 methods for comparative analysis.");
      return;
    }
    if (alternatives.length === 0 || criteria.length === 0) {
      setErrorMsg("Please ensure criteria and alternatives are populated in Setup.");
      return;
    }

    setErrorMsg(null);
    setLoading(true);

    try {
      const res = await api.compare({
        methods: selectedMethods,
        criteria,
        weights,
        alternatives,
        vikor_v: 0.5,
        ahp_normalization: "minmax",
      });

      setCompareResult(res);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to execute multi-method comparison.");
    } finally {
      setLoading(false);
    }
  };

  // ECharts Bump / Slope Rank Trajectory Chart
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
        grid: { left: "4%", right: "8%", bottom: "12%", top: "8%", containLabel: true },
        xAxis: {
          type: "category",
          data: selectedMethods.map((m) => m.replace("_", " ")),
          boundaryGap: false,
          axisLine: { lineStyle: { color: "#cbd5e1" } },
        },
        yAxis: {
          type: "value",
          inverse: true, // Rank 1 at top
          min: 1,
          max: compareResult.alternatives.length,
          interval: 1,
          name: "Rank",
          axisLabel: { formatter: "#{value}" },
          splitLine: { lineStyle: { type: "dashed", color: "#f1f5f9" } },
        },
        series: compareResult.alternatives.map((altId) => {
          const ranks = selectedMethods.map((m) => {
            const list = compareResult.method_results[m] || [];
            const found = list.find((r) => r.id === altId);
            return found ? found.rank : null;
          });

          return {
            name: altId,
            type: "line",
            data: ranks,
            smooth: true,
            symbolSize: 10,
            lineStyle: { width: 3 },
          };
        }),
      }
    : {};

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Page Header (Consistent Dark Blue Rectangle) */}
      <PageHeader
        title={`${isSupplier ? "Supplier" : "Buyer"} Multi-Method Comparison`}
        description={
          <>
            Examine ranking stability, visualize trajectory rank shifts across algorithms, and calculate pairwise Spearman rank correlation (<MathSym>r<sub>s</sub></MathSym>).
          </>
        }
        badge={
          <span className="text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-white/15 text-white border border-white/20">
            {role.toUpperCase()} BENCHMARK
          </span>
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

      {/* Comparison Results */}
      {compareResult && (
        <div className="space-y-6">
          {/* Spearman Correlation Cards */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Spearman Rank Correlation Matrix (<MathSym>r<sub>s</sub></MathSym>)
              </h3>
              <p className="text-xs text-slate-500">
                Quantifies ranking agreement between methods (+1.0 = identical ranking, 0.0 = no correlation, -1.0 = inverse ranking).
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
              {Object.entries(compareResult.spearman_correlations).map(([pair, corr]) => (
                <div
                  key={pair}
                  className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/80 dark:bg-slate-800/40 dark:border-slate-700 flex items-center justify-between"
                >
                  <div>
                    <span className="text-[11px] font-semibold text-slate-500 dark:text-slate-400 block">
                      {pair.replace("_vs_", " ↔ ")}
                    </span>
                    <span className="text-lg font-black font-mono text-slate-900 dark:text-white">
                      {corr.toFixed(4)}
                    </span>
                  </div>
                  <span
                    className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                      corr >= 0.8
                        ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                        : corr >= 0.5
                        ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                        : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"
                    }`}
                  >
                    {corr >= 0.8 ? "High Agreement" : corr >= 0.5 ? "Moderate" : "Divergent"}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Bump / Rank Trajectory Chart */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <TrendingUp className="w-5 h-5 text-brand-600" />
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Rank Trajectory (Bump Chart)
                </h3>
              </div>
              <span className="text-xs text-slate-500">Lines show rank transitions across solvers</span>
            </div>
            <div className="h-96">
              <ReactECharts option={bumpChartOption} style={{ height: "100%", width: "100%" }} />
            </div>
          </div>

          {/* Consolidated Rankings Table */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Consolidated Method Comparison Table
              </h3>
              <span className="text-xs text-slate-500">{compareResult.alternatives.length} alternatives</span>
            </div>

            <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                    <th className="p-3 font-bold text-slate-700 dark:text-slate-300 min-w-[140px]">Alternative</th>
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
                        <th className="p-2 text-center border-l border-slate-200 dark:border-slate-700">Rank</th>
                        <th className="p-2 text-right">Score</th>
                      </React.Fragment>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {compareResult.comparison_table.map((row) => (
                    <tr key={row.Alternative} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                      <td className="p-3 font-semibold text-slate-800 dark:text-slate-200">
                        {row.Alternative}
                      </td>
                      {selectedMethods.map((m) => {
                        const rk = row[`${m}_Rank`];
                        const sc = row[`${m}_Score`];
                        return (
                          <React.Fragment key={`${row.Alternative}-${m}`}>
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
