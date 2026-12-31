import React, { useEffect, useMemo, useState } from "react";
import { RefreshCw, RotateCcw } from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { DEFAULT_MATCHING_SETTINGS, MatchingSettings } from "../lib/matchingSettings";
import { MatchingIndustry, MatchingMarketRequest, MatchingScoresResponse, RankingMethod, WorkbookSettings } from "../types/api";
import { NavTab } from "../components/Sidebar";
import { PageHeader } from "../components/PageHeader";
import { METHODS, METHOD_NAMES, NumberField, Section, inputClass, tableHeadClass } from "../components/matching/shared";

// The two years before the target year are scored too, and the data start in 2018
const TARGET_YEARS = [2020, 2021, 2022, 2023];

const ErrorBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
    {children}
  </div>
);

export const MatchingPage: React.FC<{ onNavigateTab: (tab: NavTab) => void }> = ({ onNavigateTab }) => {
  const { generatorSizes, matchingSettingsOf, updateMatchingSettings } = useMCDM();

  const workbook: WorkbookSettings = useMemo(
    () => ({
      seed: generatorSizes.seed,
      tfn_delta: generatorSizes.tfnDelta,
      n_suppliers: generatorSizes.suppliers,
      n_buyers: generatorSizes.buyers,
      market_industry: generatorSizes.industry,
    }),
    [generatorSizes]
  );
  const settings = matchingSettingsOf(workbook);
  const update = (change: Partial<MatchingSettings>) => updateMatchingSettings(workbook, change);

  const { year, industry, weightSource, yearWeights, sortMethod } = settings;
  const marketRequest: MatchingMarketRequest = useMemo(
    () => ({
      ...workbook,
      year,
      ...(industry && { industry }),
      weight_source: weightSource,
      year_weights: yearWeights,
    }),
    [workbook, year, industry, weightSource, yearWeights]
  );

  const [scored, setScored] = useState<{ request: MatchingMarketRequest; market: MatchingScoresResponse } | null>(null);
  const [scoresError, setScoresError] = useState<string | null>(null);
  const [company, setCompany] = useState<string>("");

  useEffect(() => {
    let cancelled = false;
    setScoresError(null);
    const timer = setTimeout(() => {
      api
        .getMatchingScores(marketRequest)
        .then((market) => {
          if (!cancelled) setScored({ request: marketRequest, market });
        })
        .catch((err) => {
          if (cancelled) return;
          setScored(null);
          setScoresError(err.message || "Could not compute partner rankings.");
        });
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [marketRequest]);

  // Asked for separately, so another industry can be chosen when this one has too few companies
  const [industries, setIndustries] = useState<MatchingIndustry[]>([]);
  useEffect(() => {
    let cancelled = false;
    api
      .getMatchingIndustries(workbook, year)
      .then((rows) => {
        if (!cancelled) setIndustries(rows);
      })
      .catch(() => {
        if (!cancelled) setIndustries([]);
      });
    return () => {
      cancelled = true;
    };
  }, [workbook, year]);
  const shownIndustry = industry ?? industries.find((row) => row.can_match)?.industry ?? industries[0]?.industry;

  const market = scored?.market ?? null;
  const scoring = scoresError === null && scored?.request !== marketRequest;

  const buyers = market?.buyers.map((c) => c.id) ?? [];
  const suppliers = market?.suppliers.map((c) => c.id) ?? [];
  const shown = buyers.includes(company) || suppliers.includes(company) ? company : buyers[0] ?? "";
  const isBuyer = buyers.includes(shown);
  const partners = isBuyer ? suppliers : buyers;

  const scoresOf = (method: RankingMethod): number[] => {
    if (!market || !shown) return [];
    const { u, v } = market.scores[method];
    return isBuyer ? u[buyers.indexOf(shown)] : v.map((row) => row[suppliers.indexOf(shown)]);
  };
  // Equal scores go to the company listed first
  const ranksOf = (scores: number[]): number[] =>
    scores.map((score, i) => 1 + scores.filter((other, j) => other > score || (other === score && j < i)).length);

  const columns = METHODS.map((method) => {
    const scores = scoresOf(method);
    return { method, scores, ranks: ranksOf(scores) };
  });
  const sortBy = columns.find((c) => c.method === sortMethod) ?? columns[0];
  const order = partners.map((_, i) => i).sort((a, b) => sortBy.ranks[a] - sortBy.ranks[b]);

  const failedEarlier = market ? [...market.buyers, ...market.suppliers].filter((c) => c.failed_years.length > 0) : [];
  const total = yearWeights.reduce((sum, w) => sum + w, 0);
  const isChanged = JSON.stringify(settings) !== JSON.stringify(DEFAULT_MATCHING_SETTINGS);

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <PageHeader
        title="Partner Rankings"
        description="Every company ranks its potential partners on the other side using its own expert's AHP or Fuzzy AHP weights across TOPSIS, VIKOR, and Fuzzy TOPSIS."
        actions={
          <button
            type="button"
            onClick={() => update({ ...DEFAULT_MATCHING_SETTINGS })}
            disabled={!isChanged}
            className="flex items-center gap-2 px-4 py-2.5 text-xs font-bold text-white border rounded-xl bg-white/10 border-white/20 hover:bg-white/20 disabled:opacity-40"
          >
            <RotateCcw className="w-4 h-4" />
            <span>Reset settings</span>
          </button>
        }
      />

      <Section
        number={1}
        title="Market and years"
        description={
          <>
            Generated workbook: seed {workbook.seed}, {workbook.n_suppliers} suppliers, {workbook.n_buyers} buyers,{" "}
            {workbook.market_industry}.{" "}
            <button type="button" onClick={() => onNavigateTab("generator")} className="font-semibold underline text-brand-600 dark:text-brand-300">
              Change it on Data Generation
            </button>
          </>
        }
      >
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3 text-xs font-semibold text-slate-600 dark:text-slate-300">
          <label className="flex items-center gap-1.5">
            <span>Target year</span>
            <select value={year} onChange={(e) => update({ year: Number(e.target.value) })} className={inputClass}>
              {TARGET_YEARS.map((y) => (
                <option key={y}>{y}</option>
              ))}
            </select>
          </label>
          {industries.length > 1 && (
            <label className="flex items-center gap-1.5">
              <span>Industry</span>
              <select value={shownIndustry} onChange={(e) => update({ industry: e.target.value })} className={inputClass}>
                {industries.map((row) => (
                  <option key={row.industry} value={row.industry} disabled={!row.can_match}>
                    {row.industry} ({row.can_match ? `${row.buyers} buyers, ${row.suppliers} suppliers` : "too few companies"})
                  </option>
                ))}
              </select>
            </label>
          )}
          <label className="flex items-center gap-1.5">
            <span>Companies&apos; own weights</span>
            <select
              value={weightSource}
              onChange={(e) => update({ weightSource: e.target.value as MatchingSettings["weightSource"] })}
              className={inputClass}
            >
              <option value="fuzzy_ahp">Fuzzy AHP</option>
              <option value="crisp_ahp">AHP</option>
            </select>
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <span>How much each year counts</span>
            {yearWeights.map((weight, i) => {
              const scoredYear = year - yearWeights.length + 1 + i;
              return (
                <label key={i} className="flex items-center gap-1">
                  <span className="font-normal">{scoredYear}</span>
                  <NumberField
                    label={`Weight of ${scoredYear}`}
                    value={weight}
                    min={0}
                    max={100}
                    step={0.05}
                    onCommit={(v) => update({ yearWeights: yearWeights.map((old, j) => (j === i ? v : old)) })}
                  />
                </label>
              );
            })}
            {total > 0 && Math.abs(total - 1) > 1e-6 && (
              <span className="font-normal text-amber-600 dark:text-amber-400">
                (weights are normalized: {yearWeights.map((w) => `${Math.round((w / total) * 100)}%`).join(" / ")})
              </span>
            )}
            {total <= 0 && <span className="font-normal text-rose-600 dark:text-rose-400">(set at least one year above 0)</span>}
          </div>
        </div>

        {market && (
          <ul className="text-xs text-slate-600 dark:text-slate-300 space-y-1">
            <li>
              <strong>{market.industry}, {market.year}:</strong> {buyers.length} qualified buyers and {suppliers.length}{" "}
              qualified suppliers, scored over {market.years.join(", ")}.
            </li>
            {market.excluded.length > 0 && (
              <li>
                <strong>Excluded in {market.year}:</strong>{" "}
                {market.excluded.map((c) => `${c.id} (${c.reason})`).join(", ")}.
              </li>
            )}
            {failedEarlier.length > 0 && (
              <li>
                <strong>Failed a gate in an earlier year and scored 0 there:</strong>{" "}
                {failedEarlier.map((c) => `${c.id} (${c.failed_years.join(", ")})`).join(", ")}.
              </li>
            )}
          </ul>
        )}
      </Section>

      {scoresError && <ErrorBox>{scoresError}</ErrorBox>}
      {scoring && (
        <div className="flex items-center gap-2 px-4 py-3 text-xs font-semibold text-slate-600 bg-white border border-slate-200 rounded-xl dark:bg-slate-900 dark:border-slate-800 dark:text-slate-300">
          <RefreshCw className="w-4 h-4 animate-spin" />
          Ranking every company&apos;s partners with TOPSIS, VIKOR, and Fuzzy TOPSIS over three years. The first time takes longer.
        </div>
      )}

      {market && (
        <Section
          number={2}
          title="Partner rankings"
          description="Select any buyer to see how it ranks all suppliers, or any supplier to see how it ranks all buyers, using its own expert's weights across all scored years."
          busy={scoring}
        >
          <div className="flex flex-wrap items-center gap-x-5 gap-y-3 text-xs font-semibold text-slate-700 dark:text-slate-200">
            <label className="flex items-center gap-2">
              <span>Ranking made by</span>
              <select value={shown} onChange={(e) => setCompany(e.target.value)} className={inputClass}>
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
            <label className="flex items-center gap-2">
              <span>Sort by</span>
              <select
                value={sortMethod}
                onChange={(e) => update({ sortMethod: e.target.value as RankingMethod })}
                className={inputClass}
              >
                {METHODS.map((method) => (
                  <option key={method} value={method}>
                    {METHOD_NAMES[method]}
                  </option>
                ))}
              </select>
            </label>
            <span className="font-normal text-slate-500 dark:text-slate-400">
              with its own expert&apos;s weights, all scored years together
            </span>
          </div>

          <div className="border border-slate-200 rounded-xl overflow-auto max-h-[32rem] dark:border-slate-800">
            <table className="w-full text-xs">
              <thead className={`sticky top-0 ${tableHeadClass} bg-slate-100 dark:bg-slate-800`}>
                <tr>
                  <th className="p-2.5 text-left font-bold">{isBuyer ? "Supplier" : "Buyer"}</th>
                  {columns.map(({ method }) => (
                    <th key={method} className="p-2.5 text-right font-bold whitespace-nowrap">
                      {METHOD_NAMES[method]}
                      {method === sortMethod ? " ↓" : ""}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-200">
                {order.map((i) => (
                  <tr key={partners[i]} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="p-2.5 font-mono whitespace-nowrap">{partners[i]}</td>
                    {columns.map(({ method, scores, ranks }) => (
                      <td key={method} className="p-2.5 text-right font-mono whitespace-nowrap">
                        <strong>#{ranks[i]}</strong>{" "}
                        <span className="text-slate-500 dark:text-slate-400">{scores[i].toFixed(3)}</span>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      )}
    </div>
  );
};
