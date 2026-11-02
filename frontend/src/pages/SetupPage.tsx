import React, { useState } from "react";
import {
  Download,
  Upload,
  Plus,
  Trash2,
  Sparkles,
  Search,
  AlertCircle,
  Building2,
  BookmarkCheck,
  Wand2,
  Save,
  Check,
  Edit2,
  X,
  Dices,
  RotateCcw,
  Hash,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { WeightSchemeRecord } from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { MathSym } from "../components/MathSym";

export const SetupPage: React.FC = () => {
  const {
    role,
    criteria,
    alternatives,
    addCriterion,
    removeCriterion,
    updateCriterion,
    updateCriterionType,
    addAlternative,
    removeAlternative,
    updateScore,
    loadDemoData,
    savedCompanies,
    loadCompaniesIntoMatrix,
    generateSyntheticAndLoad,
    saveCurrentCompany,
    deleteCompanyRecord,
    savedSchemes,
    applyWeightScheme,
    saveCurrentScheme,
    deleteSchemeRecord,
    activeSeed,
  } = useMCDM();

  const [newCritName, setNewCritName] = useState("");
  const [newCritType, setNewCritType] = useState<"benefit" | "cost">("benefit");
  const [editingCrit, setEditingCrit] = useState<string | null>(null);
  const [editCritName, setEditCritName] = useState("");
  const [newAltId, setNewAltId] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [importError, setImportError] = useState<string | null>(null);

  // Modal / Drawer states
  const [showCompanyModal, setShowCompanyModal] = useState(false);
  const [showSchemeModal, setShowSchemeModal] = useState(false);
  const [newSchemeName, setNewSchemeName] = useState("");
  const [genCount, setGenCount] = useState(5);
  const [genSeed, setGenSeed] = useState<number>(42);
  const [genPersist, setGenPersist] = useState<boolean>(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [genNotification, setGenNotification] = useState<string | null>(null);
  const [savedSuccessMsg, setSavedSuccessMsg] = useState<string | null>(null);

  const isSupplier = role === "supplier";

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

  const handleRollRandomSeed = () => {
    const randomSeed = Math.floor(Math.random() * 900000) + 1000;
    setGenSeed(randomSeed);
  };

  const handleGenerateSynthetic = async () => {
    setIsGenerating(true);
    setGenNotification(null);
    try {
      await generateSyntheticAndLoad(genCount, genSeed, genPersist);
      setGenNotification(
        `Generated ${genCount} ${isSupplier ? "suppliers" : "buyers"} with Seed #${genSeed} (Reproducible)`
      );
      setTimeout(() => setGenNotification(null), 6000);
    } catch (err: any) {
      console.error("Failed to generate synthetic entities:", err);
    } finally {
      setIsGenerating(false);
    }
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
    link.setAttribute("download", `mcdm_${role}_decision_matrix.csv`);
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
          throw new Error("File is empty or contains only a header. (Usable: 0 rows). Please provide data rows.");
        }
        const headerCols = lines[0].split(",").map((c) => c.trim()).filter((c) => c.length > 0);
        if (headerCols.length < 2) {
          throw new Error("File must contain an ID column and at least one criterion column.");
        }

        const importedCrits = headerCols.slice(1).map((col) => {
          const isCost = col.toLowerCase().includes("(cost)");
          const cleanName = col.replace(/\s*\((benefit|cost)\)/i, "").trim();
          return { name: cleanName, type: (isCost ? "cost" : "benefit") as "benefit" | "cost" };
        });

        let usableCount = 0;
        let unusableCount = 0;
        const validAlts: { id: string; scores: Record<string, number> }[] = [];

        lines.slice(1).forEach((line) => {
          const parts = line.split(",").map((p) => p.trim());
          const altId = parts[0];
          if (!altId || parts.length < headerCols.length) {
            unusableCount++;
            return;
          }
          const scores: Record<string, number> = {};
          let hasInvalidScore = false;
          importedCrits.forEach((c, idx) => {
            const rawVal = parts[idx + 1];
            const parsed = parseFloat(rawVal);
            if (rawVal === "" || rawVal === undefined || isNaN(parsed)) {
              hasInvalidScore = true;
            } else {
              scores[c.name] = parsed;
            }
          });

          if (hasInvalidScore) {
            unusableCount++;
          } else {
            validAlts.push({ id: altId, scores });
            usableCount++;
          }
        });

        if (usableCount === 0) {
          throw new Error(`File has no usable rows. (0 usable rows, ${unusableCount} unusable rows with missing/empty data). Nothing was fabricated.`);
        }

        importedCrits.forEach((c) => addCriterion(c));
        validAlts.forEach((a) => addAlternative(a));

        if (unusableCount > 0) {
          setSavedSuccessMsg(`Imported ${usableCount} usable entities (${unusableCount} unusable rows with missing data were skipped).`);
        } else {
          setSavedSuccessMsg(`Successfully imported all ${usableCount} usable entities!`);
        }
        setTimeout(() => setSavedSuccessMsg(null), 5000);
      } catch (err: any) {
        setImportError(err.message || "Failed to parse CSV file.");
      }
    };
    reader.readAsText(file);
  };

  // Save current active alternatives to Company Repository
  const handleSaveAllToCompanies = async () => {
    try {
      for (const alt of alternatives) {
        const scores: Record<string, number> = {};
        for (const c of criteria) {
          const val = alt.scores[c.name];
          scores[c.name] = typeof val === "number" ? val : parseFloat(String(val)) || 5.0;
        }
        await saveCurrentCompany(alt.id, scores);
      }
      setSavedSuccessMsg(`Saved ${alternatives.length} companies to repository!`);
      setTimeout(() => setSavedSuccessMsg(null), 3000);
    } catch (err: any) {
      setImportError(err.message || "Failed to save companies.");
    }
  };

  const handleSaveScheme = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSchemeName.trim()) return;
    try {
      await saveCurrentScheme(newSchemeName.trim());
      setNewSchemeName("");
      setSavedSuccessMsg(`Scheme '${newSchemeName.trim()}' saved!`);
      setTimeout(() => setSavedSuccessMsg(null), 3000);
    } catch (err: any) {
      setImportError(err.message || "Failed to save scheme.");
    }
  };

  const handleApplyScheme = (scheme: WeightSchemeRecord) => {
    setImportError(null);
    const target = scheme.normalized_weights ?? scheme.weights;
    const missing = criteria.filter((c) => !(c.name in target)).map((c) => c.name);
    if (missing.length > 0) {
      setImportError(`Cannot apply profile '${scheme.scheme_name}': it has no weight for ${missing.join(", ")}.`);
      return;
    }

    applyWeightScheme(scheme);
    setSavedSuccessMsg(`Profile '${scheme.scheme_name}' applied. Rankings now use these weights.`);
    setTimeout(() => setSavedSuccessMsg(null), 5000);
  };

  const filteredAlternatives = alternatives.filter((a) =>
    a.id.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      {/* Top Banner */}
      <PageHeader
        title={`Decision Matrix Setup (${isSupplier ? "Suppliers Evaluation Pool" : "Buyers Evaluation Pool"})`}
        description={
          isSupplier
            ? "Neutral 3rd-party decision matrix evaluating industrial suppliers on Quality, Cost, Delivery, Technical Capability, and qualification gates."
            : "Neutral 3rd-party decision matrix evaluating enterprise buyers on Demand Stability, Creditworthiness, Payment Behavior, and qualification gates."
        }
        actions={
          <>
            <button
              onClick={() => loadDemoData(role)}
              className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold bg-white/10 hover:bg-white/20 rounded-lg backdrop-blur border border-white/20 transition-colors shadow-sm"
            >
              <Sparkles className="w-3.5 h-3.5 text-amber-300" />
              <span>Load 5-{isSupplier ? "Supplier" : "Buyer"} Demo</span>
            </button>
            <button
              onClick={handleExportCSV}
              className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold bg-white/10 hover:bg-white/20 rounded-lg backdrop-blur border border-white/20 transition-colors shadow-sm"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export CSV</span>
            </button>
            <label className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold bg-white text-slate-900 hover:bg-slate-100 rounded-lg cursor-pointer transition-colors shadow-sm">
              <Upload className="w-3.5 h-3.5 text-slate-700" />
              <span>Import CSV</span>
              <input type="file" accept=".csv" onChange={handleImportCSV} className="hidden" />
            </label>
          </>
        }
      />

      {/* Notification Banners */}
      {importError && (
        <div className="flex items-center gap-2 p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          <span>{importError}</span>
        </div>
      )}

      {savedSuccessMsg && (
        <div className="flex items-center gap-2 p-4 text-sm text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-xl dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-900">
          <Check className="w-4 h-4 flex-shrink-0 text-emerald-600" />
          <span>{savedSuccessMsg}</span>
        </div>
      )}

      {/* Managers Quick Bar: Companies Manager & Weight Schemes */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Companies Manager Card */}
        <div className="p-4 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 flex flex-col justify-between gap-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-xl bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                <Building2 className="w-4 h-4" />
              </div>
              <div>
                <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                  {isSupplier ? "Suppliers" : "Buyers"} Repository
                </h4>
                <p className="text-xs text-slate-500">
                  {savedCompanies.length} saved records stored in <code className="text-[11px] font-mono">data/{role}/companies</code>
                </p>
              </div>
            </div>
            <button
              onClick={() => setShowCompanyModal(true)}
              className="text-xs font-semibold px-2.5 py-1 text-brand-700 bg-brand-50 hover:bg-brand-100 dark:bg-slate-800 dark:text-brand-300 rounded-lg transition-colors border border-brand-200/50 dark:border-slate-700"
            >
              Manage ({savedCompanies.length})
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-slate-100 dark:border-slate-800">
            <button
              onClick={() => loadCompaniesIntoMatrix()}
              disabled={savedCompanies.length === 0}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-200 rounded-lg transition-colors disabled:opacity-40"
            >
              <BookmarkCheck className="w-3.5 h-3.5" />
              <span>Load Repo into Matrix</span>
            </button>
            <button
              onClick={handleSaveAllToCompanies}
              disabled={alternatives.length === 0}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-200 rounded-lg transition-colors disabled:opacity-40"
            >
              <Save className="w-3.5 h-3.5" />
              <span>Save Table to Repo</span>
            </button>
          </div>

          {/* Dedicated Reproducible Seed Generator Panel */}
          <div className="p-3 rounded-xl bg-slate-50/90 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/80 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-brand-600 dark:text-brand-400" />
                <span className="text-xs font-bold text-slate-800 dark:text-slate-200">
                  Synthetic Generator
                </span>
              </div>
              <label className="flex items-center gap-1.5 text-[11px] text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-300 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={genPersist}
                  onChange={(e) => setGenPersist(e.target.checked)}
                  className="rounded text-brand-600 focus:ring-brand-500 w-3.5 h-3.5"
                />
                <span>Persist to disk</span>
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {/* Count input */}
              <div className="flex items-center gap-1 bg-white dark:bg-slate-900 px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 shadow-sm">
                <span className="text-[11px] text-slate-400 font-medium">Count:</span>
                <input
                  type="number"
                  min={2}
                  max={500}
                  value={genCount}
                  onChange={(e) => {
                    const val = parseInt(e.target.value, 10);
                    setGenCount(isNaN(val) ? 2 : Math.max(2, Math.min(500, val)));
                  }}
                  className="w-12 text-xs font-mono font-semibold text-center bg-transparent text-slate-800 dark:text-white focus:outline-none"
                  title="Number of synthetic entities to generate (2-500)"
                />
              </div>

              {/* Seed input */}
              <div className="flex items-center gap-1 bg-white dark:bg-slate-900 px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 shadow-sm">
                <span className="text-[11px] text-slate-400 font-medium">Seed:</span>
                <input
                  type="number"
                  min={0}
                  value={genSeed}
                  onChange={(e) => {
                    const val = parseInt(e.target.value, 10);
                    setGenSeed(isNaN(val) ? 0 : Math.max(0, val));
                  }}
                  className="w-16 text-xs font-mono font-semibold text-center bg-transparent text-slate-800 dark:text-white focus:outline-none"
                  title="Random seed ensuring 100% mathematical reproducibility"
                />
              </div>

              {/* Roll Random Seed */}
              <button
                type="button"
                onClick={handleRollRandomSeed}
                title="Roll a new random seed"
                className="p-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 transition-colors shadow-sm"
              >
                <Dices className="w-3.5 h-3.5" />
              </button>

              {/* Reset to 42 */}
              <button
                type="button"
                onClick={() => setGenSeed(42)}
                title="Reset to benchmark seed (42)"
                className="p-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 transition-colors shadow-sm"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>

              {/* Generate button */}
              <button
                type="button"
                onClick={handleGenerateSynthetic}
                disabled={isGenerating}
                className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-brand-600 text-white hover:bg-brand-700 rounded-lg transition-colors shadow-sm disabled:opacity-50 ml-auto"
                title={`Generate ${genCount} reproducible entities with Seed #${genSeed}`}
              >
                <Wand2 className="w-3.5 h-3.5" />
                <span>{isGenerating ? "Generating..." : `Generate ${genCount}`}</span>
              </button>
            </div>

            {/* Seed info & notification banner */}
            {genNotification ? (
              <div className="flex items-center gap-1.5 text-[11px] text-emerald-700 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/50 px-2 py-1 rounded-md border border-emerald-200 dark:border-emerald-900">
                <Check className="w-3 h-3 shrink-0" />
                <span className="font-medium">{genNotification}</span>
              </div>
            ) : (
              <div className="flex items-center justify-between text-[10px] text-slate-400 dark:text-slate-500 pt-0.5">
                <span className="flex items-center gap-1">
                  <Hash className="w-3 h-3 text-slate-400" />
                  Deterministic: Seed #{genSeed} guarantees identical scores
                </span>
                <span>Default: 42</span>
              </div>
            )}
          </div>
        </div>

        {/* Weight Schemes Quick Card */}
        <div className="p-4 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 flex flex-col justify-between gap-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-xl bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                <BookmarkCheck className="w-4 h-4" />
              </div>
              <div>
                <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                  Weight Schemes Profiles
                </h4>
                <p className="text-xs text-slate-500">
                  {savedSchemes.length} saved profiles stored in <code className="text-[11px] font-mono">data/{role}/weights</code>
                </p>
              </div>
            </div>
            <button
              onClick={() => setShowSchemeModal(true)}
              className="text-xs font-semibold px-2.5 py-1 text-emerald-700 bg-emerald-50 hover:bg-emerald-100 dark:bg-slate-800 dark:text-emerald-300 rounded-lg transition-colors border border-emerald-200/50 dark:border-slate-700"
            >
              Schemes ({savedSchemes.length})
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-slate-100 dark:border-slate-800">
            <span className="text-xs text-slate-500 font-medium">Quick Apply:</span>
            {savedSchemes.slice(0, 3).map((sch) => (
              <button
                key={sch.scheme_name}
                onClick={() => handleApplyScheme(sch)}
                className="px-2.5 py-1 text-xs font-semibold rounded-lg bg-slate-100 hover:bg-emerald-50 hover:text-emerald-800 text-slate-700 border border-slate-200/70 transition-all dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700 dark:hover:bg-slate-700"
              >
                {sch.scheme_name}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Grid: Criteria Manager & Alternative Decision Matrix */}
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
            {criteria.map((c) => {
              const isEditing = editingCrit === c.name;
              return (
                <div
                  key={c.name}
                  className="flex items-center justify-between p-2.5 rounded-xl border border-slate-200 bg-slate-50/70 hover:bg-slate-100/70 transition-all dark:bg-slate-800/40 dark:border-slate-800"
                >
                  <div className="flex-1 min-w-0 pr-2">
                    {isEditing ? (
                      <div className="flex items-center gap-1.5">
                        <input
                          type="text"
                          value={editCritName}
                          onChange={(e) => setEditCritName(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") {
                              e.preventDefault();
                              if (editCritName.trim() && editCritName.trim() !== c.name) {
                                updateCriterion(c.name, editCritName.trim(), c.type);
                              }
                              setEditingCrit(null);
                            } else if (e.key === "Escape") {
                              setEditingCrit(null);
                            }
                          }}
                          className="w-full px-2 py-1 text-xs font-medium bg-white border border-brand-500 rounded focus:outline-none dark:bg-slate-800 dark:border-brand-400 dark:text-white"
                          autoFocus
                        />
                        <button
                          type="button"
                          onClick={() => {
                            if (editCritName.trim() && editCritName.trim() !== c.name) {
                              updateCriterion(c.name, editCritName.trim(), c.type);
                            }
                            setEditingCrit(null);
                          }}
                          className="p-1 text-emerald-600 hover:bg-emerald-50 rounded dark:hover:bg-emerald-950/40"
                          title="Save change"
                        >
                          <Check className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingCrit(null)}
                          className="p-1 text-slate-400 hover:bg-slate-100 rounded dark:hover:bg-slate-700"
                          title="Cancel"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ) : (
                      <>
                        <div className="flex items-center gap-1.5 group">
                          <p className="text-sm font-semibold text-slate-800 dark:text-slate-200 truncate">
                            {c.name}
                          </p>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingCrit(c.name);
                              setEditCritName(c.name);
                            }}
                            className="p-1 text-slate-400 hover:text-brand-600 opacity-60 hover:opacity-100 transition-opacity"
                            title="Edit criterion name"
                          >
                            <Edit2 className="w-3 h-3" />
                          </button>
                        </div>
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
                      </>
                    )}
                  </div>
                  <button
                    onClick={() => removeCriterion(c.name)}
                    className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors dark:hover:bg-rose-950/40"
                    aria-label="Remove criterion"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right: Decision Matrix Editor */}
        <div className="lg:col-span-2 p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Decision Matrix (<MathSym>X</MathSym>)
                </h3>
                {activeSeed !== null && (
                  <span
                    className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-mono font-medium rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200/60 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800"
                    title={`Deterministic synthetic data generated using Seed #${activeSeed}. Regenerating with this seed reproduces identical numbers.`}
                  >
                    <Hash className="w-3 h-3" />
                    Seed #{activeSeed}
                  </span>
                )}
              </div>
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

      {/* Companies Manager Modal */}
      {showCompanyModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl max-w-2xl w-full p-6 space-y-4 max-h-[85vh] flex flex-col">
            <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                  {isSupplier ? "Suppliers" : "Buyers"} Repository
                </h3>
                <p className="text-xs text-slate-500">
                  Individual company profiles stored on disk in <code className="text-brand-600">data/{role}/companies/</code>
                </p>
              </div>
              <button
                onClick={() => setShowCompanyModal(false)}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-white text-sm font-bold"
              >
                ✕
              </button>
            </div>

            <div className="flex-1 overflow-y-auto space-y-2 pr-1">
              {savedCompanies.length === 0 ? (
                <div className="p-8 text-center text-slate-400 text-sm">
                  No saved companies in this repository yet. Click "Save Table to Repo" to save the active matrix!
                </div>
              ) : (
                savedCompanies.map((comp) => (
                  <div
                    key={comp.company_name}
                    className="flex items-center justify-between p-3 rounded-xl border border-slate-200 bg-slate-50 dark:bg-slate-800 dark:border-slate-700"
                  >
                    <div>
                      <p className="text-sm font-bold text-slate-800 dark:text-white">
                        {comp.company_name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {Object.keys(comp.scores).length} criteria scores recorded
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => {
                          loadCompaniesIntoMatrix([comp]);
                          setShowCompanyModal(false);
                        }}
                        className="px-2.5 py-1 text-xs font-semibold rounded bg-brand-50 text-brand-700 hover:bg-brand-100 dark:bg-slate-700 dark:text-brand-300"
                      >
                        Load Row
                      </button>
                      <button
                        onClick={() => deleteCompanyRecord(comp.company_name)}
                        className="p-1 text-slate-400 hover:text-rose-600 rounded transition-colors"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>

            <div className="flex justify-between items-center pt-3 border-t border-slate-100 dark:border-slate-800">
              <button
                onClick={() => {
                  loadCompaniesIntoMatrix();
                  setShowCompanyModal(false);
                }}
                disabled={savedCompanies.length === 0}
                className="px-4 py-2 text-xs font-bold rounded-xl bg-brand-600 text-white hover:bg-brand-700 transition-colors disabled:opacity-40"
              >
                Load All ({savedCompanies.length}) into Matrix
              </button>
              <button
                onClick={() => setShowCompanyModal(false)}
                className="px-4 py-2 text-xs font-semibold rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Weight Schemes Modal */}
      {showSchemeModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl max-w-xl w-full p-6 space-y-4 max-h-[85vh] flex flex-col">
            <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                  Weight Schemes Profiles
                </h3>
                <p className="text-xs text-slate-500">
                  Named weight vectors stored on disk in <code className="text-brand-600">data/{role}/weights/</code>
                </p>
              </div>
              <button
                onClick={() => setShowSchemeModal(false)}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-white text-sm font-bold"
              >
                ✕
              </button>
            </div>

            {/* Save current weights form */}
            <form onSubmit={handleSaveScheme} className="flex items-center gap-2">
              <input
                type="text"
                placeholder="New Scheme Name (e.g. Quality Priority)..."
                value={newSchemeName}
                onChange={(e) => setNewSchemeName(e.target.value)}
                className="flex-1 px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-emerald-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
              />
              <button
                type="submit"
                className="px-3.5 py-2 text-xs font-bold rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 transition-colors shadow-sm"
              >
                Save Active
              </button>
            </form>

            <div className="flex-1 overflow-y-auto space-y-2 pr-1">
              {savedSchemes.map((sch) => (
                <div
                  key={sch.scheme_name}
                  className="flex items-center justify-between p-3 rounded-xl border border-slate-200 bg-slate-50 dark:bg-slate-800 dark:border-slate-700"
                >
                  <div>
                    <p className="text-sm font-bold text-slate-800 dark:text-white">
                      {sch.scheme_name}
                    </p>
                    <p className="text-[11px] text-slate-500 font-mono">
                      {Object.entries(sch.normalized_weights ?? sch.weights)
                        .slice(0, 3)
                        .map(([k, v]) => `${k.slice(0, 8)}: ${(Number(v) * 100).toFixed(0)}%`)
                        .join(", ")}
                      ...
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => {
                        handleApplyScheme(sch);
                        setShowSchemeModal(false);
                      }}
                      className="px-2.5 py-1 text-xs font-semibold rounded bg-emerald-100 text-emerald-800 hover:bg-emerald-200 dark:bg-slate-700 dark:text-emerald-300"
                    >
                      Apply
                    </button>
                    {sch.scheme_name !== "Equal Weights" && (
                      <button
                        onClick={() => deleteSchemeRecord(sch.scheme_name)}
                        className="p-1 text-slate-400 hover:text-rose-600 rounded transition-colors"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <div className="flex justify-end pt-3 border-t border-slate-100 dark:border-slate-800">
              <button
                onClick={() => setShowSchemeModal(false)}
                className="px-4 py-2 text-xs font-semibold rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
