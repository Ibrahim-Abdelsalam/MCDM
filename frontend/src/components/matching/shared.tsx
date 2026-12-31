import React, { useEffect, useState } from "react";
import { MatchingResultKey, MatchingSolver, RankingMethod, TerminatedPair } from "../../types/api";

export const METHOD_NAMES: Record<RankingMethod, string> = {
  TOPSIS: "TOPSIS",
  VIKOR: "VIKOR",
  FUZZY_TOPSIS: "Fuzzy TOPSIS",
};
export const METHODS = Object.keys(METHOD_NAMES) as RankingMethod[];

export const SOLVER_NAMES: Record<MatchingSolver, string> = {
  highs: "HiGHS (SciPy)",
  gurobi: "Gurobi",
};

export const RESULT_NAMES: Record<MatchingResultKey, string> = {
  model: "0–1 model: the best stable matching",
  gs_buyers: "Gale–Shapley, buyers propose",
  gs_suppliers: "Gale–Shapley, suppliers propose",
  no_stability: "0–1 model without the stability rule",
};

export const inputClass =
  "px-2 py-1 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:ring-1 focus:ring-brand-500 disabled:opacity-60 dark:bg-slate-800 dark:border-slate-700 dark:text-white";
export const quietButtonClass =
  "inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 disabled:opacity-50 dark:bg-slate-800 dark:text-slate-200 dark:border-slate-700 dark:hover:bg-slate-700";
export const tableHeadClass = "bg-slate-100/80 text-slate-700 dark:bg-slate-800/60 dark:text-slate-300";

export const pairKey = (buyerId: string, supplierId: string): string => `${buyerId}|${supplierId}`;

// A relationship that ended in or before the matching year is not started again
export const refusedIn = (pairs: TerminatedPair[], year: number): Set<string> =>
  new Set(pairs.filter((p) => p.end_year <= year).map((p) => pairKey(p.buyer_id, p.supplier_id)));

export const Section: React.FC<{
  number: number;
  title: string;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  busy?: boolean;
  children: React.ReactNode;
}> = ({ number, title, description, actions, busy, children }) => (
  <section className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-4">
    <div className="flex flex-wrap items-start justify-between gap-3 pb-3 border-b border-slate-100 dark:border-slate-800">
      <div className="space-y-0.5 max-w-3xl">
        <h3 className="text-base font-bold text-slate-900 dark:text-white">
          {number}. {title}
        </h3>
        {description && <p className="text-xs text-slate-500 dark:text-slate-400">{description}</p>}
      </div>
      {actions}
    </div>
    <div className={`space-y-4 transition-opacity ${busy ? "opacity-50" : ""}`}>{children}</div>
  </section>
);

/** A number that is applied as soon as it is valid. Leaving the field with an invalid value brings the last one back. */
export const NumberField: React.FC<{
  label: string;
  value: number;
  onCommit: (value: number) => void;
  min: number;
  max: number;
  step?: number;
  className?: string;
}> = ({ label, value, onCommit, min, max, step = 1, className = "w-16" }) => {
  const [draft, setDraft] = useState(String(value));
  const parse = (text: string): number | null => {
    const parsed = Number(text);
    const whole = !Number.isInteger(step) || Number.isInteger(parsed);
    return text.trim() !== "" && Number.isFinite(parsed) && parsed >= min && parsed <= max && whole ? parsed : null;
  };

  // Follow changes from outside, but keep what is being typed ("0." is still 0)
  useEffect(() => {
    if (parse(draft) !== value) setDraft(String(value));
  }, [value]);

  return (
    <input
      type="number"
      aria-label={label}
      value={draft}
      min={min}
      max={max}
      step={step}
      onChange={(e) => {
        setDraft(e.target.value);
        const parsed = parse(e.target.value);
        if (parsed !== null && parsed !== value) onCommit(parsed);
      }}
      onBlur={() => {
        if (parse(draft) === null) setDraft(String(value));
      }}
      className={`${inputClass} font-mono text-center ${parse(draft) === null ? "border-rose-400 dark:border-rose-500" : ""} ${className}`}
    />
  );
};
