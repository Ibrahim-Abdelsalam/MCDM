import React from "react";
import ReactECharts from "echarts-for-react";
import { ArrowRight } from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { SheetSummary, WorkbookOverview } from "../types/api";

interface WorkbookVisualOverviewProps {
  overview: WorkbookOverview;
  sheets: SheetSummary[];
}

const SUB_CARD = "p-4 rounded-xl border border-slate-200/80 bg-slate-50/70 dark:border-slate-700/80 dark:bg-slate-800/40";
const MINI_LABEL = "text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400";

export const WorkbookVisualOverview: React.FC<WorkbookVisualOverviewProps> = ({ overview, sheets }) => {
  const { theme } = useTheme();
  const isDark = theme === "dark";

  const categoryTotals: Record<string, number> = {};
  for (const s of sheets) {
    categoryTotals[s.category] = (categoryTotals[s.category] ?? 0) + s.row_count;
  }
  const categories = Object.entries(categoryTotals).sort((a, b) => a[1] - b[1]);

  const textColor = isDark ? "#cbd5e1" : "#475569";
  const gridColor = isDark ? "#334155" : "#e2e8f0";

  const chartOption = {
    backgroundColor: "transparent",
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      backgroundColor: isDark ? "#0f172a" : "#ffffff",
      borderColor: isDark ? "#334155" : "#cbd5e1",
      textStyle: { color: isDark ? "#f1f5f9" : "#0f172a", fontSize: 12 },
    },
    grid: { left: 150, right: 56, top: 8, bottom: 24 },
    xAxis: {
      type: "value",
      axisLabel: { color: textColor, fontSize: 10 },
      splitLine: { lineStyle: { color: gridColor, type: "dashed" } },
    },
    yAxis: {
      type: "category",
      data: categories.map(([cat]) => cat),
      axisLabel: { color: textColor, fontSize: 11 },
      axisLine: { lineStyle: { color: gridColor } },
    },
    series: [
      {
        type: "bar",
        data: categories.map(([, total]) => total),
        itemStyle: { color: "#6366f1", borderRadius: [0, 4, 4, 0] },
        label: {
          show: true,
          position: "right",
          color: textColor,
          fontSize: 10,
          formatter: (p: { value: number }) => p.value.toLocaleString(),
        },
      },
    ],
  };

  const flowSteps = [
    {
      step: "1. Seed & Market",
      value: `Seed #${overview.seed}`,
      detail: `${overview.supplier_count} SUP / ${overview.buyer_count} BUY · ${overview.market_industry}`,
      tone: "border-blue-200 bg-blue-50/70 dark:border-blue-800/70 dark:bg-blue-950/30",
    },
    {
      step: "2. Multi-Year Ratings",
      value: `${overview.years[0]}–${overview.years[overview.years.length - 1]}`,
      detail: `${overview.event_count} exogenous events`,
      tone: "border-emerald-200 bg-emerald-50/70 dark:border-emerald-800/70 dark:bg-emerald-950/30",
    },
    {
      step: "3. Gates & Expert MCDM",
      value: `${overview.expert_count} Experts`,
      detail: `Mean CR ${overview.mean_expert_cr.toFixed(4)}`,
      tone: "border-purple-200 bg-purple-50/70 dark:border-purple-800/70 dark:bg-purple-950/30",
    },
    {
      step: `4. ${overview.total_sheets}-Sheet Workbook`,
      value: `${overview.total_rows.toLocaleString()} rows`,
      detail: "Includes Matching_Capacities",
      tone: "border-amber-200 bg-amber-50/70 dark:border-amber-800/70 dark:bg-amber-950/30",
    },
  ];

  const supTotal = Math.max(overview.total_active_suppliers_2023, 0);
  const supQual = overview.qualified_suppliers_2023;
  const supFail = Math.max(0, supTotal - supQual);
  const buyTotal = Math.max(overview.total_active_buyers_2023, 0);
  const buyQual = overview.qualified_buyers_2023;
  const buyFail = Math.max(0, buyTotal - buyQual);
  const marketTotal = Math.max(overview.supplier_count + overview.buyer_count, 1);

  return (
    <div className="p-5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-bold text-slate-900 dark:text-white">Workbook At a Glance</h3>
        <span className="text-xs font-mono text-slate-500 dark:text-slate-400">
          {overview.total_sheets} sheets · {overview.total_rows.toLocaleString()} rows
        </span>
      </div>

      {/* 4-Step Pipeline Flowchart */}
      <div className="flex flex-col md:flex-row items-stretch md:items-center gap-2">
        {flowSteps.map((s, idx) => (
          <React.Fragment key={s.step}>
            <div className={`flex-1 rounded-xl border px-3 py-2.5 ${s.tone}`}>
              <div className="text-[10px] font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">{s.step}</div>
              <div className="mt-0.5 text-sm font-extrabold font-mono text-slate-900 dark:text-white">{s.value}</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">{s.detail}</div>
            </div>
            {idx < flowSteps.length - 1 && (
              <ArrowRight className="hidden md:block w-4 h-4 shrink-0 text-slate-400 dark:text-slate-500" />
            )}
          </React.Fragment>
        ))}
      </div>

      {/* Two-Column Visuals */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className={SUB_CARD}>
          <h4 className={`${MINI_LABEL} mb-2`}>Rows by Sheet Category</h4>
          <ReactECharts option={chartOption} style={{ height: Math.max(170, categories.length * 32 + 24), width: "100%" }} notMerge />
        </div>

        <div className={`${SUB_CARD} space-y-4`}>
          <h4 className={MINI_LABEL}>2023 Qualification & Market Split</h4>

          <div className="space-y-1">
            <div className="flex justify-between text-xs">
              <span className="font-semibold text-slate-700 dark:text-slate-200">Suppliers (2023 Gate)</span>
              <span className="font-mono text-slate-600 dark:text-slate-300">
                {supQual}/{supTotal} qualified{supFail > 0 ? ` · ${supFail} failed` : ""}
              </span>
            </div>
            <div className="h-3 w-full rounded-full overflow-hidden flex bg-slate-200 dark:bg-slate-700">
              {supTotal > 0 && (
                <>
                  <div className="h-full bg-emerald-500" style={{ width: `${(supQual / supTotal) * 100}%` }} />
                  {supFail > 0 && <div className="h-full bg-amber-400" style={{ width: `${(supFail / supTotal) * 100}%` }} />}
                </>
              )}
            </div>
          </div>

          <div className="space-y-1">
            <div className="flex justify-between text-xs">
              <span className="font-semibold text-slate-700 dark:text-slate-200">Buyers (2023 Gate)</span>
              <span className="font-mono text-slate-600 dark:text-slate-300">
                {buyQual}/{buyTotal} qualified{buyFail > 0 ? ` · ${buyFail} failed` : ""}
              </span>
            </div>
            <div className="h-3 w-full rounded-full overflow-hidden flex bg-slate-200 dark:bg-slate-700">
              {buyTotal > 0 && (
                <>
                  <div className="h-full bg-emerald-500" style={{ width: `${(buyQual / buyTotal) * 100}%` }} />
                  {buyFail > 0 && <div className="h-full bg-amber-400" style={{ width: `${(buyFail / buyTotal) * 100}%` }} />}
                </>
              )}
            </div>
          </div>

          <div className="space-y-1">
            <div className="flex justify-between text-xs">
              <span className="font-semibold text-slate-700 dark:text-slate-200">Market Side Split</span>
              <span className="font-mono text-slate-600 dark:text-slate-300">
                {overview.supplier_count} SUP ({Math.round((overview.supplier_count / marketTotal) * 100)}%) · {overview.buyer_count} BUY ({Math.round((overview.buyer_count / marketTotal) * 100)}%)
              </span>
            </div>
            <div className="h-3 w-full rounded-full overflow-hidden flex bg-slate-200 dark:bg-slate-700">
              <div className="h-full bg-sky-500" style={{ width: `${(overview.supplier_count / marketTotal) * 100}%` }} />
              <div className="h-full bg-indigo-500" style={{ width: `${(overview.buyer_count / marketTotal) * 100}%` }} />
            </div>
          </div>

          <div className="flex flex-wrap gap-3 text-[11px] text-slate-500 dark:text-slate-400 pt-1">
            <span className="flex items-center gap-1"><span className="inline-block w-2.5 h-2.5 rounded-sm bg-emerald-500" /> Qualified</span>
            <span className="flex items-center gap-1"><span className="inline-block w-2.5 h-2.5 rounded-sm bg-amber-400" /> Failed gate</span>
            <span className="flex items-center gap-1"><span className="inline-block w-2.5 h-2.5 rounded-sm bg-sky-500" /> Suppliers</span>
            <span className="flex items-center gap-1"><span className="inline-block w-2.5 h-2.5 rounded-sm bg-indigo-500" /> Buyers</span>
          </div>
        </div>
      </div>
    </div>
  );
};
