import React, { useState, useEffect } from "react";
import ReactECharts from "echarts-for-react";
import {
  Scale,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  ArrowRight,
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
import { ConsistencyMetrics, WeightsResponse } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { MathSym } from "../components/MathSym";
import { ExpertAverageWeights } from "../components/ExpertAverageWeights";
import { SAATY_VALUES, formatCrisp, snapToSaaty } from "../lib/saaty";

const sameMatrix = (a: number[][], b: number[][]) =>
  a.length === b.length && a.every((row, i) => row.length === b[i]?.length && row.every((v, j) => Math.abs(v - b[i][j]) < 1e-9));

export const WeightsPage: React.FC = () => {
  const {
    role,
    criteria,
    weights,
    setWeights,
    pairwiseMatrix,
    setPairwiseMatrix,
    expertPanel,
    setExpertPanel,
    tfnDelta,
    setTfnDelta,
    setCrispWeights: setAppliedCrispWeights,
    setFuzzyAhpWeights: setAppliedFuzzyWeights,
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
  const [isDirty, setIsDirty] = useState(false);

  // A loaded scenario keeps every expert's own judgments until a cell is edited or the criteria change
  const panel =
    expertPanel &&
    expertPanel.criteria.length === criteria.length &&
    expertPanel.criteria.every((name, i) => name === criteria[i].name)
      ? expertPanel
      : null;
  // The shown matrix is one of the panel's experts
  const selectedExpert = panel ? Math.max(0, panel.experts.findIndex((e) => sameMatrix(e.pairwise_matrix, pairwiseMatrix))) : 0;
  // One result per panel expert, in panel order; the final weights are the average of theirs
  const [panelResults, setPanelResults] = useState<WeightsResponse[]>([]);
  const panelAverage: Record<string, number> = {};
  if (panel && panelResults.length === panel.experts.length) {
    criteria.forEach((c) => {
      panelAverage[c.name] = panelResults.reduce((sum, r) => sum + (r.weights[c.name] ?? 0), 0) / panelResults.length;
    });
  }
  const panelConsistent = panelResults.length > 0 && panelResults.every((r) => r.consistency?.is_consistent);

  // AHP (eigenvector weights + consistency check) -> Fuzzy AHP (final weights)
  const applyWeightsResponse = (res: WeightsResponse) => {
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

  const requestWeights = (matrix: number[][]) =>
    api.computeWeights({ method: "FUZZY_AHP", criteria: criteria.map((c) => c.name), matrix, tfn_delta: tfnDelta });

  // The shown matrix gives the outputs below; with a panel, every expert is calculated too, for the average
  const calculateAll = async (matrix: number[][]) => {
    const [shown, ...experts] = await Promise.all([
      requestWeights(matrix),
      ...(panel ? panel.experts.map((e) => requestWeights(e.pairwise_matrix)) : []),
    ]);
    applyWeightsResponse(shown);
    setPanelResults(experts);
  };

  // Auto-verify initial matrix consistency on load
  useEffect(() => {
    setCalculatedWeights(weights);
    setIsDirty(false);
    setErrorMsg(null);

    if (criteria.length >= 2) {
      const matrixToUse =
        pairwiseMatrix.length === criteria.length &&
        pairwiseMatrix.every((r) => r.length === criteria.length)
          ? pairwiseMatrix
          : Array.from({ length: criteria.length }, (_, i) =>
              Array.from({ length: criteria.length }, (_, j) => (i === j ? 1.0 : 1.0))
            );

      calculateAll(matrixToUse).catch((err) => {
        console.warn("Initial consistency check:", err);
      });
    }
  }, [role, criteria]);

  const n = criteria.length;
  const isSupplier = role === "supplier";

  // A judgment from Saaty's scale, with its exact reciprocal; the matrix is now the user's own, not the panel's
  const handleCellChange = (i: number, j: number, val: number) => {
    const base =
      pairwiseMatrix.length === n && pairwiseMatrix.every((r) => r.length === n)
        ? pairwiseMatrix
        : Array.from({ length: n }, (_, r) =>
            Array.from({ length: n }, (_, c) => (r === c ? 1.0 : 1.0))
          );

    const nextMatrix = base.map((row) => [...row]);
    nextMatrix[i][j] = val;
    nextMatrix[j][i] = 1.0 / val;
    setPairwiseMatrix(nextMatrix);
    setExpertPanel(null);
    setPanelResults([]);
    setIsDirty(true);
    setAppliedNotice(false);
  };

  const handleTfnDeltaChange = (valStr: string) => {
    const val = parseFloat(valStr);
    if (Number.isNaN(val) || val < 0) return;
    setTfnDelta(val);
    setIsDirty(true);
    setAppliedNotice(false);
  };

  const handleCompute = async () => {
    if (n < 2) {
      setErrorMsg("Please define at least 2 criteria to construct pairwise comparisons.");
      return;
    }
    setErrorMsg(null);
    setLoading(true);

    try {
      const matrixToUse =
        pairwiseMatrix.length === n && pairwiseMatrix.every((row) => row.length === n)
          ? pairwiseMatrix
          : Array.from({ length: n }, (_, i) =>
              Array.from({ length: n }, (_, j) => (i === j ? 1.0 : 1.0))
            );

      await calculateAll(matrixToUse);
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
        setExpertPanel(null);
        setPanelResults([]);
        const critNames = criteria.map((c) => c.name);
        const res = await api.computeWeights({
          method: "FUZZY_AHP",
          criteria: critNames,
          matrix: demoMatrix,
          tfn_delta: tfnDelta,
        });
        applyWeightsResponse(res);
        setIsDirty(false);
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

    // Both weight sets go to the system: crisp AHP for the Traditional AHP rankings, Fuzzy AHP as the final weights
    if (panel) {
      if (!panelConsistent || Object.keys(panelAverage).length === 0) {
        setErrorMsg("Calculate the weights of every expert in the panel before applying their average.");
        return;
      }
      setAppliedCrispWeights(panel.crispAverage);
      setAppliedFuzzyWeights(panelAverage);
      setWeights(panelAverage);
    } else {
      setAppliedCrispWeights(crispWeights);
      setAppliedFuzzyWeights(calculatedWeights);
      setWeights(calculatedWeights);
    }
    setAppliedNotice(true);
    setTimeout(() => setAppliedNotice(false), 3000);
  };

  const handleSelectExpert = (index: number) => {
    if (!panel) return;
    const matrix = panel.experts[index].pairwise_matrix;
    setPairwiseMatrix(matrix);
    const known = panelResults[index];
    if (known && !isDirty) {
      applyWeightsResponse(known);
      return;
    }
    setLoading(true);
    requestWeights(matrix)
      .then(applyWeightsResponse)
      .catch((err) => setErrorMsg(err.message || "Failed to compute weights."))
      .finally(() => setLoading(false));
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

      {/* ===================================================================== */}
      {/* INDEPENDENT PANELS: PANEL A (CRISP AHP) & PANEL B (FUZZY AHP)         */}
      {/* ===================================================================== */}
      {/* Both panels take the taller one's height, so each panel's expert table can sit at its bottom, side by side */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 items-stretch">
        {/* ----------------------------------------------------------------- */}
        {/* PANEL A: INDEPENDENT CRISP AHP PANEL                              */}
        {/* ----------------------------------------------------------------- */}
        <div className="flex flex-col p-5 bg-white border-2 border-blue-200/80 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-blue-900/60 space-y-5">
          <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300">
                  Method 1 · Crisp AHP
                </span>
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white mt-1">
                Pairwise Comparison Matrix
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

          {/* The loaded scenario's experts, each with their own judgments as in AHP_Pairwise */}
          {panel && (
            <div className="p-3 rounded-xl bg-blue-50/70 border border-blue-200 dark:bg-blue-950/30 dark:border-blue-800 space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-bold text-blue-900 dark:text-blue-200">
                  Scenario {panel.scenarioId} · {panel.industry} · {panel.experts.length} experts
                </span>
                <label className="flex items-center gap-2 font-semibold text-blue-900 dark:text-blue-200">
                  <span>Expert</span>
                  <select
                    value={selectedExpert}
                    onChange={(e) => handleSelectExpert(Number(e.target.value))}
                    disabled={loading}
                    className="px-2 py-1 font-mono text-xs bg-white border border-blue-300 rounded dark:bg-slate-800 dark:border-blue-700 dark:text-white"
                  >
                    {panel.experts.map((expert, index) => (
                      <option key={expert.expert_id} value={index}>
                        {expert.expert_id} · {expert.role} · CR {expert.cr.toFixed(4)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <p className="text-blue-800 dark:text-blue-300">
                Each expert&apos;s own judgments, as in the AHP_Pairwise sheet. The outputs below are for the expert shown;
                the final weights are the average of all {panel.experts.length}. Editing a cell leaves the panel and uses
                your own matrix.
              </p>
            </div>
          )}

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
                            <select
                              value={SAATY_VALUES.findIndex((v) => Math.abs(v - snapToSaaty(val)) < 1e-9)}
                              onChange={(e) => handleCellChange(i, j, SAATY_VALUES[Number(e.target.value)])}
                              aria-label={`${ci.name} compared with ${cj.name}`}
                              className="w-16 px-1 py-1 text-center font-mono text-xs bg-slate-50 border border-slate-200 rounded focus:ring-1 focus:ring-blue-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
                            >
                              {SAATY_VALUES.map((v, index) => (
                                <option key={index} value={index}>
                                  {formatCrisp(v)}
                                </option>
                              ))}
                            </select>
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

          {/* Crisp AHP Output 3: each expert's AHP weights and their average, at the panel's bottom beside the
              Fuzzy AHP panel average */}
          <div className="mt-auto">
            <ExpertAverageWeights />
          </div>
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

          {panel && (
            <div className="p-2.5 rounded-xl bg-emerald-50/70 border border-emerald-200 dark:bg-emerald-950/30 dark:border-emerald-800 text-[11px] font-medium text-emerald-800 dark:text-emerald-300">
              Fuzzified from {panel?.experts[selectedExpert]?.expert_id}&apos;s judgments, as in the AHP_Pairwise_Fuzzy
              sheet when Δ matches the workbook.
            </div>
          )}

          {/* Fuzzy Pairwise Matrix Preview (l, m, u) */}
          <div className="space-y-1.5">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Fuzzified Pairwise Comparison Matrix · Triangular Fuzzy Judgments <MathSym>ã_ij = (l, m, u)</MathSym>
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
                                ({formatCrisp(tfn[0])}, <b>{formatCrisp(tfn[1])}</b>, {formatCrisp(tfn[2])})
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

          {/* Expert panel: every expert's final weight and their average, which is what gets applied */}
          {panel && Object.keys(panelAverage).length > 0 && (
            <div className="space-y-2">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Expert Panel Average · Final Weights Applied to the System
              </h4>
              <p className="text-[11px] text-slate-500">
                Each expert&apos;s <strong>Fuzzy AHP</strong> weight (columns are expert IDs, EXP-…) and their average,
                highest first. This average is what gets applied. The comparison with the crisp AHP average is at the
                bottom of the page.
              </p>
              <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
                <table className="w-full text-xs border-collapse">
                  <thead>
                    <tr className="bg-emerald-50/60 border-b border-slate-200 dark:bg-emerald-950/30 dark:border-slate-700 text-slate-700 dark:text-slate-300">
                      <th rowSpan={2} className="p-2 text-left font-bold">
                        Criterion
                      </th>
                      <th colSpan={panel.experts.length} className="p-2 text-center font-bold text-emerald-800 dark:text-emerald-300">
                        Each Expert&apos;s Fuzzy AHP Weight
                      </th>
                      <th className="p-2 text-center font-bold border-l border-slate-200 dark:border-slate-700">
                        Panel Average
                      </th>
                    </tr>
                    <tr className="bg-emerald-50/30 border-b border-slate-200 dark:bg-emerald-950/20 dark:border-slate-700 text-slate-700 dark:text-slate-300">
                      {panel.experts.map((expert, index) => (
                        <th
                          key={expert.expert_id}
                          title={`${expert.expert_id} · ${expert.role}`}
                          className={`p-2 text-right font-bold font-mono whitespace-nowrap ${index === selectedExpert ? "text-blue-700 dark:text-blue-300" : ""}`}
                        >
                          {expert.expert_id.replace("EXP-", "")}
                        </th>
                      ))}
                      <th
                        className="p-2 text-right font-bold border-l border-slate-200 dark:border-slate-700"
                        title="Average of the experts' Fuzzy AHP weights: the weights applied to the system"
                      >
                        Fuzzy AHP
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {[...critNamesList]
                      .sort((a, b) => (panelAverage[b] ?? 0) - (panelAverage[a] ?? 0))
                      .map((cName) => (
                      <tr key={cName} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                        <td className="p-2 font-semibold text-slate-800 dark:text-slate-200">{cName}</td>
                        {panelResults.map((result, index) => (
                          <td key={index} className="p-2 text-right font-mono text-slate-600 dark:text-slate-400">
                            {(result.weights[cName] ?? 0).toFixed(4)}
                          </td>
                        ))}
                        <td className="p-2 text-right font-mono font-bold text-emerald-700 dark:text-emerald-300 bg-emerald-50/60 dark:bg-emerald-950/30 border-l border-slate-200 dark:border-slate-700">
                          {(panelAverage[cName] ?? 0).toFixed(4)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="space-y-2">
        <p className="text-xs text-center text-slate-500">
          {panel ? (
            <>
              Applies both averages: the <strong className="text-blue-700 dark:text-blue-300">Crisp AHP</strong> one from
              the AHP panel for the Traditional AHP rankings, and the{" "}
              <strong className="text-emerald-700 dark:text-emerald-300">Fuzzy AHP</strong> one from the Fuzzy AHP panel as
              the final weights.
            </>
          ) : (
            <>
              Applies both weight sets: <strong className="text-blue-700 dark:text-blue-300">Crisp AHP</strong> for the
              Traditional AHP rankings and <strong className="text-emerald-700 dark:text-emerald-300">Fuzzy AHP</strong> as
              the final weights.
            </>
          )}
        </p>
        {/* Apply Button Guard: applies the AHP panel's and the Fuzzy AHP panel's weights together */}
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
            <span>
          {panel
            ? "Apply Both Panel Averages to System (Crisp AHP & Fuzzy AHP)"
            : "Apply Both Weight Sets to System (Crisp AHP & Fuzzy AHP)"}
        </span>
            <ArrowRight className="w-4 h-4" />
          </button>
        )}

        {appliedNotice && (
          <p className="text-xs text-center text-emerald-600 font-semibold animate-pulse">
            ✓ Crisp AHP and Fuzzy AHP weights applied to the system
          </p>
        )}
      </div>

      {/* ===================================================================== */}
      {/* SIDE-BY-SIDE COMPARISON SPACE: EVERY OUTPUT OF AHP vs FUZZY AHP       */}
      {/* ===================================================================== */}
      <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Layers className="w-5 h-5 text-brand-600" />
              <span>Side-by-Side Comparison: Crisp AHP Outputs vs. Fuzzy AHP Outputs</span>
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

      {/* The two expert panel averages compared: crisp AHP (AHP panel) vs. Fuzzy AHP (Fuzzy panel, applied) */}
      {panel && Object.keys(panelAverage).length > 0 && (
        <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Layers className="w-5 h-5 text-brand-600" />
                <span>Expert Panel Averages Compared: Crisp AHP vs. Fuzzy AHP</span>
              </h3>
              <p className="text-xs text-slate-500">
                The average of the {panel.experts.length} {panel.industry} experts&apos; weights in scenario {panel.scenarioId}:
                crisp AHP from the AHP panel (AHP_Weights_Avg) and Fuzzy AHP from the Fuzzy AHP panel, which is applied
                to the system. Highest crisp average first.
              </p>
            </div>
          </div>
          <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="bg-slate-100 border-b border-slate-200 dark:bg-slate-800 dark:border-slate-700 text-slate-700 dark:text-slate-300">
                  <th className="p-2.5 text-left font-bold">Criterion</th>
                  <th className="p-2.5 text-right font-bold text-blue-800 bg-blue-50/80 dark:bg-blue-950/40 dark:text-blue-300">
                    Crisp AHP Average
                  </th>
                  <th className="p-2.5 text-center font-bold text-blue-800 bg-blue-50/80 dark:bg-blue-950/40 dark:text-blue-300">
                    Rank
                  </th>
                  <th className="p-2.5 text-right font-bold text-emerald-800 bg-emerald-50/80 dark:bg-emerald-950/40 dark:text-emerald-300">
                    Fuzzy AHP Average (applied)
                  </th>
                  <th className="p-2.5 text-center font-bold text-emerald-800 bg-emerald-50/80 dark:bg-emerald-950/40 dark:text-emerald-300">
                    Rank
                  </th>
                  <th className="p-2.5 text-right font-bold" title="Fuzzy AHP average minus crisp AHP average">
                    Δ (Fuzzy − Crisp)
                  </th>
                  <th className="p-2.5 text-center font-bold" title="Crisp rank minus Fuzzy rank: positive means Fuzzy AHP ranks it higher">
                    Rank Shift
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(() => {
                  const byCrisp = [...critNamesList].sort((a, b) => (panel.crispAverage[b] ?? 0) - (panel.crispAverage[a] ?? 0));
                  const byFuzzy = [...critNamesList].sort((a, b) => (panelAverage[b] ?? 0) - (panelAverage[a] ?? 0));
                  return byCrisp.map((cName, index) => {
                    const crisp = panel.crispAverage[cName] ?? 0;
                    const fuzzy = panelAverage[cName] ?? 0;
                    const diff = fuzzy - crisp;
                    const crispRank = index + 1;
                    const fuzzyRank = byFuzzy.indexOf(cName) + 1;
                    const shift = crispRank - fuzzyRank;
                    return (
                      <tr key={cName} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                        <td className="p-2.5 font-semibold text-slate-800 dark:text-slate-200">{cName}</td>
                        <td className="p-2.5 text-right font-mono font-bold text-blue-700 dark:text-blue-300">{crisp.toFixed(5)}</td>
                        <td className="p-2.5 text-center font-mono text-blue-700 dark:text-blue-300">#{crispRank}</td>
                        <td className="p-2.5 text-right font-mono font-bold text-emerald-700 dark:text-emerald-300">{fuzzy.toFixed(5)}</td>
                        <td className="p-2.5 text-center font-mono text-emerald-700 dark:text-emerald-300">#{fuzzyRank}</td>
                        <td
                          className={`p-2.5 text-right font-mono font-semibold ${
                            Math.abs(diff) < 1e-4 ? "text-slate-400" : diff > 0 ? "text-emerald-700 dark:text-emerald-400" : "text-amber-700 dark:text-amber-400"
                          }`}
                        >
                          {diff >= 0 ? "+" : ""}
                          {diff.toFixed(5)}
                        </td>
                        <td className="p-2.5 text-center font-mono font-bold">
                          {shift === 0 ? (
                            <span className="text-slate-400">0</span>
                          ) : shift > 0 ? (
                            <span className="text-emerald-600">+{shift}</span>
                          ) : (
                            <span className="text-rose-600">{shift}</span>
                          )}
                        </td>
                      </tr>
                    );
                  });
                })()}
              </tbody>
              <tfoot>
                <tr className="border-t border-slate-200 dark:border-slate-700 font-bold text-slate-700 dark:text-slate-300">
                  <td className="p-2.5">Total</td>
                  <td className="p-2.5 text-right font-mono text-blue-700 dark:text-blue-300">
                    {Object.values(panel.crispAverage).reduce((a, b) => a + b, 0).toFixed(5)}
                  </td>
                  <td />
                  <td className="p-2.5 text-right font-mono text-emerald-700 dark:text-emerald-300">
                    {Object.values(panelAverage).reduce((a, b) => a + b, 0).toFixed(5)}
                  </td>
                  <td colSpan={3} />
                </tr>
              </tfoot>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
