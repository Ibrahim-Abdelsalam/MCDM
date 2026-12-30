import React, { useState } from "react";
import { RefreshCw, Users } from "lucide-react";
import { useMCDM } from "../context/MCDMContext";

const HAND_EDITED = "hand-edited";

/** Chooses whose experts judge the loaded scenario: every company's (the market average) or one company's own five. */
export const JudgeSelector: React.FC = () => {
  const { role, scenario, judges, expertPanel, selectJudge, matchingSettingsOf } = useMCDM();
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Demo, imported and edited data have no companies that judge them
  if (!scenario) return null;

  const judgeName = role === "supplier" ? "buyers" : "suppliers";
  const edited = new Set(
    matchingSettingsOf(scenario).judgments.filter((e) => e.year === scenario.year).map((e) => e.company_id)
  );
  const value = expertPanel ? scenario.judge_company_id ?? "" : HAND_EDITED;

  const handleSelect = async (companyId: string) => {
    setLoading(true);
    setErrorMsg(null);
    try {
      await selectJudge(companyId === "" ? null : companyId);
    } catch (err: any) {
      setErrorMsg(err.message || "Could not load this company's judgments.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 px-4 py-2.5 text-xs bg-white border border-slate-200 rounded-xl shadow-sm dark:bg-slate-900 dark:border-slate-800">
      <label className="flex items-center gap-2 font-bold text-slate-700 dark:text-slate-200">
        <Users className="w-4 h-4 text-brand-600 dark:text-brand-400" />
        <span>Judged by</span>
        <select
          value={value}
          onChange={(e) => handleSelect(e.target.value)}
          disabled={loading}
          className="px-2 py-1 text-xs font-semibold bg-slate-50 border border-slate-200 rounded-lg focus:ring-1 focus:ring-brand-500 disabled:opacity-60 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
        >
          {value === HAND_EDITED && (
            <option value={HAND_EDITED} disabled>
              A matrix changed by hand
            </option>
          )}
          <option value="">
            All {judges.length} {judgeName} (market average)
          </option>
          {judges.map((id) => (
            <option key={id} value={id}>
              {id}
              {edited.has(id) ? " (edited)" : ""}
            </option>
          ))}
        </select>
      </label>
      {loading && <RefreshCw className="w-3.5 h-3.5 animate-spin text-slate-400" />}
      <span className="text-slate-500 dark:text-slate-400">
        {value === HAND_EDITED
          ? "The weights come from a matrix changed on the Criteria Weights page. Choose here to go back to the experts."
          : scenario.judge_company_id
          ? `The weights, DEMATEL matrix and fuzzy ratings of ${scenario.judge_company_id}'s own 5 experts.`
          : `The average of every ${judgeName.slice(0, -1)}'s own 5 experts.`}
      </span>
      {errorMsg && <span className="w-full font-semibold text-rose-600 dark:text-rose-400">{errorMsg}</span>}
    </div>
  );
};
