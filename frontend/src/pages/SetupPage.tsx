import React, { useState } from "react";
import {
  Plus,
  Trash2,
  Download,
  Upload,
  ArrowUpDown,
  Sparkles,
  Search,
  Check,
  AlertCircle,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";

export const SetupPage: React.FC = () => {
  const {
    criteria,
    alternatives,
    addCriterion,
    removeCriterion,
    updateCriterionType,
    addAlternative,
    removeAlternative,
    updateScore,
    loadDemoData,
  } = useMCDM();

  const [newCritName, setNewCritName] = useState("");
  const [newCritType, setNewCritType] = useState<"benefit" | "cost">("benefit");
  const [newAltId, setNewAltId] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [importError, setImportError] = useState<string | null>(null);

  const handleAddCriterion = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCritName.trim()) return;
    addCriterion({ name: newCritName.trim(), type: newCritType });
    setNewCritName("");
  };

  const handleAddAlternative = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newAltId.trim()) return;
    const defaultScores: Record<string, number> = {};
    criteria.forEach((c) => (defaultScores[c.name] = 5.0));
    addAlternative({ id: newAltId.trim(), scores: defaultScores });
    setNewAltId("");
  };

  // Export decision matrix to CSV
  const handleExportCSV = () => {
    if (alternatives.length === 0 || criteria.length === 0) return;
    const headers = ["Alternative_ID", ...criteria.map((c) => `${c.name} (${c.type})`)];
    const rows = alternatives.map((alt) => [
      alt.id,
      ...criteria.map((c) => alt.scores[c.name] ?? 0),
    ]);
    const csvContent =
      "data:text/csv;charset=utf-8," +
      [headers.join(","), ...rows.map((e) => e.join(","))].join("\n");
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", "mcdm_decision_matrix.csv");
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Import decision matrix from CSV
  const handleImportCSV = (e: React.ChangeEvent<HTMLInputElement>) => {
    setImportError(null);
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (evt) => {
      try {
        const text = evt.target?.result as string;
        const lines = text.split("\n").filter((l) => l.trim().length > 0);
        if (lines.length < 2) {
          throw new Error("CSV file must contain a header and at least one data row.");
        }
        const headerCols = lines[0].split(",").map((c) => c.trim());
        const importedCrits = headerCols.slice(1).map((col) => {
          const isCost = col.toLowerCase().includes("(cost)");
          const cleanName = col.replace(/\s*\((benefit|cost)\)/i, "").trim();
          return { name: cleanName, type: (isCost ? "cost" : "benefit") as "benefit" | "cost" };
        });

        const importedAlts = lines.slice(1).map((line) => {
          const parts = line.split(",").map((p) => p.trim());
          const altId = parts[0];
          const scores: Record<string, number> = {};
          importedCrits.forEach((c, idx) => {
            scores[c.name] = parseFloat(parts[idx + 1]) || 0;
          });
          return { id: altId, scores };
        });

        // Add to state
        importedCrits.forEach((c) => addCriterion(c));
        importedAlts.forEach((a) => addAlternative(a));
      } catch (err: any) {
        setImportError(err.message || "Failed to parse CSV file.");
      }
    };
    reader.readAsText(file);
  };

  const filteredAlternatives = alternatives.filter((a) =>
    a.id.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Top Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 bg-gradient-to-r from-brand-700 to-brand-900 rounded-2xl text-white shadow-lg">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Decision Matrix Configuration</h2>
          <p className="text-sm text-brand-200 mt-1">
            Specify your criteria attributes (benefit vs. cost) and enter evaluation scores across alternatives.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => loadDemoData("supplier")}
            className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold bg-white/10 hover:bg-white/20 rounded-lg backdrop-blur border border-white/20 transition-colors"
          >
            <Sparkles className="w-3.5 h-3.5 text-amber-300" />
            <span>Load 5-Supplier Demo</span>
          </button>
          <button
            onClick={handleExportCSV}
            className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold bg-white/10 hover:bg-white/20 rounded-lg backdrop-blur border border-white/20 transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export CSV</span>
          </button>
          <label className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold bg-white text-brand-900 hover:bg-brand-50 rounded-lg cursor-pointer transition-colors shadow-sm">
            <Upload className="w-3.5 h-3.5" />
            <span>Import CSV</span>
            <input type="file" accept=".csv" onChange={handleImportCSV} className="hidden" />
          </label>
        </div>
      </div>

      {importError && (
        <div className="flex items-center gap-2 p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <span>{importError}</span>
        </div>
      )}

      {/* Grid: Criteria Manager & Alternative Manager */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Criteria Manager */}
        <div className="lg:col-span-1 p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-5">
          <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Criteria Definitions</h3>
              <p className="text-xs text-slate-500">{criteria.length} criteria defined</p>
            </div>
          </div>

          {/* Add criterion form */}
          <form onSubmit={handleAddCriterion} className="space-y-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                Criterion Name
              </label>
              <input
                type="text"
                placeholder="e.g. Delivery Reliability"
                value={newCritName}
                onChange={(e) => setNewCritName(e.target.value)}
                className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
              />
            </div>
            <div className="flex items-center gap-2">
              <select
                value={newCritType}
                onChange={(e) => setNewCritType(e.target.value as "benefit" | "cost")}
                className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white font-medium"
              >
                <option value="benefit">Benefit (Higher is better)</option>
                <option value="cost">Cost (Lower is better)</option>
              </select>
              <button
                type="submit"
                className="flex items-center justify-center p-2 rounded-lg bg-brand-600 text-white hover:bg-brand-700 transition-colors shadow-sm"
              >
                <Plus className="w-5 h-5" />
              </button>
            </div>
          </form>

          {/* Criteria list */}
          <div className="space-y-2 max-h-[360px] overflow-y-auto pr-1">
            {criteria.map((c) => (
              <div
                key={c.name}
                className="flex items-center justify-between p-2.5 rounded-xl border border-slate-200 bg-slate-50/70 hover:bg-slate-100/70 transition-all dark:bg-slate-800/40 dark:border-slate-800"
              >
                <div className="flex-1 min-w-0 pr-2">
                  <p className="text-sm font-semibold text-slate-800 dark:text-slate-200 truncate">
                    {c.name}
                  </p>
                  <div className="flex items-center gap-1.5 mt-1">
                    <button
                      type="button"
                      onClick={() => updateCriterionType(c.name, c.type === "benefit" ? "cost" : "benefit")}
                      className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase tracking-wider transition-colors ${
                        c.type === "benefit"
                          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                          : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                      }`}
                    >
                      {c.type}
                    </button>
                  </div>
                </div>
                <button
                  onClick={() => removeCriterion(c.name)}
                  className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors dark:hover:bg-rose-950/40"
                  aria-label="Remove criterion"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Right: Decision Matrix Editor */}
        <div className="lg:col-span-2 p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Decision Matrix ($X$)</h3>
              <p className="text-xs text-slate-500">{alternatives.length} alternatives evaluated</p>
            </div>

            {/* Add alternative inline */}
            <form onSubmit={handleAddAlternative} className="flex items-center gap-2">
              <input
                type="text"
                placeholder="New Alternative ID..."
                value={newAltId}
                onChange={(e) => setNewAltId(e.target.value)}
                className="px-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
              />
              <button
                type="submit"
                className="flex items-center gap-1 px-3 py-1.5 text-xs font-semibold bg-brand-600 text-white rounded-lg hover:bg-brand-700 transition-colors shadow-sm"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>Add</span>
              </button>
            </form>
          </div>

          {/* Search bar */}
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search alternatives by name or ID..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
            />
          </div>

          {/* Matrix table */}
          <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
                  <th className="p-3 font-bold text-slate-700 dark:text-slate-300 min-w-[150px]">
                    Alternative ID
                  </th>
                  {criteria.map((c) => (
                    <th key={c.name} className="p-3 font-semibold text-slate-700 dark:text-slate-300 min-w-[120px]">
                      <div>{c.name}</div>
                      <span
                        className={`text-[9px] font-bold uppercase px-1.5 py-0.2 rounded inline-block mt-0.5 ${
                          c.type === "benefit"
                            ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-400"
                            : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-400"
                        }`}
                      >
                        {c.type}
                      </span>
                    </th>
                  ))}
                  <th className="p-3 text-center w-12">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {filteredAlternatives.length === 0 ? (
                  <tr>
                    <td colSpan={criteria.length + 2} className="p-8 text-center text-slate-400">
                      No alternatives found. Click "Add" or load demo data.
                    </td>
                  </tr>
                ) : (
                  filteredAlternatives.map((alt) => (
                    <tr
                      key={alt.id}
                      className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40 transition-colors"
                    >
                      <td className="p-3 font-semibold text-slate-800 dark:text-slate-200">
                        {alt.id}
                      </td>
                      {criteria.map((c) => {
                        const val = alt.scores[c.name] ?? 0;
                        const displayVal = Array.isArray(val) ? val.join(", ") : val;
                        return (
                          <td key={c.name} className="p-2">
                            <input
                              type="number"
                              step="any"
                              value={displayVal}
                              onChange={(e) =>
                                updateScore(alt.id, c.name, parseFloat(e.target.value) || 0)
                              }
                              className="w-24 px-2 py-1 text-xs font-mono bg-white border border-slate-200 rounded focus:outline-none focus:ring-1 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
                            />
                          </td>
                        );
                      })}
                      <td className="p-2 text-center">
                        <button
                          onClick={() => removeAlternative(alt.id)}
                          className="p-1 text-slate-400 hover:text-rose-600 rounded transition-colors"
                          aria-label="Remove alternative"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
