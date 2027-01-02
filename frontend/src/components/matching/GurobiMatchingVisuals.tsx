import React, { useMemo, useState } from "react";
import ReactECharts from "echarts-for-react";
import { ArrowRight, CheckCircle2, XCircle } from "lucide-react";
import { useTheme } from "../../context/ThemeContext";
import { MatchedPair, MatchingRun } from "../../types/gurobiMatching";

const SUB_CARD = "p-4 rounded-xl border border-slate-200/80 bg-slate-50/70 dark:border-slate-700/80 dark:bg-slate-800/40";
const MINI_LABEL = "text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400";

const getCapacityMap = (run: MatchingRun, side: "buyer" | "supplier"): Record<string, number> => {
  const companies = side === "buyer" ? run.inputs?.buyers ?? [] : run.inputs?.suppliers ?? [];
  const req = side === "buyer" ? run.request.q_b : run.request.q_s;
  const eff = side === "buyer" ? run.inputs?.effective_capacities?.buyer : run.inputs?.effective_capacities?.supplier;
  const base = side === "buyer" ? run.inputs?.capacities?.buyer : run.inputs?.capacities?.supplier;
  const out: Record<string, number> = {};
  for (const c of companies) {
    out[c.entity_id] =
      eff?.[c.entity_id] ??
      base?.[c.entity_id] ??
      c.capacity ??
      (typeof req === "number" ? req : req?.[c.entity_id] ?? 2);
  }
  return out;
};

const getUsedCounts = (pairs: MatchedPair[]) => {
  const buyers: Record<string, number> = {};
  const suppliers: Record<string, number> = {};
  for (const p of pairs) {
    buyers[p.buyer_id] = (buyers[p.buyer_id] ?? 0) + 1;
    suppliers[p.supplier_id] = (suppliers[p.supplier_id] ?? 0) + 1;
  }
  return { buyers, suppliers };
};

export const MatchingPipelineFlow: React.FC<{ run: MatchingRun }> = ({ run }) => {
  const { inputs, result, metrics, request } = run;
  const qualBuyers = (inputs?.buyers ?? []).filter((b) => b.qualified);
  const qualSuppliers = (inputs?.suppliers ?? []).filter((s) => s.qualified);
  const buyerCaps = getCapacityMap(run, "buyer");
  const supplierCaps = getCapacityMap(run, "supplier");
  const buyerSlots = qualBuyers.reduce((sum, b) => sum + (buyerCaps[b.entity_id] ?? 2), 0);
  const supplierSlots = qualSuppliers.reduce((sum, s) => sum + (supplierCaps[s.entity_id] ?? 2), 0);
  const totalPairs = inputs?.pairs.length ?? 0;
  const openPairs = (inputs?.pairs ?? []).filter((p) => !p.terminated).length;
  const terminatedInScope = totalPairs - openPairs;

  const isSolved = run.status === "solved" && result !== null;

  const steps = [
    {
      step: "1. Qualified Market",
      value: inputs ? `${qualBuyers.length} B × ${qualSuppliers.length} S` : "—",
      detail: inputs ? `of ${inputs.buyers.length} B, ${inputs.suppliers.length} S total` : "Not loaded",
      tone: "border-blue-200 bg-blue-50/70 dark:border-blue-800/70 dark:bg-blue-950/30",
    },
    {
      step: "2. Acceptable Pairs",
      value: inputs ? `${openPairs}` : "—",
      detail: inputs ? `${terminatedInScope} terminated barred` : "Not loaded",
      tone: "border-indigo-200 bg-indigo-50/70 dark:border-indigo-800/70 dark:bg-indigo-950/30",
    },
    {
      step: "3. Capacity Slots",
      value: inputs ? `${buyerSlots} B / ${supplierSlots} S` : "—",
      detail: "max partner places",
      tone: "border-purple-200 bg-purple-50/70 dark:border-purple-800/70 dark:bg-purple-950/30",
    },
    {
      step: "4. Stable Match",
      value: isSolved ? `${result.pairs.length} pairs` : "Failed",
      detail: isSolved ? `Z = ${result.Z.toFixed(4)} (ω = ${request.omega})` : run.error?.stage ?? "Check error",
      tone: isSolved
        ? "border-emerald-200 bg-emerald-50/70 dark:border-emerald-800/70 dark:bg-emerald-950/30"
        : "border-red-200 bg-red-50/70 dark:border-red-800/70 dark:bg-red-950/30",
    },
  ];

  return (
    <div className="mt-4 space-y-3">
      {isSolved && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className={SUB_CARD}>
            <div className={MINI_LABEL}>Matched pairs</div>
            <div className="mt-1 text-xl font-extrabold font-mono text-slate-900 dark:text-white">{result.pairs.length}</div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">
              {openPairs > 0 ? `${Math.round((result.pairs.length / openPairs) * 100)}% of acceptable pairs` : "—"}
            </div>
          </div>
          <div className={SUB_CARD}>
            <div className={MINI_LABEL}>Objective Z</div>
            <div className="mt-1 text-xl font-extrabold font-mono text-slate-900 dark:text-white">{result.Z.toFixed(4)}</div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">ω = {request.omega} (buyer weight)</div>
          </div>
          <div className={SUB_CARD}>
            <div className={MINI_LABEL}>Avg u / Avg v</div>
            <div className="mt-1 text-xl font-extrabold font-mono text-slate-900 dark:text-white">
              {metrics?.average_u != null ? metrics.average_u.toFixed(3) : "—"} / {metrics?.average_v != null ? metrics.average_v.toFixed(3) : "—"}
            </div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">buyer / supplier satisfaction</div>
          </div>
          <div className={SUB_CARD}>
            <div className={MINI_LABEL}>Stability</div>
            <div className="mt-1 flex items-center gap-1.5 text-lg font-extrabold text-emerald-700 dark:text-emerald-400">
              {result.check_problems.length === 0 ? (
                <>
                  <CheckCircle2 className="w-5 h-5" /> Stable
                </>
              ) : (
                <>
                  <XCircle className="w-5 h-5 text-red-600 dark:text-red-400" />
                  <span className="text-red-600 dark:text-red-400">{result.check_problems.length} issue(s)</span>
                </>
              )}
            </div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">0 blocking pairs verified</div>
          </div>
        </div>
      )}

      <div className="flex flex-col md:flex-row items-stretch md:items-center gap-2">
        {steps.map((s, idx) => (
          <React.Fragment key={s.step}>
            <div className={`flex-1 rounded-xl border px-3 py-2.5 ${s.tone}`}>
              <div className="text-[10px] font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">{s.step}</div>
              <div className="mt-0.5 text-sm font-extrabold font-mono text-slate-900 dark:text-white">{s.value}</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">{s.detail}</div>
            </div>
            {idx < steps.length - 1 && (
              <ArrowRight className="hidden md:block w-4 h-4 shrink-0 text-slate-400 dark:text-slate-500" />
            )}
          </React.Fragment>
        ))}
      </div>
    </div>
  );
};

export const BipartiteMatchingDiagram: React.FC<{ run: MatchingRun }> = ({ run }) => {
  const [hoverEdge, setHoverEdge] = useState<MatchedPair | null>(null);
  const [hoverNode, setHoverNode] = useState<string | null>(null);

  const buyers = useMemo(
    () => (run.inputs?.buyers ?? []).filter((b) => b.qualified).map((b) => b.entity_id).sort(),
    [run.inputs]
  );
  const suppliers = useMemo(
    () => (run.inputs?.suppliers ?? []).filter((s) => s.qualified).map((s) => s.entity_id).sort(),
    [run.inputs]
  );

  if (!run.result || !run.inputs) return null;

  if (Math.max(buyers.length, suppliers.length) > 60) {
    return (
      <div className={`${SUB_CARD} mb-4 text-xs text-slate-600 dark:text-slate-400`}>
        Bipartite matching diagram is hidden for markets with more than 60 qualified companies on a side ({buyers.length} buyers, {suppliers.length} suppliers). See the score chart and table below.
      </div>
    );
  }

  const buyerCaps = getCapacityMap(run, "buyer");
  const supplierCaps = getCapacityMap(run, "supplier");
  const used = getUsedCounts(run.result.pairs);

  const width = 760;
  const rowStep = 36;
  const padTop = 36;
  const padBottom = 20;
  const maxRows = Math.max(buyers.length, suppliers.length, 1);
  const contentHeight = Math.max(200, maxRows * rowStep);
  const height = padTop + contentHeight + padBottom;

  const leftX = 165;
  const rightX = width - 165;

  const yPos = (index: number, count: number) => {
    if (count <= 1) return padTop + contentHeight / 2;
    const step = contentHeight / count;
    return padTop + step * index + step / 2;
  };

  const buyerY = Object.fromEntries(buyers.map((id, i) => [id, yPos(i, buyers.length)]));
  const supplierY = Object.fromEntries(suppliers.map((id, i) => [id, yPos(i, suppliers.length)]));

  const isEdgeHighlighted = (p: MatchedPair) => {
    if (hoverEdge) return hoverEdge.buyer_id === p.buyer_id && hoverEdge.supplier_id === p.supplier_id;
    if (hoverNode) return p.buyer_id === hoverNode || p.supplier_id === hoverNode;
    return true;
  };

  const isNodeActive = (id: string) => {
    if (!hoverEdge && !hoverNode) return true;
    if (hoverNode === id) return true;
    if (hoverEdge) return hoverEdge.buyer_id === id || hoverEdge.supplier_id === id;
    if (hoverNode) {
      return (run.result?.pairs ?? []).some(
        (p) => (p.buyer_id === hoverNode && p.supplier_id === id) || (p.supplier_id === hoverNode && p.buyer_id === id)
      );
    }
    return false;
  };

  const statusText = hoverEdge
    ? `${hoverEdge.buyer_id} ↔ ${hoverEdge.supplier_id} · u = ${hoverEdge.u.toFixed(3)}, v = ${hoverEdge.v.toFixed(3)}, w = ${hoverEdge.w.toFixed(3)} · Buyer #${hoverEdge.supplier_is_buyers_choice} / Supplier #${hoverEdge.buyer_is_suppliers_choice}`
    : hoverNode
      ? `${hoverNode}: ${(used.buyers[hoverNode] ?? used.suppliers[hoverNode] ?? 0)} / ${(buyerCaps[hoverNode] ?? supplierCaps[hoverNode] ?? 2)} places used`
      : `Hover any company or link to inspect scores and ranks (${run.result.pairs.length} links shown)`;

  return (
    <div className={`${SUB_CARD} mb-4`}>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
          Bipartite Matching Diagram
        </h4>
        <div className="text-xs font-mono text-slate-600 dark:text-slate-300 truncate">{statusText}</div>
      </div>
      <div className="overflow-x-auto">
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full max-w-[780px] mx-auto block select-none">
          <text x={leftX - 16} y={18} textAnchor="end" className="fill-slate-500 dark:fill-slate-400 text-[11px] font-bold">
            BUYERS ({buyers.length})
          </text>
          <text x={rightX + 16} y={18} textAnchor="start" className="fill-slate-500 dark:fill-slate-400 text-[11px] font-bold">
            SUPPLIERS ({suppliers.length})
          </text>

          {run.result.pairs.map((p) => {
            const y1 = buyerY[p.buyer_id];
            const y2 = supplierY[p.supplier_id];
            if (y1 === undefined || y2 === undefined) return null;
            const active = isEdgeHighlighted(p);
            const cx1 = leftX + 120;
            const cx2 = rightX - 120;
            const strokeWidth = active && (hoverEdge || hoverNode) ? 3.2 : 1.6 + p.w * 1.6;
            return (
              <path
                key={`${p.buyer_id}-${p.supplier_id}`}
                d={`M ${leftX} ${y1} C ${cx1} ${y1}, ${cx2} ${y2}, ${rightX} ${y2}`}
                fill="none"
                stroke={active ? "#0ea5e9" : "#94a3b8"}
                strokeOpacity={active ? (hoverEdge || hoverNode ? 0.95 : 0.72) : 0.16}
                strokeWidth={strokeWidth}
                className="transition-all duration-150 cursor-pointer"
                onMouseEnter={() => setHoverEdge(p)}
                onMouseLeave={() => setHoverEdge(null)}
              />
            );
          })}

          {buyers.map((id) => {
            const y = buyerY[id];
            const count = used.buyers[id] ?? 0;
            const cap = buyerCaps[id] ?? 2;
            const active = isNodeActive(id);
            const unmatched = count === 0;
            return (
              <g
                key={id}
                opacity={active ? 1 : 0.35}
                className="cursor-pointer transition-opacity duration-150"
                onMouseEnter={() => setHoverNode(id)}
                onMouseLeave={() => setHoverNode(null)}
              >
                <rect
                  x={12}
                  y={y - 12}
                  width={leftX - 18}
                  height={24}
                  rx={6}
                  className={
                    unmatched
                      ? "fill-slate-100 stroke-slate-300 dark:fill-slate-800 dark:stroke-slate-600"
                      : count >= cap
                        ? "fill-emerald-50 stroke-emerald-400 dark:fill-emerald-950/60 dark:stroke-emerald-600"
                        : "fill-sky-50 stroke-sky-400 dark:fill-sky-950/60 dark:stroke-sky-600"
                  }
                  strokeWidth={1.2}
                />
                <text x={22} y={y + 4} className="fill-slate-800 dark:fill-slate-100 text-[11px] font-mono font-semibold">
                  {id}
                </text>
                <text
                  x={leftX - 16}
                  y={y + 4}
                  textAnchor="end"
                  className="fill-slate-500 dark:fill-slate-300 text-[10px] font-mono"
                >
                  {count}/{cap}
                </text>
                <circle cx={leftX} cy={y} r={4} className={unmatched ? "fill-slate-400" : "fill-sky-500"} />
              </g>
            );
          })}

          {suppliers.map((id) => {
            const y = supplierY[id];
            const count = used.suppliers[id] ?? 0;
            const cap = supplierCaps[id] ?? 2;
            const active = isNodeActive(id);
            const unmatched = count === 0;
            return (
              <g
                key={id}
                opacity={active ? 1 : 0.35}
                className="cursor-pointer transition-opacity duration-150"
                onMouseEnter={() => setHoverNode(id)}
                onMouseLeave={() => setHoverNode(null)}
              >
                <circle cx={rightX} cy={y} r={4} className={unmatched ? "fill-slate-400" : "fill-emerald-500"} />
                <rect
                  x={rightX + 6}
                  y={y - 12}
                  width={leftX - 18}
                  height={24}
                  rx={6}
                  className={
                    unmatched
                      ? "fill-slate-100 stroke-slate-300 dark:fill-slate-800 dark:stroke-slate-600"
                      : count >= cap
                        ? "fill-emerald-50 stroke-emerald-400 dark:fill-emerald-950/60 dark:stroke-emerald-600"
                        : "fill-sky-50 stroke-sky-400 dark:fill-sky-950/60 dark:stroke-sky-600"
                  }
                  strokeWidth={1.2}
                />
                <text x={rightX + 16} y={y + 4} className="fill-slate-800 dark:fill-slate-100 text-[11px] font-mono font-semibold">
                  {id}
                </text>
                <text
                  x={width - 22}
                  y={y + 4}
                  textAnchor="end"
                  className="fill-slate-500 dark:fill-slate-300 text-[10px] font-mono"
                >
                  {count}/{cap}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className="mt-2 flex flex-wrap gap-4 text-[11px] text-slate-500 dark:text-slate-400">
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded-sm bg-emerald-100 border border-emerald-400 dark:bg-emerald-950 dark:border-emerald-600" /> Full capacity
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded-sm bg-sky-100 border border-sky-400 dark:bg-sky-950 dark:border-sky-600" /> Partially matched
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-2.5 h-2.5 rounded-sm bg-slate-100 border border-slate-300 dark:bg-slate-800 dark:border-slate-600" /> Unmatched
        </span>
        <span>Line thickness reflects combined score (w).</span>
      </div>
    </div>
  );
};

export const MatchedPairsScoreChart: React.FC<{ run: MatchingRun }> = ({ run }) => {
  const { theme } = useTheme();
  const isDark = theme === "dark";

  if (!run.result || run.result.pairs.length === 0) return null;

  const sorted = [...run.result.pairs].sort((a, b) => b.w - a.w);
  const shown = sorted.slice(0, 25);
  const labels = shown.map((p) => `${p.buyer_id.replace("BUY-", "B")}–${p.supplier_id.replace("SUP-", "S")}`);
  const textColor = isDark ? "#cbd5e1" : "#475569";
  const gridColor = isDark ? "#334155" : "#e2e8f0";

  const option = {
    backgroundColor: "transparent",
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      backgroundColor: isDark ? "#0f172a" : "#ffffff",
      borderColor: isDark ? "#334155" : "#cbd5e1",
      textStyle: { color: isDark ? "#f1f5f9" : "#0f172a", fontSize: 12 },
    },
    legend: {
      top: 0,
      textStyle: { color: textColor, fontSize: 11 },
    },
    grid: { left: 42, right: 16, top: 34, bottom: shown.length > 8 ? 64 : 42 },
    xAxis: {
      type: "category",
      data: labels,
      axisLabel: { color: textColor, fontSize: 10, rotate: shown.length > 8 ? 35 : 0 },
      axisLine: { lineStyle: { color: gridColor } },
    },
    yAxis: {
      type: "value",
      min: 0,
      max: 1,
      axisLabel: { color: textColor, fontSize: 10 },
      splitLine: { lineStyle: { color: gridColor, type: "dashed" } },
    },
    series: [
      {
        name: "u (Buyer)",
        type: "bar",
        data: shown.map((p) => Number(p.u.toFixed(3))),
        itemStyle: { color: "#0ea5e9", borderRadius: [3, 3, 0, 0] },
      },
      {
        name: "v (Supplier)",
        type: "bar",
        data: shown.map((p) => Number(p.v.toFixed(3))),
        itemStyle: { color: "#10b981", borderRadius: [3, 3, 0, 0] },
      },
      {
        name: "w (Combined)",
        type: "bar",
        data: shown.map((p) => Number(p.w.toFixed(3))),
        itemStyle: { color: "#6366f1", borderRadius: [3, 3, 0, 0] },
      },
    ],
  };

  return (
    <div className={`${SUB_CARD} mb-4`}>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
          Matched Pair Scores (u, v, w)
        </h4>
        {sorted.length > shown.length && (
          <span className="text-[11px] text-slate-500 dark:text-slate-400">
            Showing top {shown.length} of {sorted.length} pairs by w
          </span>
        )}
      </div>
      <ReactECharts option={option} style={{ height: 240, width: "100%" }} notMerge />
    </div>
  );
};

const ProgressRow: React.FC<{ label: string; value: number; display: string; colorClass: string }> = ({
  label,
  value,
  display,
  colorClass,
}) => {
  const pct = Math.max(0, Math.min(100, value * 100));
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="text-slate-600 dark:text-slate-300">{label}</span>
        <span className="font-mono font-semibold text-slate-900 dark:text-white">{display}</span>
      </div>
      <div className="h-2.5 w-full rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
        <div className={`h-full rounded-full transition-all duration-300 ${colorClass}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
};

export const QualityMeasuresVisual: React.FC<{ metrics: Record<string, number> }> = ({ metrics }) => (
  <div className="mb-4 grid grid-cols-1 md:grid-cols-2 gap-4">
    <div className={`${SUB_CARD} space-y-3`}>
      <h4 className={MINI_LABEL}>Capacity Utilization</h4>
      <ProgressRow
        label="Buyer places filled"
        value={metrics.buyer_places_filled ?? 0}
        display={`${((metrics.buyer_places_filled ?? 0) * 100).toFixed(1)}%`}
        colorClass="bg-sky-500"
      />
      <ProgressRow
        label="Supplier places filled"
        value={metrics.supplier_places_filled ?? 0}
        display={`${((metrics.supplier_places_filled ?? 0) * 100).toFixed(1)}%`}
        colorClass="bg-emerald-500"
      />
    </div>
    <div className={`${SUB_CARD} space-y-3`}>
      <h4 className={MINI_LABEL}>Satisfaction Averages (0–1)</h4>
      <ProgressRow
        label="Average buyer score (u)"
        value={metrics.average_u ?? 0}
        display={(metrics.average_u ?? 0).toFixed(3)}
        colorClass="bg-sky-500"
      />
      <ProgressRow
        label="Average supplier score (v)"
        value={metrics.average_v ?? 0}
        display={(metrics.average_v ?? 0).toFixed(3)}
        colorClass="bg-emerald-500"
      />
      <ProgressRow
        label="Average combined score (w)"
        value={metrics.average_w ?? 0}
        display={(metrics.average_w ?? 0).toFixed(3)}
        colorClass="bg-indigo-500"
      />
    </div>
  </div>
);

export const UnmatchedVisual: React.FC<{ run: MatchingRun }> = ({ run }) => {
  if (!run.result || !run.inputs) return null;
  const qualBuyers = run.inputs.buyers.filter((b) => b.qualified).length;
  const qualSuppliers = run.inputs.suppliers.filter((s) => s.qualified).length;
  const unmatchedB = run.result.unmatched_buyers.length;
  const unmatchedS = run.result.unmatched_suppliers.length;

  const rows = [
    { label: "Buyers", total: qualBuyers, matched: Math.max(0, qualBuyers - unmatchedB), unmatched: unmatchedB },
    { label: "Suppliers", total: qualSuppliers, matched: Math.max(0, qualSuppliers - unmatchedS), unmatched: unmatchedS },
  ];

  return (
    <div className={`${SUB_CARD} mb-4 space-y-3`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className={MINI_LABEL}>Matched vs Unmatched Companies</h4>
        <div className="flex items-center gap-3 text-[11px] text-slate-500 dark:text-slate-400">
          <span className="flex items-center gap-1">
            <span className="inline-block w-2.5 h-2.5 rounded-sm bg-emerald-500" /> Matched
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block w-2.5 h-2.5 rounded-sm bg-amber-400" /> Unmatched
          </span>
        </div>
      </div>
      {rows.map((r) => {
        const matchedPct = r.total > 0 ? (r.matched / r.total) * 100 : 0;
        const unmatchedPct = r.total > 0 ? (r.unmatched / r.total) * 100 : 0;
        return (
          <div key={r.label} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-700 dark:text-slate-200">{r.label} ({r.total} qualified)</span>
              <span className="font-mono text-slate-600 dark:text-slate-300">
                {r.matched} matched ({matchedPct.toFixed(0)}%) · {r.unmatched} unmatched ({unmatchedPct.toFixed(0)}%)
              </span>
            </div>
            <div className="h-3 w-full rounded-full overflow-hidden flex bg-slate-200 dark:bg-slate-700">
              {matchedPct > 0 && <div className="h-full bg-emerald-500" style={{ width: `${matchedPct}%` }} />}
              {unmatchedPct > 0 && <div className="h-full bg-amber-400" style={{ width: `${unmatchedPct}%` }} />}
            </div>
          </div>
        );
      })}
    </div>
  );
};

export const CapacityUsageVisual: React.FC<{ run: MatchingRun }> = ({ run }) => {
  if (!run.inputs) return null;
  const used = getUsedCounts(run.result?.pairs ?? []);
  const buyerCaps = getCapacityMap(run, "buyer");
  const supplierCaps = getCapacityMap(run, "supplier");
  const buyers = run.inputs.buyers.filter((b) => b.qualified);
  const suppliers = run.inputs.suppliers.filter((s) => s.qualified);

  const renderSide = (title: string, items: typeof buyers, caps: Record<string, number>, usedMap: Record<string, number>) => (
    <div className={`${SUB_CARD} space-y-2 max-h-60 overflow-y-auto`}>
      <h4 className={MINI_LABEL}>{title} ({items.length})</h4>
      {items.map((c) => {
        const cap = caps[c.entity_id] ?? 2;
        const count = usedMap[c.entity_id] ?? 0;
        const pct = cap > 0 ? Math.min(100, (count / cap) * 100) : 0;
        const color = count >= cap ? "bg-emerald-500" : count > 0 ? "bg-sky-500" : "bg-slate-400";
        return (
          <div key={c.entity_id} className="grid grid-cols-[92px_1fr_44px] items-center gap-2 text-xs">
            <span className="font-mono text-slate-700 dark:text-slate-200 truncate">{c.entity_id}</span>
            <div className="h-2 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
              <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
            </div>
            <span className="font-mono text-right text-slate-600 dark:text-slate-300">{count}/{cap}</span>
          </div>
        );
      })}
    </div>
  );

  return (
    <div className="mt-4 mb-3 grid grid-cols-1 md:grid-cols-2 gap-4">
      {renderSide("Buyer capacity used", buyers, buyerCaps, used.buyers)}
      {renderSide("Supplier capacity used", suppliers, supplierCaps, used.suppliers)}
    </div>
  );
};

export const PairScoresHeatmap: React.FC<{ run: MatchingRun }> = ({ run }) => {
  const { theme } = useTheme();
  const isDark = theme === "dark";
  const [metric, setMetric] = useState<"w" | "u" | "v">("w");

  if (!run.inputs) return null;

  const buyers = [...new Set(run.inputs.pairs.map((p) => p.buyer_id))].sort();
  const suppliers = [...new Set(run.inputs.pairs.map((p) => p.supplier_id))].sort();

  if (buyers.length === 0 || suppliers.length === 0) return null;

  if (buyers.length > 25 || suppliers.length > 25) {
    return (
      <div className={`${SUB_CARD} mt-4 mb-3 text-xs text-slate-600 dark:text-slate-400`}>
        Pair score heatmap is hidden for markets larger than 25×25 ({buyers.length}×{suppliers.length}). Inspect all pairs in the table below.
      </div>
    );
  }

  const matchedSet = new Set((run.result?.pairs ?? []).map((p) => `${p.buyer_id}|${p.supplier_id}`));
  const omega = run.request.omega;
  const textColor = isDark ? "#cbd5e1" : "#475569";

  const data = run.inputs.pairs.map((p) => {
    const val = metric === "u" ? p.u : metric === "v" ? p.v : omega * p.u + (1 - omega) * p.v;
    const isMatched = matchedSet.has(`${p.buyer_id}|${p.supplier_id}`);
    return {
      value: [suppliers.indexOf(p.supplier_id), buyers.indexOf(p.buyer_id), Number(val.toFixed(3))],
      isMatched,
      terminated: p.terminated,
      buyer_id: p.buyer_id,
      supplier_id: p.supplier_id,
      u: p.u,
      v: p.v,
    };
  });

  const option = {
    backgroundColor: "transparent",
    tooltip: {
      position: "top",
      backgroundColor: isDark ? "#0f172a" : "#ffffff",
      borderColor: isDark ? "#334155" : "#cbd5e1",
      textStyle: { color: isDark ? "#f1f5f9" : "#0f172a", fontSize: 12 },
      formatter: (params: { data: { buyer_id: string; supplier_id: string; u: number; v: number; value: number[]; isMatched: boolean; terminated: boolean } }) => {
        const d = params.data;
        const status = d.isMatched ? "Matched ★" : d.terminated ? "Terminated ×" : "Acceptable";
        return `${d.buyer_id} ↔ ${d.supplier_id}<br/>${metric}: <b>${d.value[2].toFixed(3)}</b> (u=${d.u.toFixed(3)}, v=${d.v.toFixed(3)})<br/>${status}`;
      },
    },
    grid: { left: 72, right: 48, top: 12, bottom: 52 },
    xAxis: {
      type: "category",
      data: suppliers.map((s) => s.replace("SUP-", "S")),
      axisLabel: { color: textColor, fontSize: 10, rotate: suppliers.length > 10 ? 35 : 0 },
    },
    yAxis: {
      type: "category",
      data: buyers.map((b) => b.replace("BUY-", "B")),
      axisLabel: { color: textColor, fontSize: 10 },
    },
    visualMap: {
      min: 0,
      max: 1,
      orient: "vertical",
      right: 0,
      top: "center",
      itemHeight: 110,
      textStyle: { color: textColor, fontSize: 10 },
      inRange: {
        color: isDark ? ["#1e293b", "#0369a1", "#10b981"] : ["#f1f5f9", "#7dd3fc", "#059669"],
      },
    },
    series: [
      {
        type: "heatmap",
        data,
        label: {
          show: true,
          fontSize: 10,
          formatter: (params: { data: { isMatched: boolean; terminated: boolean; value: number[] } }) => {
            if (params.data.isMatched) return "★";
            if (params.data.terminated) return "×";
            return buyers.length <= 8 && suppliers.length <= 15 ? params.data.value[2].toFixed(2) : "";
          },
          color: (params: { data: { isMatched: boolean; terminated: boolean } }) =>
            params.data.isMatched ? "#fef08a" : params.data.terminated ? "#ef4444" : isDark ? "#f8fafc" : "#0f172a",
        },
        itemStyle: {
          borderColor: isDark ? "#0f172a" : "#ffffff",
          borderWidth: 1,
        },
      },
    ],
  };

  return (
    <div className={`${SUB_CARD} mt-4 mb-3`}>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <div>
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Pair Scores Heatmap ({buyers.length}×{suppliers.length})
          </h4>
          <p className="text-[11px] text-slate-500 dark:text-slate-400">★ matched pair · × terminated pair</p>
        </div>
        <div className="flex rounded-lg p-0.5 bg-slate-200/80 dark:bg-slate-700/80">
          {(["w", "u", "v"] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setMetric(m)}
              className={`px-2.5 py-1 text-xs font-semibold rounded-md transition-colors ${
                metric === m
                  ? "bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-white"
                  : "text-slate-600 dark:text-slate-300"
              }`}
            >
              {m}
            </button>
          ))}
        </div>
      </div>
      <ReactECharts option={option} style={{ height: Math.max(210, buyers.length * 36 + 70), width: "100%" }} notMerge />
    </div>
  );
};

export const TimingBreakdownVisual: React.FC<{ timing: Record<string, number> }> = ({ timing }) => {
  const inputSec = timing.input_seconds ?? 0;
  const solveSec = timing.solve_seconds ?? 0;
  const totalSec = timing.total_seconds ?? inputSec + solveSec;
  const otherSec = Math.max(0, totalSec - inputSec - solveSec);
  const denom = Math.max(totalSec, 1e-6);

  const segments = [
    { label: "Input prep", seconds: inputSec, pct: (inputSec / denom) * 100, color: "bg-sky-500" },
    { label: "Gurobi solve", seconds: solveSec, pct: (solveSec / denom) * 100, color: "bg-emerald-500" },
    { label: "Other / save", seconds: otherSec, pct: (otherSec / denom) * 100, color: "bg-slate-400" },
  ];

  return (
    <div className={`${SUB_CARD} mb-4 space-y-2.5`}>
      <div className="flex items-center justify-between gap-2">
        <h4 className={MINI_LABEL}>Runtime Breakdown</h4>
        <span className="text-xs font-mono font-semibold text-slate-900 dark:text-white">
          Total: {totalSec.toFixed(3)}s
        </span>
      </div>
      <div className="h-3.5 w-full rounded-full overflow-hidden flex bg-slate-200 dark:bg-slate-700">
        {segments.map((s) =>
          s.pct > 0 ? <div key={s.label} className={`h-full ${s.color}`} style={{ width: `${s.pct}%` }} title={`${s.label}: ${s.seconds.toFixed(3)}s`} /> : null
        )}
      </div>
      <div className="flex flex-wrap gap-4 text-xs text-slate-600 dark:text-slate-300">
        {segments.map((s) => (
          <span key={s.label} className="flex items-center gap-1.5 font-mono">
            <span className={`inline-block w-2.5 h-2.5 rounded-sm ${s.color}`} />
            {s.label}: {s.seconds.toFixed(3)}s ({s.pct.toFixed(0)}%)
          </span>
        ))}
      </div>
    </div>
  );
};
