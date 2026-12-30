import React, { useState } from "react";
import { CheckCircle2 } from "lucide-react";
import { MatchingScoresResponse, RankingMethod } from "../../types/api";
import { METHODS, METHOD_NAMES, inputClass, pairKey, tableHeadClass } from "./shared";

const METHOD_NOTES: Record<RankingMethod, string> = {
  TOPSIS: "Raw scores. The best partner is closest to the ideal one and farthest from the worst one.",
  VIKOR: "Raw scores. A compromise between the overall result and the single worst weakness.",
  FUZZY_TOPSIS: "The company's own experts' ratings in words (Low, High, …) instead of raw scores.",
};

interface MethodPanelProps {
  market: MatchingScoresResponse;
  chosen: RankingMethod | null;
  onChoose: (method: RankingMethod) => void;
  refused: Set<string>;
}

const mean = (values: number[]) => values.reduce((sum, v) => sum + v, 0) / values.length;
const correlation = (value: number | null) => (value === null ? "-" : value.toFixed(2));

/** The three rankings side by side, how much they agree, and the choice of the one that is used for matching. */
export const MethodPanel: React.FC<MethodPanelProps> = ({ market, chosen, onChoose, refused }) => {
  const [company, setCompany] = useState<string>("");
  const buyers = market.buyers.map((c) => c.id);
  const suppliers = market.suppliers.map((c) => c.id);
  // Another year or industry can leave the shown company out
  const shown = buyers.includes(company) || suppliers.includes(company) ? company : buyers[0];
  const isBuyer = buyers.includes(shown);
  const partners = isBuyer ? suppliers : buyers;

  const scoresOf = (method: RankingMethod): number[] => {
    const { u, v } = market.scores[method];
    return isBuyer ? u[buyers.indexOf(shown)] : v.map((row) => row[suppliers.indexOf(shown)]);
  };
  // Equal scores go to the company listed first, as in the matching
  const ranksOf = (scores: number[]): number[] =>
    scores.map((score, i) => 1 + scores.filter((other, j) => other > score || (other === score && j < i)).length);

  const columns = METHODS.map((method) => {
    const scores = scoresOf(method);
    return { method, scores, ranks: ranksOf(scores) };
  });
  const sortBy = columns.find((c) => c.method === (chosen ?? "TOPSIS"))!;
  const order = partners.map((_, i) => i).sort((a, b) => sortBy.ranks[a] - sortBy.ranks[b]);

  const agreementOf = (method: RankingMethod, side: "buyers" | "suppliers") => {
    const values = market.agreement
      .filter((row) => row.method_1 === method || row.method_2 === method)
      .map((row) => row[side])
      .filter((value): value is number => value !== null);
    return values.length > 0 ? mean(values) : null;
  };

  return (
    <>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3" role="radiogroup" aria-label="Ranking method used for matching">
        {METHODS.map((method) => {
          const isChosen = chosen === method;
          return (
            <button
              key={method}
              type="button"
              role="radio"
              aria-checked={isChosen}
              onClick={() => onChoose(method)}
              className={`p-4 text-left rounded-xl border-2 transition-colors space-y-2 ${
                isChosen
                  ? "border-emerald-500 bg-emerald-50/70 dark:bg-emerald-950/30"
                  : "border-slate-200 hover:border-brand-300 dark:border-slate-700 dark:hover:border-brand-500"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-bold text-slate-900 dark:text-white">{METHOD_NAMES[method]}</span>
                {isChosen ? (
                  <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-700 dark:text-emerald-300">
                    <CheckCircle2 className="w-4 h-4" /> Used for matching
                  </span>
                ) : (
                  <span className="text-xs font-semibold text-brand-600 dark:text-brand-300">Use this method</span>
                )}
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">{METHOD_NOTES[method]}</p>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                Agreement with the other two:{" "}
                <strong className="font-mono">{correlation(agreementOf(method, "buyers"))}</strong> for buyers,{" "}
                <strong className="font-mono">{correlation(agreementOf(method, "suppliers"))}</strong> for suppliers
              </p>
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-5 gap-5">
        <div className="xl:col-span-2 space-y-2">
          <h4 className="text-xs font-bold text-slate-700 dark:text-slate-200">How alike the methods order the partners</h4>
          <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
            <table className="w-full text-xs">
              <thead className={tableHeadClass}>
                <tr>
                  <th className="p-2 text-left font-bold">Methods</th>
                  <th className="p-2 text-right font-bold">Buyers&apos; lists</th>
                  <th className="p-2 text-right font-bold">Suppliers&apos; lists</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-200">
                {market.agreement.map((row) => (
                  <tr key={`${row.method_1}-${row.method_2}`}>
                    <td className="p-2">
                      {METHOD_NAMES[row.method_1]} and {METHOD_NAMES[row.method_2]}
                    </td>
                    <td className="p-2 text-right font-mono">{correlation(row.buyers)}</td>
                    <td className="p-2 text-right font-mono">{correlation(row.suppliers)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            Spearman correlation, averaged over the companies. 1 means the same order, 0 means unrelated orders, below 0
            means opposite ones.
          </p>
        </div>

        <div className="xl:col-span-3 space-y-2">
          <label className="flex flex-wrap items-center gap-2 text-xs font-bold text-slate-700 dark:text-slate-200">
            <span>Ranking made by</span>
            <select value={shown} onChange={(e) => setCompany(e.target.value)} className={inputClass}>
              <optgroup label="Buyers">
                {buyers.map((id) => (
                  <option key={id}>{id}</option>
                ))}
              </optgroup>
              <optgroup label="Suppliers">
                {suppliers.map((id) => (
                  <option key={id}>{id}</option>
                ))}
              </optgroup>
            </select>
            <span className="font-normal text-slate-500 dark:text-slate-400">
              with its own experts&apos; weights, all scored years together
            </span>
          </label>
          <div className="border border-slate-200 rounded-xl overflow-auto max-h-[26rem] dark:border-slate-800">
            <table className="w-full text-xs">
              <thead className={`sticky top-0 ${tableHeadClass} bg-slate-100 dark:bg-slate-800`}>
                <tr>
                  <th className="p-2 text-left font-bold">{isBuyer ? "Supplier" : "Buyer"}</th>
                  {columns.map(({ method }) => (
                    <th key={method} className="p-2 text-right font-bold whitespace-nowrap">
                      {METHOD_NAMES[method]}
                      {method === chosen ? " ✓" : ""}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-200">
                {order.map((i) => {
                  const ended = refused.has(isBuyer ? pairKey(shown, partners[i]) : pairKey(partners[i], shown));
                  return (
                    <tr key={partners[i]} className={ended ? "text-slate-400 dark:text-slate-500" : ""}>
                      <td className="p-2 font-mono whitespace-nowrap">
                        {partners[i]}
                        {ended && <span className="ml-2 font-sans italic">Terminated</span>}
                      </td>
                      {columns.map(({ method, scores, ranks }) => (
                        <td key={method} className="p-2 text-right font-mono whitespace-nowrap">
                          <strong>#{ranks[i]}</strong> <span className="text-slate-500 dark:text-slate-400">{scores[i].toFixed(3)}</span>
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </>
  );
};
