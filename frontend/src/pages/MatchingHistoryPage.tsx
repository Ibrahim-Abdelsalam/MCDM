import React, { useEffect, useState } from "react";
import { api } from "../lib/api";
import { MatchingHistoryEntry } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { SolverHistory } from "../components/matching/SolverHistory";

export const MatchingHistoryPage: React.FC = () => {
  const [entries, setEntries] = useState<MatchingHistoryEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const loadHistory = () => {
    setLoading(true);
    api
      .getMatchingHistory(100)
      .then((rows) => {
        setEntries(rows);
        setError(null);
      })
      .catch((err) => setError(err.message || "Could not load the solver history."))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadHistory();
  }, []);

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <PageHeader
        title="Matching Solver History"
        description="Every stored matching solve, newest first: the 0–1 model, both Gale–Shapley directions, errors, request, and metadata."
      />

      <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800">
        <SolverHistory entries={entries} loading={loading} error={error} onRefresh={loadHistory} />
      </div>
    </div>
  );
};
