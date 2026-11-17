import React, { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { ExpertAveragesResponse } from "../types/api";

const inputClass =
  "px-1.5 py-1 font-mono text-xs bg-slate-50 border border-slate-200 rounded focus:ring-1 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white";

export const ExpertAverageWeights: React.FC = () => {
  const { role, expertPanel, activeSeed } = useMCDM();
  // Start on the loaded scenario when there is one; the choices can still be changed by hand
  const [seed, setSeed] = useState(String(expertPanel && activeSeed !== null ? activeSeed : 42));
  const [data, setData] = useState<ExpertAveragesResponse | null>(null);
  const [year, setYear] = useState<number | null>(expertPanel?.year ?? null);
  const [industry, setIndustry] = useState<string | null>(expertPanel?.industry ?? null);

  // Follow every newly loaded scenario
  useEffect(() => {
    if (!expertPanel) return;
    if (activeSeed !== null) setSeed(String(activeSeed));
    setYear(expertPanel.year);
    setIndustry(expertPanel.industry);
  }, [expertPanel, activeSeed]);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const parsed = Number(seed);
    if (seed.trim() === "" || !Number.isInteger(parsed) || parsed < 0) {
      setData(null);
      setLoading(false);
      setErrorMsg("Seed must be a whole number, 0 or higher.");
      return;
    }

    let cancelled = false;
    setErrorMsg(null);
    setLoading(true);
    const timer = setTimeout(() => {
      api.getExpertAverages(role, parsed)
        .then((res) => {
          if (!cancelled) setData(res);
        })
        .catch((err) => {
          if (!cancelled) {
            setData(null);
            setErrorMsg(err.message || "Failed to load the expert weights.");
          }
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }, 300);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [role, seed]);

  const scenarios = data && data.entity_type === role ? data.scenarios : [];
  const years = Array.from(new Set(scenarios.map((s) => s.year)));
  const industries = Array.from(new Set(scenarios.map((s) => s.industry)));
  const activeYear = year ?? years[0];
  const activeIndustry = industry ?? industries[0];
  const scenario = scenarios.find((s) => s.year === activeYear && s.industry === activeIndustry);
  const showsLoadedScenario =
    expertPanel !== null && scenario?.scenario_id === expertPanel.scenarioId && seed === String(activeSeed);

  return (
    // Shown inside the Crisp AHP panel, styled like its other outputs
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Crisp AHP Output 3 · Expert Average Weights
          </h4>
          {showsLoadedScenario && (
            <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300">
              Loaded scenario
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-3 text-xs font-semibold text-slate-600 dark:text-slate-300">
          {loading && <RefreshCw className="w-3.5 h-3.5 animate-spin text-slate-400" />}
          <label className="flex items-center gap-1.5">
            <span>Seed</span>
            <input
              type="number"
              min={0}
              step={1}
              value={seed}
              onChange={(e) => setSeed(e.target.value)}
              className={`w-20 text-center ${inputClass}`}
            />
          </label>
          <label className="flex items-center gap-1.5">
            <span>Year</span>
            <select
              value={activeYear ?? ""}
              onChange={(e) => setYear(Number(e.target.value))}
              className={inputClass}
            >
              {years.map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-1.5">
            <span>Industry</span>
            <select
              value={activeIndustry ?? ""}
              onChange={(e) => setIndustry(e.target.value)}
              className={inputClass}
            >
              {industries.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <p className="text-[11px] text-slate-500">
        Each expert&apos;s <strong>crisp AHP</strong> (eigenvector) weight (columns are expert IDs, EXP-…) and their
        average, highest first: the AHP_Weights_Avg sheet of the generated dataset for this seed.{" "}
        {showsLoadedScenario
          ? "This is the loaded scenario, so this average is the Traditional AHP weights used for ranking. The comparison with the Fuzzy AHP average is at the bottom of the page."
          : "Shown for reference: another scenario doesn't change the weights on this page or the rankings."}
      </p>

      {errorMsg && (
        <div className="p-3 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          {errorMsg}
        </div>
      )}

      {scenario && (
        <div className={`border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800 ${loading ? "opacity-50" : ""}`}>
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr className="bg-blue-50/60 border-b border-slate-200 dark:bg-blue-950/30 dark:border-slate-700 text-slate-700 dark:text-slate-300">
                <th rowSpan={2} className="p-2 text-left font-bold">
                  <div>Criterion</div>
                  <div className="font-mono font-normal text-slate-500">{scenario.scenario_id}</div>
                </th>
                <th colSpan={scenario.experts.length} className="p-2 text-center font-bold text-blue-800 dark:text-blue-300">
                  Each Expert&apos;s Crisp AHP Weight
                </th>
                <th className="p-2 text-center font-bold border-l border-slate-200 dark:border-slate-700">Panel Average</th>
              </tr>
              <tr className="bg-blue-50/30 border-b border-slate-200 dark:bg-blue-950/20 dark:border-slate-700 text-slate-700 dark:text-slate-300">
                {scenario.experts.map((expert) => (
                  <th
                    key={expert.expert_id}
                    title={`${expert.expert_id} · ${expert.role}`}
                    className="p-2 text-right font-bold font-mono whitespace-nowrap"
                  >
                    {expert.expert_id.replace("EXP-", "")}
                  </th>
                ))}
                <th
                  className="p-2 text-right font-bold border-l border-slate-200 dark:border-slate-700"
                  title="Average of the experts' crisp AHP weights: AHP_Weights_Avg"
                >
                  Crisp AHP
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-800 dark:text-slate-200">
              {scenario.rows.map((row) => (
                <tr key={row.criterion} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="p-2 font-semibold">{row.criterion}</td>
                  {scenario.experts.map((expert) => (
                    <td key={expert.expert_id} className="p-2 text-right font-mono text-slate-600 dark:text-slate-400">
                      {row.expert_weights[expert.expert_id].toFixed(4)}
                    </td>
                  ))}
                  <td className="p-2 text-right font-mono font-bold text-blue-700 dark:text-blue-300 bg-blue-50/60 dark:bg-blue-950/30 border-l border-slate-200 dark:border-slate-700">
                    {row.avg_ahp_weight.toFixed(5)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
