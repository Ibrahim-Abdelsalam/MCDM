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
  ShieldAlert,
  ShieldCheck,
  Lock,
  RotateCcw,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { useTheme } from "../context/ThemeContext";
import { api } from "../lib/api";
import { chartAxisColor, chartGridColor, chartLabelStyle, escapeHtml, wrapChartLabel } from "../lib/utils";
import { ConsistencyMetrics, WeightSchemeRecord, WeightsResponse } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { MathSym } from "../components/MathSym";
import { ExpertAverageWeights } from "../components/ExpertAverageWeights";
import { MatrixManagerButton } from "../components/MatrixManager";

export const WeightsPage: React.FC = () => {
  const {
    role,
    criteria,
    weights,
    setWeights,
    pairwiseMatrix,
    setPairwiseMatrix,
    fuzzyPairwiseMatrix,
    setFuzzyPairwiseMatrix,
    tfnDelta,
    setTfnDelta,
    savedSchemes,
    applyWeightScheme,
    saveCurrentScheme,
  } = useMCDM();
  const { theme } = useTheme();
  const axisColor = chartAxisColor(theme);

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [consistency, setConsistency] = useState<ConsistencyMetrics | null>(null);
  const [calculatedWeights, setCalculatedWeights] = useState<Record<string, number>>(weights);
  const [crispWeights, setCrispWeights] = useState<Record<string, number>>({});
  const [fuzzyWeights, setFuzzyWeights] = useState<Record<string, number[]>>({});
  const [criteriaRanks, setCriteriaRanks] = useState<Record<string, number>>({});
  const [appliedNotice, setAppliedNotice] = useState(false);
  const [schemeNameInput, setSchemeNameInput] = useState("");
  const [savedSuccessMsg, setSavedSuccessMsg] = useState<string | null>(null);
  const [isDirty, setIsDirty] = useState(false);
  const [viewedProfile, setViewedProfile] = useState<string | null>(null);

  // A loaded scenario keeps the experts' combined fuzzy judgments until its matrix or spread is changed
  const usesExpertJudgments = criteria.length > 0 && fuzzyPairwiseMatrix.length === criteria.length;
  const expertJudgments = usesExpertJudgments ? fuzzyPairwiseMatrix : undefined;

  // AHP (eigenvector weights + consistency check) -> Fuzzy AHP (final weights)
  const applyWeightsResponse = (res: WeightsResponse) => {
    setViewedProfile(null);
    setCalculatedWeights(res.weights);
    setCrispWeights(res.crisp_weights ?? {});
    setFuzzyWeights(res.fuzzy_weights ?? {});
    setCriteriaRanks(res.criteria_ranks ?? {});
    if (res.consistency) {
      setConsistency(res.consistency);
    }
  };

  // Auto-verify initial matrix consistency on load
  useEffect(() => {
    setCalculatedWeights(weights);
    setIsDirty(false);
    setErrorMsg(null);

    if (criteria.length >= 2) {
      const critNames = criteria.map((c) => c.name);
      const matrixToUse =
        pairwiseMatrix.length === criteria.length &&
        pairwiseMatrix.every((r) => r.length === criteria.length)
          ? pairwiseMatrix
          : Array.from({ length: criteria.length }, (_, i) =>
              Array.from({ length: criteria.length }, (_, j) => (i === j ? 1.0 : 1.0))
            );

      api.computeWeights({
        method: "FUZZY_AHP",
        criteria: critNames,
        matrix: matrixToUse,
        fuzzy_matrix: expertJudgments,
        tfn_delta: tfnDelta,
      })
        .then(applyWeightsResponse)
        .catch((err) => {
          console.warn("Initial consistency check:", err);
        });
    }
  }, [role, criteria]);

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
    setFuzzyPairwiseMatrix([]);
    setIsDirty(true);
    setAppliedNotice(false);
    setViewedProfile(null);
  };

  const handleTfnDeltaChange = (valStr: string) => {
    const val = parseFloat(valStr);
    if (Number.isNaN(val) || val < 0) return;
    setTfnDelta(val);
    setFuzzyPairwiseMatrix([]);
    setIsDirty(true);
    setAppliedNotice(false);
    setViewedProfile(null);
  };

  const profileWeights = (scheme: WeightSchemeRecord) => scheme.normalized_weights ?? scheme.weights;

  // The profile the system is ranking with, if its weights match the applied ones
  const isAppliedProfile = (scheme: WeightSchemeRecord) => {
    const target = profileWeights(scheme);
    return (
      criteria.length > 0 &&
      criteria.every((c) => Math.abs((target[c.name] ?? NaN) - (weights[c.name] ?? NaN)) < 1e-9)
    );
  };

  const handleApplyProfile = (scheme: WeightSchemeRecord) => {
    setErrorMsg(null);
    const target = profileWeights(scheme);
    const missing = criteria.filter((c) => !(c.name in target)).map((c) => c.name);
    if (missing.length > 0) {
      setErrorMsg(`Cannot apply profile '${scheme.scheme_name}': it has no weight for ${missing.join(", ")}.`);
      return;
    }
    const extra = Object.keys(target).filter((name) => !criteria.some((c) => c.name === name));
    if (extra.length > 0) {
      setErrorMsg(`Cannot apply profile '${scheme.scheme_name}': it also has weights for ${extra.join(", ")}, which are not current criteria.`);
      return;
    }

    applyWeightScheme(scheme);
    setCalculatedWeights(target);
    setCrispWeights({});
    setFuzzyWeights({});
    setCriteriaRanks({});
    setViewedProfile(scheme.scheme_name);
    setSavedSuccessMsg(
      `Profile '${scheme.scheme_name}' applied. Rankings now use these weights; the pairwise matrix and its consistency check are unchanged.`
    );
    setTimeout(() => setSavedSuccessMsg(null), 5000);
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
        method: "FUZZY_AHP",
        criteria: critNames,
        matrix: matrixToUse,
        fuzzy_matrix: expertJudgments,
        tfn_delta: tfnDelta,
      });

      applyWeightsResponse(res);
      setIsDirty(false);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to compute weights.");
    } finally {
      setLoading(false);
    }
  };

  const handleRestoreConsistentMatrix = async () => {
    setErrorMsg(null);
    setLoading(true);
    try {
      const data = await api.getDemoData();
      const demoMatrix =
        role === "supplier"
          ? data.supplier_scenario.pairwise_matrix
          : data.buyer_scenario.pairwise_matrix;

      if (demoMatrix) {
        setPairwiseMatrix(demoMatrix);
        setFuzzyPairwiseMatrix([]);
        const critNames = criteria.map((c) => c.name);
        const res = await api.computeWeights({
          method: "FUZZY_AHP",
          criteria: critNames,
          matrix: demoMatrix,
          tfn_delta: tfnDelta,
        });
        applyWeightsResponse(res);
        setIsDirty(false);
        setSavedSuccessMsg("Restored canonical consistent pairwise comparison matrix.");
        setTimeout(() => setSavedSuccessMsg(null), 3000);
      }
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to restore baseline matrix.");
    } finally {
      setLoading(false);
    }
  };

  const handleApplyWeights = () => {
    if (isDirty) {
      setErrorMsg("Matrix has uncalculated modifications. Please click 'Calculate Weights' to verify Saaty consistency before applying.");
      return;
    }
    if (!consistency) {
      setErrorMsg("Please click 'Calculate Weights' to evaluate Saaty consistency before applying.");
      return;
    }
    if (!consistency.is_consistent) {
      setErrorMsg(`Cannot apply weights: Saaty consistency ratio (CR = ${consistency.cr.toFixed(4)}) exceeds the 0.10 threshold. In accordance with AHP axiomatic foundations, inconsistent matrices violate preference transitivity and cannot be applied to the system.`);
      return;
    }

    setWeights(calculatedWeights);
    setAppliedNotice(true);
    setTimeout(() => setAppliedNotice(false), 3000);
  };

  const handleSaveScheme = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!schemeNameInput.trim()) return;
    if (isDirty) {
      setErrorMsg("Cannot save profile: Pairwise matrix has uncalculated edits. Please click 'Calculate Weights' first.");
      return;
    }
    if (consistency && !consistency.is_consistent) {
      setErrorMsg(`Cannot save scheme: The pairwise matrix is inconsistent (CR = ${consistency.cr.toFixed(4)} > 0.10). Inconsistent weight profiles cannot be saved to the repository.`);
      return;
    }
    try {
      await saveCurrentScheme(schemeNameInput.trim(), calculatedWeights);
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
        return `<b>${escapeHtml(item.name)}</b><br/>Weight: ${(item.value * 100).toFixed(2)}% (${item.value.toFixed(4)})`;
      },
    },
    grid: { left: "3%", right: "8%", bottom: "3%", top: "4%", containLabel: true },
    xAxis: {
      type: "value",
      max: Math.max(...Object.values(calculatedWeights), 0.2) * 1.15,
      axisLabel: {
        formatter: (val: number) => `${(val * 100).toFixed(0)}%`,
        color: axisColor,
      },
      splitLine: { lineStyle: { color: chartGridColor(theme) } },
    },
    yAxis: {
      type: "category",
      data: Object.keys(calculatedWeights),
      axisLabel: {
        formatter: (name: string) => wrapChartLabel(name),
        interval: 0,
        color: axisColor,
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
          ...chartLabelStyle(theme),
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
            Derive criteria weights from Saaty's 1–9 pairwise comparisons with the principal eigenvector, verify consistency (CR ≤ 0.10), then adjust for judgment uncertainty with Fuzzy AHP.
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

      {/* Pipeline Order */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
        {[
          { title: "1. AHP", detail: "Principal eigenvector weights, with CI and CR" },
          { title: "2. Fuzzy AHP", detail: "Same matrix as fuzzy judgments, giving the final weights" },
          { title: "3. TOPSIS & VIKOR", detail: "Rank the alternatives using the final weights" },
        ].map((step) => (
          <div
            key={step.title}
            className="p-3 bg-white border border-slate-200 rounded-xl shadow-sm dark:bg-slate-900 dark:border-slate-800"
          >
            <div className="font-bold text-slate-900 dark:text-white">{step.title}</div>
            <div className="text-slate-500 dark:text-slate-400">{step.detail}</div>
          </div>
        ))}
      </div>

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
                onClick={() => handleApplyProfile(sch)}
                aria-pressed={isAppliedProfile(sch)}
                className={`px-2.5 py-1 text-xs font-semibold rounded-lg border transition-all ${
                  isAppliedProfile(sch)
                    ? "bg-emerald-600 text-white border-emerald-600 hover:bg-emerald-700"
                    : "bg-slate-100 hover:bg-emerald-50 hover:text-emerald-800 text-slate-700 border-slate-200/70 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700 dark:hover:bg-slate-700"
                }`}
              >
                {sch.scheme_name}
              </button>
            ))}
            <MatrixManagerButton label="Manage Profiles" initialTab="profiles" />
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
                1 = Equal, 3 = Moderate, 5 = Strong, 7 = Very Strong, 9 = Extreme. Values from 1/9 to 9. Reciprocals update automatically.
              </p>
            </div>
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300 whitespace-nowrap">
              <span>Fuzzy spread (tfn_delta)</span>
              <input
                type="number"
                min={0}
                max={8}
                step={0.5}
                value={tfnDelta}
                onChange={(e) => handleTfnDeltaChange(e.target.value)}
                className="w-16 px-1.5 py-1 text-center font-mono text-xs bg-slate-50 border border-slate-200 rounded focus:ring-1 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
              />
            </label>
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
                              min={0.1111}
                              max={9}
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
            <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Consistency Ratio (<MathSym>CR</MathSym>)
              </h3>
              {isDirty && (
                <span className="px-2 py-0.5 text-[10px] font-bold rounded bg-amber-100 text-amber-800 border border-amber-300 dark:bg-amber-950 dark:text-amber-300 dark:border-amber-800">
                  Matrix Modified
                </span>
              )}
            </div>

            {isDirty ? (
              <div className="p-4 rounded-xl border border-amber-200 bg-amber-50 dark:bg-amber-950/40 dark:border-amber-800 text-amber-900 dark:text-amber-300 space-y-2">
                <div className="flex items-center gap-2 font-bold text-xs">
                  <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400" />
                  <span>Judgments Modified — Recalculation Required</span>
                </div>
                <p className="text-[11px] leading-relaxed">
                  Pairwise comparisons were changed. Click <strong>"Calculate Weights"</strong> above to re-evaluate Saaty consistency metrics (<MathSym>CI, CR</MathSym>).
                </p>
              </div>
            ) : consistency ? (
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
                  <div className="flex justify-between pt-1 font-sans text-[11px] font-semibold border-t border-current/10">
                    <span>Saaty Threshold:</span>
                    <span>CR ≤ 0.10</span>
                  </div>
                </div>
              </div>
            ) : (
              <div className="p-8 text-center text-xs text-slate-400 border border-dashed rounded-xl">
                Click "Calculate Weights" to evaluate Saaty consistency.
              </div>
            )}

            {/* Inconsistency Warning & Recovery Banner */}
            {!isDirty && consistency && !consistency.is_consistent && (
              <div className="p-4 bg-rose-50 border-2 border-rose-300 rounded-xl dark:bg-rose-950/50 dark:border-rose-800 text-rose-900 dark:text-rose-200 space-y-2.5">
                <div className="flex items-center gap-2 font-bold text-xs text-rose-700 dark:text-rose-300">
                  <ShieldAlert className="w-4 h-4 text-rose-600 dark:text-rose-400 flex-shrink-0" />
                  <span>System Error Prevention: Inconsistent Matrix Blocked</span>
                </div>
                <p className="text-[11px] leading-relaxed">
                  Saaty's Consistency Ratio (<MathSym>CR</MathSym> = {consistency.cr.toFixed(4)}) exceeds the permissible threshold of <strong>0.10</strong>.
                  In accordance with AHP axiomatic foundations, applying inconsistent weights violates preference transitivity and distorts downstream rankings.
                </p>
                <div className="pt-1">
                  <button
                    onClick={handleRestoreConsistentMatrix}
                    disabled={loading}
                    className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-brand-700 bg-white hover:bg-brand-50 border border-brand-300 rounded-lg dark:bg-slate-800 dark:text-brand-300 dark:border-brand-700 transition-colors shadow-sm"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    <span>Restore Consistent Baseline Matrix</span>
                  </button>
                </div>
              </div>
            )}

            {/* Apply Button Guard */}
            {isDirty ? (
              <button
                disabled
                className="flex items-center justify-center gap-2 w-full py-2.5 px-4 text-xs font-bold text-amber-700 bg-amber-100 border border-amber-300 rounded-xl cursor-not-allowed dark:bg-amber-950/40 dark:text-amber-400 dark:border-amber-800"
              >
                <AlertTriangle className="w-4 h-4" />
                <span>Matrix Modified — Calculate Weights First</span>
              </button>
            ) : !consistency ? (
              <button
                disabled
                className="flex items-center justify-center gap-2 w-full py-2.5 px-4 text-xs font-bold text-slate-400 bg-slate-100 border border-slate-200 rounded-xl cursor-not-allowed dark:bg-slate-800 dark:text-slate-500 dark:border-slate-700"
              >
                <span>Calculate Weights Before Applying</span>
              </button>
            ) : !consistency.is_consistent ? (
              <button
                disabled
                className="flex items-center justify-center gap-2 w-full py-2.5 px-4 text-xs font-bold text-rose-600 bg-rose-100 border border-rose-300 rounded-xl cursor-not-allowed dark:bg-rose-950/40 dark:text-rose-400 dark:border-rose-900 shadow-sm"
              >
                <Lock className="w-4 h-4" />
                <span>Cannot Apply: Inconsistent Matrix (CR &gt; 0.10)</span>
              </button>
            ) : (
              <button
                onClick={handleApplyWeights}
                disabled={Object.keys(calculatedWeights).length === 0}
                className="flex items-center justify-center gap-2 w-full py-2.5 px-4 text-xs font-bold text-white bg-brand-600 hover:bg-brand-700 rounded-xl transition-all shadow-md shadow-brand-600/20 disabled:opacity-50"
              >
                <ShieldCheck className="w-4 h-4" />
                <span>Apply Consistent Weights to System</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            )}

            {appliedNotice && (
              <p className="text-xs text-center text-emerald-600 font-semibold animate-pulse">
                ✓ Consistent system weights updated successfully!
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Weights Bar Chart */}
      <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
        <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
          <h3 className="text-base font-bold text-slate-900 dark:text-white">
            {viewedProfile ? `Weights Distribution (Profile: ${viewedProfile})` : "Final Weights Distribution (Fuzzy AHP)"}
          </h3>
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

      {/* Crisp AHP vs Fuzzy AHP Weights */}
      {Object.keys(crispWeights).length > 0 && (
        <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
          <h3 className="text-base font-bold text-slate-900 dark:text-white border-b border-slate-100 dark:border-slate-800 pb-3">
            Crisp AHP vs Fuzzy AHP Weights
          </h3>
          <p className="text-xs text-slate-500">
            Judgments become triangular fuzzy numbers: 1 → (1, 1, 1), 2–8 → (k−{tfnDelta}, k, k+{tfnDelta}) limited to 1–9, 9 → (9, 9, 9), with reciprocals (1/u, 1/m, 1/l). Fuzzy weights use Buckley's fuzzy geometric mean; the final weight is their centroid, normalized to sum to 1.
          </p>
          {usesExpertJudgments && (
            <p className="text-xs font-semibold text-emerald-700 dark:text-emerald-400">
              These weights use the loaded scenario's expert judgments: each expert's judgments are fuzzified, then combined with the geometric mean of their fuzzy numbers. Changing a matrix value or the fuzzy spread switches to fuzzifying the matrix shown above.
            </p>
          )}
          <p className="text-xs text-slate-500">
            The total shift has two parts. Method Shift is the change from the eigenvector to the plain geometric mean of the same judgments, before any fuzziness. Fuzzy Shift is the change from the geometric mean to the final weight, which is the effect of the judgment uncertainty.
          </p>
          <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700 text-slate-700 dark:text-slate-300">
                  <th className="p-3 text-left font-bold">Rank</th>
                  <th className="p-3 text-left font-bold">Criterion</th>
                  <th className="p-3 text-right font-bold">AHP Weight</th>
                  <th className="p-3 text-right font-bold">Geometric Mean</th>
                  <th className="p-3 text-right font-bold">Fuzzy Weight (l, m, u)</th>
                  <th className="p-3 text-right font-bold">Final Weight</th>
                  <th className="p-3 text-right font-bold">Method Shift</th>
                  <th className="p-3 text-right font-bold">Fuzzy Shift</th>
                  <th className="p-3 text-right font-bold">Total Shift</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-800 dark:text-slate-200">
                {Object.keys(calculatedWeights)
                  .sort((a, b) => (criteriaRanks[a] ?? 0) - (criteriaRanks[b] ?? 0))
                  .map((name) => {
                    const crisp = crispWeights[name] ?? 0;
                    // The middle fuzzy weight is the plain geometric mean of the judgments
                    const geometricMean = fuzzyWeights[name]?.[1] ?? crisp;
                    const shifts = [geometricMean - crisp, calculatedWeights[name] - geometricMean, calculatedWeights[name] - crisp];
                    return (
                      <tr key={name}>
                        <td className="p-3 font-mono">{criteriaRanks[name]}</td>
                        <td className="p-3 font-semibold">{name}</td>
                        <td className="p-3 text-right font-mono">{crisp.toFixed(4)}</td>
                        <td className="p-3 text-right font-mono">{geometricMean.toFixed(4)}</td>
                        <td className="p-3 text-right font-mono whitespace-nowrap">
                          ({(fuzzyWeights[name] ?? []).map((x) => x.toFixed(4)).join(", ")})
                        </td>
                        <td className="p-3 text-right font-mono">{calculatedWeights[name].toFixed(4)}</td>
                        {shifts.map((shift, column) => (
                          <td key={column} className="p-3 text-right font-mono">
                            {shift >= 0 ? "+" : ""}
                            {shift.toFixed(4)}
                          </td>
                        ))}
                      </tr>
                    );
                  })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <ExpertAverageWeights />
    </div>
  );
};
