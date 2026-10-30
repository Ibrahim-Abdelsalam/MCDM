import React from "react";
import { useMCDM } from "../context/MCDMContext";

interface PageHeaderProps {
  title: React.ReactNode;
  description: React.ReactNode;
  actions?: React.ReactNode;
}

export const PageHeader: React.FC<PageHeaderProps> = ({
  title,
  description,
  actions,
}) => {
  const { role } = useMCDM();
  const isSupplier = role === "supplier";

  return (
    <div
      className={`relative overflow-hidden flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl text-white shadow-lg border border-white/10 ${
        isSupplier
          ? "bg-gradient-to-r from-[#0d3c54] via-[#0a2e40] to-[#07202d]"
          : "bg-gradient-to-r from-[#222a41] via-[#2d3755] to-[#39466c]"
      }`}
    >
      <div className="space-y-1 relative z-10 max-w-3xl">
        <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-white/10 text-white/90 border border-white/15 mb-1 w-fit">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
          <span>3rd-Party Decision Platform</span>
          <span className="text-white/40">•</span>
          <span>{isSupplier ? "Evaluating Suppliers Pool" : "Evaluating Buyers Pool"}</span>
        </div>
        <h2 className="text-2xl font-bold tracking-tight text-white">{title}</h2>
        <p className="text-sm text-slate-200 leading-relaxed font-normal">{description}</p>
      </div>

      {actions && (
        <div className="flex flex-wrap items-center gap-2.5 relative z-10 shrink-0">
          {actions}
        </div>
      )}

      {/* Subtle background decoration accent */}
      <div className="absolute -right-8 -bottom-8 w-48 h-48 bg-white/5 rounded-full blur-2xl pointer-events-none" />
    </div>
  );
};

export default PageHeader;
