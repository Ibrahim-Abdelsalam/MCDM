import React, { useState } from "react";
import ReactECharts from "echarts-for-react";
import { Award, Play, Info, Check, Filter } from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { RankedAlternative, SolveResponse } from "../types/api";

export const RankingPage: React.FC = () => {
  const { criteria, alternatives, weights } = useMCDM();

  const [selectedMethod, setSelectedMethod] = useState<
    "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR" | "AHP" | "FUZZY_AHP"
  >("TOPSIS");
  const [vikorV, setVikorV] = useState(0.5);
  const [ahpNorm, setAhpNorm] = useState<"minmax" | "sum">("minmax");

  const [solveResult, setSolveResult] = useState<SolveResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [selectedRadarAlts, setSelectedRadarAlts] = useState<string[]>([]);

  const handleRunSolve = async () => {
    if (alternatives.length === 0 || criteria.length === 0) return;
    setLoading(true);
    setErrorMsg(null);

    try {
      const res = await api.solve({
        method: selectedMethod,
        criteria,
        weights,
        alternatives,
        vikor_v: vikorV,
        ahp_normalization: ahpNorm,
      });

      setSolveResult(res);
      // Default to top 3 for radar comparison
      if (res.rankings.length > 0) {
        setSelectedRadarAlts(res.rankings.slice(0, Math.min(3, res.rankings.length)).map((r) => r.id));
      }
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to execute MCDM method.");
    } finally {
      setLoading(false);
    }
  };

  const rankings = solveResult?.rankings || [];

  // Bar Chart Option
  const barChartOption = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
    },
    grid: { left: "3%", right: "8%", bottom: "3%", top: "4%", containLabel: true },
    xAxis: {
      type: "value",
      name: "Score",
    },
    yAxis: {
      type: "category",
      data: [...rankings].reverse().map((r) => r.id),
      axisLabel: { width: 140, overflow: "truncate" },
    },
    series: [
      {
        type: "bar",
        data: [...rankings].reverse().map((r) => r.score),
        itemStyle: {
          color: (params: any) => {
            const idx = rankings.length - 1 - params.dataIndex;
            return idx === 0 ? "#2e7d5e" : idx === 1 ? "#39466c" : "#0f4662";
          },
          borderRadius: [0, 4, 4, 0],
        },
        label: {
          show: true,
          position: "right",
          formatter: "{c}",
          fontSize: 11,
          fontWeight: "bold",
        },
      },
    ],
  };

  // Radar Chart Option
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
      {/* Top Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 bg-gradient-to-r from-brand-900 via-brand-800 to-slate-900 rounded-2xl text-white shadow-lg">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">MCDM Multi-Method Evaluation</h2>
          <p className="text-sm text-slate-300 mt-1">
            Execute classical and fuzzy multi-criteria decision algorithms across your active dataset.
          </p>
        </div>
        <button
          onClick={handleRunSolve}
          disabled={loading || alternatives.length === 0}
          className="flex items-center gap-2 px-6 py-2.5 text-xs font-bold bg-emerald-600 hover:bg-emerald-500 rounded-xl transition-all shadow-md shadow-emerald-600/30 disabled:opacity-50"
        >
          <Play className="w-4 h-4 fill-current" />
          <span>{loading ? "Computing..." : `Run ${selectedMethod}`}</span>
        </button>
      </div>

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
                  ? "bg-brand-600 text-white shadow-md shadow-brand-600/25"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
              }`}
            >
              {m.replace("_", " ")}
            </button>
          ))}
        </div>

        {/* Method-Specific Controls */}
        {selectedMethod === "VIKOR" && (
          <div className="flex items-center gap-4 p-3 bg-slate-50 border border-slate-200 rounded-xl dark:bg-slate-800/40 dark:border-slate-800 text-xs">
            <span className="font-semibold text-slate-700 dark:text-slate-300">
              Compromise Parameter (v): {vikorV.toFixed(2)}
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
              v = 0.5 (Balanced Compromise), v &gt; 0.5 (Group Utility), v &lt; 0.5 (Individual Regret)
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
            <div className="flex items-start gap-2 p-2.5 bg-blue-50/70 border border-blue-200/60 rounded-lg text-[11px] text-blue-900 dark:bg-blue-950/40 dark:text-blue-300 dark:border-blue-900">
              <Info className="w-4 h-4 flex-shrink-0 mt-0.5 text-blue-600 dark:text-blue-400" />
              <span>
                <strong>Methodological Design Note:</strong> 'minmax' scales scores relative to the observed sample bounds, whereas classical Saaty 'sum' normalizes column sums to 1.0 (with reciprocal transformation for cost criteria). Both options are supported; evaluate sensitivity for potential rank-reversals.
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Results View */}
      {rankings.length > 0 && (
        <>
          {/* Top 3 Podium Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {rankings.slice(0, 3).map((r, idx) => (
              <div
                key={r.id}
                className={`p-5 rounded-2xl border flex items-center justify-between shadow-sm ${
                  idx === 0
                    ? "bg-emerald-50 border-emerald-200 dark:bg-emerald-950/40 dark:border-emerald-800"
                    : idx === 1
                    ? "bg-blue-50 border-blue-200 dark:bg-blue-950/40 dark:border-blue-800"
                    : "bg-slate-50 border-slate-200 dark:bg-slate-800/40 dark:border-slate-700"
                }`}
              >
                <div>
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <Award
                      className={`w-4 h-4 ${
                        idx === 0
                          ? "text-amber-500"
                          : idx === 1
                          ? "text-slate-400"
                          : "text-amber-700"
                      }`}
                    />
                    <span>Rank #{r.rank}</span>
                  </div>
                  <h4 className="text-base font-extrabold text-slate-900 dark:text-white mt-1">
                    {r.id}
                  </h4>
                </div>
                <div className="text-right">
                  <span className="text-[10px] text-slate-500 uppercase font-semibold">Score</span>
                  <p className="text-xl font-black font-mono text-brand-700 dark:text-brand-300">
                    {r.score.toFixed(4)}
                  </p>
                </div>
              </div>
            ))}
          </div>

          {/* Table & Bar Chart */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Ranked Table */}
            <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Complete {selectedMethod} Ranked Alternatives
              </h3>
              <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                      <th className="p-3 font-bold text-slate-700 dark:text-slate-300">Rank</th>
                      <th className="p-3 font-bold text-slate-700 dark:text-slate-300">Alternative</th>
                      <th className="p-3 font-bold text-slate-700 dark:text-slate-300 text-right">Score</th>
                      <th className="p-3 font-semibold text-slate-500 text-right">Intermediates</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {rankings.map((r) => (
                      <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                        <td className="p-3 font-bold">
                          <span
                            className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-[11px] font-bold ${
                              r.rank === 1
                                ? "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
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
                <ReactECharts option={barChartOption} style={{ height: "100%", width: "100%" }} />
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
                          ? "bg-brand-600 text-white border-brand-600"
                          : "bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100 dark:bg-slate-800 dark:border-slate-700 dark:text-slate-300"
                      }`}
                    >
                      {a.id}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="h-96">
              <ReactECharts option={radarChartOption} style={{ height: "100%", width: "100%" }} />
            </div>
          </div>
        </>
      )}
    </div>
  );
};
