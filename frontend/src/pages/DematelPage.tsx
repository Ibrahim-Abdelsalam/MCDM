import React, { useState } from "react";
import ReactECharts from "echarts-for-react";
import {
  GitBranch,
  Play,
  RefreshCw,
  ArrowRight,
  Sliders,
  CheckCircle2,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { DEMATELResponse } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { MathSym } from "../components/MathSym";

export const DematelPage: React.FC = () => {
  const { role, criteria, dematelMatrix, setDematelMatrix, setWeights } = useMCDM();

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [dematelResult, setDematelResult] = useState<DEMATELResponse | null>(null);
  const [thresholdAlpha, setThresholdAlpha] = useState<number | null>(null);
  const [appliedNotice, setAppliedNotice] = useState(false);

  const n = criteria.length;
  const isSupplier = role === "supplier";

  const handleCellChange = (i: number, j: number, valStr: string) => {
    let val = parseFloat(valStr) || 0;
    if (i === j) val = 0; // diagonal remains 0
    if (val < 0) val = 0;
    if (val > 4) val = 4;

    const nextMatrix = dematelMatrix.map((row) => [...row]);
    nextMatrix[i][j] = val;
    setDematelMatrix(nextMatrix);
  };

  const handleRunAnalysis = async () => {
    if (n < 2) {
      setErrorMsg("Please define at least 2 criteria in Setup.");
      return;
    }
    setErrorMsg(null);
    setLoading(true);

    try {
      const critNames = criteria.map((c) => c.name);
      const res = await api.runDematel({
        criteria: critNames,
        direct_matrix: dematelMatrix,
        threshold: thresholdAlpha,
      });

      setDematelResult(res);
      if (thresholdAlpha === null) {
        setThresholdAlpha(res.threshold);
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

  // ECharts Options
  // 1. Causal Scatter Plot (X = D+R, Y = D-R)
  const causalPlotOption = dematelResult
    ? {
        tooltip: {
          formatter: (params: any) => {
            const [prom, rel, name, type] = params.data;
            return `
              <div class="space-y-1">
                <b>${name}</b><br/>
                Prominence (D+R): <b>${Number(prom).toFixed(4)}</b><br/>
                Relation (D-R): <b>${Number(rel).toFixed(4)}</b><br/>
                Classification: <span class="font-bold ${
                  rel >= 0 ? "text-emerald-600" : "text-blue-600"
                }">${type}</span>
              </div>
            `;
          },
        },
        grid: { left: "8%", right: "8%", bottom: "10%", top: "10%", containLabel: true },
        xAxis: {
          name: "Prominence (D + R)",
          nameLocation: "middle",
          nameGap: 30,
          type: "value",
          scale: true,
          splitLine: { lineStyle: { type: "dashed", color: "#e2e8f0" } },
        },
        yAxis: {
          name: "Net Relation (D − R)",
          nameLocation: "middle",
          nameGap: 40,
          type: "value",
          scale: true,
          splitLine: { lineStyle: { type: "dashed", color: "#e2e8f0" } },
        },
        series: [
          {
            type: "scatter",
            symbolSize: 24,
            data: dematelResult.summary.map((s) => [
              s.prominence,
              s.relation,
              s.criterion,
              s.causal_type,
            ]),
            itemStyle: {
              color: (params: any) => (params.data[1] >= 0 ? "#2e7d5e" : isSupplier ? "#0f4662" : "#39466c"),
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
                itemStyle: { color: isCause ? "#2e7d5e" : isSupplier ? "#0f4662" : "#39466c" },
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
      {/* Page Header (Consistent Dark Blue Rectangle) */}
      <PageHeader
        title="DEMATEL Structural Modeling"
        description={
          <>
            Analyze criteria interdependencies, classify factors into Cause and Effect groups, and model influence networks.
          </>
        }
        badge={
          <span className="text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-white/15 text-white border border-white/20">
            {role.toUpperCase()} CAUSAL
          </span>
        }
        actions={
          <button
            onClick={handleRunAnalysis}
            disabled={loading || n < 2}
            className="flex items-center gap-2 px-6 py-2.5 text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl transition-all shadow-md shadow-emerald-600/30 disabled:opacity-50"
          >
            {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4 fill-current" />}
            <span>Execute DEMATEL</span>
          </button>
        }
      />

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
              Direct Relation / Influence Matrix (<MathSym>Z</MathSym>)
            </h3>
            <p className="text-xs text-slate-500">
              0 = No Influence, 1 = Low, 2 = Medium, 3 = High, 4 = Very High. Diagonal remains 0.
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
              {criteria.map((ci, i) => (
                <tr key={ci.name} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="p-3 text-left font-semibold text-slate-800 dark:text-slate-200">
                    {ci.name}
                  </td>
                  {criteria.map((cj, j) => {
                    const isDiag = i === j;
                    const val = dematelMatrix[i]?.[j] ?? 0;
                    return (
                      <td key={cj.name} className="p-2">
                        {isDiag ? (
                          <span className="font-mono text-slate-400 font-bold">0</span>
                        ) : (
                          <input
                            type="number"
                            min="0"
                            max="4"
                            step="1"
                            value={val}
                            onChange={(e) => handleCellChange(i, j, e.target.value)}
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

      {/* Analytics Visualizations */}
      {dematelResult && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Causal Scatter Plot */}
            <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Causal Diagram: <MathSym>D + R</MathSym> vs <MathSym>D − R</MathSym>
                </h3>
                <span className="text-xs text-slate-500">Green = Cause, Blue = Effect</span>
              </div>
              <div className="h-80">
                <ReactECharts option={causalPlotOption} style={{ height: "100%", width: "100%" }} />
              </div>
            </div>

            {/* Influence Network Graph */}
            <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">
                    Influence Network Diagram
                  </h3>
                  <p className="text-xs text-slate-500">
                    Arrows indicate influence above threshold <MathSym>α</MathSym>
                  </p>
                </div>

                {/* Threshold Slider */}
                <div className="flex items-center gap-2 text-xs">
                  <span className="font-semibold text-slate-700 dark:text-slate-300">
                    Threshold (<MathSym>α</MathSym>):
                  </span>
                  <input
                    type="number"
                    step="0.001"
                    min="0"
                    max="1"
                    value={thresholdAlpha ?? dematelResult.threshold}
                    onChange={(e) => {
                      setThresholdAlpha(parseFloat(e.target.value) || 0);
                      handleRunAnalysis();
                    }}
                    className="w-20 px-2 py-0.5 font-mono text-center border rounded dark:bg-slate-800 dark:border-slate-700"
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
                  Prominence (<MathSym>D + R</MathSym>) dictates overall criteria importance, while Relation (<MathSym>D − R</MathSym>) reveals net causal impact.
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
                  {dematelResult.summary.map((s) => {
                    const isCause = s.relation >= 0;
                    return (
                      <tr key={s.criterion} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                        <td className="p-3 font-semibold text-slate-800 dark:text-slate-200">{s.criterion}</td>
                        <td className="p-3 font-mono text-right text-slate-600 dark:text-slate-400">{s.d.toFixed(4)}</td>
                        <td className="p-3 font-mono text-right text-slate-600 dark:text-slate-400">{s.r.toFixed(4)}</td>
                        <td className="p-3 font-mono font-bold text-right text-brand-700 dark:text-brand-300">{s.prominence.toFixed(4)}</td>
                        <td className="p-3 font-mono text-right text-slate-600 dark:text-slate-400">{s.relation.toFixed(4)}</td>
                        <td className="p-3 text-center">
                          <span
                            className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                              isCause
                                ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                                : "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300"
                            }`}
                          >
                            {s.causal_type}
                          </span>
                        </td>
                        <td className="p-3 font-mono font-bold text-right text-emerald-700 dark:text-emerald-400">
                          {(s.prominence_weight * 100).toFixed(2)}% ({s.prominence_weight.toFixed(4)})
                        </td>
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
