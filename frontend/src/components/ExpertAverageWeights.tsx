import React, { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { ExpertAveragesResponse } from "../types/api";

const inputClass =
  "px-1.5 py-1 font-mono text-xs bg-slate-50 border border-slate-200 rounded focus:ring-1 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white";

export const ExpertAverageWeights: React.FC = () => {
  const { role } = useMCDM();
  const [seed, setSeed] = useState("42");
  const [data, setData] = useState<ExpertAveragesResponse | null>(null);
  const [year, setYear] = useState<number | null>(null);
  const [industry, setIndustry] = useState<string | null>(null);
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

  return (
    <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-3">
        <h3 className="text-base font-bold text-slate-900 dark:text-white">Expert Average Weights</h3>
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

      <p className="text-xs text-slate-500">
        Several experts weight each criterion in every scenario. Average is the plain average of their AHP weights, the same values as the AHP_Weights_Avg sheet of the generated dataset for this seed. Shown for reference: it doesn't change the weights above or the rankings.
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
              <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700 text-slate-700 dark:text-slate-300">
                <th className="p-3 text-left font-bold">
                  <div>Criterion</div>
                  <div className="font-mono font-normal text-slate-500">{scenario.scenario_id}</div>
                </th>
                {scenario.experts.map((expert) => (
                  <th key={expert.expert_id} className="p-3 text-right font-bold whitespace-nowrap">
                    <div className="font-mono">{expert.expert_id}</div>
                    <div className="font-normal text-slate-500">{expert.role}</div>
                  </th>
                ))}
                <th className="p-3 text-right font-bold">Average</th>
                <th className="p-3 text-right font-bold">Experts</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-800 dark:text-slate-200">
              {scenario.rows.map((row) => (
                <tr key={row.criterion}>
                  <td className="p-3 font-semibold">{row.criterion}</td>
                  {scenario.experts.map((expert) => (
                    <td key={expert.expert_id} className="p-3 text-right font-mono">
                      {row.expert_weights[expert.expert_id].toFixed(4)}
                    </td>
                  ))}
                  <td className="p-3 text-right font-mono font-bold bg-emerald-50 dark:bg-emerald-950/40">
                    {row.avg_ahp_weight.toFixed(5)}
                  </td>
                  <td className="p-3 text-right font-mono">{row.expert_count}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="border-t border-slate-200 dark:border-slate-700 font-bold text-slate-700 dark:text-slate-300">
                <td className="p-3">Total</td>
                {scenario.experts.map((expert) => (
                  <td key={expert.expert_id} className="p-3 text-right font-mono">
                    {scenario.rows.reduce((sum, row) => sum + row.expert_weights[expert.expert_id], 0).toFixed(4)}
                  </td>
                ))}
                <td className="p-3 text-right font-mono bg-emerald-50 dark:bg-emerald-950/40">
                  {scenario.rows.reduce((sum, row) => sum + row.avg_ahp_weight, 0).toFixed(5)}
                </td>
                <td className="p-3" />
              </tr>
            </tfoot>
          </table>
        </div>
      )}
    </div>
  );
};
