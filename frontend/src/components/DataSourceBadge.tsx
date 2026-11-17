import React from "react";
import { Beaker, Database, Pencil } from "lucide-react";
import { DataSource, useMCDM } from "../context/MCDMContext";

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

/** Displays the active dataset origin, entity count, and generation context. */
export const DataSourceBadge: React.FC = () => {
  const { dataSource, alternatives, activeSeed, loadedYear } = useMCDM();
  const style = SOURCE_STYLES[dataSource];
  const details = [
    ...(dataSource === "generated" && loadedYear !== null ? [String(loadedYear)] : []),
    `${alternatives.length} ${alternatives.length === 1 ? "company" : "companies"}`,
    ...(dataSource === "generated" && activeSeed !== null ? [`seed #${activeSeed}`] : []),
  ].join(" · ");

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-semibold rounded-full border ${style.className}`}
      title="The data currently being ranked"
    >
      {style.icon}
      <span>{style.label}</span>
      <span className="font-normal opacity-80">· {details}</span>
    </span>
  );
};
