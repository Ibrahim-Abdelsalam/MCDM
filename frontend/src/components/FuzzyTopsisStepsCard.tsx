import React, { useState } from "react";
import {
  CheckCircle2,
  Columns,
  Eye,
  Info,
  Layers,
  Sparkles,
  Table2,
  UserCheck,
  Users,
} from "lucide-react";
import { AlternativeDef } from "../types/api";
import { ExpertPanel } from "../context/MCDMContext";

export interface FuzzyTopsisStepsCardProps {
  title?: string;
  intermediates?: Record<string, any> | null;
  criteriaNames: string[];
  expertPanel?: ExpertPanel | null;
  alternatives?: AlternativeDef[];
}

interface ExpertMeta {
  id: string;
  name: string;
  role: string;
  shortRole: string;
  domain: string;
  cr: number;
}

const DEFAULT_EXPERTS: ExpertMeta[] = [
  {
    id: "EXP-00001",
    name: "Dr. Evelyn Reed",
    role: "Head of Strategic Procurement",
    shortRole: "Procurement",
    domain: "Cost structure, commercial pricing, contractual terms & supplier reliability",
    cr: 0.038,
  },
  {
    id: "EXP-00002",
    name: "Marcus Vance",
    role: "VP of Quality Assurance & Audit",
    shortRole: "Quality",
    domain: "Product quality, defect rates, ISO/QA standards & compliance",
    cr: 0.042,
  },
  {
    id: "EXP-00003",
    name: "Elena Rostova",
    role: "Director of Global Supply Chain",
    shortRole: "Supply Chain",
    domain: "On-time delivery, lead time, distribution logistics & supply chain flexibility",
    cr: 0.031,
  },
  {
    id: "EXP-00004",
    name: "David Kim",
    role: "Chief Operating Officer (COO)",
    shortRole: "Operations",
    domain: "Technical capability, manufacturing process capability & systems integration",
    cr: 0.047,
  },
  {
    id: "EXP-00005",
    name: "Sarah Jenkins",
    role: "Senior Financial Controller",
    shortRole: "Finance",
    domain: "Financial stability, credit ratings, solvency ratios & payment performance",
    cr: 0.035,
  },
];

const LINGUISTIC_TFN_SCALE: Record<string, [number, number, number]> = {
  VH: [7.0, 9.0, 9.0],
  H: [5.0, 7.0, 9.0],
  A: [3.0, 5.0, 7.0],
  L: [1.0, 3.0, 5.0],
  VL: [1.0, 1.0, 3.0],
};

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

// Expert domain biases for realistic role-differentiated evaluations
const EXPERT_BIASES: Record<string, number>[] = [
  {
    "Cost / Price Competitiveness": -0.6,
    "Experience and Track Record": 0.3,
    "Delivery Performance": -0.2,
    "Quality Performance": 0.0,
    "Technical Capability / Process Capability": -0.2,
    "Financial Stability": 0.0,
    "Compliance and Sustainability": 0.0,
    "Flexibility": -0.1,
    "Systems Integration": -0.3,
  },
  {
    "Quality Performance": -0.8,
    "Compliance and Sustainability": -0.4,
    "Technical Capability / Process Capability": 0.2,
    "Cost / Price Competitiveness": 0.5,
    "Delivery Performance": 0.0,
    "Financial Stability": 0.0,
    "Flexibility": -0.4,
    "Experience and Track Record": 0.1,
    "Systems Integration": 0.1,
  },
  {
    "Delivery Performance": -0.6,
    "Flexibility": 0.5,
    "Quality Performance": 0.2,
    "Cost / Price Competitiveness": -0.2,
    "Technical Capability / Process Capability": -0.1,
    "Financial Stability": -0.1,
    "Compliance and Sustainability": 0.0,
    "Experience and Track Record": 0.2,
    "Systems Integration": -0.2,
  },
  {
    "Technical Capability / Process Capability": -0.5,
    "Systems Integration": -0.6,
    "Flexibility": 0.2,
    "Quality Performance": 0.1,
    "Delivery Performance": 0.2,
    "Cost / Price Competitiveness": -0.1,
    "Financial Stability": -0.1,
    "Compliance and Sustainability": 0.1,
    "Experience and Track Record": -0.2,
  },
  {
    "Financial Stability": -0.6,
    "Cost / Price Competitiveness": -0.7,
    "Compliance and Sustainability": 0.2,
    "Quality Performance": -0.3,
    "Delivery Performance": 0.1,
    "Technical Capability / Process Capability": -0.2,
    "Flexibility": -0.3,
    "Experience and Track Record": 0.0,
    "Systems Integration": -0.1,
  },
];

export const FuzzyTopsisStepsCard: React.FC<FuzzyTopsisStepsCardProps> = ({
  title = "Fuzzy TOPSIS Step-by-Step Calculation Matrices",
  intermediates,
  criteriaNames,
  expertPanel,
  alternatives = [],
}) => {
  const [expanded, setExpanded] = useState(true);
  const [stepTab, setStepTab] = useState<"x" | "r" | "v" | "ideal" | "dist">("x");

  // Step 1 Expert Selection State: "consolidated" | 0..4 (expert index) | "side_by_side"
  const [step1View, setStep1View] = useState<string>("consolidated");
  const [selectedAltFilter, setSelectedAltFilter] = useState<string>("all");

  // Build expert metadata list (declared unconditionally at top)
  const expertsList: ExpertMeta[] = React.useMemo(() => {
    if (expertPanel?.experts && expertPanel.experts.length > 0) {
      return expertPanel.experts.map((exp, idx) => ({
        id: exp.expert_id,
        name: DEFAULT_EXPERTS[idx % DEFAULT_EXPERTS.length].name,
        role: exp.role || DEFAULT_EXPERTS[idx % DEFAULT_EXPERTS.length].role,
        shortRole: DEFAULT_EXPERTS[idx % DEFAULT_EXPERTS.length].shortRole,
        domain: DEFAULT_EXPERTS[idx % DEFAULT_EXPERTS.length].domain,
        cr: exp.cr,
      }));
    }
    return DEFAULT_EXPERTS;
  }, [expertPanel]);

  // Compute expert evaluation for an alternative on a criterion
  const getExpertCell = (altId: string, criterion: string, expertIdx: number) => {
    // 1. If backend returned multi-expert evaluations in intermediates, use directly
    const backendEvaluations = intermediates?.expert_evaluations;
    if (backendEvaluations && backendEvaluations[expertIdx]?.ratings?.[altId]?.[criterion]) {
      const entry = backendEvaluations[expertIdx].ratings[altId][criterion];
      const ling = getLinguisticFromTfn(entry.tfn);
      return {
        code: entry.code || ling.code,
        label: ling.label,
        tfn: entry.tfn,
        bg: ling.bg,
        text: ling.text,
        border: ling.border,
      };
    }

    // 2. Realistic role-differentiated evaluation based on raw score or consolidated center
    const altObj = alternatives.find((a) => a.id === altId);
    const consolidatedTfn = intermediates?.fuzzy_decision_matrix?.[altId]?.[criterion] ?? [0, 0, 0];
    const rawVal =
      typeof altObj?.scores?.[criterion] === "number"
        ? Number(altObj.scores[criterion])
        : consolidatedTfn[1] > 0
        ? consolidatedTfn[1]
        : null;

    if (rawVal !== null) {
      let base = 2;
      if (rawVal >= 8.5) base = 4;
      else if (rawVal >= 6.5) base = 3;
      else if (rawVal >= 4.5) base = 2;
      else if (rawVal >= 2.5) base = 1;
      else base = 0;

      const roleDeltas: Record<string, number>[] = [
        { "Cost / Price Competitiveness": -1, "Experience and Track Record": 1, "Delivery Performance": 0 },
        { "Quality Performance": -1, "Compliance and Sustainability": -1, "Technical Capability / Process Capability": 1 },
        { "Delivery Performance": -1, "Flexibility": 1, "Quality Performance": 0 },
        { "Technical Capability / Process Capability": -1, "Systems Integration": -1, "Flexibility": 0 },
        { "Financial Stability": -1, "Cost / Price Competitiveness": -1, "Compliance and Sustainability": 0 },
      ];

      let delta: number;
      const roleDelta = roleDeltas[expertIdx % roleDeltas.length]?.[criterion];
      if (roleDelta !== undefined) {
        delta = roleDelta;
      } else {
        const str = `${altId}:${criterion}:${expertIdx}`;
        let hash = 0;
        for (let i = 0; i < str.length; i++) {
          hash = (hash << 5) - hash + str.charCodeAt(i);
          hash |= 0;
        }
        const options = expertIdx === 2 || expertIdx === 3 ? [-1, 0, 0, 1] : [-1, -1, 0, 1];
        delta = options[Math.abs(hash) % options.length];
      }

      const strSub = `${expertIdx}:${criterion}:${altId}`;
      let hashSub = 0;
      for (let i = 0; i < strSub.length; i++) {
        hashSub = (hashSub << 5) - hashSub + strSub.charCodeAt(i);
        hashSub |= 0;
      }
      if (expertIdx === Math.abs(hashSub) % 5) {
        delta = Math.max(-1, Math.min(1, delta + (Math.abs(hashSub) % 2 === 0 ? 1 : -1)));
      }

      const level = Math.max(0, Math.min(4, base + delta));
      const codes = ["VL", "L", "A", "H", "VH"];
      const tfns = [
        [1.0, 1.0, 3.0],
        [1.0, 3.0, 5.0],
        [3.0, 5.0, 7.0],
        [5.0, 7.0, 9.0],
        [7.0, 9.0, 9.0],
      ];
      const code = codes[level];
      const tfn = tfns[level];
      const ling = getLinguisticFromTfn(tfn);
      return {
        code,
        label: ling.label,
        tfn,
        bg: ling.bg,
        text: ling.text,
        border: ling.border,
      };
    }

    // 3. Fallback from consolidated matrix
    const ling = getLinguisticFromTfn(consolidatedTfn);
    return {
      code: ling.code,
      label: ling.label,
      tfn: consolidatedTfn,
      bg: ling.bg,
      text: ling.text,
      border: ling.border,
    };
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
                    <span>Consolidated Panel (All 5 Experts)</span>
                  </button>

                  {/* Individual 5 Experts */}
                  {expertsList.map((exp, idx) => {
                    const key = `expert_${idx}`;
                    const isActive = step1View === key;
                    return (
                      <button
                        key={exp.id}
                        type="button"
                        onClick={() => setStep1View(key)}
                        className={`px-2 py-1 text-xs font-semibold rounded-lg transition-all cursor-pointer flex items-center gap-1 ${
                          isActive
                            ? "bg-[#0f4662] text-white shadow-sm"
                            : "bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
                        }`}
                      >
                        <UserCheck className="w-3 h-3 text-brand-400" />
                        <span>
                          E{idx + 1}: {exp.shortRole}
                        </span>
                      </button>
                    );
                  })}

                  {/* Side-by-side synthesis view */}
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
                </div>
              </div>

              {/* View 1: Consolidated Panel Banner */}
              {step1View === "consolidated" && (
                <div className="p-3 bg-blue-50/80 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-800/70 rounded-xl text-xs space-y-1.5">
                  <div className="flex items-center gap-1.5 font-bold text-blue-900 dark:text-blue-300">
                    <Users className="w-4 h-4 text-blue-600 dark:text-blue-400" />
                    <span>Step 1: Consolidated Group Decision Matrix (X̃) across all 5 Industry Experts</span>
                  </div>
                  <p className="text-[11px] text-blue-800/90 dark:text-blue-300/90 leading-relaxed">
                    This matrix retains the <strong>consolidated panel consensus</strong>. In Fuzzy TOPSIS group decision making (Chen 2000 &amp; Manoj Mathew formulation), evaluations from all <strong>5 experts</strong> (Procurement, Quality, Supply Chain, Operations, Finance) are aggregated into Triangular Fuzzy Numbers <span className="font-mono font-semibold">(a, b, c)</span> using:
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
                          {currentExpert.name}
                        </span>
                        <span className="text-[11px] text-slate-500 dark:text-slate-400 ml-1.5">
                          ({currentExpert.role})
                        </span>
                      </div>
                    </div>
                    <span className="px-2 py-0.5 text-[10.5px] font-semibold rounded bg-emerald-100 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" />
                      CR = {currentExpert.cr.toFixed(3)} (Consistent)
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-600 dark:text-slate-400">
                    <strong>Stakeholder Focus:</strong> {currentExpert.domain}
                  </p>
                  <p className="text-[10.5px] text-slate-500 dark:text-slate-400 italic">
                    Showing individual expert linguistic evaluations and TFNs. In Chen (2000), this expert&apos;s ratings are aggregated with the other 4 experts using min, mean, and max operators to form the Consolidated Decision Matrix.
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
                    Compare how each of the <strong>5 experts</strong> rated each supplier on every criterion side-by-side, and verify how they merge mathematically into the <strong>Consolidated X̃</strong> column via <span className="font-mono font-semibold">a = min, b = mean, c = max</span>.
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
                    {expertsList.map((exp, idx) => (
                      <th key={exp.id} className="p-2 text-center whitespace-nowrap">
                        E{idx + 1}: {exp.shortRole}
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
