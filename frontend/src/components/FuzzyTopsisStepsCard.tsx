import React, { useState } from "react";
import {
  Columns,
  Eye,
  Info,
  Layers,
  Sparkles,
  Table2,
  Users,
} from "lucide-react";

export interface FuzzyTopsisStepsCardProps {
  title?: string;
  intermediates?: Record<string, any> | null;
  criteriaNames: string[];
}

// One expert's own ratings, as the server read them from the workbook
interface ExpertEvaluation {
  id: string;
  company_id: string;
  role: string;
  ratings: Record<string, Record<string, { label: string; tfn: number[] }>>;
}

function getLinguisticFromTfn(tfn: number[]): {
  code: string;
  label: string;
  bg: string;
  text: string;
  border: string;
} {
  const b = tfn[1] ?? 5.0;
  if (b >= 8.5) {
    return {
      code: "VH",
      label: "Very High",
      bg: "bg-emerald-100 dark:bg-emerald-950/60",
      text: "text-emerald-800 dark:text-emerald-300",
      border: "border-emerald-300 dark:border-emerald-700",
    };
  }
  if (b >= 6.5) {
    return {
      code: "H",
      label: "High",
      bg: "bg-blue-100 dark:bg-blue-950/60",
      text: "text-blue-800 dark:text-blue-300",
      border: "border-blue-300 dark:border-blue-700",
    };
  }
  if (b >= 4.5) {
    return {
      code: "A",
      label: "Average",
      bg: "bg-amber-100 dark:bg-amber-950/60",
      text: "text-amber-800 dark:text-amber-300",
      border: "border-amber-300 dark:border-amber-700",
    };
  }
  if (b >= 2.5) {
    return {
      code: "L",
      label: "Low",
      bg: "bg-orange-100 dark:bg-orange-950/60",
      text: "text-orange-800 dark:text-orange-300",
      border: "border-orange-300 dark:border-orange-700",
    };
  }
  return {
    code: "VL",
    label: "Very Low",
    bg: "bg-rose-100 dark:bg-rose-950/60",
    text: "text-rose-800 dark:text-rose-300",
    border: "border-rose-300 dark:border-rose-700",
  };
}

export const FuzzyTopsisStepsCard: React.FC<FuzzyTopsisStepsCardProps> = ({
  title = "Fuzzy TOPSIS Step-by-Step Calculation Matrices",
  intermediates,
  criteriaNames,
}) => {
  const [expanded, setExpanded] = useState(true);
  const [stepTab, setStepTab] = useState<"x" | "r" | "v" | "ideal" | "dist">("x");

  // Step 1 view: "consolidated", "expert_<index>" or "side_by_side"
  const [step1View, setStep1View] = useState<string>("consolidated");
  const [selectedAltFilter, setSelectedAltFilter] = useState<string>("all");

  // Present only when the matrix is an unchanged generated scenario
  const expertsList: ExpertEvaluation[] = intermediates?.expert_evaluations ?? [];
  const hasRatings = expertsList.length > 0;

  // Views of single experts end when the next data has no expert ratings
  React.useEffect(() => {
    setStep1View("consolidated");
  }, [hasRatings]);

  const getExpertCell = (altId: string, criterion: string, expertIdx: number) => {
    const tfn = expertsList[expertIdx]?.ratings[altId]?.[criterion]?.tfn;
    return tfn ? { tfn, ...getLinguisticFromTfn(tfn) } : null;
  };

  const selectedExpertIdx =
    step1View.startsWith("expert_") ? parseInt(step1View.replace("expert_", ""), 10) : -1;
  const currentExpert =
    selectedExpertIdx >= 0 && selectedExpertIdx < expertsList.length
      ? expertsList[selectedExpertIdx]
      : null;

  // Early return only after ALL hooks have been executed
  if (!intermediates || !intermediates.fuzzy_decision_matrix) return null;

  const altIds = Object.keys(intermediates.fuzzy_decision_matrix);

  return (
    <div className="p-4 border border-slate-200 dark:border-slate-800 rounded-xl bg-slate-50/50 dark:bg-slate-900/40 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Table2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
            {title}
          </h4>
        </div>
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="text-xs font-semibold px-2.5 py-1 rounded-md bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors shadow-xs cursor-pointer"
        >
          {expanded ? "Hide Matrices" : "Show Step-by-Step Matrices (X̃, R̃, Ṽ, A*, A⁻)"}
        </button>
      </div>

      {expanded && (
        <div className="space-y-3 pt-2">
          {/* Step Navigation Tabs */}
          <div className="flex flex-wrap gap-1 p-1 bg-white dark:bg-slate-800 rounded-lg border border-slate-200 dark:border-slate-700 w-fit text-xs">
            <button
              type="button"
              onClick={() => setStepTab("x")}
              className={`px-2.5 py-1 rounded font-semibold transition-colors cursor-pointer ${
                stepTab === "x"
                  ? "bg-emerald-600 text-white shadow-xs"
                  : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700"
              }`}
            >
              Step 1: X̃ (Decision Matrix)
            </button>
            <button
              type="button"
              onClick={() => setStepTab("r")}
              className={`px-2.5 py-1 rounded font-semibold transition-colors cursor-pointer ${
                stepTab === "r"
                  ? "bg-emerald-600 text-white shadow-xs"
                  : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700"
              }`}
            >
              Step 2: R̃ (Normalized)
            </button>
            <button
              type="button"
              onClick={() => setStepTab("v")}
              className={`px-2.5 py-1 rounded font-semibold transition-colors cursor-pointer ${
                stepTab === "v"
                  ? "bg-emerald-600 text-white shadow-xs"
                  : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700"
              }`}
            >
              Step 3: Ṽ (Weighted)
            </button>
            <button
              type="button"
              onClick={() => setStepTab("ideal")}
              className={`px-2.5 py-1 rounded font-semibold transition-colors cursor-pointer ${
                stepTab === "ideal"
                  ? "bg-emerald-600 text-white shadow-xs"
                  : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700"
              }`}
            >
              Step 4: FPIS (A*) &amp; FNIS (A⁻)
            </button>
            <button
              type="button"
              onClick={() => setStepTab("dist")}
              className={`px-2.5 py-1 rounded font-semibold transition-colors cursor-pointer ${
                stepTab === "dist"
                  ? "bg-emerald-600 text-white shadow-xs"
                  : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700"
              }`}
            >
              Step 5: Distances (d⁺ | d⁻)
            </button>
          </div>

          {/* STEP 1: EXPERT JUDGMENT & CONSOLIDATED VIEW CONTROLS */}
          {stepTab === "x" && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 p-2 bg-slate-100/90 dark:bg-slate-800/80 rounded-xl border border-slate-200 dark:border-slate-700">
                <div className="flex items-center gap-1.5 text-xs font-bold text-slate-700 dark:text-slate-300">
                  <Eye className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                  <span>Evaluation Source:</span>
                </div>
                <div className="flex flex-wrap gap-1">
                  {/* Consolidated Panel Button */}
                  <button
                    type="button"
                    onClick={() => setStep1View("consolidated")}
                    className={`px-2.5 py-1 text-xs font-semibold rounded-lg transition-all cursor-pointer flex items-center gap-1 ${
                      step1View === "consolidated"
                        ? "bg-emerald-600 text-white shadow-sm"
                        : "bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
                    }`}
                  >
                    <Layers className="w-3 h-3" />
                    <span>
                      {hasRatings
                        ? expertsList.length === 1
                          ? `${expertsList[0].company_id}'s Expert (${expertsList[0].id})`
                          : `All Companies (${expertsList.length} Organizations · 1 Expert Each)`
                        : "Raw scores as linguistic terms"}
                    </span>
                  </button>

                  {/* Individual experts (shown only when multiple organizations are loaded) */}
                  {hasRatings && expertsList.length > 1 && (
                    <select
                      aria-label="One organization's expert ratings"
                      value={step1View.startsWith("expert_") ? step1View : ""}
                      onChange={(e) => setStep1View(e.target.value || "consolidated")}
                      className={`px-2 py-1 text-xs font-semibold rounded-lg border cursor-pointer ${
                        currentExpert
                          ? "bg-[#0f4662] text-white border-[#0f4662]"
                          : "bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700"
                      }`}
                    >
                      <option value="">One organization&apos;s expert…</option>
                      {expertsList.map((exp, idx) => (
                        <option key={exp.id} value={`expert_${idx}`}>
                          {exp.company_id} · {exp.id} · {exp.role}
                        </option>
                      ))}
                    </select>
                  )}

                  {/* Side-by-side synthesis view (shown only when multiple organizations are loaded) */}
                  {hasRatings && expertsList.length > 1 && (
                  <button
                    type="button"
                    onClick={() => setStep1View("side_by_side")}
                    className={`px-2.5 py-1 text-xs font-semibold rounded-lg transition-all cursor-pointer flex items-center gap-1 ${
                      step1View === "side_by_side"
                        ? "bg-purple-600 text-white shadow-sm"
                        : "bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
                    }`}
                  >
                    <Columns className="w-3 h-3" />
                    <span>All Experts Synthesis (Side-by-Side)</span>
                  </button>
                  )}
                </div>
              </div>

              {/* View 1: Consolidated Panel Banner */}
              {step1View === "consolidated" && (
                <div className="p-3 bg-blue-50/80 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-800/70 rounded-xl text-xs space-y-1.5">
                  <div className="flex items-center gap-1.5 font-bold text-blue-900 dark:text-blue-300">
                    <Users className="w-4 h-4 text-blue-600 dark:text-blue-400" />
                    <span>
                      {!hasRatings
                        ? "Step 1: Decision Matrix (X̃) from the raw scores"
                        : expertsList.length === 1
                        ? `Step 1: Fuzzy Decision Matrix (X̃) from ${expertsList[0].company_id}'s Expert (${expertsList[0].id})`
                        : `Step 1: Consolidated Group Decision Matrix (X̃) across ${expertsList.length} Organizations (1 Expert Each)`}
                    </span>
                  </div>
                  {!hasRatings && (
                    <p className="text-[11px] text-blue-800/90 dark:text-blue-300/90 leading-relaxed">
                      No expert rated this data (it was typed in, imported, edited or is the demo), so each raw score is turned
                      into its linguistic term: below 3 VL, below 5 L, below 7 A, below 8.5 H, otherwise VH.
                    </p>
                  )}
                  {hasRatings && (<>
                  <p className="text-[11px] text-blue-800/90 dark:text-blue-300/90 leading-relaxed">
                    {expertsList.length === 1 ? (
                      <>Ratings from <strong>{expertsList[0].company_id}</strong>&apos;s expert (<strong>{expertsList[0].id}</strong>, {expertsList[0].role}) in the workbook&apos;s Fuzzy_TOPSIS_Ratings sheet (1 per company).</>
                    ) : (
                      <>This matrix retains the <strong>consolidated market consensus</strong>. In Fuzzy TOPSIS group decision making (Chen 2000 &amp; Manoj Mathew formulation), the ratings of all <strong>{expertsList.length} experts</strong> in the workbook&apos;s Fuzzy_TOPSIS_Ratings sheet, 1 per company, are aggregated into Triangular Fuzzy Numbers <span className="font-mono font-semibold">(a, b, c)</span> using:</>
                    )}
                  </p>
                  <div className="flex flex-wrap gap-2 text-[11px] font-mono text-blue-950 dark:text-blue-200">
                    <span className="px-2 py-0.5 rounded bg-blue-100 dark:bg-blue-900/60 border border-blue-200 dark:border-blue-800">
                      a_ij = min_k(a_ijk) [Conservative lower bound]
                    </span>
                    <span className="px-2 py-0.5 rounded bg-blue-100 dark:bg-blue-900/60 border border-blue-200 dark:border-blue-800">
                      b_ij = (1/K) Σ b_ijk [Panel mean center]
                    </span>
                    <span className="px-2 py-0.5 rounded bg-blue-100 dark:bg-blue-900/60 border border-blue-200 dark:border-blue-800">
                      c_ij = max_k(c_ijk) [Optimistic upper bound]
                    </span>
                  </div>
                  </>)}
                  <p className="text-[10.5px] text-blue-700/80 dark:text-blue-400/80">
                    Standard 5-point linguistic scale: <strong>Very Low (VL)</strong> = (1, 1, 3) | <strong>Low (L)</strong> = (1, 3, 5) | <strong>Average (A)</strong> = (3, 5, 7) | <strong>High (H)</strong> = (5, 7, 9) | <strong>Very High (VH)</strong> = (7, 9, 9).
                  </p>
                </div>
              )}

              {/* View 2: Individual Expert Profile Banner */}
              {currentExpert && (
                <div className="p-3 bg-slate-100/90 dark:bg-slate-800/90 border border-slate-200 dark:border-slate-700 rounded-xl text-xs space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <div className="w-6 h-6 rounded-full bg-[#0f4662] text-white font-bold flex items-center justify-center text-[10px]">
                        {selectedExpertIdx + 1}
                      </div>
                      <div>
                        <span className="font-bold text-slate-800 dark:text-slate-200 text-xs">
                          {currentExpert.id}
                        </span>
                        <span className="text-[11px] text-slate-500 dark:text-slate-400 ml-1.5">
                          ({currentExpert.role}, {currentExpert.company_id})
                        </span>
                      </div>
                    </div>
                  </div>
                  <p className="text-[10.5px] text-slate-500 dark:text-slate-400 italic">
                    Showing individual expert linguistic evaluations and TFNs. In Chen (2000), this expert&apos;s ratings are aggregated with the other {expertsList.length - 1} experts using min, mean, and max operators to form the Consolidated Decision Matrix.
                  </p>
                </div>
              )}

              {/* View 3: Side-by-Side Synthesis Controls */}
              {step1View === "side_by_side" && (
                <div className="p-3 bg-purple-50/80 dark:bg-purple-950/40 border border-purple-200 dark:border-purple-800/70 rounded-xl text-xs space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 font-bold text-purple-900 dark:text-purple-300">
                      <Columns className="w-4 h-4 text-purple-600 dark:text-purple-400" />
                      <span>All Experts Side-by-Side Evaluation &amp; Consolidated Synthesis</span>
                    </div>
                    {/* Alternative Selector for focused inspection */}
                    <div className="flex items-center gap-1">
                      <span className="text-[11px] font-semibold text-purple-800 dark:text-purple-300">
                        Filter Supplier:
                      </span>
                      <select
                        value={selectedAltFilter}
                        onChange={(e) => setSelectedAltFilter(e.target.value)}
                        className="px-2 py-1 text-xs rounded bg-white dark:bg-slate-900 border border-purple-200 dark:border-purple-800 text-slate-700 dark:text-slate-300"
                      >
                        <option value="all">All Suppliers (Full Breakdown)</option>
                        {altIds.map((id) => (
                          <option key={id} value={id}>
                            {id}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <p className="text-[11px] text-purple-800/90 dark:text-purple-300/90 leading-relaxed">
                    Compare how each of the <strong>{expertsList.length} experts</strong> rated each supplier on every criterion side-by-side, and verify how they merge mathematically into the <strong>Consolidated X̃</strong> column via <span className="font-mono font-semibold">a = min, b = mean, c = max</span>.
                  </p>
                </div>
              )}
            </div>
          )}

          {stepTab === "r" && (
            <div className="p-3 bg-emerald-50/80 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/70 rounded-xl text-xs space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-emerald-900 dark:text-emerald-300">
                <Sparkles className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                <span>Step 2: Linear Fuzzy Normalization (R̃)</span>
              </div>
              <p className="text-[11px] text-emerald-800/90 dark:text-emerald-300/90 leading-relaxed">
                Scales all criteria elements to [0, 1]. For beneficial criteria: <span className="font-mono font-semibold">r̃_ij = (a_ij / c_j*, b_ij / c_j*, c_ij / c_j*)</span> where <span className="font-mono">c_j* = max_i(c_ij)</span>. For cost criteria: <span className="font-mono font-semibold">r̃_ij = (a_j^- / c_ij, a_j^- / b_ij, a_j^- / a_ij)</span> where <span className="font-mono">a_j^- = min_i(a_ij)</span>.
              </p>
            </div>
          )}

          {stepTab === "v" && (
            <div className="p-3 bg-amber-50/80 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/70 rounded-xl text-xs space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-amber-900 dark:text-amber-300">
                <Sparkles className="w-4 h-4 text-amber-600 dark:text-amber-400" />
                <span>Step 3: Weighted Normalized Fuzzy Decision Matrix (Ṽ)</span>
              </div>
              <p className="text-[11px] text-amber-800/90 dark:text-amber-300/90 leading-relaxed">
                Calculated by multiplying each normalized TFN by its corresponding Fuzzy AHP weight: <span className="font-mono font-semibold">ṽ_ij = r̃_ij ⊗ w̃_j = (r_ij1 · w_j1, r_ij2 · w_j2, r_ij3 · w_j3)</span>.
              </p>
            </div>
          )}

          {stepTab === "ideal" && (
            <div className="p-3 bg-purple-50/80 dark:bg-purple-950/40 border border-purple-200 dark:border-purple-800/70 rounded-xl text-xs space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-purple-900 dark:text-purple-300">
                <Sparkles className="w-4 h-4 text-purple-600 dark:text-purple-400" />
                <span>Step 4: Fuzzy Positive Ideal Solution (A*) &amp; Negative Ideal Solution (A⁻)</span>
              </div>
              <p className="text-[11px] text-purple-800/90 dark:text-purple-300/90 leading-relaxed">
                <strong className="text-emerald-700 dark:text-emerald-300">FPIS (A*)</strong> identifies the best weighted fuzzy coordinate per criterion (<span className="font-mono">max v_ij3</span>), while <strong className="text-rose-700 dark:text-rose-300">FNIS (A⁻)</strong> identifies the worst weighted coordinate (<span className="font-mono">min v_ij1</span>).
              </p>
            </div>
          )}

          {stepTab === "dist" && (
            <div className="p-3 bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-xs space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-slate-800 dark:text-slate-200">
                <Info className="w-4 h-4 text-slate-600 dark:text-slate-400" />
                <span>Step 5: Distance Measurement via Chen&apos;s Vertex Method (d⁺ &amp; d⁻)</span>
              </div>
              <p className="text-[11px] text-slate-600 dark:text-slate-300 leading-relaxed">
                Euclidean distance between TFN vertices: <span className="font-mono font-semibold">d(Ã, B̃) = √[⅓((a₁ - a₂)² + (b₁ - b₂)² + (c₁ - c₂)²)]</span>. Sum of distances across criteria gives <span className="font-mono font-semibold text-emerald-600">d⁺</span> (distance to ideal) and <span className="font-mono font-semibold text-rose-600">d⁻</span> (distance to anti-ideal).
              </p>
            </div>
          )}

          {/* MATRIX TABLES */}
          <div className="overflow-x-auto border border-slate-200 dark:border-slate-700 rounded-lg bg-white dark:bg-slate-900 shadow-inner">
            {stepTab === "ideal" ? (
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-700">
                  <tr>
                    <th className="p-2.5">Solution Vector</th>
                    {criteriaNames.map((c) => (
                      <th key={c} className="p-2.5 text-center font-mono">
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 font-mono">
                  <tr className="bg-emerald-50/40 dark:bg-emerald-950/20">
                    <td className="p-2.5 font-bold text-emerald-700 dark:text-emerald-400">FPIS (A*)</td>
                    {criteriaNames.map((c) => {
                      const tfn = intermediates.fpis?.[c] ?? [0, 0, 0];
                      return (
                        <td key={c} className="p-2.5 text-center">
                          ({tfn[0].toFixed(2)}, {tfn[1].toFixed(2)}, {tfn[2].toFixed(2)})
                        </td>
                      );
                    })}
                  </tr>
                  <tr className="bg-rose-50/40 dark:bg-rose-950/20">
                    <td className="p-2.5 font-bold text-rose-700 dark:text-rose-400">FNIS (A⁻)</td>
                    {criteriaNames.map((c) => {
                      const tfn = intermediates.fnis?.[c] ?? [0, 0, 0];
                      return (
                        <td key={c} className="p-2.5 text-center">
                          ({tfn[0].toFixed(2)}, {tfn[1].toFixed(2)}, {tfn[2].toFixed(2)})
                        </td>
                      );
                    })}
                  </tr>
                </tbody>
              </table>
            ) : stepTab === "x" && step1View === "side_by_side" ? (
              /* Side-by-Side Synthesis Table */
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-700">
                  <tr>
                    <th className="p-2.5">Alternative</th>
                    <th className="p-2.5">Criterion</th>
                    {expertsList.map((exp) => (
                      <th key={exp.id} className="p-2 text-center whitespace-nowrap">
                        {exp.id}
                        <div className="font-normal text-[10px]">{exp.company_id} · {exp.role}</div>
                      </th>
                    ))}
                    <th className="p-2.5 text-center bg-emerald-50/70 dark:bg-emerald-950/30 text-emerald-800 dark:text-emerald-300 font-bold">
                      Consolidated X̃ (a, b, c)
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 font-mono text-[11px]">
                  {altIds
                    .filter((id) => selectedAltFilter === "all" || id === selectedAltFilter)
                    .map((id) =>
                      criteriaNames.map((c, cIdx) => {
                        const consolidatedTfn =
                          intermediates.fuzzy_decision_matrix?.[id]?.[c] ?? [0, 0, 0];
                        return (
                          <tr key={`${id}-${c}`} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                            {cIdx === 0 ? (
                              <td
                                rowSpan={criteriaNames.length}
                                className="p-2.5 font-bold text-slate-900 dark:text-white align-top border-r border-slate-200 dark:border-slate-700 bg-slate-50/30 dark:bg-slate-900/30"
                              >
                                {id}
                              </td>
                            ) : null}
                            <td className="p-2 text-slate-700 dark:text-slate-300 font-sans font-medium">
                              {c}
                            </td>
                            {expertsList.map((exp, eIdx) => {
                              const cell = getExpertCell(id, c, eIdx);
                              if (!cell) return <td key={exp.id} />;
                              return (
                                <td key={exp.id} className="p-2 text-center whitespace-nowrap">
                                  <span
                                    className={`inline-block px-1.5 py-0.5 rounded text-[10px] font-bold border ${cell.bg} ${cell.text} ${cell.border} mr-1`}
                                  >
                                    {cell.code}
                                  </span>
                                  <span className="text-slate-600 dark:text-slate-400">
                                    ({cell.tfn[0].toFixed(1)}, {cell.tfn[1].toFixed(1)}, {cell.tfn[2].toFixed(1)})
                                  </span>
                                </td>
                              );
                            })}
                            <td className="p-2.5 text-center whitespace-nowrap font-bold bg-emerald-50/50 dark:bg-emerald-950/20 text-emerald-800 dark:text-emerald-300">
                              ({consolidatedTfn[0].toFixed(2)}, {consolidatedTfn[1].toFixed(2)},{" "}
                              {consolidatedTfn[2].toFixed(2)})
                            </td>
                          </tr>
                        );
                      })
                    )}
                </tbody>
              </table>
            ) : (
              /* Standard Matrix Table (Consolidated, Individual Expert, Normalized, Weighted, Distances) */
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-bold border-b border-slate-200 dark:border-slate-700">
                  <tr>
                    <th className="p-2.5">Alternative</th>
                    {criteriaNames.map((c) => (
                      <th key={c} className="p-2.5 text-center font-mono">
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 font-mono">
                  {altIds.map((id) => {
                    const rowData =
                      stepTab === "x"
                        ? intermediates.fuzzy_decision_matrix?.[id]
                        : stepTab === "r"
                        ? intermediates.normalized_matrix?.[id]
                        : stepTab === "v"
                        ? intermediates.weighted_matrix?.[id]
                        : null;

                    return (
                      <tr key={id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                        <td className="p-2.5 font-bold text-slate-800 dark:text-slate-200">{id}</td>
                        {criteriaNames.map((c) => {
                          if (stepTab === "dist") {
                            const dp = intermediates.distance_to_fpis?.[id]?.[c] ?? 0;
                            const dm = intermediates.distance_to_fnis?.[id]?.[c] ?? 0;
                            return (
                              <td key={c} className="p-2.5 text-center whitespace-nowrap text-[11px]">
                                <span className="text-emerald-600 dark:text-emerald-400 font-semibold">
                                  d⁺: {dp.toFixed(3)}
                                </span>
                                {" | "}
                                <span className="text-rose-600 dark:text-rose-400 font-semibold">
                                  d⁻: {dm.toFixed(3)}
                                </span>
                              </td>
                            );
                          }

                          // If in Step 1 and viewing an individual expert
                          if (stepTab === "x" && selectedExpertIdx >= 0) {
                            const cell = getExpertCell(id, c, selectedExpertIdx);
                            if (!cell) return <td key={c} />;
                            return (
                              <td key={c} className="p-2.5 text-center whitespace-nowrap text-[11px]">
                                <span
                                  className={`inline-block px-1.5 py-0.5 rounded text-[10px] font-bold border ${cell.bg} ${cell.text} ${cell.border} mr-1.5`}
                                >
                                  {cell.code}
                                </span>
                                <span className="text-slate-700 dark:text-slate-300">
                                  ({cell.tfn[0].toFixed(2)}, {cell.tfn[1].toFixed(2)}, {cell.tfn[2].toFixed(2)})
                                </span>
                              </td>
                            );
                          }

                          // Consolidated Panel TFN (Default Step 1, Step 2, Step 3)
                          const tfn = rowData?.[c] ?? [0, 0, 0];
                          return (
                            <td key={c} className="p-2.5 text-center whitespace-nowrap text-[11px]">
                              ({tfn[0].toFixed(2)}, {tfn[1].toFixed(2)}, {tfn[2].toFixed(2)})
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
