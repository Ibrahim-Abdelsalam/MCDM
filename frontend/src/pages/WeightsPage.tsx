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
  Layers,
  Sparkles,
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
  const [crispRanks, setCrispRanks] = useState<Record<string, number>>({});
  const [fuzzyWeights, setFuzzyWeights] = useState<Record<string, number[]>>({});
  const [fuzzyGeometricMeans, setFuzzyGeometricMeans] = useState<Record<string, number[]>>({});
  const [geometricMeanWeights, setGeometricMeanWeights] = useState<Record<string, number>>({});
  const [fuzzyMatrixUsed, setFuzzyMatrixUsed] = useState<number[][][]>([]);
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
    setCrispRanks(res.crisp_ranks ?? {});
    setFuzzyWeights(res.fuzzy_weights ?? {});
    setFuzzyGeometricMeans(res.fuzzy_geometric_means ?? {});
    setGeometricMeanWeights(res.geometric_mean_weights ?? {});
    setFuzzyMatrixUsed(res.fuzzy_matrix_used ?? []);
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

      api
        .computeWeights({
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
      setErrorMsg(
        `Cannot apply profile '${scheme.scheme_name}': it also has weights for ${extra.join(", ")}, which are not current criteria.`
      );
      return;
    }

    applyWeightScheme(scheme);
    setCalculatedWeights(target);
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
      setErrorMsg(
        "Matrix has uncalculated modifications. Please click 'Calculate Weights' to verify Saaty consistency before applying."
      );
      return;
    }
    if (!consistency) {
      setErrorMsg("Please click 'Calculate Weights' to evaluate Saaty consistency before applying.");
      return;
    }
    if (!consistency.is_consistent) {
      setErrorMsg(
        `Cannot apply weights: Saaty consistency ratio (CR = ${consistency.cr.toFixed(4)}) exceeds the 0.10 threshold. In accordance with AHP axiomatic foundations, inconsistent matrices violate preference transitivity and cannot be applied to the system.`
      );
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
      setErrorMsg(
        "Cannot save profile: Pairwise matrix has uncalculated edits. Please click 'Calculate AHP & Fuzzy AHP' first."
      );
      return;
    }
    if (consistency && !consistency.is_consistent) {
      setErrorMsg(
        `Cannot save scheme: The pairwise matrix is inconsistent (CR = ${consistency.cr.toFixed(4)} > 0.10). Inconsistent weight profiles cannot be saved to the repository.`
      );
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

  const critNamesList = criteria.map((c) => c.name);
  const hasBothOutputs = Object.keys(crispWeights).length > 0 && Object.keys(calculatedWeights).length > 0;

  // Side-by-Side Dual Series ECharts Bar Chart (Crisp AHP vs Fuzzy AHP)
  const sideBySideChartOption = {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (params: any) => {
        if (!Array.isArray(params) || params.length === 0) return "";
        const crit = params[0].name;
        const lines = [`<b>${escapeHtml(crit)}</b>`];
        params.forEach((p: any) => {
          lines.push(
            `${escapeHtml(p.seriesName)}: <b>${(Number(p.value) * 100).toFixed(2)}%</b> (${Number(p.value).toFixed(4)})`
          );
        });
        const fTri = fuzzyWeights[crit];
        if (fTri && fTri.length === 3) {
          lines.push(
            `<span style="opacity:0.8">Fuzzy TFN (l, m, u): (${fTri.map((x) => x.toFixed(4)).join(", ")})</span>`
          );
        }
        return lines.join("<br/>");
      },
    },
    legend: {
      data: hasBothOutputs ? ["Crisp AHP (Eigenvector)", "Fuzzy AHP (Defuzzified Centroid)"] : ["Active Weights"],
      bottom: 0,
      textStyle: { color: axisColor, fontSize: 11, fontWeight: 600 },
    },
    grid: { left: "3%", right: "10%", bottom: "12%", top: "4%", containLabel: true },
    xAxis: {
      type: "value",
      max:
        Math.max(
          ...Object.values(calculatedWeights),
          ...Object.values(crispWeights),
          0.2
        ) * 1.18,
      axisLabel: {
        formatter: (val: number) => `${(val * 100).toFixed(0)}%`,
        color: axisColor,
      },
      splitLine: { lineStyle: { color: chartGridColor(theme) } },
    },
    yAxis: {
      type: "category",
      data: critNamesList,
      inverse: true,
      axisLabel: {
        formatter: (name: string) => wrapChartLabel(name),
        interval: 0,
        color: axisColor,
      },
    },
    series: hasBothOutputs
      ? [
          {
            name: "Crisp AHP (Eigenvector)",
            type: "bar",
            data: critNamesList.map((c) => crispWeights[c] ?? 0),
            itemStyle: {
              color: "#3b82f6",
              borderRadius: [0, 4, 4, 0],
            },
            label: {
              show: true,
              position: "right",
              formatter: (p: any) => `${(p.value * 100).toFixed(2)}%`,
              fontSize: 10,
              fontWeight: "bold",
              ...chartLabelStyle(theme),
            },
          },
          {
            name: "Fuzzy AHP (Defuzzified Centroid)",
            type: "bar",
            data: critNamesList.map((c) => calculatedWeights[c] ?? 0),
            itemStyle: {
              color: "#10b981",
              borderRadius: [0, 4, 4, 0],
            },
            label: {
              show: true,
              position: "right",
              formatter: (p: any) => `${(p.value * 100).toFixed(2)}%`,
              fontSize: 10,
              fontWeight: "bold",
              ...chartLabelStyle(theme),
            },
          },
        ]
      : [
          {
            name: "Active Weights",
            type: "bar",
            data: critNamesList.map((c) => calculatedWeights[c] ?? 0),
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
        title={`Criteria Weights: Independent AHP & Fuzzy AHP (${isSupplier ? "Suppliers Evaluation" : "Buyers Evaluation"})`}
        description={
          <>
            Inspect and execute <strong>Crisp AHP</strong> (principal eigenvector &amp; consistency check{" "}
            <MathSym>CR ≤ 0.10</MathSym>) and <strong>Fuzzy AHP</strong> (Buckley&apos;s TFN geometric mean &amp;
            centroid defuzzification) in independent panels, then compare every output side-by-side.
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
        <div className="flex items-center gap-2 flex-wrap">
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

      {/* ===================================================================== */}
      {/* INDEPENDENT PANELS: PANEL A (CRISP AHP) & PANEL B (FUZZY AHP)         */}
      {/* ===================================================================== */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 items-start">
        {/* ----------------------------------------------------------------- */}
        {/* PANEL A: INDEPENDENT CRISP AHP PANEL                              */}
        {/* ----------------------------------------------------------------- */}
        <div className="p-5 bg-white border-2 border-blue-200/80 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-blue-900/60 space-y-5">
          <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300">
                  Method 1 · Crisp AHP
                </span>
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white mt-1">
                Crisp AHP Panel: Saaty Matrix (<MathSym>A</MathSym>) &amp; Eigenvector Outputs
              </h3>
              <p className="text-xs text-slate-500">
                1 = Equal, 3 = Moderate, 5 = Strong, 7 = Very Strong, 9 = Extreme (1/9 to 9). Reciprocals{" "}
                <MathSym>
                  a<sub>ji</sub> = 1/a<sub>ij</sub>
                </MathSym>{" "}
                update automatically.
              </p>
            </div>
          </div>

          {/* Crisp Pairwise Matrix Input */}
          <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
            <table className="w-full text-center border-collapse text-xs">
              <thead>
                <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                  <th className="p-2.5 text-left font-bold text-slate-700 dark:text-slate-300 min-w-[120px]">
                    Criteria
                  </th>
                  {criteria.map((c) => (
                    <th key={c.name} className="p-2 font-semibold text-slate-700 dark:text-slate-300 min-w-[64px]">
                      {c.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {criteria.map((ci, i) => (
                  <tr key={ci.name} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="p-2.5 text-left font-semibold text-slate-800 dark:text-slate-200">
                      {ci.name}
                    </td>
                    {criteria.map((cj, j) => {
                      const val = pairwiseMatrix[i]?.[j] ?? 1.0;
                      const isDiagonal = i === j;
                      return (
                        <td key={cj.name} className="p-1.5">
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
                              className="w-14 px-1 py-1 text-center font-mono text-xs bg-slate-50 border border-slate-200 rounded focus:ring-1 focus:ring-blue-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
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

          {/* Crisp AHP Output 1: Consistency Metrics */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Crisp AHP Output 1 · Saaty Consistency Verification (<MathSym>CR ≤ 0.10</MathSym>)
              </h4>
              {isDirty && (
                <span className="px-2 py-0.5 text-[10px] font-bold rounded bg-amber-100 text-amber-800 border border-amber-300 dark:bg-amber-950 dark:text-amber-300 dark:border-amber-800">
                  Recalculation Required
                </span>
              )}
            </div>

            {isDirty ? (
              <div className="p-3.5 rounded-xl border border-amber-200 bg-amber-50 dark:bg-amber-950/40 dark:border-amber-800 text-amber-900 dark:text-amber-300 text-xs flex items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0" />
                  <span>
                    Pairwise judgments modified. Click <strong>&ldquo;Calculate AHP &amp; Fuzzy AHP&rdquo;</strong> to
                    recompute <MathSym>λ_max, CI, CR</MathSym> and weights.
                  </span>
                </div>
              </div>
            ) : consistency ? (
              <div
                className={`p-3.5 rounded-xl border ${
                  consistency.is_consistent
                    ? "bg-emerald-50/70 border-emerald-200 text-emerald-900 dark:bg-emerald-950/30 dark:border-emerald-800 dark:text-emerald-300"
                    : "bg-rose-50/70 border-rose-200 text-rose-900 dark:bg-rose-950/30 dark:border-rose-800 dark:text-rose-300"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-bold text-sm">
                    {consistency.is_consistent ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                    ) : (
                      <AlertTriangle className="w-4 h-4 text-rose-600 dark:text-rose-400" />
                    )}
                    <span>{consistency.is_consistent ? "Matrix is Consistent" : "Matrix is Inconsistent"}</span>
                  </div>
                  <div className="text-lg font-black font-mono">CR = {consistency.cr.toFixed(4)}</div>
                </div>
                <div className="grid grid-cols-4 gap-2 text-xs font-mono pt-2 mt-2 border-t border-current/15">
                  <div>
                    <span className="opacity-70 block text-[10px]">λ_max</span>
                    <span className="font-bold">{consistency.lambda_max.toFixed(4)}</span>
                  </div>
                  <div>
                    <span className="opacity-70 block text-[10px]">CI</span>
                    <span className="font-bold">{consistency.ci.toFixed(4)}</span>
                  </div>
                  <div>
                    <span className="opacity-70 block text-[10px]">RI (n={n})</span>
                    <span className="font-bold">{consistency.ri.toFixed(2)}</span>
                  </div>
                  <div>
                    <span className="opacity-70 block text-[10px]">Threshold</span>
                    <span className="font-bold">≤ 0.1000</span>
                  </div>
                </div>
              </div>
            ) : null}

            {!isDirty && consistency && !consistency.is_consistent && (
              <div className="p-3 bg-rose-50 border border-rose-300 rounded-xl dark:bg-rose-950/50 dark:border-rose-800 text-rose-900 dark:text-rose-200 flex items-center justify-between gap-3 text-xs">
                <div className="flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-rose-600 flex-shrink-0" />
                  <span>Inconsistent matrix blocked from ranking pipeline (CR &gt; 0.10).</span>
                </div>
                <button
                  onClick={handleRestoreConsistentMatrix}
                  disabled={loading}
                  className="flex items-center gap-1 px-2.5 py-1 text-xs font-bold text-brand-700 bg-white hover:bg-brand-50 border border-brand-300 rounded-lg dark:bg-slate-800 dark:text-brand-300 dark:border-brand-700 shrink-0"
                >
                  <RotateCcw className="w-3 h-3" />
                  <span>Restore Consistent</span>
                </button>
              </div>
            )}
          </div>

          {/* Crisp AHP Output 2: Principal Eigenvector Weights Table */}
          {Object.keys(crispWeights).length > 0 && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Crisp AHP Output 2 · Principal Eigenvector Weights (<MathSym>w^AHP</MathSym>)
                </h4>
                <span className="text-[11px] font-mono text-slate-500">
                  Sum = {Object.values(crispWeights).reduce((a, b) => a + b, 0).toFixed(4)}
                </span>
              </div>
              <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
                <table className="w-full text-xs border-collapse">
                  <thead>
                    <tr className="bg-blue-50/60 border-b border-slate-200 dark:bg-blue-950/30 dark:border-slate-700 text-slate-700 dark:text-slate-300">
                      <th className="p-2.5 text-center font-bold w-14">Rank</th>
                      <th className="p-2.5 text-left font-bold">Criterion</th>
                      <th className="p-2.5 text-right font-bold">Eigenvector Weight</th>
                      <th className="p-2.5 text-right font-bold">Share (%)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {critNamesList
                      .slice()
                      .sort((a, b) => (crispRanks[a] ?? 99) - (crispRanks[b] ?? 99))
                      .map((cName) => {
                        const w = crispWeights[cName] ?? 0;
                        const rk = crispRanks[cName] ?? "-";
                        return (
                          <tr key={cName} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                            <td className="p-2.5 text-center font-mono font-bold text-blue-700 dark:text-blue-300">
                              #{rk}
                            </td>
                            <td className="p-2.5 font-semibold text-slate-800 dark:text-slate-200">{cName}</td>
                            <td className="p-2.5 text-right font-mono font-bold text-slate-900 dark:text-white">
                              {w.toFixed(4)}
                            </td>
                            <td className="p-2.5 text-right font-mono text-blue-700 dark:text-blue-300">
                              {(w * 100).toFixed(2)}%
                            </td>
                          </tr>
                        );
                      })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* ----------------------------------------------------------------- */}
        {/* PANEL B: INDEPENDENT FUZZY AHP PANEL                              */}
        {/* ----------------------------------------------------------------- */}
        <div className="p-5 bg-white border-2 border-emerald-200/80 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-emerald-900/60 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                  Method 2 · Fuzzy AHP
                </span>
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white mt-1">
                Fuzzy AHP Panel: TFN Matrix <MathSym>(l, m, u)</MathSym> &amp; Buckley Outputs
              </h3>
              <p className="text-xs text-slate-500">
                Converts judgments into triangular fuzzy numbers{" "}
                <MathSym>(k−Δ, k, k+Δ)</MathSym>, computes Buckley&apos;s fuzzy geometric mean{" "}
                <MathSym>r̃_i</MathSym>, and defuzzifies via Center of Area.
              </p>
            </div>

            <label className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-emerald-50/70 border border-emerald-200 dark:bg-emerald-950/40 dark:border-emerald-800 text-xs font-semibold text-emerald-900 dark:text-emerald-200">
              <Sparkles className="w-3.5 h-3.5 text-emerald-600" />
              <span>Fuzzy Spread (Δ):</span>
              <input
                type="number"
                min={0}
                max={8}
                step={0.5}
                value={tfnDelta}
                onChange={(e) => handleTfnDeltaChange(e.target.value)}
                className="w-14 px-1.5 py-0.5 text-center font-mono text-xs bg-white border border-emerald-300 rounded focus:ring-1 focus:ring-emerald-500 dark:bg-slate-800 dark:border-emerald-700 dark:text-white"
              />
            </label>
          </div>

          {usesExpertJudgments && (
            <div className="p-2.5 rounded-xl bg-emerald-50/70 border border-emerald-200 dark:bg-emerald-950/30 dark:border-emerald-800 text-[11px] font-medium text-emerald-800 dark:text-emerald-300">
              Using aggregated multi-expert TFN judgments from the loaded scenario. Editing a pairwise cell or changing Δ
              switches to direct fuzzification of Matrix <MathSym>A</MathSym>.
            </div>
          )}

          {/* Fuzzy Pairwise Matrix Preview (l, m, u) */}
          <div className="space-y-1.5">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Fuzzy AHP Input Matrix · Triangular Fuzzy Judgments <MathSym>ã_ij = (l, m, u)</MathSym>
            </h4>
            <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
              <table className="w-full text-center border-collapse text-[11px]">
                <thead>
                  <tr className="bg-emerald-50/50 border-b border-slate-200 dark:bg-emerald-950/20 dark:border-slate-700">
                    <th className="p-2.5 text-left font-bold text-slate-700 dark:text-slate-300 min-w-[115px]">
                      Criteria
                    </th>
                    {criteria.map((c) => (
                      <th key={c.name} className="p-2 font-semibold text-slate-700 dark:text-slate-300 min-w-[95px]">
                        {c.name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {criteria.map((ci, i) => (
                    <tr key={ci.name} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                      <td className="p-2.5 text-left font-semibold text-slate-800 dark:text-slate-200">
                        {ci.name}
                      </td>
                      {criteria.map((cj, j) => {
                        const isDiag = i === j;
                        const tfn = fuzzyMatrixUsed[i]?.[j];
                        return (
                          <td key={cj.name} className="p-2 font-mono whitespace-nowrap">
                            {isDiag ? (
                              <span className="text-slate-400 font-bold">(1, 1, 1)</span>
                            ) : tfn && tfn.length === 3 ? (
                              <span className="text-emerald-800 dark:text-emerald-300">
                                ({tfn[0].toFixed(2)}, <b>{tfn[1].toFixed(2)}</b>, {tfn[2].toFixed(2)})
                              </span>
                            ) : (
                              <span className="text-slate-400">-</span>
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

          {/* Fuzzy AHP Output 1 & 2: Buckley Geometric Mean, TFN Weights, and Centroid Weights */}
          {Object.keys(calculatedWeights).length > 0 && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Fuzzy AHP Outputs · Buckley Geometric Mean (<MathSym>r̃_i</MathSym>), Fuzzy TFN Weights (
                  <MathSym>w̃_i</MathSym>) &amp; Final Centroid (<MathSym>w^FAHP</MathSym>)
                </h4>
                <span className="text-[11px] font-mono text-slate-500">
                  Sum = {Object.values(calculatedWeights).reduce((a, b) => a + b, 0).toFixed(4)}
                </span>
              </div>

              <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
                <table className="w-full text-xs border-collapse">
                  <thead>
                    <tr className="bg-emerald-50/60 border-b border-slate-200 dark:bg-emerald-950/30 dark:border-slate-700 text-slate-700 dark:text-slate-300">
                      <th className="p-2.5 text-center font-bold w-12">Rank</th>
                      <th className="p-2.5 text-left font-bold">Criterion</th>
                      <th className="p-2.5 text-right font-bold">Fuzzy GM r̃_i (l, m, u)</th>
                      <th className="p-2.5 text-right font-bold">Fuzzy Weight w̃_i (l, m, u)</th>
                      <th className="p-2.5 text-right font-bold">Centroid Weight</th>
                      <th className="p-2.5 text-right font-bold">Share (%)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {critNamesList
                      .slice()
                      .sort((a, b) => (criteriaRanks[a] ?? 99) - (criteriaRanks[b] ?? 99))
                      .map((cName) => {
                        const fw = calculatedWeights[cName] ?? 0;
                        const fTri = fuzzyWeights[cName];
                        const rTri = fuzzyGeometricMeans[cName];
                        const rk = criteriaRanks[cName] ?? "-";
                        return (
                          <tr key={cName} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                            <td className="p-2.5 text-center font-mono font-bold text-emerald-700 dark:text-emerald-300">
                              #{rk}
                            </td>
                            <td className="p-2.5 font-semibold text-slate-800 dark:text-slate-200">{cName}</td>
                            <td className="p-2.5 text-right font-mono text-[11px] text-slate-600 dark:text-slate-400 whitespace-nowrap">
                              {rTri && rTri.length === 3
                                ? `(${rTri.map((x) => x.toFixed(3)).join(", ")})`
                                : "-"}
                            </td>
                            <td className="p-2.5 text-right font-mono text-[11px] text-slate-700 dark:text-slate-300 whitespace-nowrap">
                              {fTri && fTri.length === 3
                                ? `(${fTri.map((x) => x.toFixed(4)).join(", ")})`
                                : "-"}
                            </td>
                            <td className="p-2.5 text-right font-mono font-bold text-slate-900 dark:text-white">
                              {fw.toFixed(4)}
                            </td>
                            <td className="p-2.5 text-right font-mono font-bold text-emerald-700 dark:text-emerald-400">
                              {(fw * 100).toFixed(2)}%
                            </td>
                          </tr>
                        );
                      })}
                  </tbody>
                </table>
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

      {/* ===================================================================== */}
      {/* SIDE-BY-SIDE COMPARISON SPACE: EVERY OUTPUT OF AHP vs FUZZY AHP       */}
      {/* ===================================================================== */}
      <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Layers className="w-5 h-5 text-brand-600" />
              <span>
                {viewedProfile
                  ? `Weights Distribution (Profile: ${viewedProfile})`
                  : "Side-by-Side Comparison: Crisp AHP Outputs vs. Fuzzy AHP Outputs"}
              </span>
            </h3>
            <p className="text-xs text-slate-500">
              Direct comparison of every output from Crisp AHP (eigenvector weights &amp; ranks) and Fuzzy AHP (Buckley
              geometric mean, TFN spread, defuzzified centroid weights &amp; ranks).
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs font-mono">
            <span className="px-2.5 py-1 rounded-lg bg-blue-50 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300 border border-blue-200 dark:border-blue-800">
              Crisp Sum = {Object.values(crispWeights).reduce((a, b) => a + b, 0).toFixed(4)}
            </span>
            <span className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
              Fuzzy Sum = {Object.values(calculatedWeights).reduce((a, b) => a + b, 0).toFixed(4)}
            </span>
          </div>
        </div>

        {/* Visual Side-by-Side Bar Chart */}
        <div className="h-80">
          <ReactECharts
            option={sideBySideChartOption}
            notMerge={true}
            lazyUpdate={true}
            style={{ height: "100%", width: "100%" }}
          />
        </div>

        {/* Comprehensive Side-by-Side Output Table */}
        {hasBothOutputs && (
          <div className="space-y-2">
            <p className="text-xs text-slate-500">
              <strong>Shift Decomposition:</strong> <em>Method Shift</em> is the difference between the Crisp AHP
              eigenvector weight and the plain geometric mean (<MathSym>w_m</MathSym>) before fuzziness.{" "}
              <em>Fuzzy Shift</em> is the change from the geometric mean to the final defuzzified centroid weight caused
              by judgment uncertainty (<MathSym>Δ = {tfnDelta}</MathSym>).
            </p>
            <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="bg-slate-100 border-b border-slate-200 dark:bg-slate-800 dark:border-slate-700 text-[11px] uppercase tracking-wider">
                    <th rowSpan={2} className="p-3 text-left font-bold text-slate-700 dark:text-slate-300">
                      Criterion
                    </th>
                    <th
                      colSpan={3}
                      className="p-2 text-center font-bold text-blue-800 bg-blue-50/70 border-l border-slate-200 dark:bg-blue-950/40 dark:text-blue-300 dark:border-slate-700"
                    >
                      Crisp AHP Outputs (Principal Eigenvector)
                    </th>
                    <th
                      colSpan={5}
                      className="p-2 text-center font-bold text-emerald-800 bg-emerald-50/70 border-l border-slate-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-slate-700"
                    >
                      Fuzzy AHP Outputs (Buckley TFN &amp; Centroid)
                    </th>
                    <th
                      colSpan={4}
                      className="p-2 text-center font-bold text-slate-700 bg-slate-100/90 border-l border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700"
                    >
                      Side-by-Side Shift Diagnostics
                    </th>
                  </tr>
                  <tr className="bg-slate-50 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700 text-[11px] text-slate-600 dark:text-slate-300">
                    {/* Crisp AHP Columns */}
                    <th className="p-2.5 text-right font-bold border-l border-slate-200 dark:border-slate-700">
                      AHP Weight
                    </th>
                    <th className="p-2.5 text-right font-bold">AHP %</th>
                    <th className="p-2.5 text-center font-bold">AHP Rank</th>

                    {/* Fuzzy AHP Columns */}
                    <th className="p-2.5 text-right font-bold border-l border-slate-200 dark:border-slate-700">
                      Geom. Mean (m)
                    </th>
                    <th className="p-2.5 text-right font-bold">Fuzzy Weight (l, m, u)</th>
                    <th className="p-2.5 text-right font-bold">TFN Spread (u−l)</th>
                    <th className="p-2.5 text-right font-bold">Fuzzy Weight</th>
                    <th className="p-2.5 text-center font-bold">Fuzzy Rank</th>

                    {/* Shifts */}
                    <th className="p-2.5 text-right font-bold border-l border-slate-200 dark:border-slate-700">
                      Method Shift
                    </th>
                    <th className="p-2.5 text-right font-bold">Fuzzy Shift</th>
                    <th className="p-2.5 text-right font-bold">Total Δw</th>
                    <th className="p-2.5 text-center font-bold">Rank Δ</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-800 dark:text-slate-200">
                  {Object.keys(calculatedWeights)
                    .sort((a, b) => (criteriaRanks[a] ?? 0) - (criteriaRanks[b] ?? 0))
                    .map((name) => {
                      const crisp = crispWeights[name] ?? 0;
                      const fuzzyFinal = calculatedWeights[name] ?? 0;
                      const fTri = fuzzyWeights[name] ?? [crisp, crisp, crisp];
                      const geometricMean = geometricMeanWeights[name] ?? fTri[1] ?? crisp;
                      const spread = (fTri[2] ?? 0) - (fTri[0] ?? 0);
                      const cRank = crispRanks[name] ?? criteriaRanks[name] ?? 1;
                      const fRank = criteriaRanks[name] ?? 1;
                      const rankDiff = cRank - fRank;
                      const methodShift = geometricMean - crisp;
                      const fuzzyShift = fuzzyFinal - geometricMean;
                      const totalShift = fuzzyFinal - crisp;

                      return (
                        <tr key={name} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                          <td className="p-2.5 font-semibold">{name}</td>

                          {/* Crisp AHP */}
                          <td className="p-2.5 text-right font-mono font-semibold text-blue-700 dark:text-blue-300 border-l border-slate-100 dark:border-slate-800">
                            {crisp.toFixed(4)}
                          </td>
                          <td className="p-2.5 text-right font-mono text-slate-600 dark:text-slate-400">
                            {(crisp * 100).toFixed(2)}%
                          </td>
                          <td className="p-2.5 text-center font-mono font-bold text-blue-700 dark:text-blue-300">
                            #{cRank}
                          </td>

                          {/* Fuzzy AHP */}
                          <td className="p-2.5 text-right font-mono border-l border-slate-100 dark:border-slate-800">
                            {geometricMean.toFixed(4)}
                          </td>
                          <td className="p-2.5 text-right font-mono whitespace-nowrap text-[11px]">
                            ({fTri.map((x) => x.toFixed(4)).join(", ")})
                          </td>
                          <td className="p-2.5 text-right font-mono text-slate-500">
                            {spread.toFixed(4)}
                          </td>
                          <td className="p-2.5 text-right font-mono font-bold text-emerald-700 dark:text-emerald-400">
                            {fuzzyFinal.toFixed(4)} ({(fuzzyFinal * 100).toFixed(2)}%)
                          </td>
                          <td className="p-2.5 text-center font-mono font-bold text-emerald-700 dark:text-emerald-400">
                            #{fRank}
                          </td>

                          {/* Shifts */}
                          <td className="p-2.5 text-right font-mono border-l border-slate-100 dark:border-slate-800">
                            {methodShift >= 0 ? "+" : ""}
                            {methodShift.toFixed(4)}
                          </td>
                          <td className="p-2.5 text-right font-mono">
                            {fuzzyShift >= 0 ? "+" : ""}
                            {fuzzyShift.toFixed(4)}
                          </td>
                          <td
                            className={`p-2.5 text-right font-mono font-bold ${
                              Math.abs(totalShift) > 0.005
                                ? "text-amber-700 dark:text-amber-400"
                                : "text-slate-700 dark:text-slate-300"
                            }`}
                          >
                            {totalShift >= 0 ? "+" : ""}
                            {totalShift.toFixed(4)}
                          </td>
                          <td className="p-2.5 text-center font-mono font-bold">
                            {rankDiff === 0 ? (
                              <span className="text-slate-400">0</span>
                            ) : rankDiff > 0 ? (
                              <span className="text-emerald-600">+{rankDiff}</span>
                            ) : (
                              <span className="text-rose-600">{rankDiff}</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      <ExpertAverageWeights />
    </div>
  );
};
