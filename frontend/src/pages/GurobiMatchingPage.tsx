import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Play } from "lucide-react";
import { PageHeader } from "../components/PageHeader";
import { MatchingHistoryPanel } from "../components/MatchingHistoryPanel";
import {
  BipartiteMatchingDiagram,
  CapacityUsageVisual,
  MatchedPairsScoreChart,
  MatchingPipelineFlow,
  PairScoresHeatmap,
  QualityMeasuresVisual,
  TimingBreakdownVisual,
  UnmatchedVisual,
} from "../components/matching/GurobiMatchingVisuals";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { CapacitySetting, MatchingRun } from "../types/gurobiMatching";
import { WorkbookSettings } from "../types/api";
import { NavTab } from "../components/Sidebar";

const YEARS = [2018, 2019, 2020, 2021, 2022, 2023];
const CARD = "p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800";
const INPUT =
  "w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white";
const LABEL = "block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1";
const TITLE = "text-base font-bold text-slate-900 dark:text-white";

const METRIC_LABELS: Record<string, string> = {
  acceptable_pairs: "Acceptable pairs",
  matched_pairs: "Matched pairs",
  average_w: "Average combined score (w)",
  average_u: "Average buyer score (u)",
  average_v: "Average supplier score (v)",
  average_buyer_choice: "Average rank of the supplier for the buyer",
  average_supplier_choice: "Average rank of the buyer for the supplier",
  buyer_places_filled: "Buyer places filled",
  supplier_places_filled: "Supplier places filled",
  unmatched_buyers: "Unmatched buyers",
  unmatched_suppliers: "Unmatched suppliers",
};

const readable = (key: string) => key.charAt(0).toUpperCase() + key.slice(1).replace(/_/g, " ");

const Facts: React.FC<{ rows: Array<[string, React.ReactNode]> }> = ({ rows }) => (
  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-8 text-sm">
    {rows.map(([label, value]) => (
      <div key={label} className="flex justify-between gap-4 py-1.5 border-b border-slate-100 dark:border-slate-800">
        <dt className="text-slate-600 dark:text-slate-400">{label}</dt>
        <dd className="text-right font-medium text-slate-900 dark:text-white break-words min-w-0">{value}</dd>
      </div>
    ))}
  </dl>
);

const Section: React.FC<{ title: string; children: React.ReactNode }> = ({ title, children }) => (
  <details className={CARD}>
    <summary className={`${TITLE} cursor-pointer`}>{title}</summary>
    <div className="mt-4 overflow-x-auto">{children}</div>
  </details>
);

const Table: React.FC<{ head: string[]; rows: Array<Array<string | number>> }> = ({ head, rows }) => (
  <table className="w-full text-sm text-left">
    <thead>
      <tr className="border-b border-slate-200 dark:border-slate-700 text-xs text-slate-600 dark:text-slate-400">
        {head.map((h) => (
          <th key={h} className="py-2 pr-4 font-semibold">{h}</th>
        ))}
      </tr>
    </thead>
    <tbody>
      {rows.map((row, i) => (
        <tr key={i} className="border-b border-slate-100 dark:border-slate-800 text-slate-800 dark:text-slate-200">
          {row.map((cell, j) => (
            <td key={j} className="py-1.5 pr-4 tabular-nums whitespace-nowrap">{cell}</td>
          ))}
        </tr>
      ))}
    </tbody>
  </table>
);

const formatSideCapacity = (v: CapacitySetting, label: string) => {
  if (v == null) return `2 ${label} (default)`;
  if (typeof v === "number") return `up to ${v} ${label}`;
  const vals = Object.values(v);
  if (vals.length === 0) return `2 ${label} (default)`;
  const min = Math.min(...vals);
  const max = Math.max(...vals);
  return min === max ? `up to ${min} ${label}` : `custom per-company ${label} (${min}–${max})`;
};

const formatCapacitySummary = (q_b: CapacitySetting, q_s: CapacitySetting) =>
  `${formatSideCapacity(q_b, "suppliers per buyer")} and ${formatSideCapacity(q_s, "buyers per supplier")}`;

const RunDetail: React.FC<{ run: MatchingRun; onSaved: (run: MatchingRun) => void }> = ({ run, onSaved }) => {
  const [note, setNote] = useState(run.note);
  const [noteError, setNoteError] = useState<string | null>(null);
  const { result, inputs, error } = run;
  const industryOf = Object.fromEntries((inputs?.buyers ?? []).map((b) => [b.entity_id, b.industry]));
  const capacityRows = inputs
    ? [
        ...inputs.buyers.map((c) => [
          c.entity_id,
          "Buyer",
          c.company_size,
          c.qualified ? "Yes" : "No",
          inputs.effective_capacities?.buyer?.[c.entity_id] ??
            inputs.capacities?.buyer?.[c.entity_id] ??
            c.capacity ??
            (typeof run.request.q_b === "number" ? run.request.q_b : run.request.q_b?.[c.entity_id] ?? 2),
        ]),
        ...inputs.suppliers.map((c) => [
          c.entity_id,
          "Supplier",
          c.company_size,
          c.qualified ? "Yes" : "No",
          inputs.effective_capacities?.supplier?.[c.entity_id] ??
            inputs.capacities?.supplier?.[c.entity_id] ??
            c.capacity ??
            (typeof run.request.q_s === "number" ? run.request.q_s : run.request.q_s?.[c.entity_id] ?? 2),
        ]),
      ]
    : [];

  const saveNote = async () => {
    setNoteError(null);
    try {
      onSaved(await api.saveMatchingNote(run.id, note));
    } catch (e) {
      setNoteError((e as Error).message);
    }
  };

  return (
    <div className="space-y-4">
      <div className={CARD}>
        <h3 className={TITLE}>
          {run.status === "solved" && result ? `${result.pairs.length} pairs matched, Z = ${result.Z.toFixed(4)}` : "This matching failed"}
        </h3>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          {new Date(run.created_at).toLocaleString()} · {run.request.industry ?? "All industries"}, {run.request.year} · ω {run.request.omega} ·{" "}
          {formatCapacitySummary(run.request.q_b, run.request.q_s)}
          <br />
          Workbook: seed {run.request.seed}, {run.request.n_suppliers} suppliers, {run.request.n_buyers} buyers, {run.request.market_industry}
        </p>
        {run.history_error && <p className="mt-3 text-sm text-red-700 dark:text-red-400">{run.history_error}</p>}
        {error && (
          <div className="mt-4 p-3 rounded-xl bg-red-50 text-red-800 dark:bg-red-950/40 dark:text-red-300 text-sm">
            <p className="flex items-start gap-2 font-semibold">
              <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" /> {error.message}
            </p>
            <p className="mt-1">Failed at: {error.stage}</p>
          </div>
        )}
        {run.status === "solved" && result && (
          <p className="mt-3 text-sm text-slate-700 dark:text-slate-300">
            No blocking pairs.{" "}
            {result.other_optimal_matchings.length > 0
              ? `${result.other_optimal_matchings.length} other matching(s) have the same Z; the one with the highest buyer satisfaction is shown.`
              : "No other matching has the same Z."}
            {inputs && inputs.skipped_industries.length > 0 && ` Left out for having fewer than 2 qualified companies on a side: ${inputs.skipped_industries.join(", ")}.`}
          </p>
        )}
        <MatchingPipelineFlow run={run} />
        <div className="mt-4">
          <label htmlFor="run-note" className={LABEL}>Your note on this matching</label>
          <div className="flex gap-2">
            <input
              id="run-note"
              value={note}
              maxLength={2000}
              onChange={(e) => setNote(e.target.value)}
              placeholder="e.g. Good result, but too many suppliers are unmatched"
              className={INPUT}
            />
            <button
              type="button"
              onClick={saveNote}
              disabled={note.trim() === run.note}
              className="px-4 py-2 text-sm font-semibold rounded-lg bg-brand-600 text-white hover:bg-brand-700 disabled:opacity-50"
            >
              Save
            </button>
          </div>
          {noteError && <p className="mt-1 text-sm text-red-700 dark:text-red-400">The note was not saved: {noteError}</p>}
        </div>
      </div>

      {result && (
        <div className={`${CARD} overflow-x-auto`}>
          <h3 className={`${TITLE} mb-3`}>Matched pairs</h3>
          <BipartiteMatchingDiagram run={run} />
          <MatchedPairsScoreChart run={run} />
          <div className="max-h-96 overflow-y-auto">
          <Table
            head={["Industry", "Buyer", "Supplier", "u", "v", "w", "Buyer's choice", "Supplier's choice"]}
            rows={result.pairs.map((p) => [
              industryOf[p.buyer_id], p.buyer_id, p.supplier_id, p.u.toFixed(3), p.v.toFixed(3), p.w.toFixed(3),
              `#${p.supplier_is_buyers_choice}`, `#${p.buyer_is_suppliers_choice}`,
            ])}
          />
          </div>
        </div>
      )}

      {run.metrics && (
        <Section title="Quality measures">
          <QualityMeasuresVisual metrics={run.metrics} />
          <Facts
            rows={Object.entries(run.metrics).map(([k, v]) => [METRIC_LABELS[k] ?? readable(k), k.endsWith("places_filled") ? `${(v * 100).toFixed(0)}%` : v])}
          />
        </Section>
      )}
      {result && (
        <Section title={`Unmatched companies (${result.unmatched_buyers.length + result.unmatched_suppliers.length})`}>
          <UnmatchedVisual run={run} />
          <Facts rows={[["Buyers", result.unmatched_buyers.join(", ") || "None"], ["Suppliers", result.unmatched_suppliers.join(", ") || "None"]]} />
        </Section>
      )}
      {inputs && (
        <Section title="Input data used">
          <Facts
            rows={[
              ["Qualified buyers", `${inputs.buyers.filter((b) => b.qualified).length} of ${inputs.buyers.length}`],
              ["Qualified suppliers", `${inputs.suppliers.filter((s) => s.qualified).length} of ${inputs.suppliers.length}`],
              ["Terminated pairs", inputs.terminated_pairs.map((t) => `${t.buyer_id} and ${t.supplier_id} (${t.end_year})`).join(", ") || "None"],
              ["Input fingerprint", run.input_hash ?? "-"],
              ...Object.entries(inputs.assumptions).map(([k, v]): [string, React.ReactNode] => [readable(k), v]),
            ]}
          />
          <h4 className="mt-5 mb-1 text-sm font-semibold text-slate-900 dark:text-white">Company capacities ({capacityRows.length})</h4>
          <CapacityUsageVisual run={run} />
          <div className="max-h-72 overflow-y-auto">
            <Table
              head={["Entity", "Side", "Size", "Qualified", "Capacity"]}
              rows={capacityRows}
            />
          </div>
          <h4 className="mt-5 mb-1 text-sm font-semibold text-slate-900 dark:text-white">All pair scores ({inputs.pairs.length})</h4>
          <PairScoresHeatmap run={run} />
          <div className="max-h-80 overflow-y-auto">
            <Table
              head={["Buyer", "Supplier", "u", "v", "Status"]}
              rows={inputs.pairs.map((p) => [p.buyer_id, p.supplier_id, p.u.toFixed(3), p.v.toFixed(3), p.terminated ? "Terminated" : "Acceptable"])}
            />
          </div>
        </Section>
      )}
      <Section title="Solver and run details">
        <TimingBreakdownVisual timing={run.timing} />
        <Facts rows={[["Run ID", run.id], ...Object.entries({ ...run.solver, ...run.timing, ...run.environment }).map(([k, v]): [string, React.ReactNode] => [readable(k), v])]} />
      </Section>
      {error && (
        <Section title="Technical error details">
          <pre className="text-xs whitespace-pre-wrap break-words text-slate-700 dark:text-slate-300">{error.traceback}</pre>
        </Section>
      )}
    </div>
  );
};

export const GurobiMatchingPage: React.FC<{ onNavigateTab: (tab: NavTab) => void }> = ({ onNavigateTab }) => {
  const { generatorSizes } = useMCDM();
  const workbook: WorkbookSettings = {
    seed: generatorSizes.seed,
    tfn_delta: generatorSizes.tfnDelta,
    n_suppliers: generatorSizes.suppliers,
    n_buyers: generatorSizes.buyers,
    market_industry: generatorSizes.industry,
  };
  const queryClient = useQueryClient();
  const [form, setForm] = useState({ year: 2023, industry: "", omega: "0.5", q_b: "2", q_s: "2" });
  const [customBuyerCaps, setCustomBuyerCaps] = useState<Record<string, string>>({});
  const [customSupplierCaps, setCustomSupplierCaps] = useState<Record<string, string>>({});
  const [run, setRun] = useState<MatchingRun | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const workbookKey = `${workbook.seed}|${workbook.tfn_delta}|${workbook.n_suppliers}|${workbook.n_buyers}|${workbook.market_industry}`;
  useEffect(() => {
    setCustomBuyerCaps({});
    setCustomSupplierCaps({});
  }, [workbookKey]);

  const industries = useQuery({ queryKey: ["gurobi-matching-industries", workbook], queryFn: () => api.getMatchingIndustries(workbook, 2023) });
  const capacitiesPreview = useQuery({
    queryKey: ["matching-capacities-preview", workbook],
    queryFn: () =>
      api.getGeneratorSheetPreview("Matching_Capacities", {
        seed: workbook.seed,
        tfn_delta: workbook.tfn_delta,
        n_suppliers: workbook.n_suppliers,
        n_buyers: workbook.n_buyers,
        market_industry: workbook.market_industry,
        page_size: 1000,
      }),
  });
  const history = useQuery({ queryKey: ["matching-history"], queryFn: api.getMatchingHistory });
  const newest = history.data?.runs[0]?.id;

  const scopedRows = (capacitiesPreview.data?.rows ?? []).filter(
    (r) => !form.industry || String(r.industry) === form.industry
  );
  const buyerCapRows = scopedRows.filter((r) => String(r.entity_type) === "buyer");
  const supplierCapRows = scopedRows.filter((r) => String(r.entity_type) === "supplier");
  const customBuyerCount = buyerCapRows.filter(
    (r) => customBuyerCaps[String(r.entity_id)] !== undefined && customBuyerCaps[String(r.entity_id)] !== form.q_b
  ).length;
  const customSupplierCount = supplierCapRows.filter(
    (r) => customSupplierCaps[String(r.entity_id)] !== undefined && customSupplierCaps[String(r.entity_id)] !== form.q_s
  ).length;
  const customCount = customBuyerCount + customSupplierCount;

  const setCustomCap = (side: "buyer" | "supplier", entityId: string, value: string, sideDefault: string) => {
    const updater = side === "buyer" ? setCustomBuyerCaps : setCustomSupplierCaps;
    updater((prev) => {
      if (value === "" || value === sideDefault) {
        const next = { ...prev };
        delete next[entityId];
        return next;
      }
      return { ...prev, [entityId]: value };
    });
  };

  const open = async (id: string) => {
    setProblem(null);
    try {
      setRun(await api.getMatchingRun(id));
    } catch (e) {
      setProblem((e as Error).message);
    }
  };

  // Show the latest run when the page opens
  useEffect(() => {
    if (newest && !run && !busy) void open(newest);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [newest]);

  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [key]: key === "year" ? Number(e.target.value) : e.target.value }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setProblem(null);
    const buildSideCap = (
      rows: Array<Record<string, unknown>>,
      sideDefault: string,
      custom: Record<string, string>
    ): CapacitySetting => {
      const hasCustom = rows.some((r) => {
        const id = String(r.entity_id);
        return custom[id] !== undefined && custom[id] !== sideDefault;
      });
      if (hasCustom) {
        return Object.fromEntries(rows.map((r) => {
          const id = String(r.entity_id);
          return [id, Number(custom[id] ?? sideDefault)];
        }));
      }
      return sideDefault === "2" ? null : Number(sideDefault);
    };
    const settings = {
      ...workbook,
      year: form.year,
      industry: form.industry || null,
      omega: Number(form.omega),
      q_b: buildSideCap(buyerCapRows, form.q_b, customBuyerCaps),
      q_s: buildSideCap(supplierCapRows, form.q_s, customSupplierCaps),
    };
    try {
      setRun(await api.runMatching(settings));
    } catch (err) {
      setProblem(`The matching did not start, so it is not in the history: ${(err as Error).message}`);
    } finally {
      setBusy(false);
      void queryClient.invalidateQueries({ queryKey: ["matching-history"] });
    }
  };

  const numberField = (key: "omega" | "q_b" | "q_s", label: string, step: string) => (
    <div>
      <label htmlFor={`match-${key}`} className={LABEL}>{label}</label>
      <input id={`match-${key}`} type="number" required min={0} step={step} value={form[key]} onChange={set(key)} className={INPUT} />
    </div>
  );

  return (
    <div className="space-y-6 max-w-[1500px] mx-auto">
      <PageHeader
        title="Gurobi Matching"
        description="Match buyers with suppliers using the stable matching model. Every run is saved in the history, with its data, settings, result or error."
      />
      <div className="flex flex-col xl:flex-row gap-6 items-start">
        <div className="flex-1 min-w-0 w-full space-y-4">
          <form onSubmit={submit} className={CARD}>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              <div>
                <label htmlFor="match-year" className={LABEL}>Year</label>
                <select id="match-year" value={form.year} onChange={set("year")} className={INPUT}>
                  {YEARS.map((y) => <option key={y}>{y}</option>)}
                </select>
              </div>
              <div>
                <label htmlFor="match-industry" className={LABEL}>Industry</label>
                <select id="match-industry" value={form.industry} onChange={set("industry")} className={INPUT}>
                  <option value="">All industries</option>
                  {(industries.data ?? []).map((row) => <option key={row.industry}>{row.industry}</option>)}
                </select>
              </div>
              {numberField("omega", "Buyer weight ω (0 to 1)", "any")}
              {numberField("q_b", "Default suppliers per buyer", "1")}
              {numberField("q_s", "Default buyers per supplier", "1")}
            </div>
            <details className="mt-4 rounded-xl border border-slate-200 dark:border-slate-700 p-3">
              <summary className="cursor-pointer text-xs font-semibold text-slate-700 dark:text-slate-300">
                Customize per-company capacities (optional){customCount > 0 ? ` · ${customCount} customized` : ""}
              </summary>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600 dark:text-slate-400">
                <span>
                  Defaults to <strong>2</strong> per company in{" "}
                  <button type="button" onClick={() => onNavigateTab("generator")} className="font-semibold underline text-brand-600 dark:text-brand-300">
                    Data Generation → Matching_Capacities
                  </button>
                  . Override any individual company below.
                </span>
                {customCount > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setCustomBuyerCaps({});
                      setCustomSupplierCaps({});
                    }}
                    className="font-semibold text-brand-600 dark:text-brand-300 hover:underline"
                  >
                    Reset custom values
                  </button>
                )}
              </div>
              {capacitiesPreview.isLoading && (
                <p className="mt-3 text-xs text-slate-500">Loading companies…</p>
              )}
              {capacitiesPreview.error && (
                <p className="mt-3 text-xs text-red-700 dark:text-red-400">
                  Could not load Matching_Capacities: {(capacitiesPreview.error as Error).message}
                </p>
              )}
              {!capacitiesPreview.isLoading && !capacitiesPreview.error && (
                <div className="mt-3 grid grid-cols-1 lg:grid-cols-2 gap-4">
                  {(
                    [
                      { side: "buyer" as const, title: "Buyers", rows: buyerCapRows, custom: customBuyerCaps, sideDefault: form.q_b },
                      { side: "supplier" as const, title: "Suppliers", rows: supplierCapRows, custom: customSupplierCaps, sideDefault: form.q_s },
                    ]
                  ).map(({ side, title, rows, custom, sideDefault }) => (
                    <div key={side} className="max-h-60 overflow-y-auto border border-slate-100 dark:border-slate-800 rounded-lg">
                      <table className="w-full text-xs text-left">
                        <thead className="sticky top-0 bg-slate-50 dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-400">
                          <tr>
                            <th className="py-1.5 px-2 font-semibold">{title} ({rows.length})</th>
                            <th className="py-1.5 px-2 font-semibold">Size</th>
                            <th className="py-1.5 px-2 font-semibold w-24">Capacity</th>
                          </tr>
                        </thead>
                        <tbody>
                          {rows.map((r) => {
                            const id = String(r.entity_id);
                            const val = custom[id] ?? sideDefault;
                            return (
                              <tr key={id} className="border-b border-slate-100 dark:border-slate-800 text-slate-800 dark:text-slate-200">
                                <td className="py-1 px-2 font-mono whitespace-nowrap">{id}</td>
                                <td className="py-1 px-2 whitespace-nowrap">{String(r.company_size)}</td>
                                <td className="py-1 px-2">
                                  <input
                                    type="number"
                                    min={1}
                                    step={1}
                                    aria-label={`Capacity for ${id}`}
                                    value={val}
                                    onChange={(e) => setCustomCap(side, id, e.target.value, sideDefault)}
                                    className="w-20 px-2 py-1 text-xs bg-slate-50 border border-slate-200 rounded focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
                                  />
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  ))}
                </div>
              )}
            </details>
            <p className="mt-4 text-xs text-slate-600 dark:text-slate-400">
              Generated workbook: seed {workbook.seed}, {workbook.n_suppliers} suppliers, {workbook.n_buyers} buyers, {workbook.market_industry}.{" "}
              <button type="button" onClick={() => onNavigateTab("generator")} className="font-semibold underline text-brand-600 dark:text-brand-300">
                Change it on Data Generation
              </button>
            </p>
            <button
              type="submit"
              disabled={busy}
              className="mt-4 flex items-center gap-2 px-5 py-2.5 text-sm font-semibold rounded-lg bg-brand-600 text-white hover:bg-brand-700 disabled:opacity-60"
            >
              <Play className="w-4 h-4" /> {busy ? "Matching…" : "Run matching"}
            </button>
            {problem && <p role="alert" className="mt-3 text-sm text-red-700 dark:text-red-400">{problem}</p>}
          </form>
          {run && (
            <RunDetail
              key={run.id}
              run={run}
              onSaved={(saved) => {
                setRun(saved);
                void queryClient.invalidateQueries({ queryKey: ["matching-history"] });
              }}
            />
          )}
        </div>
        <MatchingHistoryPanel
          history={history.data}
          loadError={history.error ? history.error.message : null}
          selectedId={run?.id ?? null}
          onSelect={open}
        />
      </div>
    </div>
  );
};
