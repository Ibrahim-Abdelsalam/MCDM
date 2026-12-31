import React, { useState } from "react";
import { AlertTriangle, Info } from "lucide-react";
import { MatchedPair, MatchingResult, MatchingResultKey, MatchingSolveResponse } from "../../types/api";
import { RESULT_NAMES, pairKey, tableHeadClass } from "./shared";

const ordinal = (n: number): string => {
  const tens = n % 100;
  const suffix = tens >= 11 && tens <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] ?? "th";
  return `${n}${suffix}`;
};

/** The matchings found by every method, and the pairs of the one selected in the table. */
export const MatchResults: React.FC<{ solution: MatchingSolveResponse }> = ({ solution }) => {
  const [selected, setSelected] = useState<MatchingResultKey>("model");
  const shown: MatchingResult = solution.results.find((r) => r.key === selected) ?? solution.results[0];
  const pairs = new Map<string, MatchedPair>(shown.pairs.map((p) => [pairKey(p.buyer_id, p.supplier_id), p]));
  const refused = new Set(solution.refused_pairs.map((p) => pairKey(p.buyer_id, p.supplier_id)));
  const blocking = new Set(shown.blocking_pairs.map((p) => pairKey(p.buyer_id, p.supplier_id)));
  const partnersOf = (side: "buyer_id" | "supplier_id", id: string) => shown.pairs.filter((p) => p[side] === id);

  const model = solution.results.find((r) => r.key === "model");
  const free = solution.results.find((r) => r.key === "no_stability");
  const stabilityCost = model && free && free.objective > 0 ? (100 * (free.objective - model.objective)) / free.objective : null;
  const unmatched = solution.suppliers.filter((s) => s.places > 0 && partnersOf("supplier_id", s.id).length === 0);

  return (
    <>
      {solution.model_error && (
        <div className="flex items-start gap-2 p-3 text-xs text-amber-900 bg-amber-50 border border-amber-300 rounded-xl dark:bg-amber-950/40 dark:text-amber-200 dark:border-amber-800">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>The stable 0–1 model did not finish, so its result is not shown. {solution.model_error}</span>
        </div>
      )}
      {solution.no_stability_error && (
        <div className="flex items-start gap-2 p-3 text-xs text-amber-900 bg-amber-50 border border-amber-300 rounded-xl dark:bg-amber-950/40 dark:text-amber-200 dark:border-amber-800">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>The 0–1 model without the stability rule did not finish, so the stability cost is not shown. {solution.no_stability_error}</span>
        </div>
      )}

      <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
        <table className="w-full text-xs">
          <thead className={tableHeadClass}>
            <tr>
              <th className="p-2.5 text-left font-bold">Matching (click one to see its pairs)</th>
              <th className="p-2.5 text-right font-bold">Pairs</th>
              <th className="p-2.5 text-right font-bold">Buyers&apos; total</th>
              <th className="p-2.5 text-right font-bold">Suppliers&apos; total</th>
              <th className="p-2.5 text-right font-bold">Z</th>
              <th className="p-2.5 text-right font-bold">Pairs that would leave</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-200">
            {solution.results.map((result) => (
              <tr
                key={result.key}
                onClick={() => setSelected(result.key)}
                className={`cursor-pointer ${
                  result.key === shown.key ? "bg-emerald-50 dark:bg-emerald-950/40" : "hover:bg-slate-50 dark:hover:bg-slate-800/40"
                }`}
              >
                <td className="p-2.5">
                  <button type="button" aria-pressed={result.key === shown.key} className="font-semibold text-left">
                    {result.key === shown.key ? "● " : "○ "}
                    {RESULT_NAMES[result.key]}
                  </button>
                </td>
                <td className="p-2.5 text-right font-mono">{result.pairs.length}</td>
                <td className="p-2.5 text-right font-mono">{result.buyer_total.toFixed(3)}</td>
                <td className="p-2.5 text-right font-mono">{result.supplier_total.toFixed(3)}</td>
                <td className="p-2.5 text-right font-mono font-bold">{result.objective.toFixed(3)}</td>
                <td
                  className={`p-2.5 text-right font-mono font-bold ${
                    result.blocking_pairs.length > 0 ? "text-rose-600 dark:text-rose-400" : "text-emerald-700 dark:text-emerald-400"
                  }`}
                >
                  {result.blocking_pairs.length === 0 ? "0 (stable)" : result.blocking_pairs.length}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
        <Info className="w-4 h-4 shrink-0 text-brand-600 dark:text-brand-400" />
        <p>
          {solution.only_one_stable
            ? "This market has only one stable matching: Gale–Shapley gives the same pairs whichever side proposes."
            : "This market has more than one stable matching: each side does best when it is the one that proposes."}
          {stabilityCost !== null && ` The stability rule costs ${stabilityCost.toFixed(1)}% of the highest possible Z.`}
        </p>
      </div>

      <div className="space-y-2">
        <h4 className="text-xs font-bold text-slate-700 dark:text-slate-200">Pairs of: {RESULT_NAMES[shown.key]}</h4>
        <div className="border border-slate-200 rounded-xl overflow-auto max-h-[32rem] dark:border-slate-800">
          <table className="w-full text-xs text-center">
            <thead className={`${tableHeadClass} sticky top-0 z-10 bg-slate-100 dark:bg-slate-800`}>
              <tr>
                <th className="sticky left-0 p-2 text-left font-bold bg-slate-100 dark:bg-slate-800">Buyer</th>
                {solution.suppliers.map((s) => (
                  <th key={s.id} title={s.id} className="px-0.5 py-2 font-mono text-[11px] font-semibold whitespace-nowrap">
                    {s.id.replace("SUP-", "S-").replace(/-0+(?=\d)/, "-")}
                  </th>
                ))}
                <th className="p-2 font-bold whitespace-nowrap">Places used</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {solution.buyers.map((b) => (
                <tr key={b.id}>
                  <th className="sticky left-0 p-2 text-left font-mono font-semibold whitespace-nowrap bg-white text-slate-800 dark:bg-slate-900 dark:text-slate-200">{b.id}</th>
                  {solution.suppliers.map((s) => {
                    const key = pairKey(b.id, s.id);
                    const pair = pairs.get(key);
                    const [text, title, style] = pair
                      ? ["✓", `${b.id} and ${s.id} are matched`, "bg-emerald-600 text-white font-bold"]
                      : refused.has(key)
                      ? ["T", `${b.id} and ${s.id}: Terminated, cannot be matched`, "bg-slate-200 text-slate-500 dark:bg-slate-700 dark:text-slate-300"]
                      : blocking.has(key)
                      ? ["!", `${b.id} and ${s.id} would both leave a partner for each other`, "bg-rose-100 text-rose-700 font-bold dark:bg-rose-950 dark:text-rose-300"]
                      : ["·", `${b.id} and ${s.id} are not matched`, "text-slate-300 dark:text-slate-600"];
                    return (
                      <td key={s.id} className="px-0.5 py-1">
                        <span title={title} className={`inline-flex items-center justify-center w-6 h-6 rounded-md ${style}`}>
                          {text}
                        </span>
                      </td>
                    );
                  })}
                  <td className="p-2 font-mono text-slate-700 dark:text-slate-200 whitespace-nowrap">
                    {partnersOf("buyer_id", b.id).length} / {b.places}
                  </td>
                </tr>
              ))}
              <tr className="bg-slate-50 dark:bg-slate-800/40">
                <th className="sticky left-0 p-2 text-left font-bold whitespace-nowrap bg-slate-50 text-slate-700 dark:bg-slate-800 dark:text-slate-300">Places used</th>
                {solution.suppliers.map((s) => (
                  <td key={s.id} className="px-0.5 py-2 font-mono text-[11px] whitespace-nowrap text-slate-700 dark:text-slate-200">
                    {partnersOf("supplier_id", s.id).length}/{s.places}
                  </td>
                ))}
                <td />
              </tr>
            </tbody>
          </table>
        </div>
        <p className="text-[11px] text-slate-500 dark:text-slate-400">
          ✓ matched · T Terminated relationship, refused
          {blocking.size > 0 && " · ! a pair that would rather leave its partners and work together"}
        </p>
      </div>

      <div className="space-y-2">
        <h4 className="text-xs font-bold text-slate-700 dark:text-slate-200">Who got whom, and how high each side ranked the other</h4>
        <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
          <table className="w-full text-xs">
            <thead className={tableHeadClass}>
              <tr>
                <th className="p-2 text-left font-bold">Buyer</th>
                <th className="p-2 text-left font-bold">Suppliers, from the buyer&apos;s most to least preferred</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-200">
              {solution.buyers.map((b) => (
                <tr key={b.id}>
                  <td className="p-2 font-mono font-semibold whitespace-nowrap align-top">{b.id}</td>
                  <td className="p-2">
                    <div className="flex flex-wrap gap-2">
                      {partnersOf("buyer_id", b.id)
                        .sort((x, y) => x.buyer_choice - y.buyer_choice)
                        .map((p) => (
                          <span key={p.supplier_id} className="px-2.5 py-1.5 border border-slate-200 rounded-lg dark:border-slate-700">
                            <strong className="font-mono">{p.supplier_id}</strong>
                            <span className="block text-[11px] text-slate-500 dark:text-slate-400">
                              buyer&apos;s {ordinal(p.buyer_choice)} choice, supplier&apos;s {ordinal(p.supplier_choice)}
                            </span>
                          </span>
                        ))}
                      {partnersOf("buyer_id", b.id).length === 0 && <span className="text-slate-500">No supplier</span>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-slate-600 dark:text-slate-300">
          Suppliers without a buyer: {unmatched.length > 0 ? unmatched.map((s) => s.id).join(", ") : "none"}.
        </p>
      </div>
    </>
  );
};
