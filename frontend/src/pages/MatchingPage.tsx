import React, { useEffect, useMemo, useRef, useState } from "react";
import { Play, RefreshCw, RotateCcw } from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { DEFAULT_MATCHING_SETTINGS, MatchingSettings } from "../lib/matchingSettings";
import { MatchingIndustry, MatchingMarketRequest, MatchingScoresResponse, MatchingSolveResponse, WorkbookSettings } from "../types/api";
import { NavTab } from "../components/Sidebar";
import { PageHeader } from "../components/PageHeader";
import { CompanyPlaces } from "../components/matching/CompanyPlaces";
import { JudgmentEditor } from "../components/matching/JudgmentEditor";
import { MatchResults } from "../components/matching/MatchResults";
import { MethodPanel } from "../components/matching/MethodPanel";
import { TerminatedPairsEditor } from "../components/matching/TerminatedPairsEditor";
import { METHOD_NAMES, NumberField, Section, inputClass, refusedIn } from "../components/matching/shared";

// The two years before the matching year are scored too, and the data start in 2018
const MATCHING_YEARS = [2020, 2021, 2022, 2023];

const ErrorBox: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
    {children}
  </div>
);

export const MatchingPage: React.FC<{ onNavigateTab: (tab: NavTab) => void }> = ({ onNavigateTab }) => {
  const { generatorSizes, matchingSettingsOf, updateMatchingSettings, saveJudgments } = useMCDM();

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
  const update = (change: Partial<Omit<MatchingSettings, "judgments">>) => updateMatchingSettings(workbook, change);

  const { year, industry, weightSource, yearWeights, judgments, method, buyerPlaces, supplierPlaces, companyPlaces, omega, solver, terminatedPairs } = settings;
  const marketRequest: MatchingMarketRequest = useMemo(
    () => ({
      ...workbook,
      year,
      ...(industry && { industry }),
      weight_source: weightSource,
      year_weights: yearWeights,
      judgment_edits: judgments,
    }),
    [workbook, year, industry, weightSource, yearWeights, judgments]
  );

  // The scores together with the request they answer, so a matching is never made from outdated ones
  const [scored, setScored] = useState<{ request: MatchingMarketRequest; market: MatchingScoresResponse } | null>(null);
  const [scoresError, setScoresError] = useState<string | null>(null);
  const [solution, setSolution] = useState<MatchingSolveResponse | null>(null);
  const [solveError, setSolveError] = useState<string | null>(null);
  const [solving, setSolving] = useState(false);
  const latestSolve = useRef(0);
  const solveController = useRef<AbortController | null>(null);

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
          setSolution(null);
          setScoresError(err.message || "Could not score the market.");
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
        // The scores request reports the same problem
        if (!cancelled) setIndustries([]);
      });
    return () => {
      cancelled = true;
    };
  }, [workbook, year]);
  const shownIndustry = industry ?? industries.find((row) => row.can_match)?.industry ?? industries[0]?.industry;

  const market = scored?.market ?? null;
  const scoring = scoresError === null && scored?.request !== marketRequest;

  // Any change to the inputs makes the previous matching outdated, so it is cleared until Run matching is pressed again
  useEffect(() => {
    latestSolve.current += 1;
    solveController.current?.abort();
    solveController.current = null;
    setSolving(false);
    setSolveError(null);
    setSolution(null);
  }, [scored, marketRequest, method, buyerPlaces, supplierPlaces, companyPlaces, omega, solver, terminatedPairs]);

  useEffect(
    () => () => {
      latestSolve.current += 1;
      solveController.current?.abort();
    },
    []
  );

  const runMatching = () => {
    if (!method || !scored || scored.request !== marketRequest || solving) return;
    const run = ++latestSolve.current;
    solveController.current?.abort();
    const controller = new AbortController();
    solveController.current = controller;
    setSolveError(null);
    setSolving(true);
    api
      .solveMatching(
        {
          ...marketRequest,
          method,
          buyer_places: buyerPlaces,
          supplier_places: supplierPlaces,
          company_places: companyPlaces,
          omega,
          solver,
          terminated_pairs: terminatedPairs,
        },
        controller.signal
      )
      .then((res) => {
        if (run === latestSolve.current && !controller.signal.aborted) setSolution(res);
      })
      .catch((err) => {
        if (controller.signal.aborted || run !== latestSolve.current) return;
        setSolution(null);
        setSolveError(err.message || "Could not match the market.");
      })
      .finally(() => {
        if (run === latestSolve.current && !controller.signal.aborted) {
          setSolving(false);
          if (solveController.current === controller) solveController.current = null;
        }
      });
  };

  const buyers = market?.buyers.map((c) => c.id) ?? [];
  const suppliers = market?.suppliers.map((c) => c.id) ?? [];
  const pairs = terminatedPairs ?? market?.terminated_pairs ?? [];
  const failedEarlier = market ? [...market.buyers, ...market.suppliers].filter((c) => c.failed_years.length > 0) : [];
  const total = yearWeights.reduce((sum, w) => sum + w, 0);
  const isChanged = settings !== DEFAULT_MATCHING_SETTINGS && JSON.stringify(settings) !== JSON.stringify(DEFAULT_MATCHING_SETTINGS);

  const handleReset = async () => {
    update({ ...DEFAULT_MATCHING_SETTINGS });
    await saveJudgments(workbook, []).catch((err) => setScoresError(err.message));
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <PageHeader
        title="Buyer–Supplier Matching"
        description="Every company ranks its possible partners with its own experts' weights. You choose the ranking method, press Run matching, and the market is matched so that no buyer and supplier would rather leave their partners for each other."
        actions={
          <>
            <button
              type="button"
              onClick={() => onNavigateTab("history")}
              className="flex items-center gap-2 px-4 py-2.5 text-xs font-bold text-white border rounded-xl bg-white/10 border-white/20 hover:bg-white/20"
            >
              <span>Solver history</span>
            </button>
            <button
              type="button"
              onClick={handleReset}
              disabled={!isChanged}
              className="flex items-center gap-2 px-4 py-2.5 text-xs font-bold text-white border rounded-xl bg-white/10 border-white/20 hover:bg-white/20 disabled:opacity-40"
            >
              <RotateCcw className="w-4 h-4" />
              <span>Reset everything on this page</span>
            </button>
          </>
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
            <span>Match the year</span>
            <select value={year} onChange={(e) => update({ year: Number(e.target.value) })} className={inputClass}>
              {MATCHING_YEARS.map((y) => (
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
                    onCommit={(value) => update({ yearWeights: yearWeights.map((w, k) => (k === i ? value : w)) })}
                  />
                </label>
              );
            })}
            {total > 0 && (
              <span className="font-normal text-slate-500 dark:text-slate-400">
                = {yearWeights.map((w) => `${Math.round((1000 * w) / total) / 10}%`).join(" / ")}
              </span>
            )}
          </div>
        </div>

        {market && (market.excluded.length > 0 || failedEarlier.length > 0) && (
          <ul className="space-y-1 text-xs text-slate-600 dark:text-slate-300">
            {market.excluded.length > 0 && (
              <li>
                <strong>Not in the {market.year} market:</strong> {market.excluded.map((c) => `${c.id} (${c.reason})`).join(", ")}.
              </li>
            )}
            {failedEarlier.length > 0 && (
              <li>
                <strong>Failed a gate earlier, so that year counts as 0:</strong>{" "}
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
          Ranking every company&apos;s partners with three methods over three years. The first time takes longer.
        </div>
      )}

      {market && (
        <>
          <Section
            number={2}
            title="Compare the ranking methods and choose one"
            description="The chosen method gives both sides' satisfaction: how much each buyer wants each supplier, and the reverse. Then press Run matching in step 3."
            busy={scoring}
          >
            <MethodPanel market={market} chosen={method} onChoose={(m) => update({ method: m })} refused={refusedIn(pairs, market.year)} />
          </Section>

          <Section
            number={3}
            title={method ? `Matching with ${METHOD_NAMES[method]}` : "Matching"}
            description="The 0–1 model finds the stable matching with the highest total satisfaction Z. Gale–Shapley finds the best stable matching for the side that proposes. Press Run matching to solve after choosing a method or changing any input."
            actions={
              <button
                type="button"
                onClick={runMatching}
                disabled={!method || !scored || scored.request !== marketRequest || scoring || solving}
                title={!method ? "Choose a ranking method in step 2 first" : scoring ? "Wait until scoring finishes" : "Solve the 0–1 model and both Gale–Shapley directions"}
                className="flex items-center gap-2 px-4 py-2 text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-500 rounded-xl transition-all shadow-md shadow-emerald-600/25 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {solving ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4 fill-current" />}
                <span>{solving ? "Matching..." : solution ? "Run matching again" : "Run matching"}</span>
              </button>
            }
            busy={scoring}
          >
            <div className="flex flex-wrap items-center gap-x-5 gap-y-3 text-xs font-semibold text-slate-600 dark:text-slate-300">
              <label className="flex items-center gap-1.5">
                <span>Suppliers each buyer can take</span>
                <NumberField label="Suppliers each buyer can take" value={buyerPlaces} min={0} max={500} onCommit={(v) => update({ buyerPlaces: v })} />
              </label>
              <label className="flex items-center gap-1.5">
                <span>Buyers each supplier can serve</span>
                <NumberField label="Buyers each supplier can serve" value={supplierPlaces} min={0} max={500} onCommit={(v) => update({ supplierPlaces: v })} />
              </label>
              <label className="flex items-center gap-1.5" title="ω: 0.5 counts both sides the same, 1 counts only the buyers">
                <span>Buyers&apos; share in Z (ω)</span>
                <NumberField label="Buyers' share in Z" value={omega} min={0} max={1} step={0.1} onCommit={(v) => update({ omega: v })} />
              </label>
              <label className="flex items-center gap-1.5" title="MILP engine for the 0–1 model; Gale–Shapley is unaffected. Gurobi uses the local Gurobi license.">
                <span>0–1 model solver</span>
                <select
                  aria-label="0-1 model solver"
                  value={solver}
                  onChange={(e) => update({ solver: e.target.value as MatchingSettings["solver"] })}
                  className={inputClass}
                >
                  <option value="highs">HiGHS (SciPy)</option>
                  <option value="gurobi">Gurobi</option>
                </select>
              </label>
            </div>
            <CompanyPlaces
              buyers={buyers}
              suppliers={suppliers}
              buyerPlaces={buyerPlaces}
              supplierPlaces={supplierPlaces}
              places={companyPlaces}
              onChange={(places) => update({ companyPlaces: places })}
            />
            {solveError && <ErrorBox>{solveError}</ErrorBox>}
            {!method && (
              <p className="p-4 text-sm text-center text-slate-600 border border-dashed border-slate-300 rounded-xl dark:text-slate-300 dark:border-slate-700">
                Choose a ranking method in step 2, then press Run matching to see the 0–1 model and both Gale–Shapley results.
              </p>
            )}
            {method && !solution && !solving && !scoring && !solveError && (
              <p className="p-4 text-sm text-center text-slate-600 border border-dashed border-slate-300 rounded-xl dark:text-slate-300 dark:border-slate-700">
                Press Run matching to compute the 0–1 model and both Gale–Shapley matchings with {METHOD_NAMES[method]}.
              </p>
            )}
            {solution && <MatchResults solution={solution} />}
          </Section>

          <Section
            number={4}
            title="Terminated pairs"
            description="A buyer and supplier whose relationship ended are not matched again from that year on. The matching uses this list when you press Run matching."
            busy={scoring}
          >
            <TerminatedPairsEditor
              pairs={pairs}
              buyers={[...buyers, ...market.excluded.filter((c) => c.entity_type === "buyer").map((c) => c.id)].sort()}
              suppliers={[...suppliers, ...market.excluded.filter((c) => c.entity_type === "supplier").map((c) => c.id)].sort()}
              year={market.year}
              isEdited={terminatedPairs !== null}
              onChange={(next) => update({ terminatedPairs: next })}
            />
          </Section>

          <Section
            number={5}
            title="Experts' judgments"
            description="Every company has 5 experts, each with a new matrix every year. A saved change is used here and on the Ranking, Weights and Compare pages. The generated workbook does not change."
          >
            <JudgmentEditor
              workbook={workbook}
              buyers={buyers}
              suppliers={suppliers}
              years={market.years}
              edits={judgments}
              onSave={(edits) => saveJudgments(workbook, edits)}
            />
          </Section>
        </>
      )}
    </div>
  );
};
