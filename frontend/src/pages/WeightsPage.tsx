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
  BarChart3,
  Users,
  User,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { useTheme } from "../context/ThemeContext";
import { api } from "../lib/api";
import { chartAxisColor, chartGridColor, chartLabelStyle, escapeHtml, wrapChartLabel } from "../lib/utils";
import { ConsistencyMetrics, WeightsResponse } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { JudgeSelector } from "../components/JudgeSelector";
import { PairwiseMatrixInput } from "../components/PairwiseMatrixInput";
import { MathSym } from "../components/MathSym";
import { formatCrisp } from "../lib/saaty";

const sameMatrix = (a: number[][], b: number[][]) =>
  a.length === b.length && a.every((row, i) => row.length === b[i]?.length && row.every((v, j) => Math.abs(v - b[i][j]) < 1e-9));

interface MatrixOrganizationSelectorProps {
  accent: "blue" | "emerald";
  role: "supplier" | "buyer";
  hasScenario: boolean;
  judges: string[];
  selectedJudgeId: string | null;
  shownCompanyId: string | null;
  expertId?: string;
  expertRole?: string;
  expertCr?: number;
  disabled: boolean;
  onSelectJudge: (companyId: string) => void;
  onLoadGenerated: () => void;
}

const MatrixOrganizationSelector: React.FC<MatrixOrganizationSelectorProps> = ({
  accent,
  role,
  hasScenario,
  judges,
  selectedJudgeId,
  shownCompanyId,
  expertId,
  expertRole,
  expertCr,
  disabled,
  onSelectJudge,
  onLoadGenerated,
}) => {
  const isBlue = accent === "blue";
  const boxClass = isBlue
    ? "bg-blue-50/70 border-blue-200 dark:bg-blue-950/30 dark:border-blue-800"
    : "bg-emerald-50/70 border-emerald-200 dark:bg-emerald-950/30 dark:border-emerald-800";
  const textClass = isBlue ? "text-blue-900 dark:text-blue-200" : "text-emerald-900 dark:text-emerald-200";
  const mutedClass = isBlue ? "text-blue-700/80 dark:text-blue-300/80" : "text-emerald-700/80 dark:text-emerald-300/80";
  const selectBorder = isBlue
    ? "border-blue-300 dark:border-blue-700 focus:ring-blue-500"
    : "border-emerald-300 dark:border-emerald-700 focus:ring-emerald-500";
  const idleBtn = isBlue
    ? "bg-white text-blue-900 border-blue-200 hover:bg-blue-100/70 dark:bg-slate-800 dark:text-blue-200 dark:border-blue-800 dark:hover:bg-slate-700"
    : "bg-white text-emerald-900 border-emerald-200 hover:bg-emerald-100/70 dark:bg-slate-800 dark:text-emerald-200 dark:border-emerald-800 dark:hover:bg-slate-700";

  const orgKind = role === "supplier" ? "Buyer" : "Supplier";
  const targetKind = role === "supplier" ? "Supplier" : "Buyer";
  const targetPlural = role === "supplier" ? "Suppliers" : "Buyers";
  const dropdownValue = selectedJudgeId ?? shownCompanyId ?? judges[0] ?? "";

  return (
    <div className={`p-3 rounded-xl border space-y-1.5 text-xs ${boxClass}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        {hasScenario && judges.length > 0 ? (
          <label className={`flex items-center gap-2 font-semibold ${textClass}`}>
            <span>Judged by {orgKind}</span>
            <select
              value={dropdownValue}
              onChange={(e) => onSelectJudge(e.target.value)}
              disabled={disabled}
              aria-label={`Judged by ${orgKind} for pairwise matrix`}
              className={`px-2 py-1 font-mono text-xs bg-white border rounded-lg focus:ring-1 disabled:opacity-60 dark:bg-slate-800 dark:text-white ${selectBorder}`}
            >
              {judges.map((id) => (
                <option key={id} value={id}>
                  {id}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <span className={`font-semibold ${textClass}`}>Custom / Demo Matrix</span>
            <button
              type="button"
              disabled={disabled}
              onClick={onLoadGenerated}
              className={`px-2.5 py-1 rounded-lg border font-semibold transition-colors disabled:opacity-60 cursor-pointer ${idleBtn}`}
            >
              Load Generated Organizations
            </button>
          </div>
        )}

        {hasScenario && shownCompanyId && (
          <span className={`text-[11px] ${mutedClass}`}>
            {expertId ? (
              <>
                Expert: <strong className="font-mono">{expertId}</strong>
                {expertRole ? ` · ${expertRole}` : ""}
                {expertCr !== undefined ? ` · CR ${expertCr.toFixed(4)}` : ""}
              </>
            ) : (
              <>Showing {orgKind} <strong className="font-mono">{shownCompanyId}</strong>&apos;s expert matrix</>
            )}
          </span>
        )}
      </div>

      <div className={`flex flex-wrap items-center justify-between gap-2 text-[11px] ${mutedClass}`}>
        <span>
          Weighting <strong>{targetKind} criteria</strong> to evaluate <strong>{targetPlural}</strong>.
        </span>
        {hasScenario && shownCompanyId && selectedJudgeId === null && (
          <span className="italic">
            Market average active — showing {shownCompanyId}&apos;s matrix
          </span>
        )}
      </div>
    </div>
  );
};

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
    scenario,
    judges,
    selectJudge,
    generatorSizes,
    loadedYear,
    loadGeneratedWorkbookScenario,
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
  const [comparisonView, setComparisonView] = useState<"expert" | "panel">("expert");
  const [showChart, setShowChart] = useState(false);

  // A loaded scenario keeps each organization's single expert matrix until a cell is edited or the criteria change
  const panel =
    expertPanel &&
    expertPanel.criteria.length === criteria.length &&
    expertPanel.criteria.every((name, i) => name === criteria[i].name)
      ? expertPanel
      : null;
  const isMarketAverageMode = Boolean(panel && !panel.companyId && panel.experts.length > 1);
  // The shown matrix belongs to one organization's expert
  const selectedExpert = panel ? Math.max(0, panel.experts.findIndex((e) => sameMatrix(e.pairwise_matrix, pairwiseMatrix))) : 0;
  const activeExpert = panel ? panel.experts[selectedExpert] : null;
  const activeOrgKind = role === "supplier" ? "Buyer" : "Supplier";
  const activeOrgLabel = scenario?.judge_company_id ?? activeExpert?.company_id ?? null;

  // One result per organization when viewing the market average
  const [panelResults, setPanelResults] = useState<WeightsResponse[]>([]);
  const panelAverage: Record<string, number> = {};
  if (isMarketAverageMode && panel && panelResults.length === panel.experts.length) {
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

  // Calculate the shown matrix; when viewing market average across multiple organizations, compute all of them too
  const calculateAll = async (matrix: number[][]) => {
    if (isMarketAverageMode && panel) {
      const [shown, ...experts] = await Promise.all([
        requestWeights(matrix),
        ...panel.experts.map((e) => requestWeights(e.pairwise_matrix)),
      ]);
      applyWeightsResponse(shown);
      setPanelResults(experts);
    } else {
      const shown = await requestWeights(matrix);
      applyWeightsResponse(shown);
      setPanelResults([]);
    }
  };

  // Auto-recompute when role, criteria, scenario, or loaded organization changes (never on manual cell edits)
  useEffect(() => {
    setCalculatedWeights(weights);
    setIsDirty(false);
    setErrorMsg(null);
    if (!isMarketAverageMode) {
      setComparisonView("expert");
    }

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
  }, [role, criteria, scenario, expertPanel]);

  const n = criteria.length;
  const isSupplier = role === "supplier";
  const targetLabel = isSupplier ? "Supplier" : "Buyer";

  const handleSelectOrganization = async (companyId: string) => {
    setErrorMsg(null);
    setLoading(true);
    try {
      await selectJudge(companyId);
      setComparisonView("expert");
      setIsDirty(false);
      setAppliedNotice(false);
    } catch (err: any) {
      setErrorMsg(err.message || `Could not load ${activeOrgKind} ${companyId}'s judgments.`);
    } finally {
      setLoading(false);
    }
  };

  const handleLoadGenerated = async () => {
    setErrorMsg(null);
    setLoading(true);
    try {
      await loadGeneratedWorkbookScenario({
        seed: generatorSizes.seed,
        tfn_delta: generatorSizes.tfnDelta,
        n_suppliers: generatorSizes.suppliers,
        n_buyers: generatorSizes.buyers,
        market_industry: generatorSizes.industry,
        entity_type: role,
        year: loadedYear ?? 2023,
        qualified_only: true,
        persist_companies: false,
      });
      setComparisonView("expert");
      setIsDirty(false);
      setAppliedNotice(false);
    } catch (err: any) {
      setErrorMsg(err.message || "Could not load generated organizations.");
    } finally {
      setLoading(false);
    }
  };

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
    if (isMarketAverageMode && panel) {
      if (!panelConsistent || Object.keys(panelAverage).length === 0) {
        setErrorMsg("Calculate weights for all organizations before applying the market average.");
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

  const critNamesList = criteria.map((c) => c.name);
  const isPanelView =
    comparisonView === "panel" && isMarketAverageMode && Boolean(panel && Object.keys(panelAverage).length > 0);
  const activeCrisp = isPanelView && panel ? panel.crispAverage : crispWeights;
  const activeFuzzy = isPanelView && panel ? panelAverage : calculatedWeights;
  const sortedCriteria =
    Object.keys(activeFuzzy).length > 0
      ? Object.keys(activeFuzzy).sort((a, b) => (activeFuzzy[b] ?? 0) - (activeFuzzy[a] ?? 0))
      : critNamesList;

  const hasBothOutputs = Object.keys(activeCrisp).length > 0 && Object.keys(activeFuzzy).length > 0;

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
          ...Object.values(activeFuzzy),
          ...Object.values(activeCrisp),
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
      data: sortedCriteria,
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
            data: sortedCriteria.map((c) => activeCrisp[c] ?? 0),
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
            data: sortedCriteria.map((c) => activeFuzzy[c] ?? 0),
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
            data: sortedCriteria.map((c) => activeFuzzy[c] ?? 0),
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

      <JudgeSelector />

      {/* Pipeline Order */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
        {[
          { title: "1. AHP", detail: "Principal eigenvector weights, with CI and CR" },
          { title: "2. Fuzzy AHP", detail: "Same matrix as fuzzy judgments, giving the final weights" },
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

          {/* Buyer / Supplier Selector for Crisp AHP Pairwise Matrix */}
          <MatrixOrganizationSelector
            accent="blue"
            role={role}
            hasScenario={Boolean(scenario)}
            judges={judges}
            selectedJudgeId={scenario?.judge_company_id ?? null}
            shownCompanyId={activeOrgLabel}
            expertId={activeExpert?.expert_id}
            expertRole={activeExpert?.role}
            expertCr={activeExpert?.cr}
            disabled={loading}
            onSelectJudge={handleSelectOrganization}
            onLoadGenerated={handleLoadGenerated}
          />

          {/* Crisp Pairwise Matrix Input */}
          <PairwiseMatrixInput criteria={criteria.map((c) => c.name)} matrix={pairwiseMatrix} onChange={handleCellChange} />

          {/* Crisp AHP Output 1: Consistency Metrics */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Crisp AHP Output 1 · Saaty Consistency Verification ({activeOrgLabel ? `${activeOrgLabel} · ` : ""}<MathSym>CR ≤ 0.10</MathSym>)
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
                  Crisp AHP Output 2 · {targetLabel} Criteria Weights{activeOrgLabel ? ` by ${activeOrgLabel}` : ""} (<MathSym>w^AHP</MathSym>)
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

          {/* Buyer / Supplier Selector for Fuzzy AHP Pairwise Matrix */}
          <MatrixOrganizationSelector
            accent="emerald"
            role={role}
            hasScenario={Boolean(scenario)}
            judges={judges}
            selectedJudgeId={scenario?.judge_company_id ?? null}
            shownCompanyId={activeOrgLabel}
            expertId={activeExpert?.expert_id}
            expertRole={activeExpert?.role}
            expertCr={activeExpert?.cr}
            disabled={loading}
            onSelectJudge={handleSelectOrganization}
            onLoadGenerated={handleLoadGenerated}
          />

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

          {/* Fuzzy AHP Output: Buckley Geometric Mean, TFN Weights, and Centroid Weights */}
          {Object.keys(calculatedWeights).length > 0 && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Fuzzy AHP Output · {targetLabel} Criteria Weights{activeOrgLabel ? ` by ${activeOrgLabel}` : ""} (<MathSym>w^FAHP</MathSym>)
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
        </div>
      </div>

      {/* ===================================================================== */}
      {/* FINAL WEIGHTS COMPARISON: CRISP AHP VS. FUZZY AHP                      */}
      {/* Placed immediately below per-expert evaluation tables for fast reading */}
      {/* ===================================================================== */}
      {hasBothOutputs && (
        <div className="p-5 bg-white border-2 border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded bg-brand-100 text-brand-800 dark:bg-brand-950 dark:text-brand-300">
                  Side-by-Side Comparison
                </span>
                <span className="text-xs font-semibold text-slate-500">
                  {isPanelView
                    ? `Market Average (${panel?.experts.length} ${role === "supplier" ? "Buyers" : "Suppliers"})`
                    : activeOrgLabel
                    ? `Selected ${activeOrgKind}: ${activeOrgLabel}${activeExpert ? ` (${activeExpert.expert_id} · ${activeExpert.role})` : ""}`
                    : "Active Matrix"}
                </span>
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white mt-1 flex items-center gap-2">
                <Layers className="w-5 h-5 text-brand-600" />
                <span>Final Weights: Crisp AHP vs. Fuzzy AHP</span>
              </h3>
              <p className="text-xs text-slate-500">
                {isPanelView
                  ? `Comparing market-average ${targetLabel} criteria weights across ${panel?.experts.length} organizations, 1 expert per organization (Scenario ${panel?.scenarioId} · ${panel?.industry}).`
                  : activeOrgLabel
                  ? `Comparing Crisp AHP and Fuzzy AHP ${targetLabel} criteria weights set by ${activeOrgKind} ${activeOrgLabel}${activeExpert ? ` (${activeExpert.expert_id} · ${activeExpert.role})` : ""}.`
                  : `Comparing Crisp AHP and Fuzzy AHP ${targetLabel} criteria weights for the active pairwise matrix.`}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {isMarketAverageMode && panel && Object.keys(panelAverage).length > 0 && (
                <div className="flex items-center p-1 bg-slate-100 dark:bg-slate-800 rounded-xl text-xs font-semibold">
                  <button
                    type="button"
                    onClick={() => setComparisonView("expert")}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${
                      !isPanelView
                        ? "bg-white dark:bg-slate-700 text-blue-700 dark:text-blue-300 shadow-sm font-bold"
                        : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                    }`}
                  >
                    <User className="w-3.5 h-3.5" />
                    <span>{activeOrgLabel ?? "Selected Organization"}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setComparisonView("panel")}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-all ${
                      isPanelView
                        ? "bg-white dark:bg-slate-700 text-emerald-700 dark:text-emerald-300 shadow-sm font-bold"
                        : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                    }`}
                  >
                    <Users className="w-3.5 h-3.5" />
                    <span>Market Average ({panel.experts.length} {role === "supplier" ? "Buyers" : "Suppliers"})</span>
                  </button>
                </div>
              )}

              <button
                type="button"
                onClick={() => setShowChart((prev) => !prev)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-semibold transition-all ${
                  showChart
                    ? "bg-slate-100 border-slate-300 text-slate-900 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
                    : "bg-white border-slate-200 text-slate-600 hover:bg-slate-50 dark:bg-slate-900 dark:border-slate-800 dark:text-slate-400"
                }`}
              >
                <BarChart3 className="w-3.5 h-3.5 text-brand-600" />
                <span>{showChart ? "Hide Chart" : "Show Visual Chart"}</span>
              </button>
            </div>
          </div>

          {/* Clean, Organized Table with separated columns for effortless reading */}
          <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800 shadow-sm bg-white dark:bg-slate-900">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="bg-slate-100 border-b border-slate-200 dark:bg-slate-800 dark:border-slate-700 text-[11px] uppercase tracking-wider text-slate-700 dark:text-slate-300">
                  <th rowSpan={2} className="p-3 text-left font-bold w-1/4">
                    Criterion
                  </th>
                  <th
                    colSpan={2}
                    className="p-2 text-center font-bold text-blue-800 bg-blue-50/70 border-l border-slate-200 dark:bg-blue-950/40 dark:text-blue-300 dark:border-slate-700"
                  >
                    Crisp AHP Weights
                  </th>
                  <th
                    colSpan={2}
                    className="p-2 text-center font-bold text-emerald-800 bg-emerald-50/70 border-l border-slate-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-slate-700"
                  >
                    Fuzzy AHP Weights
                  </th>
                  <th
                    colSpan={2}
                    className="p-2 text-center font-bold text-slate-700 bg-slate-50 border-l border-slate-200 dark:bg-slate-800/80 dark:text-slate-300 dark:border-slate-700"
                  >
                    Difference (Fuzzy − Crisp)
                  </th>
                </tr>
                <tr className="bg-slate-50/90 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700 text-[10px] uppercase font-bold text-slate-600 dark:text-slate-400">
                  <th className="p-2 text-right border-l border-slate-200 dark:border-slate-700">Weight</th>
                  <th className="p-2 text-right">Share %</th>
                  <th className="p-2 text-right border-l border-slate-200 dark:border-slate-700">Weight</th>
                  <th className="p-2 text-right">Share %</th>
                  <th className="p-2 text-right border-l border-slate-200 dark:border-slate-700">Δ Weight</th>
                  <th className="p-2 text-right">Δ Share %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-800 dark:text-slate-200">
                {sortedCriteria.map((cName) => {
                  const crisp = activeCrisp[cName] ?? 0;
                  const fuzzy = activeFuzzy[cName] ?? 0;
                  const diff = fuzzy - crisp;
                  const diffShare = diff * 100;
                  const isNearZero = Math.abs(diff) < 1e-4;
                  const diffColor = isNearZero
                    ? "text-slate-400 dark:text-slate-500"
                    : diff > 0
                    ? "text-emerald-700 dark:text-emerald-400 font-bold"
                    : "text-amber-700 dark:text-amber-400 font-bold";

                  return (
                    <tr key={cName} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40 transition-colors">
                      <td className="p-2.5 font-semibold text-slate-900 dark:text-white">{cName}</td>

                      {/* Crisp AHP: Weight & Share */}
                      <td className="p-2.5 text-right font-mono font-bold text-blue-700 dark:text-blue-300 border-l border-slate-100 dark:border-slate-800">
                        {crisp.toFixed(4)}
                      </td>
                      <td className="p-2.5 text-right font-mono text-slate-600 dark:text-slate-400">
                        {(crisp * 100).toFixed(2)}%
                      </td>

                      {/* Fuzzy AHP: Weight & Share */}
                      <td className="p-2.5 text-right font-mono font-bold text-emerald-700 dark:text-emerald-400 border-l border-slate-100 dark:border-slate-800">
                        {fuzzy.toFixed(4)}
                      </td>
                      <td className="p-2.5 text-right font-mono text-slate-600 dark:text-slate-400">
                        {(fuzzy * 100).toFixed(2)}%
                      </td>

                      {/* Difference: Δ Weight & Δ Share */}
                      <td className={`p-2.5 text-right font-mono border-l border-slate-100 dark:border-slate-800 ${diffColor}`}>
                        {isNearZero ? "0.0000" : `${diff > 0 ? "+" : ""}${diff.toFixed(4)}`}
                      </td>
                      <td className={`p-2.5 text-right font-mono ${diffColor}`}>
                        {isNearZero ? "0.00%" : `${diffShare > 0 ? "+" : ""}${diffShare.toFixed(2)}%`}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
              <tfoot>
                <tr className="border-t-2 border-slate-200 dark:border-slate-700 font-bold text-slate-700 dark:text-slate-300 bg-slate-50/70 dark:bg-slate-800/50">
                  <td className="p-2.5 font-bold">Total Sum</td>
                  <td className="p-2.5 text-right font-mono text-blue-700 dark:text-blue-300 border-l border-slate-200 dark:border-slate-700">
                    {Object.values(activeCrisp).reduce((a, b) => a + b, 0).toFixed(4)}
                  </td>
                  <td className="p-2.5 text-right font-mono text-slate-600 dark:text-slate-400">
                    100.00%
                  </td>
                  <td className="p-2.5 text-right font-mono text-emerald-700 dark:text-emerald-300 border-l border-slate-200 dark:border-slate-700">
                    {Object.values(activeFuzzy).reduce((a, b) => a + b, 0).toFixed(4)}
                  </td>
                  <td className="p-2.5 text-right font-mono text-slate-600 dark:text-slate-400">
                    100.00%
                  </td>
                  <td className="p-2.5 text-right font-mono text-slate-500 border-l border-slate-200 dark:border-slate-700">
                    0.0000
                  </td>
                  <td className="p-2.5 text-right font-mono text-slate-500">
                    0.00%
                  </td>
                </tr>
              </tfoot>
            </table>
          </div>

          {/* Optional Visual Side-by-Side Bar Chart */}
          {showChart && (
            <div className="pt-4 border-t border-slate-100 dark:border-slate-800 space-y-2">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Visual Weights Distribution ({isPanelView ? "Market Average" : activeOrgLabel ?? "Active Matrix"})
              </h4>
              <div className="h-72">
                <ReactECharts
                  option={sideBySideChartOption}
                  notMerge={true}
                  lazyUpdate={true}
                  style={{ height: "100%", width: "100%" }}
                />
              </div>
            </div>
          )}
        </div>
      )}

      {/* Apply Button Guard: applies the AHP panel's and the Fuzzy AHP panel's weights together */}
      <div className="space-y-2">
        <p className="text-xs text-center text-slate-500">
          {isMarketAverageMode && panel ? (
            <>
              Applies the market average across {panel.experts.length} {role === "supplier" ? "buyers" : "suppliers"}:{" "}
              <strong className="text-blue-700 dark:text-blue-300">Crisp AHP</strong> for the Traditional AHP rankings,
              and <strong className="text-emerald-700 dark:text-emerald-300">Fuzzy AHP</strong> as the final weights.
            </>
          ) : (
            <>
              Applies {activeOrgLabel ? `${activeOrgLabel}'s` : "both"} weight sets:{" "}
              <strong className="text-blue-700 dark:text-blue-300">Crisp AHP</strong> for the Traditional AHP rankings
              and <strong className="text-emerald-700 dark:text-emerald-300">Fuzzy AHP</strong> as the final weights.
            </>
          )}
        </p>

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
              {isMarketAverageMode && panel
                ? `Apply Market Average Weights to System (${panel.experts.length} ${role === "supplier" ? "Buyers" : "Suppliers"})`
                : `Apply ${activeOrgLabel ? `${activeOrgLabel}'s ` : ""}Weights to System (Crisp AHP & Fuzzy AHP)`}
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
    </div>
  );
};
