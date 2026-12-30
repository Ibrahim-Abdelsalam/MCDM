import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, RefreshCw, RotateCcw, Save, Trash2 } from "lucide-react";
import { api } from "../../lib/api";
import { snapToSaaty } from "../../lib/saaty";
import { CompanyJudgmentsResponse, ConsistencyMetrics, JudgmentEdit, WorkbookSettings } from "../../types/api";
import { PairwiseMatrixInput } from "../PairwiseMatrixInput";
import { inputClass, quietButtonClass } from "./shared";

const sameMatrix = (a: number[][], b: number[][]) => a.every((row, i) => row.every((v, j) => Math.abs(v - b[i][j]) < 1e-6));

interface JudgmentEditorProps {
  workbook: WorkbookSettings;
  buyers: string[];
  suppliers: string[];
  years: number[];
  edits: JudgmentEdit[];
  onSave: (edits: JudgmentEdit[]) => Promise<void>;
}

/** Edits one expert's pairwise matrix for one year. Only consistent matrices (CR up to 0.10) can be saved. */
export const JudgmentEditor: React.FC<JudgmentEditorProps> = ({ workbook, buyers, suppliers, years, edits, onSave }) => {
  const [companyChoice, setCompany] = useState("");
  const [yearChoice, setYear] = useState<number | null>(null);
  const [expertIndex, setExpertIndex] = useState(0);
  const [data, setData] = useState<CompanyJudgmentsResponse | null>(null);
  const [draft, setDraft] = useState<number[][] | null>(null);
  const [check, setCheck] = useState<ConsistencyMetrics | null>(null);
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const company = buyers.includes(companyChoice) || suppliers.includes(companyChoice) ? companyChoice : buyers[0];
  const year = yearChoice !== null && years.includes(yearChoice) ? yearChoice : years[years.length - 1];

  useEffect(() => {
    let cancelled = false;
    setErrorMsg(null);
    api
      .getCompanyJudgments(workbook, company, year)
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setData(null);
          setErrorMsg(err.message || "Could not load this company's judgments.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [workbook, company, year]);

  const loaded = data && data.company_id === company && data.year === year ? data : null;
  const expert = loaded?.experts[expertIndex] ?? null;
  const isThis = (e: JudgmentEdit) => e.expert_id === expert?.expert_id && e.year === year;
  const saved = edits.find(isThis);
  const current = saved?.matrix ?? expert?.matrix ?? null;

  // Start again from the saved matrix when another expert is shown or the saved one changes
  useEffect(() => {
    setDraft(current);
  }, [expert, saved]);

  // The consistency of what is on screen, checked by the same solver as everywhere else
  useEffect(() => {
    if (!draft || !loaded) return;
    let cancelled = false;
    setCheck(null);
    const timer = setTimeout(() => {
      api
        .computeWeights({ method: "AHP", criteria: loaded.criteria, matrix: draft })
        .then((res) => {
          if (!cancelled) setCheck(res.consistency ?? null);
        })
        .catch((err) => {
          if (!cancelled) setErrorMsg(err.message || "Could not check the consistency.");
        });
    }, 200);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [draft]);

  const handleCell = (i: number, j: number, value: number) => {
    if (!draft) return;
    const next = draft.map((row) => [...row]);
    next[i][j] = value;
    next[j][i] = 1 / value;
    setDraft(next);
  };

  const save = async (next: JudgmentEdit[]) => {
    setSaving(true);
    setErrorMsg(null);
    try {
      await onSave(next);
    } catch (err: any) {
      setErrorMsg(err.message || "Could not save the judgments.");
    } finally {
      setSaving(false);
    }
  };

  const changed = Boolean(draft && current && !sameMatrix(draft, current));
  const consistent = check?.is_consistent ?? false;

  const handleSave = () => {
    if (!expert || !draft) return;
    const others = edits.filter((e) => !isThis(e));
    // Setting every judgment back by hand is no longer an edit
    if (sameMatrix(draft, expert.matrix)) return void save(others);
    const matrix = draft.map((row) => row.map(snapToSaaty));
    void save([...others, { expert_id: expert.expert_id, company_id: company, year, matrix }]);
  };

  return (
    <>
      <div className="flex flex-wrap items-center gap-3 text-xs font-semibold text-slate-600 dark:text-slate-300">
        <label className="flex items-center gap-1.5">
          <span>Company</span>
          <select value={company} onChange={(e) => setCompany(e.target.value)} className={inputClass}>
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
        </label>
        <label className="flex items-center gap-1.5">
          <span>Year</span>
          <select value={year} onChange={(e) => setYear(Number(e.target.value))} className={inputClass}>
            {years.map((y) => (
              <option key={y}>{y}</option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-1.5">
          <span>Expert</span>
          <select value={expertIndex} onChange={(e) => setExpertIndex(Number(e.target.value))} className={inputClass}>
            {(loaded?.experts ?? []).map((e, index) => (
              <option key={e.expert_id} value={index}>
                {e.expert_id} · {e.role}
                {edits.some((x) => x.expert_id === e.expert_id && x.year === year) ? " (edited)" : ""}
              </option>
            ))}
          </select>
        </label>
        {!loaded && !errorMsg && <RefreshCw className="w-3.5 h-3.5 animate-spin text-slate-400" />}
      </div>

      {errorMsg && (
        <div className="p-3 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          {errorMsg}
        </div>
      )}

      {loaded && draft && draft.length === loaded.criteria.length && (
        <>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            This {loaded.judges === "supplier" ? "buyer's" : "supplier's"} expert says how important each {loaded.judges} criterion is
            compared with the others: 1 is equal, 9 is extremely more important, 1/9 is extremely less.
          </p>
          <PairwiseMatrixInput criteria={loaded.criteria} matrix={draft} onChange={handleCell} disabled={saving} />
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span
              className={`inline-flex items-center gap-1.5 font-bold ${
                check === null
                  ? "text-slate-500"
                  : consistent
                  ? "text-emerald-700 dark:text-emerald-400"
                  : "text-rose-600 dark:text-rose-400"
              }`}
            >
              {check === null ? (
                "Checking the consistency…"
              ) : consistent ? (
                <>
                  <CheckCircle2 className="w-4 h-4" /> CR = {check.cr.toFixed(4)}, consistent
                </>
              ) : (
                <>
                  <AlertTriangle className="w-4 h-4" /> CR = {check.cr.toFixed(4)}, above 0.10: these judgments contradict each other and
                  cannot be saved
                </>
              )}
            </span>
            <div className="flex items-center gap-2 ml-auto">
              {changed && (
                <button type="button" onClick={() => setDraft(current)} disabled={saving} className={quietButtonClass}>
                  <RotateCcw className="w-3.5 h-3.5" /> Undo changes
                </button>
              )}
              <button
                type="button"
                onClick={handleSave}
                disabled={!changed || !consistent || saving}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-bold text-white bg-emerald-600 rounded-lg hover:bg-emerald-500 disabled:opacity-50"
              >
                {saving ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />} Save judgments
              </button>
            </div>
          </div>
        </>
      )}

      {edits.length > 0 && (
        <div className="p-3 text-xs border border-amber-200 bg-amber-50/70 rounded-xl dark:bg-amber-950/30 dark:border-amber-900 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <strong className="text-amber-900 dark:text-amber-200">Edited judgments in use ({edits.length})</strong>
            <button type="button" onClick={() => void save([])} disabled={saving} className={quietButtonClass}>
              <RotateCcw className="w-3.5 h-3.5" /> Remove all edits
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {edits.map((e) => (
              <span
                key={`${e.expert_id}-${e.year}`}
                className="inline-flex items-center gap-1.5 px-2 py-1 font-mono bg-white border border-amber-200 rounded-lg dark:bg-slate-900 dark:border-amber-900 dark:text-slate-200"
              >
                {e.company_id} · {e.expert_id} · {e.year}
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void save(edits.filter((x) => x !== e))}
                  aria-label={`Remove the edit of ${e.expert_id} for ${e.year}`}
                  className="text-slate-400 hover:text-rose-600"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </span>
            ))}
          </div>
        </div>
      )}
    </>
  );
};
