import React, { useState } from "react";
import {
  AlertTriangle,
  Binary,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Scale,
  Sparkles,
  Users,
} from "lucide-react";
import { CriterionDef, PanelExpert } from "../types/api";
import { ExpertPanel } from "../context/MCDMContext";

export interface FuzzyTopsisExpertPairwiseCardProps {
  expertPanel: ExpertPanel | null;
  activeMatrix: number[][];
  criteria: CriterionDef[];
  tfnDelta?: number;
  fuzzyAhpWeights?: Record<string, number>;
}

// Convert Saaty crisp judgment into Triangular Fuzzy Number (l, m, u)
function saatyToTfn(val: number, delta: number): [number, number, number] {
  if (Math.abs(val - 1.0) < 1e-6) {
    return [1.0, 1.0, 1.0 + delta];
  }
  if (val >= 1.0) {
    const k = Math.round(val);
    const low = Math.max(1, k - delta);
    const up = Math.min(9, k + delta);
    return [low, k, up];
  } else {
    const k = Math.round(1.0 / val);
    const low = Math.max(1, k - delta);
    const up = Math.min(9, k + delta);
    return [
      Number((1.0 / up).toFixed(3)),
      Number((1.0 / k).toFixed(3)),
      Number((1.0 / low).toFixed(3)),
    ];
  }
}

// Format Saaty number as integer or fraction (e.g. "3" or "1/3")
function formatSaatyValue(val: number): string {
  if (Math.abs(val - 1.0) < 1e-4) return "1";
  if (val >= 1.0) return Number.isInteger(val) ? String(val) : val.toFixed(2);
  const inv = Math.round(1.0 / val);
  return `1/${inv}`;
}

export const FuzzyTopsisExpertPairwiseCard: React.FC<FuzzyTopsisExpertPairwiseCardProps> = ({
  expertPanel,
  activeMatrix,
  criteria,
  tfnDelta = 1,
  fuzzyAhpWeights = {},
}) => {
  const [expanded, setExpanded] = useState(true);
  const [selectedExpertIndex, setSelectedExpertIndex] = useState<number>(0);
  const [viewMode, setViewMode] = useState<"saaty" | "tfn" | "weights">("saaty");

  if (criteria.length < 2) return null;

  // One expert per organization; fall back to a single active-matrix expert when no scenario is loaded
  const experts: PanelExpert[] = React.useMemo(() => {
    if (expertPanel?.experts && expertPanel.experts.length > 0) {
      return expertPanel.experts;
    }
    const n = criteria.length;
    const base =
      activeMatrix.length === n
        ? activeMatrix
        : Array.from({ length: n }, (_, i) => Array.from({ length: n }, (_, j) => (i === j ? 1 : 1)));
    return [
      {
        expert_id: "EXP-00001",
        role: "Organization Expert",
        pairwise_matrix: base,
        cr: 0,
        ahp_weights: fuzzyAhpWeights,
        fuzzy_weights: fuzzyAhpWeights,
      },
    ];
  }, [expertPanel, activeMatrix, criteria, fuzzyAhpWeights]);

  React.useEffect(() => {
    if (selectedExpertIndex >= experts.length) {
      setSelectedExpertIndex(0);
    }
  }, [experts.length, selectedExpertIndex]);

  const hasExperts = experts.length > 0;
  const isSingleOrg = experts.length === 1;

  // Selected matrix (index in experts or -1 for market average when multiple organizations are loaded)
  const isExpertSelected = selectedExpertIndex >= 0 && selectedExpertIndex < experts.length;
  const currentExpert = isExpertSelected ? experts[selectedExpertIndex] : isSingleOrg ? experts[0] : null;

  const currentMatrix =
    currentExpert && currentExpert.pairwise_matrix.length === criteria.length
      ? currentExpert.pairwise_matrix
      : activeMatrix.length === criteria.length
      ? activeMatrix
      : Array.from({ length: criteria.length }, (_, i) =>
          Array.from({ length: criteria.length }, (_, j) => (i === j ? 1 : 1))
        );

  const cr = currentExpert?.cr;
  const isConsistent = cr !== undefined ? cr <= 0.1 : null;

  return (
    <div className="p-4 border border-slate-200 dark:border-slate-800 rounded-2xl bg-white dark:bg-slate-900 shadow-sm space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="p-1 rounded-lg bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
              <Users className="w-4 h-4" />
            </span>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <span>{isSingleOrg ? "Organization Expert Pairwise Matrix" : "Organization Pairwise Comparison Matrices"}</span>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
                {isSingleOrg ? `1 Expert (${experts[0].company_id ?? "Organization"})` : `${experts.length} Organizations · 1 Expert Each`}
              </span>
            </h3>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {isSingleOrg ? (
              <>
                Observe the 1–9 Saaty judgments and Triangular Fuzzy Numbers (TFNs) provided by{" "}
                <strong>{experts[0].company_id ? `${experts[0].company_id}'s expert` : "this organization's expert"}</strong> to establish the Fuzzy AHP criteria weights.
              </>
            ) : (
              <>
                Observe the 1–9 Saaty judgments and Triangular Fuzzy Numbers (TFNs) provided by each organization&apos;s expert (<strong>1 expert per organization</strong>) to establish the Fuzzy AHP criteria weights.
              </>
            )}
          </p>
        </div>

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 transition-colors cursor-pointer"
        >
          {expanded ? (
            <>
              <span>Hide Matrix</span>
              <ChevronUp className="w-3.5 h-3.5" />
            </>
          ) : (
            <>
              <span>Show Expert Pairwise Matrix</span>
              <ChevronDown className="w-3.5 h-3.5" />
            </>
          )}
        </button>
      </div>

      {expanded && (
        <div className="space-y-4 pt-1">
          {/* Controls Bar: Expert Tabs & View Mode */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            {/* Organization / Expert Selector */}
            <div className="flex flex-wrap items-center gap-1.5">
              {!isSingleOrg && (
                <>
                  <span className="text-xs font-bold text-slate-600 dark:text-slate-400 mr-1">
                    Select Organization:
                  </span>
                  {experts.map((exp: PanelExpert, idx: number) => {
                    const isSel = idx === selectedExpertIndex;
                    return (
                      <button
                        key={exp.expert_id}
                        type="button"
                        onClick={() => setSelectedExpertIndex(idx)}
                        className={`px-2.5 py-1 text-xs font-semibold rounded-lg border transition-all cursor-pointer ${
                          isSel
                            ? "bg-emerald-600 text-white border-emerald-600 shadow-sm"
                            : "bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700"
                        }`}
                      >
                        <span className="font-mono">{exp.company_id ?? exp.expert_id}</span>
                        <span className="text-[10px] ml-1.5 opacity-80">({exp.role})</span>
                      </button>
                    );
                  })}
                  <button
                    type="button"
                    onClick={() => setSelectedExpertIndex(-1)}
                    className={`px-2.5 py-1 text-xs font-semibold rounded-lg border transition-all cursor-pointer ${
                      selectedExpertIndex === -1
                        ? "bg-emerald-600 text-white border-emerald-600 shadow-sm"
                        : "bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700"
                    }`}
                  >
                    <span>Market Average</span>
                  </button>
                </>
              )}
            </div>

            {/* Matrix Mode Switcher (Saaty vs TFN vs Weights) */}
            <div className="inline-flex items-center p-1 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs">
              <button
                type="button"
                onClick={() => setViewMode("saaty")}
                className={`px-3 py-1 font-semibold rounded-md transition-all cursor-pointer ${
                  viewMode === "saaty"
                    ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-xs"
                    : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                }`}
              >
                1. Saaty Scale (1–9)
              </button>
              <button
                type="button"
                onClick={() => setViewMode("tfn")}
                className={`px-3 py-1 font-semibold rounded-md transition-all cursor-pointer ${
                  viewMode === "tfn"
                    ? "bg-white dark:bg-slate-900 text-emerald-700 dark:text-emerald-400 shadow-xs"
                    : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                }`}
              >
                2. Fuzzy TFNs (l, m, u)
              </button>
              <button
                type="button"
                onClick={() => setViewMode("weights")}
                className={`px-3 py-1 font-semibold rounded-md transition-all cursor-pointer ${
                  viewMode === "weights"
                    ? "bg-white dark:bg-slate-900 text-blue-700 dark:text-blue-400 shadow-xs"
                    : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                }`}
              >
                3. Derived Weights
              </button>
            </div>
          </div>

          {/* Expert Information Banner */}
          {currentExpert && (
            <div className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 text-xs">
              <div className="flex items-center gap-3">
                <span className="font-bold text-slate-800 dark:text-slate-200">
                  {currentExpert.expert_id} · <span className="text-emerald-700 dark:text-emerald-400 font-semibold">{currentExpert.role} Expert</span>
                </span>
                <span className="text-slate-400">|</span>
                <span className="text-slate-600 dark:text-slate-400">
                  Judgments in Saaty 1–9 format, converted with spread <MathSym>Δ = {tfnDelta}</MathSym>
                </span>
              </div>

              {cr !== undefined && (
                <div className="flex items-center gap-2">
                  <span className="text-slate-500 font-medium">Consistency Ratio (CR):</span>
                  <span
                    className={`inline-flex items-center gap-1 font-mono font-bold px-2 py-0.5 rounded-md ${
                      isConsistent
                        ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                        : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"
                    }`}
                  >
                    {isConsistent ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                    ) : (
                      <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
                    )}
                    <span>{cr.toFixed(4)}</span>
                    <span className="text-[10px] font-normal">
                      ({isConsistent ? "CR ≤ 0.10 Consistent" : "CR > 0.10 Inconsistent"})
                    </span>
                  </span>
                </div>
              )}
            </div>
          )}

          {/* Main Matrix Table */}
          {viewMode === "weights" ? (
            /* Derived Weights View */
            <div className="border border-slate-200 dark:border-slate-700 rounded-xl overflow-x-auto bg-white dark:bg-slate-900 shadow-inner">
              <table className="w-full text-xs text-left border-collapse">
                <thead className="bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-700">
                  <tr>
                    <th className="p-2.5">Criterion</th>
                    <th className="p-2.5 text-right">This Expert&apos;s Fuzzy AHP Weight</th>
                    <th className="p-2.5 text-right border-l border-slate-200 dark:border-slate-700">
                      {isSingleOrg ? "Active Fuzzy AHP Weight (Used in Fuzzy TOPSIS)" : "Market Average Weight (Used in Fuzzy TOPSIS)"}
                    </th>
                    <th className="p-2.5 text-center">Rank</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 font-mono">
                  {criteria.map((c) => {
                    const expertW = currentExpert?.fuzzy_weights?.[c.name] ?? 0;
                    const panelW = fuzzyAhpWeights[c.name] ?? expertW;
                    return (
                      <tr key={c.name} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                        <td className="p-2.5 font-sans font-semibold text-slate-800 dark:text-slate-200">
                          {c.name}
                        </td>
                        <td className="p-2.5 text-right font-bold text-slate-800 dark:text-slate-200">
                          {(expertW * 100).toFixed(2)}%{" "}
                          <span className="text-[10px] text-slate-400 font-normal">({expertW.toFixed(4)})</span>
                        </td>
                        <td className="p-2.5 text-right font-bold text-emerald-700 dark:text-emerald-300 border-l border-slate-200 dark:border-slate-700">
                          {(panelW * 100).toFixed(2)}%{" "}
                          <span className="text-[10px] text-emerald-600/70 font-normal">({panelW.toFixed(4)})</span>
                        </td>
                        <td className="p-2.5 text-center font-sans font-bold text-slate-600 dark:text-slate-400">
                          {Object.values(fuzzyAhpWeights).filter((v) => v > panelW).length + 1}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            /* Pairwise Comparison Matrix Table (Saaty or TFN) */
            <div className="border border-slate-200 dark:border-slate-700 rounded-xl overflow-x-auto bg-white dark:bg-slate-900 shadow-inner">
              <table className="w-full text-center border-collapse text-xs">
                <thead>
                  <tr className="bg-slate-100 dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 font-bold">
                    <th className="p-2.5 text-left min-w-[140px]">Criteria</th>
                    {criteria.map((c) => (
                      <th key={c.name} className="p-2 font-mono min-w-[80px]">
                        {c.name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 font-mono">
                  {criteria.map((ci, i) => (
                    <tr key={ci.name} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="p-2.5 text-left font-sans font-semibold text-slate-800 dark:text-slate-200 whitespace-nowrap">
                        {ci.name}
                      </td>
                      {criteria.map((cj, j) => {
                        const val = currentMatrix[i]?.[j] ?? 1.0;
                        const isDiag = i === j;

                        if (viewMode === "tfn") {
                          const tfn = saatyToTfn(val, tfnDelta);
                          return (
                            <td
                              key={cj.name}
                              className={`p-2 text-[11px] whitespace-nowrap ${
                                isDiag
                                  ? "bg-slate-50/70 dark:bg-slate-800/30 text-slate-400 font-semibold"
                                  : "text-emerald-700 dark:text-emerald-400"
                              }`}
                            >
                              ({tfn[0].toFixed(2)}, {tfn[1].toFixed(2)}, {tfn[2].toFixed(2)})
                            </td>
                          );
                        }

                        // Saaty Mode
                        return (
                          <td
                            key={cj.name}
                            className={`p-2 font-bold ${
                              isDiag
                                ? "bg-slate-50/70 dark:bg-slate-800/30 text-slate-400"
                                : val > 1.0
                                ? "text-blue-700 dark:text-blue-300"
                                : val < 1.0
                                ? "text-amber-700 dark:text-amber-400"
                                : "text-slate-700 dark:text-slate-300"
                            }`}
                          >
                            {formatSaatyValue(val)}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Scale Legend */}
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400 pt-1">
            <div className="flex items-center gap-1.5">
              <Scale className="w-3.5 h-3.5 text-slate-400" />
              <span>
                <strong>Saaty Scale:</strong> 1 = Equal, 3 = Moderate, 5 = Strong, 7 = Very Strong, 9 = Extreme (with reciprocals{" "}
                <span className="font-mono">1/k</span>).
              </span>
            </div>
            {viewMode === "tfn" && (
              <span className="flex items-center gap-1 text-emerald-700 dark:text-emerald-400 font-semibold">
                <Sparkles className="w-3.5 h-3.5" />
                <span>TFN conversion active with spread Δ = {tfnDelta}</span>
              </span>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

// Helper component for KaTeX / text math symbol
function MathSym({ children }: { children: React.ReactNode }) {
  return <span className="font-serif italic">{children}</span>;
}
