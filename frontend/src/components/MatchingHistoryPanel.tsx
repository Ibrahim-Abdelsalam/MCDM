import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, Download, History } from "lucide-react";
import { api } from "../lib/api";
import { cn } from "../lib/utils";
import { CapacitySetting, MatchingHistory } from "../types/gurobiMatching";

const formatCap = (v: CapacitySetting): string => {
  if (v == null) return "2";
  if (typeof v === "number") return String(v);
  const vals = Object.values(v);
  if (vals.length === 0) return "2";
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  return min === max ? String(min) : `custom (${min}–${max})`;
};

interface MatchingHistoryPanelProps {
  history: MatchingHistory | undefined;
  loadError: string | null;
  selectedId: string | null;
  onSelect: (id: string) => void;
}

type Filter = "all" | "solved" | "failed";

export const MatchingHistoryPanel: React.FC<MatchingHistoryPanelProps> = ({ history, loadError, selectedId, onSelect }) => {
  const [filter, setFilter] = useState<Filter>("all");
  const runs = history?.runs ?? [];
  const count = (f: Filter) => (f === "all" ? runs.length : runs.filter((r) => r.status === f).length);
  const shown = filter === "all" ? runs : runs.filter((r) => r.status === filter);

  return (
    <aside
      aria-label="Matching history"
      className="w-full xl:w-80 shrink-0 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 xl:sticky xl:top-4 flex flex-col max-h-[calc(100vh-6rem)]"
    >
      <div className="p-4 border-b border-slate-100 dark:border-slate-800 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
            <History className="w-4 h-4" /> Matching history
          </h3>
          {runs.length > 0 && (
            <a
              href={api.matchingHistoryExportUrl}
              download
              className="flex items-center gap-1 text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline"
            >
              <Download className="w-3.5 h-3.5" /> Download all
            </a>
          )}
        </div>
        <div className="flex rounded-lg p-0.5 bg-slate-100 dark:bg-slate-800">
          {(["all", "solved", "failed"] as Filter[]).map((f) => (
            <button
              key={f}
              type="button"
              aria-pressed={filter === f}
              onClick={() => setFilter(f)}
              className={cn(
                "flex-1 py-1.5 rounded-md text-xs font-semibold capitalize",
                filter === f
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                  : "text-slate-600 dark:text-slate-400"
              )}
            >
              {f} ({count(f)})
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-y-auto p-2 space-y-1">
        {loadError && <p className="p-3 text-sm text-red-700 dark:text-red-400">The history could not be loaded: {loadError}</p>}
        {!loadError && history && shown.length === 0 && (
          <p className="p-3 text-sm text-slate-500 dark:text-slate-400">
            {runs.length === 0 ? "No matchings yet. Each run is saved here, including runs that fail." : `No ${filter} matchings.`}
          </p>
        )}
        {shown.map((run) => (
          <button
            key={run.id}
            type="button"
            aria-current={selectedId === run.id}
            onClick={() => onSelect(run.id)}
            className={cn(
              "w-full text-left p-3 rounded-xl border",
              selectedId === run.id
                ? "border-brand-500 bg-slate-50 dark:bg-slate-800"
                : "border-transparent hover:bg-slate-50 dark:hover:bg-slate-800/60"
            )}
          >
            <div className="flex items-center justify-between gap-2 text-sm font-semibold text-slate-900 dark:text-white">
              <span className="flex items-center gap-1.5">
                {run.status === "solved" ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                ) : (
                  <AlertTriangle className="w-4 h-4 text-red-600" />
                )}
                {run.status === "solved" ? `${run.matched_pairs} pairs, Z = ${run.Z?.toFixed(2)}` : "Failed"}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
              {run.request.industry ?? "All industries"}, {run.request.year} · ω {run.request.omega} · capacity{" "}
              {formatCap(run.request.q_b)}/{formatCap(run.request.q_s)}
            </p>
            {run.error_message && <p className="mt-1 text-xs text-red-700 dark:text-red-400 line-clamp-2">{run.error_message}</p>}
            {run.note && <p className="mt-1 text-xs italic text-slate-600 dark:text-slate-400 line-clamp-2">{run.note}</p>}
            <p className="mt-1 text-xs text-slate-500">{new Date(run.created_at).toLocaleString()}</p>
          </button>
        ))}
        {history && history.unreadable_files.length > 0 && (
          <p className="p-3 text-xs text-amber-700 dark:text-amber-400">
            Could not read {history.unreadable_files.length} stored file(s): {history.unreadable_files.join(", ")}
          </p>
        )}
      </div>
    </aside>
  );
};
