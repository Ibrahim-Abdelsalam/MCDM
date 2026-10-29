import React, { useState } from "react";
import ReactECharts from "echarts-for-react";
import { GitBranch, Play, RefreshCw, ArrowRight, Info, Sliders } from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { DEMATELResponse } from "../types/api";

export const DematelPage: React.FC = () => {
  const { criteria, dematelMatrix, setDematelMatrix, setWeights } = useMCDM();

  const [dematelResult, setDematelResult] = useState<DEMATELResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [customThreshold, setCustomThreshold] = useState<number | null>(null);
  const [appliedNotice, setAppliedNotice] = useState(false);

  const n = criteria.length;

  const currentMatrix =
    dematelMatrix.length === n && dematelMatrix[0]?.length === n
      ? dematelMatrix
      : Array.from({ length: n }, (_, i) =>
          Array.from({ length: n }, (_, j) => (i === j ? 0.0 : 1.0))
        );

  const handleCellChange = (i: number, j: number, val: number) => {
    if (i === j) return;
    const updated = currentMatrix.map((row) => [...row]);
    updated[i][j] = Math.max(0, val);
    setDematelMatrix(updated);
  };

  const handleRunAnalysis = async () => {
    if (n < 2) return;
    setLoading(true);
    setErrorMsg(null);

    try {
      const crits = criteria.map((c) => c.name);
      const res = await api.runDematel({
        criteria: crits,
        direct_matrix: currentMatrix,
        threshold: customThreshold,
      });

      setDematelResult(res);
      if (customThreshold === null) {
        setCustomThreshold(res.threshold);
      }
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to execute DEMATEL analysis.");
    } finally {
      setLoading(false);
    }
  };

  const handleApplyProminenceWeights = () => {
    if (!dematelResult) return;
    setWeights(dematelResult.prominence_weights);
    setAppliedNotice(true);
    setTimeout(() => setAppliedNotice(false), 3000);
  };

  // 1. Causal Scatter Plot (X: Prominence D+R, Y: Relation D-R)
  const scatterOption = dematelResult
    ? {
        tooltip: {
          trigger: "item",
          formatter: (params: any) => {
            const [prom, rel, name, type] = params.data;
            return `
              <div class="font-sans text-xs">
                <b>${name}</b><br/>
                Prominence (D+R): <b>${prom.toFixed(4)}</b><br/>
                Relation (D-R): <b>${rel.toFixed(4)}</b><br/>
                Classification: <span class="font-bold ${
                  rel > 0 ? "text-emerald-500" : "text-amber-500"
                }">${type}</span>
              </div>
            `;
          },
        },
        grid: { left: "8%", right: "8%", bottom: "10%", top: "10%" },
        xAxis: {
          type: "value",
          name: "Prominence (D + R)",
          nameLocation: "middle",
          nameGap: 30,
          scale: true,
          splitLine: { lineStyle: { type: "dashed" } },
        },
        yAxis: {
          type: "value",
          name: "Relation (D - R)",
          nameLocation: "middle",
          nameGap: 35,
          scale: true,
          splitLine: { lineStyle: { type: "dashed" } },
        },
        series: [
          {
            type: "scatter",
            symbolSize: 22,
            data: dematelResult.summary.map((item) => [
              item.prominence,
              item.relation,
              item.criterion,
              item.causal_type,
            ]),
            itemStyle: {
              color: (params: any) => (params.data[1] >= 0 ? "#2e7d5e" : "#0f4662"),
            },
            label: {
              show: true,
              formatter: (p: any) => p.data[2],
              position: "top",
              fontSize: 11,
              fontWeight: "bold",
            },
            markLine: {
              silent: true,
              lineStyle: { type: "dashed", color: "#94a3b8" },
              data: [{ yAxis: 0 }],
            },
          },
        ],
      }
    : {};

  // 2. Influence Network Graph
  const networkOption = dematelResult
    ? {
        tooltip: {
          formatter: (params: any) => {
            if (params.dataType === "edge") {
              return `Influence: <b>${params.data.source} → ${params.data.target}</b><br/>Weight: ${params.data.value}`;
            }
            return `Criterion: <b>${params.name}</b>`;
          },
        },
        series: [
          {
            type: "graph",
            layout: "circular",
            symbolSize: 38,
            roam: true,
            label: { show: true, fontSize: 11, fontWeight: "bold" },
            edgeSymbol: ["circle", "arrow"],
            edgeSymbolSize: [4, 10],
            edgeLabel: {
              fontSize: 10,
            },
            data: dematelResult.criteria.map((c) => {
              const item = dematelResult.summary.find((s) => s.criterion === c);
              const isCause = (item?.relation ?? 0) >= 0;
              return {
                name: c,
                itemStyle: { color: isCause ? "#2e7d5e" : "#0f4662" },
              };
            }),
            links: dematelResult.edges.map((e) => ({
              source: e.source,
              target: e.target,
              value: e.weight,
              lineStyle: {
                width: Math.max(1, e.weight * 5),
                curveness: 0.2,
                color: "#64748b",
              },
            })),
            lineStyle: { opacity: 0.85 },
          },
        ],
      }
    : {};

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 bg-gradient-to-r from-brand-950 via-brand-800 to-slate-900 rounded-2xl text-white shadow-lg">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">DEMATEL Structural Modeling</h2>
          <p className="text-sm text-slate-300 mt-1">
            Analyze criteria interdependencies, classify factors into Cause/Effect groups, and compute influence networks.
          </p>
        </div>
        <button
          onClick={handleRunAnalysis}
          disabled={loading || n < 2}
          className="flex items-center gap-2 px-6 py-2.5 text-xs font-bold bg-emerald-600 hover:bg-emerald-500 rounded-xl transition-all shadow-md shadow-emerald-600/30 disabled:opacity-50"
        >
          {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4 fill-current" />}
          <span>Execute DEMATEL</span>
        </button>
      </div>

      {errorMsg && (
        <div className="p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          {errorMsg}
        </div>
      )}

      {/* Direct Relation Matrix */}
      <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Direct Relation / Influence Matrix ($Z$)
            </h3>
            <p className="text-xs text-slate-500">
              0 = No Influence, 1 = Low, 2 = Medium, 3 = High, 4 = Very High. Diagonal must remain 0.
            </p>
          </div>
        </div>

        <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
          <table className="w-full text-center border-collapse text-xs">
            <thead>
              <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                <th className="p-3 text-left font-bold text-slate-700 dark:text-slate-300 min-w-[130px]">
                  Impact From \ On
                </th>
                {criteria.map((c) => (
                  <th key={c.name} className="p-3 font-semibold text-slate-700 dark:text-slate-300 min-w-[70px]">
                    {c.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {criteria.map((rowCrit, i) => (
                <tr key={rowCrit.name} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                  <td className="p-3 text-left font-semibold text-slate-800 dark:text-slate-200">
                    {rowCrit.name}
                  </td>
                  {criteria.map((colCrit, j) => {
                    const isDiag = i === j;
                    const val = currentMatrix[i]?.[j] ?? 0.0;
                    return (
                      <td key={colCrit.name} className="p-1.5">
                        {isDiag ? (
                          <span className="inline-block px-2 py-1 font-mono font-bold text-slate-400 bg-slate-100 dark:bg-slate-800 rounded">
                            0.0
                          </span>
                        ) : (
                          <input
                            type="number"
                            min="0"
                            step="any"
                            value={val}
                            onChange={(e) => handleCellChange(i, j, parseFloat(e.target.value) || 0)}
                            className="w-16 px-1.5 py-1 text-center font-mono text-xs bg-slate-50 border border-slate-200 rounded focus:ring-1 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
                          />
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* DEMATEL Outputs */}
      {dematelResult && (
        <div className="space-y-6">
          {/* Scatter Plot & Network Graph Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Causal Scatter Plot */}
            <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
              <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Causal Diagram: Prominence vs. Relation
                </h3>
                <span className="text-[11px] text-slate-500">
                  Green = Cause (D-R &gt; 0) | Blue = Effect (D-R &lt; 0)
                </span>
              </div>
              <div className="h-80">
                <ReactECharts option={scatterOption} style={{ height: "100%", width: "100%" }} />
              </div>
            </div>

            {/* Network Graph */}
            <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 dark:border-slate-800 pb-3">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Significant Influence Network
                </h3>
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-slate-500">Threshold (α):</span>
                  <input
                    type="number"
                    step="0.01"
                    value={customThreshold ?? dematelResult.threshold}
                    onChange={(e) => {
                      const val = parseFloat(e.target.value) || 0;
                      setCustomThreshold(val);
                      handleRunAnalysis();
                    }}
                    className="w-20 px-2 py-0.5 font-mono text-center border rounded dark:bg-slate-800"
                  />
                </div>
              </div>
              <div className="h-80">
                <ReactECharts option={networkOption} style={{ height: "100%", width: "100%" }} />
              </div>
            </div>
          </div>

          {/* Prominence & Relation Summary Table */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  DEMATEL Structural Analytics & Prominence Weights
                </h3>
                <p className="text-xs text-slate-500">
                  Prominence ($D+R$) dictates overall criteria importance, while Relation ($D-R$) reveals net causal impact.
                </p>
              </div>

              <button
                onClick={handleApplyProminenceWeights}
                className="flex items-center gap-2 px-4 py-2 text-xs font-bold text-white bg-brand-600 hover:bg-brand-700 rounded-xl transition-all shadow-md shadow-brand-600/20"
              >
                <span>Apply Prominence Weights to System</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>

            {appliedNotice && (
              <p className="text-xs text-center text-emerald-600 font-semibold animate-pulse">
                ✓ DEMATEL prominence weights successfully applied to global weight vector!
              </p>
            )}

            <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                    <th className="p-3 font-bold text-slate-700 dark:text-slate-300">Criterion</th>
                    <th className="p-3 font-mono font-bold text-right text-slate-700 dark:text-slate-300">D (Impact Sent)</th>
                    <th className="p-3 font-mono font-bold text-right text-slate-700 dark:text-slate-300">R (Impact Received)</th>
                    <th className="p-3 font-mono font-bold text-right text-brand-700 dark:text-brand-300">Prominence (D+R)</th>
                    <th className="p-3 font-mono font-bold text-right text-slate-700 dark:text-slate-300">Relation (D-R)</th>
                    <th className="p-3 font-bold text-center">Causal Classification</th>
                    <th className="p-3 font-mono font-bold text-right text-emerald-700 dark:text-emerald-400">Prominence Weight</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {dematelResult.summary.map((row) => (
                    <tr key={row.criterion} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="p-3 font-semibold text-slate-800 dark:text-slate-200">{row.criterion}</td>
                      <td className="p-3 font-mono text-right">{row.d.toFixed(4)}</td>
                      <td className="p-3 font-mono text-right">{row.r.toFixed(4)}</td>
                      <td className="p-3 font-mono font-bold text-right text-brand-700 dark:text-brand-300">{row.prominence.toFixed(4)}</td>
                      <td className="p-3 font-mono text-right">{row.relation.toFixed(4)}</td>
                      <td className="p-3 text-center">
                        <span
                          className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                            row.relation >= 0
                              ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                              : "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300"
                          }`}
                        >
                          {row.causal_type}
                        </span>
                      </td>
                      <td className="p-3 font-mono font-bold text-right text-emerald-600 dark:text-emerald-400">
                        {(row.prominence_weight * 100).toFixed(2)}%
                      </td>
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
