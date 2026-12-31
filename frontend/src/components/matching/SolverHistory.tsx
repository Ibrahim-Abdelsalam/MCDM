import React from "react";
import { RefreshCw } from "lucide-react";
import { MatchingHistoryEntry, MatchingHistoryStatus } from "../../types/api";
import { METHOD_NAMES, RESULT_NAMES, SOLVER_NAMES, quietButtonClass, tableHeadClass } from "./shared";

const STATUS_LABELS: Record<MatchingHistoryStatus, string> = {
  solved: "Solved",
  partial: "Partial",
  unsolved: "Unsolved",
};

const STATUS_STYLES: Record<MatchingHistoryStatus, string> = {
  solved: "text-emerald-700 bg-emerald-50 border-emerald-200 dark:text-emerald-300 dark:bg-emerald-950/40 dark:border-emerald-900",
  partial: "text-amber-800 bg-amber-50 border-amber-200 dark:text-amber-200 dark:bg-amber-950/40 dark:border-amber-900",
  unsolved: "text-rose-700 bg-rose-50 border-rose-200 dark:text-rose-300 dark:bg-rose-950/40 dark:border-rose-900",
};

const formatTime = (value: string): string => {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
};

interface SolverHistoryProps {
  entries: MatchingHistoryEntry[];
  loading: boolean;
  error: string | null;
  onRefresh: () => void;
}

/** Every stored matching solve from app/data/matching_history.jsonl, newest first. */
export const SolverHistory: React.FC<SolverHistoryProps> = ({ entries, loading, error, onRefresh }) => (
  <>
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p className="text-xs text-slate-500 dark:text-slate-400">
        Stored in <code className="font-mono">app/data/matching_history.jsonl</code>; includes solved, partial and
        unsolved cases with their Gale–Shapley and 0–1 model answers.
      </p>
      <button type="button" onClick={onRefresh} disabled={loading} className={quietButtonClass}>
        <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
      </button>
    </div>

    {error && (
      <div className="p-3 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
        {error}
      </div>
    )}
    {!error && entries.length === 0 && !loading && (
      <p className="p-4 text-sm text-center text-slate-600 border border-dashed border-slate-300 rounded-xl dark:text-slate-300 dark:border-slate-700">
        No matching solves recorded yet. Choose a ranking method on the Matching page to record the first one.
      </p>
    )}

    <div className="space-y-3">
      {entries.map((entry) => {
        const { request, response, metadata } = entry;
        const details = {
          id: entry.id,
          timestamp: entry.timestamp,
          status: entry.status,
          duration_ms: entry.duration_ms,
          request,
          metadata,
          errors: entry.errors,
          pairs: Object.fromEntries(
            response.results.map((result) => [
              result.key,
              result.pairs.map((pair) => `${pair.buyer_id} <-> ${pair.supplier_id}`),
            ])
          ),
        };
        return (
          <article
            key={entry.id}
            className="p-3 space-y-3 border border-slate-200 rounded-xl dark:border-slate-800"
          >
            <header className="flex flex-wrap items-center gap-2 text-xs">
              <span
                className={`px-2 py-0.5 font-bold border rounded-md ${STATUS_STYLES[entry.status]}`}
              >
                {STATUS_LABELS[entry.status]}
              </span>
              <span className="font-semibold text-slate-800 dark:text-slate-100">
                {METHOD_NAMES[request.method]} · {request.year} · {response.industry}
              </span>
              <span className="px-2 py-0.5 font-semibold text-slate-600 bg-slate-100 border border-slate-200 rounded-md dark:text-slate-300 dark:bg-slate-800 dark:border-slate-700">
                {SOLVER_NAMES[request.solver ?? response.solver ?? "highs"]}
              </span>
              <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                {formatTime(entry.timestamp)} · {entry.duration_ms.toFixed(0)} ms
              </span>
            </header>

            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Buyers {request.buyer_places} places · Suppliers {request.supplier_places} places · ω {request.omega} ·{" "}
              {(request.judgment_edits ?? []).length} judgment edit(s) · {response.acceptable_pairs} of{" "}
              {response.total_pairs} pairs acceptable
            </p>

            {(entry.errors.model || entry.errors.no_stability) && (
              <div className="p-2 text-xs text-amber-900 bg-amber-50 border border-amber-300 rounded-lg dark:bg-amber-950/40 dark:text-amber-200 dark:border-amber-800">
                {entry.errors.model && <p>Stable 0–1 model: {entry.errors.model}</p>}
                {entry.errors.no_stability && <p>0–1 model without the stability rule: {entry.errors.no_stability}</p>}
              </div>
            )}

            <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
              <table className="w-full text-xs">
                <thead className={tableHeadClass}>
                  <tr>
                    <th className="p-2 text-left font-bold">Matching</th>
                    <th className="p-2 text-right font-bold">Pairs</th>
                    <th className="p-2 text-right font-bold">Z</th>
                    <th className="p-2 text-right font-bold">Blocking pairs</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-200">
                  {response.results.map((result) => (
                    <tr key={result.key}>
                      <td className="p-2">{RESULT_NAMES[result.key]}</td>
                      <td className="p-2 text-right font-mono">{result.pairs.length}</td>
                      <td className="p-2 text-right font-mono">{result.objective.toFixed(3)}</td>
                      <td className="p-2 text-right font-mono">
                        {result.blocking_pairs.length === 0 ? "0 (stable)" : result.blocking_pairs.length}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <details className="text-xs">
              <summary className="font-semibold cursor-pointer text-slate-600 dark:text-slate-300">
                Request, metadata and matched pairs
              </summary>
              <pre className="mt-2 p-3 overflow-auto max-h-80 text-[11px] bg-slate-50 border border-slate-200 rounded-lg dark:bg-slate-950 dark:border-slate-800 dark:text-slate-200">
                {JSON.stringify(details, null, 2)}
              </pre>
            </details>
          </article>
        );
      })}
    </div>
  </>
);
