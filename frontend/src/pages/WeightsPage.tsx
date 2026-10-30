import React, { useState, useEffect } from "react";
import ReactECharts from "echarts-for-react";
import {
  Scale,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  ArrowRight,
  BookmarkCheck,
  Save,
  Check,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { ConsistencyMetrics } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { MathSym } from "../components/MathSym";

export const WeightsPage: React.FC = () => {
  const {
    role,
    criteria,
    weights,
    setWeights,
    pairwiseMatrix,
    setPairwiseMatrix,
    savedSchemes,
    applyWeightScheme,
    saveCurrentScheme,
  } = useMCDM();

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [consistency, setConsistency] = useState<ConsistencyMetrics | null>(null);
  const [calculatedWeights, setCalculatedWeights] = useState<Record<string, number>>(weights);
  const [appliedNotice, setAppliedNotice] = useState(false);
  const [schemeNameInput, setSchemeNameInput] = useState("");
  const [savedSuccessMsg, setSavedSuccessMsg] = useState<string | null>(null);

  useEffect(() => {
    setCalculatedWeights(weights);
    setConsistency(null);
    setErrorMsg(null);
  }, [role, criteria, weights]);

  const n = criteria.length;
  const isSupplier = role === "supplier";

  // Handle cell change with automatic reciprocal assignment
  const handleCellChange = (i: number, j: number, valStr: string) => {
    let val = parseFloat(valStr) || 1.0;
    if (val <= 0) val = 1.0;

    const base =
      pairwiseMatrix.length === n && pairwiseMatrix.every((r) => r.length === n)
        ? pairwiseMatrix
        : Array.from({ length: n }, (_, r) =>
            Array.from({ length: n }, (_, c) => (r === c ? 1.0 : 1.0))
          );

    const nextMatrix = base.map((row) => [...row]);
    nextMatrix[i][j] = val;
    nextMatrix[j][i] = parseFloat((1.0 / val).toFixed(4));
    setPairwiseMatrix(nextMatrix);
  };

  const handleCompute = async () => {
    if (n < 2) {
      setErrorMsg("Please define at least 2 criteria to construct pairwise comparisons.");
      return;
    }
    setErrorMsg(null);
    setLoading(true);

    try {
      const critNames = criteria.map((c) => c.name);
      const matrixToUse =
        pairwiseMatrix.length === n && pairwiseMatrix.every((row) => row.length === n)
          ? pairwiseMatrix
          : Array.from({ length: n }, (_, i) =>
              Array.from({ length: n }, (_, j) => (i === j ? 1.0 : 1.0))
            );

      const res = await api.computeWeights({
        method: "AHP",
        criteria: critNames,
        matrix: matrixToUse,
      });

      setCalculatedWeights(res.weights);
      if (res.consistency) {
        setConsistency(res.consistency);
      }
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to compute weights.");
    } finally {
      setLoading(false);
    }
  };

  const handleApplyWeights = () => {
    setWeights(calculatedWeights);
    setAppliedNotice(true);
    setTimeout(() => setAppliedNotice(false), 3000);
  };

  const handleSaveScheme = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!schemeNameInput.trim()) return;
    try {
      await saveCurrentScheme(schemeNameInput.trim());
      setSavedSuccessMsg(`Scheme '${schemeNameInput.trim()}' saved to repository!`);
      setSchemeNameInput("");
      setTimeout(() => setSavedSuccessMsg(null), 3000);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to save weight scheme.");
    }
  };

  // ECharts Bar Chart Option
  const chartOption = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (params: any) => {
        const item = params[0];
        return `<b>${item.name}</b><br/>Weight: ${(item.value * 100).toFixed(2)}% (${item.value.toFixed(4)})`;
      },
    },
    grid: { left: "3%", right: "8%", bottom: "3%", top: "4%", containLabel: true },
    xAxis: {
      type: "value",
      max: Math.max(...Object.values(calculatedWeights), 0.2) * 1.15,
      axisLabel: {
        formatter: (val: number) => `${(val * 100).toFixed(0)}%`,
      },
    },
    yAxis: {
      type: "category",
      data: Object.keys(calculatedWeights),
      axisLabel: {
        width: 130,
        overflow: "truncate",
      },
    },
    series: [
      {
        type: "bar",
        data: Object.values(calculatedWeights),
        itemStyle: {
          color: isSupplier ? "#0f4662" : "#39466c",
          borderRadius: [0, 4, 4, 0],
        },
        label: {
          show: true,
          position: "right",
          formatter: (p: any) => `${(p.value * 100).toFixed(1)}%`,
          fontSize: 11,
          fontWeight: "bold",
        },
      },
    ],
  };

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Page Header */}
      <PageHeader
        title={`Criteria Weights & Expert Consensus (${isSupplier ? "Suppliers Evaluation" : "Buyers Evaluation"})`}
        description={
          <>
            Derive objective criteria weights using Saaty's 1–9 pairwise comparisons and verify mathematical consistency (
            <MathSym>CR</MathSym> &lt; 0.10) across expert judgments.
          </>
        }
        actions={
          <button
            onClick={handleCompute}
            disabled={loading || n < 2}
            className="flex items-center gap-2 px-5 py-2.5 text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl transition-all shadow-md shadow-emerald-600/30 disabled:opacity-50"
          >
            {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Scale className="w-4 h-4" />}
            <span>Calculate Weights</span>
          </button>
        }
      />

      {errorMsg && (
        <div className="p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          {errorMsg}
        </div>
      )}

      {savedSuccessMsg && (
        <div className="flex items-center gap-2 p-4 text-sm text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-xl dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-900">
          <Check className="w-4 h-4 flex-shrink-0 text-emerald-600" />
          <span>{savedSuccessMsg}</span>
        </div>
      )}

      {/* Quick Schemes Selector Bar */}
      <div className="p-4 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <BookmarkCheck className="w-4 h-4 text-emerald-600" />
          <span className="text-xs font-bold text-slate-700 dark:text-slate-300">
            Saved Weight Profiles:
          </span>
          <div className="flex flex-wrap gap-1.5 ml-1">
            {savedSchemes.map((sch) => (
              <button
                key={sch.scheme_name}
                onClick={() => applyWeightScheme(sch)}
                className="px-2.5 py-1 text-xs font-semibold rounded-lg bg-slate-100 hover:bg-emerald-50 hover:text-emerald-800 text-slate-700 border border-slate-200/70 transition-all dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700 dark:hover:bg-slate-700"
              >
                {sch.scheme_name}
              </button>
            ))}
          </div>
        </div>

        {/* Save Current Weights */}
        <form onSubmit={handleSaveScheme} className="flex items-center gap-2">
          <input
            type="text"
            placeholder="Scheme name..."
            value={schemeNameInput}
            onChange={(e) => setSchemeNameInput(e.target.value)}
            className="px-2.5 py-1 text-xs bg-slate-50 border border-slate-200 rounded-lg dark:bg-slate-800 dark:border-slate-700 dark:text-white"
          />
          <button
            type="submit"
            className="flex items-center gap-1 px-3 py-1 text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg transition-colors shadow-sm"
          >
            <Save className="w-3 h-3" />
            <span>Save Profile</span>
          </button>
        </form>
      </div>

      {/* Grid: Matrix & Consistency Badge */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Pairwise Matrix */}
        <div className="lg:col-span-2 p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Saaty Pairwise Comparison Matrix (<MathSym>A</MathSym>)
              </h3>
              <p className="text-xs text-slate-500">
                1 = Equal, 3 = Moderate, 5 = Strong, 7 = Very Strong, 9 = Extreme. Reciprocals update automatically.
              </p>
            </div>
          </div>

          <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
            <table className="w-full text-center border-collapse text-xs">
              <thead>
                <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                  <th className="p-3 text-left font-bold text-slate-700 dark:text-slate-300 min-w-[130px]">
                    Criteria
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
                      const val = pairwiseMatrix[i]?.[j] ?? 1.0;
                      const isDiagonal = i === j;
                      return (
                        <td key={cj.name} className="p-2">
                          {isDiagonal ? (
                            <span className="font-mono text-slate-400 font-bold">1</span>
                          ) : (
                            <input
                              type="number"
                              step="any"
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

        {/* Consistency Analytics & Apply */}
        <div className="space-y-6">
          {/* Consistency Card */}
          <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Consistency Ratio (<MathSym>CR</MathSym>)
            </h3>
            {consistency ? (
              <div
                className={`p-4 rounded-xl border flex flex-col gap-2 ${
                  consistency.is_consistent
                    ? "bg-emerald-50 border-emerald-200 text-emerald-900 dark:bg-emerald-950/40 dark:border-emerald-800 dark:text-emerald-300"
                    : "bg-rose-50 border-rose-200 text-rose-900 dark:bg-rose-950/40 dark:border-rose-800 dark:text-rose-300"
                }`}
              >
                <div className="flex items-center gap-2 font-bold text-base">
                  {consistency.is_consistent ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
                  ) : (
                    <AlertTriangle className="w-5 h-5 text-rose-600 dark:text-rose-400" />
                  )}
                  <span>{consistency.is_consistent ? "Matrix is Consistent" : "Matrix is Inconsistent"}</span>
                </div>
                <div className="text-2xl font-black font-mono mt-1">
                  CR = {consistency.cr.toFixed(4)}
                </div>
                <div className="text-xs space-y-1 pt-2 border-t border-current/20 font-mono">
                  <div className="flex justify-between">
                    <span>λ_max:</span>
                    <span>{consistency.lambda_max.toFixed(4)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>CI:</span>
                    <span>{consistency.ci.toFixed(4)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>RI (n={n}):</span>
                    <span>{consistency.ri.toFixed(2)}</span>
                  </div>
                </div>
              </div>
            ) : (
              <div className="p-8 text-center text-xs text-slate-400 border border-dashed rounded-xl">
                Click "Calculate Weights" to evaluate Saaty consistency.
              </div>
            )}

            <button
              onClick={handleApplyWeights}
              disabled={Object.keys(calculatedWeights).length === 0}
              className="flex items-center justify-center gap-2 w-full py-2.5 px-4 text-xs font-bold text-white bg-brand-600 hover:bg-brand-700 rounded-xl transition-all shadow-md shadow-brand-600/20 disabled:opacity-50"
            >
              <span>Apply to Global System Weights</span>
              <ArrowRight className="w-4 h-4" />
            </button>
            {appliedNotice && (
              <p className="text-xs text-center text-emerald-600 font-semibold animate-pulse">
                ✓ System weights updated successfully!
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Weights Bar Chart */}
      <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
        <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
          <h3 className="text-base font-bold text-slate-900 dark:text-white">Normalized Weights Distribution</h3>
          <span className="text-xs text-slate-500 font-mono">
            Sum = {Object.values(calculatedWeights).reduce((a, b) => a + b, 0).toFixed(4)}
          </span>
        </div>
        <div className="h-72">
          <ReactECharts
            option={chartOption}
            notMerge={true}
            lazyUpdate={true}
            style={{ height: "100%", width: "100%" }}
          />
        </div>
      </div>
    </div>
  );
};
