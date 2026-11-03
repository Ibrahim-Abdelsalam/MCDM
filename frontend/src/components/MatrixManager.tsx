import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import {
  Beaker,
  Building2,
  Check,
  Database,
  Download,
  FolderOpen,
  Pencil,
  Plus,
  Save,
  Scale,
  Search,
  Table2,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { DataSource, useMCDM } from "../context/MCDMContext";
import { MatrixCsvResult, SCORE_SCALE_MAX, SCORE_SCALE_MIN, buildMatrixCsv, parseMatrixCsv, parseScore } from "../lib/matrixCsv";
import { CompanyRecord, WeightSchemeRecord } from "../types/api";

type ManagerTab = "matrix" | "repository" | "profiles";

const MAX_IMPORT_BYTES = 5 * 1024 * 1024;
const PROTECTED_PROFILES = ["equal weights"];

const SOURCE_STYLES: Record<DataSource, { label: string; className: string; icon: React.ReactNode }> = {
  custom: {
    label: "Custom User Matrix",
    className: "bg-amber-50 text-amber-900 border-amber-300",
    icon: <Pencil className="w-3.5 h-3.5" />,
  },
  demo: {
    label: "Benchmark Demo",
    className: "bg-slate-100 text-slate-800 border-slate-300",
    icon: <Database className="w-3.5 h-3.5" />,
  },
  generated: {
    label: "Generated Synthetic",
    className: "bg-emerald-50 text-emerald-900 border-emerald-300",
    icon: <Beaker className="w-3.5 h-3.5" />,
  },
};

const inputClass =
  "px-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white";
const secondaryButtonClass =
  "inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 dark:bg-slate-800 dark:hover:bg-slate-700 dark:text-slate-200 rounded-lg transition-colors disabled:opacity-40";
const primaryButtonClass =
  "inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-brand-600 hover:bg-brand-700 text-white rounded-lg transition-colors shadow-sm disabled:opacity-40";

// What is being ranked right now: typed or imported data, a demo, or generated data
export const DataSourceBadge: React.FC = () => {
  const { dataSource, alternatives, activeSeed } = useMCDM();
  const style = SOURCE_STYLES[dataSource];
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-semibold rounded-full border ${style.className}`}
      title="The data currently being ranked"
    >
      {style.icon}
      <span>{style.label}</span>
      <span className="font-normal opacity-80">
        · {alternatives.length} {alternatives.length === 1 ? "company" : "companies"}
        {dataSource === "generated" && activeSeed !== null ? ` · seed #${activeSeed}` : ""}
      </span>
    </span>
  );
};

// Two clicks to delete, so a stray click cannot remove a file
const ConfirmDeleteButton: React.FC<{ label: string; prompt: string; onConfirm: () => void; text?: string }> = ({ label, prompt, onConfirm, text }) => {
  const [confirming, setConfirming] = useState(false);
  if (!confirming) {
    return (
      <button
        type="button"
        onClick={() => setConfirming(true)}
        aria-label={label}
        title={label}
        className={
          text
            ? secondaryButtonClass
            : "p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors dark:hover:bg-rose-950/40"
        }
      >
        <Trash2 className={text ? "w-3.5 h-3.5" : "w-4 h-4"} />
        {text && <span>{text}</span>}
      </button>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 text-xs">
      <span className="font-semibold text-rose-700 dark:text-rose-300">{prompt}</span>
      <button
        type="button"
        onClick={() => {
          setConfirming(false);
          onConfirm();
        }}
        className="px-2 py-1 font-bold text-white bg-rose-600 hover:bg-rose-700 rounded"
      >
        Delete
      </button>
      <button
        type="button"
        onClick={() => setConfirming(false)}
        className="px-2 py-1 font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 rounded"
      >
        Cancel
      </button>
    </span>
  );
};

const ScoreCell: React.FC<{ value: number; label: string; onCommit: (value: number) => void }> = ({ value, label, onCommit }) => {
  const [draft, setDraft] = useState(String(value));

  // Follow outside changes, but keep what is being typed, such as "7." while it still means 7
  useEffect(() => {
    if (parseScore(draft) !== value) setDraft(String(value));
  }, [value]);

  const parsed = parseScore(draft);
  const outsideScale = parsed !== null && (parsed < SCORE_SCALE_MIN || parsed > SCORE_SCALE_MAX);
  const stateClass =
    parsed === null
      ? "border-rose-500 ring-1 ring-rose-500"
      : outsideScale
      ? "border-amber-400 bg-amber-50 dark:bg-amber-950/40"
      : "border-slate-200 dark:border-slate-700";

  return (
    <input
      type="text"
      inputMode="decimal"
      aria-label={label}
      aria-invalid={parsed === null}
      value={draft}
      onChange={(e) => {
        setDraft(e.target.value);
        const next = parseScore(e.target.value);
        if (next !== null && next !== value) onCommit(next);
      }}
      onBlur={() => {
        if (parseScore(draft) === null) setDraft(String(value));
      }}
      className={`w-20 px-2 py-1 text-xs font-mono bg-white border rounded focus:outline-none focus:ring-1 focus:ring-brand-500 dark:bg-slate-800 dark:text-white ${stateClass}`}
    />
  );
};

type Notice = { kind: "success" | "error"; text: string } | null;

const NoticeBanner: React.FC<{ notice: Notice }> = ({ notice }) =>
  notice && (
    <div
      role="status"
      className={`px-3 py-2 text-xs rounded-lg border ${
        notice.kind === "success"
          ? "text-emerald-800 bg-emerald-50 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-900"
          : "text-rose-700 bg-rose-50 border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900"
      }`}
    >
      {notice.text}
    </div>
  );

const MatrixTab: React.FC = () => {
  const { role, criteria, alternatives, addAlternative, removeAlternative, updateScore, clearAlternatives, importAlternatives, replaceMatrixFromFile } = useMCDM();

  const [newId, setNewId] = useState("");
  const [search, setSearch] = useState("");
  const [notice, setNotice] = useState<Notice>(null);
  const [dragging, setDragging] = useState(false);
  const [pending, setPending] = useState<{ fileName: string; parsed: MatrixCsvResult } | null>(null);

  const visible = alternatives.filter((a) => a.id.toLowerCase().includes(search.trim().toLowerCase()));
  const outsideScale = alternatives.reduce(
    (count, alt) =>
      count + criteria.filter((c) => Number(alt.scores[c.name]) < SCORE_SCALE_MIN || Number(alt.scores[c.name]) > SCORE_SCALE_MAX).length,
    0
  );

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    const id = newId.trim();
    if (!id) return;
    if (alternatives.some((a) => a.id.toLowerCase() === id.toLowerCase())) {
      setNotice({ kind: "error", text: `"${id}" is already in the table.` });
      return;
    }
    const scores: Record<string, number> = {};
    criteria.forEach((c) => (scores[c.name] = 5.0));
    addAlternative({ id, scores });
    setNewId("");
    setNotice({ kind: "success", text: `Added "${id}" with a default score of 5 on every criterion. Edit its row to set real scores.` });
  };

  const handleExport = () => {
    const url = URL.createObjectURL(new Blob([buildMatrixCsv(criteria, alternatives)], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `mcdm_${role}_decision_matrix.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const readFile = (file: File) => {
    setNotice(null);
    setPending(null);
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setNotice({ kind: "error", text: `"${file.name}" is not a .csv file.` });
      return;
    }
    if (file.size > MAX_IMPORT_BYTES) {
      setNotice({ kind: "error", text: `"${file.name}" is larger than 5 MB.` });
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const parsed = parseMatrixCsv(String(reader.result ?? ""), criteria);
      if (parsed.error) setNotice({ kind: "error", text: `${file.name}: ${parsed.error}` });
      else setPending({ fileName: file.name, parsed });
    };
    reader.onerror = () => setNotice({ kind: "error", text: `"${file.name}" could not be read.` });
    reader.readAsText(file);
  };

  const finishImport = (count: number) => {
    const skipped = pending?.parsed.skippedRows.length ?? 0;
    setNotice({
      kind: "success",
      text: `Imported ${count} ${count === 1 ? "company" : "companies"} from ${pending?.fileName}${skipped ? `. ${skipped} unusable rows were skipped` : ""}.`,
    });
    setPending(null);
  };

  return (
    <div className="space-y-3">
      <NoticeBanner notice={notice} />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <form onSubmit={handleAdd} className="flex items-center gap-2">
          <input
            type="text"
            placeholder="New company name or ID..."
            aria-label="New company name or ID"
            value={newId}
            onChange={(e) => setNewId(e.target.value)}
            className={`w-56 ${inputClass}`}
          />
          <button type="submit" className={primaryButtonClass} disabled={criteria.length === 0}>
            <Plus className="w-3.5 h-3.5" />
            <span>Add Alternative</span>
          </button>
        </form>
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
            <input
              type="text"
              placeholder="Search..."
              aria-label="Search companies"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className={`w-36 pl-8 ${inputClass}`}
            />
          </div>
          <button type="button" onClick={handleExport} disabled={alternatives.length === 0} className={secondaryButtonClass}>
            <Download className="w-3.5 h-3.5" />
            <span>Export Decision Matrix (.csv)</span>
          </button>
          {alternatives.length > 0 && (
            <ConfirmDeleteButton label="Clear the whole table" text="Clear Table" prompt={`Remove all ${alternatives.length} rows from the table?`} onConfirm={clearAlternatives} />
          )}
        </div>
      </div>

      <label
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const file = e.dataTransfer.files?.[0];
          if (file) readFile(file);
        }}
        className={`flex items-center justify-center gap-2 p-3 text-xs border-2 border-dashed rounded-xl cursor-pointer transition-colors ${
          dragging
            ? "border-brand-500 bg-brand-50 dark:bg-brand-950/40"
            : "border-slate-300 hover:border-brand-400 text-slate-600 dark:border-slate-700 dark:text-slate-300"
        }`}
      >
        <Upload className="w-4 h-4" />
        <span>
          <strong>Import CSV</strong>: drop a file here or click to choose. Format:{" "}
          <code className="font-mono">Alternative_ID, Criterion_1, Criterion_2, ...</code>
        </span>
        <input
          type="file"
          accept=".csv,text/csv"
          aria-label="Import CSV"
          className="sr-only"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) readFile(file);
            e.target.value = "";
          }}
        />
      </label>

      {pending && (
        <div className="p-3 space-y-2 text-xs border rounded-xl border-brand-200 bg-brand-50/60 dark:border-brand-800 dark:bg-brand-950/30 text-slate-700 dark:text-slate-200">
          <p className="font-bold">
            {pending.fileName}: {pending.parsed.fileRows.length} usable {pending.parsed.fileRows.length === 1 ? "row" : "rows"}
            {pending.parsed.skippedRows.length > 0 && `, ${pending.parsed.skippedRows.length} skipped`}
          </p>
          {pending.parsed.skippedRows.length > 0 && (
            <ul className="list-disc pl-4 space-y-0.5">
              {pending.parsed.skippedRows.slice(0, 5).map((row) => (
                <li key={row.line}>
                  Line {row.line}: {row.reason}
                </li>
              ))}
              {pending.parsed.skippedRows.length > 5 && <li>and {pending.parsed.skippedRows.length - 5} more</li>}
            </ul>
          )}
          {pending.parsed.missingCriteria.length > 0 && (
            <p>
              <strong>Not in the file:</strong> {pending.parsed.missingCriteria.join(", ")}. Scores are not made up, so it can't be added to the current criteria.
            </p>
          )}
          {pending.parsed.extraColumns.length > 0 && (
            <p>
              <strong>Not current criteria:</strong> {pending.parsed.extraColumns.join(", ")}.
            </p>
          )}
          {pending.parsed.directionConflicts.length > 0 && (
            <p>
              <strong>Direction differs from the current criteria:</strong> {pending.parsed.directionConflicts.join(", ")}. The current direction is kept unless you use the file's criteria.
            </p>
          )}
          <div className="flex flex-wrap items-center gap-2 pt-1">
            {pending.parsed.missingCriteria.length === 0 && (
              <>
                <button
                  type="button"
                  className={primaryButtonClass}
                  onClick={() => {
                    importAlternatives(pending.parsed.matchedRows, "replace");
                    finishImport(pending.parsed.matchedRows.length);
                  }}
                >
                  Replace Table
                </button>
                <button
                  type="button"
                  className={secondaryButtonClass}
                  onClick={() => {
                    importAlternatives(pending.parsed.matchedRows, "append");
                    finishImport(pending.parsed.matchedRows.length);
                  }}
                >
                  Add to Table
                </button>
              </>
            )}
            {(pending.parsed.missingCriteria.length > 0 || pending.parsed.extraColumns.length > 0 || pending.parsed.directionConflicts.length > 0) && pending.parsed.fileCriteria.length >= 2 && (
              <button
                type="button"
                className={pending.parsed.missingCriteria.length > 0 ? primaryButtonClass : secondaryButtonClass}
                onClick={() => {
                  replaceMatrixFromFile(pending.parsed.fileCriteria, pending.parsed.fileRows);
                  finishImport(pending.parsed.fileRows.length);
                }}
              >
                Use the File's Criteria ({pending.parsed.fileCriteria.length})
              </button>
            )}
            <button type="button" className={secondaryButtonClass} onClick={() => setPending(null)}>
              Cancel
            </button>
          </div>
          {(pending.parsed.missingCriteria.length > 0 || pending.parsed.extraColumns.length > 0 || pending.parsed.directionConflicts.length > 0) && (
            <p className="text-slate-500 dark:text-slate-400">
              Using the file's criteria replaces the table and the criteria for this session, and resets weights and pairwise judgments to equal.
            </p>
          )}
        </div>
      )}

      {outsideScale > 0 && (
        <p className="px-3 py-2 text-xs text-amber-900 bg-amber-50 border border-amber-200 rounded-lg dark:bg-amber-950/40 dark:text-amber-200 dark:border-amber-900">
          {outsideScale} {outsideScale === 1 ? "score is" : "scores are"} outside {SCORE_SCALE_MIN}–{SCORE_SCALE_MAX}. TOPSIS and VIKOR accept raw values, but Fuzzy TOPSIS reads every score as a {SCORE_SCALE_MIN}–{SCORE_SCALE_MAX} rating, and the repository only stores {SCORE_SCALE_MIN}–{SCORE_SCALE_MAX}.
        </p>
      )}

      <div className="overflow-auto max-h-[48vh] border border-slate-200 rounded-xl dark:border-slate-800">
        <table className="w-full text-xs text-left border-collapse">
          <thead className="sticky top-0 z-10 bg-slate-100 dark:bg-slate-800">
            <tr className="border-b border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300">
              <th className="p-2.5 font-bold min-w-[170px]">Alternative ({alternatives.length})</th>
              {criteria.map((c) => (
                <th key={c.name} className="p-2.5 font-semibold min-w-[110px] align-top">
                  <div>{c.name}</div>
                  <span
                    className={`inline-block mt-0.5 px-1.5 text-[9px] font-bold uppercase rounded ${
                      c.type === "benefit"
                        ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-400"
                        : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-400"
                    }`}
                  >
                    {c.type}
                  </span>
                </th>
              ))}
              <th className="p-2.5 w-20 text-center font-bold">Delete</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800 bg-white dark:bg-slate-900">
            {visible.length === 0 ? (
              <tr>
                <td colSpan={criteria.length + 2} className="p-8 text-center text-slate-400">
                  {alternatives.length === 0
                    ? "The table is empty. Add a company, import a CSV, or load saved companies from the repository."
                    : "No company matches the search."}
                </td>
              </tr>
            ) : (
              visible.map((alt) => (
                <tr key={alt.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="p-2.5 font-semibold text-slate-800 dark:text-slate-200">{alt.id}</td>
                  {criteria.map((c) => (
                    <td key={c.name} className="p-1.5">
                      <ScoreCell
                        value={Number(alt.scores[c.name])}
                        label={`${alt.id}, ${c.name}`}
                        onCommit={(value) => updateScore(alt.id, c.name, value)}
                      />
                    </td>
                  ))}
                  <td className="p-1.5 text-center">
                    <button
                      type="button"
                      onClick={() => removeAlternative(alt.id)}
                      aria-label={`Delete ${alt.id} from the table`}
                      title="Remove from the table"
                      className="p-1 text-slate-400 hover:text-rose-600 rounded transition-colors"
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

      <p className="text-xs text-slate-500 dark:text-slate-400">
        Changes apply to the rankings straight away. This table lives in your browser session: refreshing the page, switching pool, loading a demo or resetting replaces it, so save it to the repository to keep it.
      </p>
    </div>
  );
};

// The repository names files like the backend does, so names that would share a file can be spotted
const repositoryKey = (name: string) =>
  name
    .trim()
    .replace(/[^\p{L}\p{N}_]+/gu, "_")
    .replace(/^_+|_+$/g, "")
    .toLowerCase();

const RepositoryTab: React.FC = () => {
  const { role, criteria, alternatives, savedCompanies, refreshCompanies, deleteCompanyRecord, loadCompaniesIntoMatrix, saveAlternativesToRepo } = useMCDM();

  const [notice, setNotice] = useState<Notice>(null);
  const [confirmingSave, setConfirmingSave] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    refreshCompanies(role);
  }, [role]);

  const missingFor = (company: CompanyRecord) => criteria.filter((c) => typeof company.scores[c.name] !== "number").map((c) => c.name);
  const inTable = (company: CompanyRecord) => alternatives.some((a) => a.id.toLowerCase() === company.company_name.toLowerCase());
  const savedKeys = new Set(savedCompanies.map((c) => repositoryKey(c.company_name)));
  const overwrites = alternatives.filter((a) => savedKeys.has(repositoryKey(a.id))).length;

  const handleLoad = (companies?: CompanyRecord[]) => {
    const { loaded, skipped } = loadCompaniesIntoMatrix(companies);
    const parts = [`Loaded ${loaded} into the table.`];
    if (skipped.length > 0) parts.push(`Skipped ${skipped.join(", ")}: no score for every current criterion.`);
    setNotice({ kind: loaded > 0 ? "success" : "error", text: parts.join(" ") });
  };

  const handleSave = async () => {
    setConfirmingSave(false);
    setSaving(true);
    const { saved, failed } = await saveAlternativesToRepo();
    setSaving(false);
    const first = failed[0];
    setNotice({
      kind: failed.length > 0 ? "error" : "success",
      text:
        `Saved ${saved} of ${saved + failed.length} rows to data/${role}/companies.` +
        (first ? ` ${failed.length} not saved. "${first.id}": ${first.reason}` : ""),
    });
  };

  const handleDelete = async (name: string) => {
    try {
      await deleteCompanyRecord(name);
      setNotice({ kind: "success", text: `Deleted the saved record for "${name}". The table was not changed.` });
    } catch (err: any) {
      setNotice({ kind: "error", text: err.message || `Could not delete "${name}".` });
    }
  };

  return (
    <div className="space-y-3">
      <NoticeBanner notice={notice} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-slate-500 dark:text-slate-400">
          {savedCompanies.length} saved in <code className="font-mono">data/{role}/companies</code>
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" className={secondaryButtonClass} disabled={savedCompanies.length === 0} onClick={() => handleLoad()}>
            <FolderOpen className="w-3.5 h-3.5" />
            <span>Load All Saved ({savedCompanies.length})</span>
          </button>
          {confirmingSave ? (
            <span className="inline-flex flex-wrap items-center gap-1.5 text-xs">
              <span className="font-semibold text-slate-700 dark:text-slate-200">
                Save {alternatives.length} rows{overwrites > 0 ? `, replacing ${overwrites} saved ${overwrites === 1 ? "record" : "records"}` : ""}?
              </span>
              <button type="button" className={primaryButtonClass} onClick={handleSave}>
                Save
              </button>
              <button type="button" className={secondaryButtonClass} onClick={() => setConfirmingSave(false)}>
                Cancel
              </button>
            </span>
          ) : (
            <button type="button" className={primaryButtonClass} disabled={alternatives.length === 0 || saving} onClick={() => setConfirmingSave(true)}>
              <Save className="w-3.5 h-3.5" />
              <span>{saving ? "Saving..." : "Save Table to Repo"}</span>
            </button>
          )}
        </div>
      </div>

      <div className="space-y-2 overflow-y-auto max-h-[52vh] pr-1">
        {savedCompanies.length === 0 ? (
          <p className="p-8 text-sm text-center text-slate-400">No saved companies yet. Use "Save Table to Repo" to keep the current table.</p>
        ) : (
          savedCompanies.map((company) => {
            const missing = missingFor(company);
            return (
              <div
                key={company.company_name}
                className="flex flex-wrap items-center justify-between gap-2 p-3 border rounded-xl border-slate-200 bg-slate-50 dark:bg-slate-800/50 dark:border-slate-700"
              >
                <div className="min-w-0">
                  <p className="text-sm font-bold text-slate-800 dark:text-white">{company.company_name}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {missing.length > 0
                      ? `Can't load with the current criteria: no score for ${missing.slice(0, 2).join(", ")}${missing.length > 2 ? ` and ${missing.length - 2} more` : ""}`
                      : `${Object.keys(company.scores).length} criteria scores${inTable(company) ? " · in the table" : ""}`}
                  </p>
                </div>
                <div className="flex items-center gap-1.5">
                  <button type="button" className={secondaryButtonClass} disabled={missing.length > 0} onClick={() => handleLoad([company])}>
                    {inTable(company) ? <Check className="w-3.5 h-3.5" /> : <Plus className="w-3.5 h-3.5" />}
                    <span>{inTable(company) ? "Reload" : "Load into Matrix"}</span>
                  </button>
                  <ConfirmDeleteButton
                    label={`Delete the saved record for ${company.company_name}`}
                    prompt="Delete this file from disk?"
                    onConfirm={() => handleDelete(company.company_name)}
                  />
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};

interface ProfileDraft {
  original: string | null; // the profile being edited, or null for a new one
  name: string;
  values: Record<string, string>;
}

const ProfilesTab: React.FC = () => {
  const { role, criteria, weights, savedSchemes, refreshSchemes, applyWeightScheme, deleteSchemeRecord, saveCurrentScheme } = useMCDM();
  const [notice, setNotice] = useState<Notice>(null);
  const [draft, setDraft] = useState<ProfileDraft | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    refreshSchemes(role);
  }, [role]);

  const startNew = () => {
    setNotice(null);
    const values: Record<string, string> = {};
    criteria.forEach((c) => (values[c.name] = typeof weights[c.name] === "number" ? String(Number(weights[c.name].toFixed(4))) : "1"));
    setDraft({ original: null, name: "", values });
  };

  const startEdit = (scheme: WeightSchemeRecord) => {
    setNotice(null);
    const values: Record<string, string> = {};
    criteria.forEach((c) => (values[c.name] = c.name in scheme.weights ? String(scheme.weights[c.name]) : ""));
    setDraft({ original: scheme.scheme_name, name: scheme.scheme_name, values });
  };

  const editedScheme = draft?.original ? savedSchemes.find((s) => s.scheme_name === draft.original) : undefined;
  const droppedCriteria = editedScheme ? Object.keys(editedScheme.weights).filter((name) => !criteria.some((c) => c.name === name)) : [];

  const parsedWeights = draft
    ? criteria.map((c) => {
        const value = parseScore(draft.values[c.name] ?? "");
        return value !== null && value >= 0 ? value : null;
      })
    : [];
  const weightTotal = parsedWeights.reduce<number>((sum, value) => sum + (value ?? 0), 0);

  const trimmedName = draft?.name.trim() ?? "";
  const nameProblem = !draft
    ? null
    : !trimmedName
    ? "Enter a profile name."
    : PROTECTED_PROFILES.includes(trimmedName.toLowerCase())
    ? `"${trimmedName}" is a protected default name.`
    : savedSchemes.some((s) => s.scheme_name !== draft.original && repositoryKey(s.scheme_name) === repositoryKey(trimmedName))
    ? `A profile named "${trimmedName}" already exists.`
    : null;
  const weightProblem = !draft
    ? null
    : parsedWeights.some((value) => value === null)
    ? "Every criterion needs a weight of 0 or more."
    : weightTotal <= 0
    ? "At least one weight must be above 0."
    : null;

  const handleSaveDraft = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft || nameProblem || weightProblem) return;
    const original = draft.original;
    const toSave: Record<string, number> = {};
    criteria.forEach((c, i) => (toSave[c.name] = parsedWeights[i] as number));

    setSaving(true);
    try {
      // The new file is written first. A rename that only changes case keeps the same file, so that file must stay
      await saveCurrentScheme(trimmedName, toSave);
      const renamed = original !== null && repositoryKey(original) !== repositoryKey(trimmedName);
      if (renamed) await deleteSchemeRecord(original as string);
      setDraft(null);
      setNotice({
        kind: "success",
        text: `${original ? "Updated" : "Saved"} the profile "${trimmedName}"${renamed ? ` (was "${original}")` : ""}. Click Apply to rank with it.`,
      });
    } catch (err: any) {
      setNotice({ kind: "error", text: err.message || `Could not save "${trimmedName}".` });
    } finally {
      setSaving(false);
    }
  };

  const handleApply = (scheme: WeightSchemeRecord) => {
    const target = scheme.normalized_weights ?? scheme.weights;
    const missing = criteria.filter((c) => !(c.name in target)).map((c) => c.name);
    if (missing.length > 0) {
      setNotice({ kind: "error", text: `"${scheme.scheme_name}" has no weight for ${missing.join(", ")}.` });
      return;
    }
    const extra = Object.keys(target).filter((name) => !criteria.some((c) => c.name === name));
    if (extra.length > 0) {
      setNotice({ kind: "error", text: `"${scheme.scheme_name}" also has weights for ${extra.join(", ")}, which are not current criteria. Edit it to remove them.` });
      return;
    }
    applyWeightScheme(scheme);
    setNotice({ kind: "success", text: `"${scheme.scheme_name}" applied. Rankings now use these weights.` });
  };

  const handleDelete = async (name: string) => {
    try {
      await deleteSchemeRecord(name);
      if (draft?.original === name) setDraft(null);
      setNotice({ kind: "success", text: `Deleted the profile "${name}". Weights already applied were not changed.` });
    } catch (err: any) {
      setNotice({ kind: "error", text: err.message || `Could not delete "${name}".` });
    }
  };

  return (
    <div className="space-y-3">
      <NoticeBanner notice={notice} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-slate-500 dark:text-slate-400">
          {savedSchemes.length} saved in <code className="font-mono">data/{role}/weights</code>
        </p>
        <button type="button" className={primaryButtonClass} disabled={criteria.length === 0 || saving} onClick={startNew}>
          <Plus className="w-3.5 h-3.5" />
          <span>New Profile</span>
        </button>
      </div>

      {draft && (
        <form
          onSubmit={handleSaveDraft}
          aria-label={draft.original ? `Edit profile ${draft.original}` : "New profile"}
          className="p-3 space-y-3 text-xs border rounded-xl border-brand-200 bg-brand-50/60 dark:border-brand-800 dark:bg-brand-950/30 text-slate-700 dark:text-slate-200"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-bold">{draft.original ? `Edit "${draft.original}"` : "New weight profile"}</p>
            <p className="text-slate-500 dark:text-slate-400">Use any scale: weights are converted to shares that total 100%.</p>
          </div>
          <label className="flex flex-col gap-1 font-medium">
            <span>Profile name</span>
            <input
              type="text"
              aria-label="Profile name"
              placeholder="e.g. Quality Priority"
              value={draft.name}
              onChange={(e) => setDraft({ ...draft, name: e.target.value })}
              className={`w-full max-w-sm ${inputClass}`}
            />
          </label>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-1.5">
            {criteria.map((c, i) => {
              const value = parsedWeights[i];
              return (
                <label key={c.name} className="flex items-center justify-between gap-2">
                  <span className="min-w-0">{c.name}</span>
                  <span className="flex items-center flex-shrink-0 gap-2">
                    <input
                      type="text"
                      inputMode="decimal"
                      aria-label={`Weight for ${c.name}`}
                      aria-invalid={value === null}
                      value={draft.values[c.name] ?? ""}
                      onChange={(e) => setDraft({ ...draft, values: { ...draft.values, [c.name]: e.target.value } })}
                      className={`w-20 px-2 py-1 font-mono bg-white border rounded focus:outline-none focus:ring-1 focus:ring-brand-500 dark:bg-slate-800 dark:text-white ${
                        value === null ? "border-rose-500 ring-1 ring-rose-500" : "border-slate-200 dark:border-slate-700"
                      }`}
                    />
                    <span className="w-12 font-mono text-right text-slate-500 dark:text-slate-400">
                      {value !== null && weightTotal > 0 ? `${((value / weightTotal) * 100).toFixed(1)}%` : "-"}
                    </span>
                  </span>
                </label>
              );
            })}
          </div>
          {droppedCriteria.length > 0 && (
            <p className="text-amber-800 dark:text-amber-300">
              Saving removes the weights for {droppedCriteria.join(", ")}, which are not current criteria.
            </p>
          )}
          {(nameProblem || weightProblem) && <p className="font-medium text-rose-700 dark:text-rose-300">{nameProblem ?? weightProblem}</p>}
          <div className="flex items-center gap-2">
            <button type="submit" className={primaryButtonClass} disabled={Boolean(nameProblem || weightProblem) || saving}>
              <Save className="w-3.5 h-3.5" />
              <span>{saving ? "Saving..." : "Save Profile"}</span>
            </button>
            <button type="button" className={secondaryButtonClass} onClick={() => setDraft(null)}>
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="space-y-2 overflow-y-auto max-h-[56vh] pr-1">
        {savedSchemes.map((scheme) => {
          const isProtected = PROTECTED_PROFILES.includes(scheme.scheme_name.trim().toLowerCase());
          const top = Object.entries(scheme.normalized_weights ?? scheme.weights)
            .sort((a, b) => Number(b[1]) - Number(a[1]))
            .slice(0, 3)
            .map(([name, weight]) => `${name} ${(Number(weight) * 100).toFixed(0)}%`)
            .join(", ");
          return (
            <div
              key={scheme.scheme_name}
              className="flex flex-wrap items-center justify-between gap-2 p-3 border rounded-xl border-slate-200 bg-slate-50 dark:bg-slate-800/50 dark:border-slate-700"
            >
              <div className="min-w-0">
                <p className="text-sm font-bold text-slate-800 dark:text-white">{scheme.scheme_name}</p>
                <p className="text-xs text-slate-500 dark:text-slate-400">{top}</p>
              </div>
              <div className="flex items-center gap-1.5">
                <button type="button" className={secondaryButtonClass} onClick={() => handleApply(scheme)}>
                  Apply
                </button>
                {isProtected ? (
                  <span className="px-2 text-xs font-medium text-slate-400">Protected default</span>
                ) : (
                  <>
                    <button type="button" className={secondaryButtonClass} disabled={saving} onClick={() => startEdit(scheme)}>
                      <Pencil className="w-3.5 h-3.5" />
                      <span>Edit</span>
                    </button>
                    <ConfirmDeleteButton
                      label={`Delete profile ${scheme.scheme_name}`}
                      prompt="Delete this profile from disk?"
                      onConfirm={() => handleDelete(scheme.scheme_name)}
                    />
                  </>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

const TABS: Array<{ id: ManagerTab; label: string; icon: React.ReactNode }> = [
  { id: "matrix", label: "Decision Matrix", icon: <Table2 className="w-4 h-4" /> },
  { id: "repository", label: "Company Repository", icon: <Building2 className="w-4 h-4" /> },
  { id: "profiles", label: "Weight Profiles", icon: <Scale className="w-4 h-4" /> },
];

const MatrixManagerWindow: React.FC<{ initialTab: ManagerTab; onClose: () => void }> = ({ initialTab, onClose }) => {
  const { role } = useMCDM();
  const [tab, setTab] = useState<ManagerTab>(initialTab);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [onClose]);

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="matrix-manager-title"
        className="flex flex-col w-full max-w-6xl max-h-[92vh] p-5 space-y-4 bg-white border shadow-2xl dark:bg-slate-900 border-slate-200 dark:border-slate-800 rounded-2xl"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1.5">
            <h2 id="matrix-manager-title" className="text-lg font-bold text-slate-900 dark:text-white">
              Company &amp; Decision Matrix Manager ({role === "supplier" ? "Suppliers" : "Buyers"})
            </h2>
            <DataSourceBadge />
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close the manager"
            className="p-1.5 text-slate-400 rounded-lg hover:text-slate-700 hover:bg-slate-100 dark:hover:text-white dark:hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div role="tablist" className="flex flex-wrap gap-1 p-1 bg-slate-100 rounded-xl dark:bg-slate-800 w-fit">
          {TABS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={tab === item.id}
              onClick={() => setTab(item.id)}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold rounded-lg transition-colors ${
                tab === item.id
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                  : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-white"
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}
        </div>

        <div className="flex-1 min-h-0 overflow-y-auto">
          {tab === "matrix" && <MatrixTab />}
          {tab === "repository" && <RepositoryTab />}
          {tab === "profiles" && <ProfilesTab />}
        </div>
      </div>
    </div>,
    document.body
  );
};

interface MatrixManagerButtonProps {
  label?: string;
  initialTab?: ManagerTab;
  variant?: "header" | "plain";
}

export const MatrixManagerButton: React.FC<MatrixManagerButtonProps> = ({
  label = "Manage Decision Matrix & Entities",
  initialTab = "matrix",
  variant = "plain",
}) => {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className={
          variant === "header"
            ? "inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold bg-white text-slate-900 hover:bg-slate-100 rounded-lg transition-colors shadow-sm"
            : secondaryButtonClass
        }
      >
        <Table2 className="w-3.5 h-3.5" />
        <span>{label}</span>
      </button>
      {open && <MatrixManagerWindow initialTab={initialTab} onClose={() => setOpen(false)} />}
    </>
  );
};

// What is being ranked, and the way to change it
export const MatrixStatusBar: React.FC = () => (
  <div className="flex flex-wrap items-center justify-between gap-3">
    <DataSourceBadge />
    <MatrixManagerButton />
  </div>
);
