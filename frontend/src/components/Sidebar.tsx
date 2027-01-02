import React from "react";
import {
  Sliders,
  Scale,
  Award,
  GitBranch,
  Handshake,
  Link2,
  BarChart3,
  Database,
  Sparkles,
  Building2,
  ShoppingCart,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { cn } from "../lib/utils";

export type NavTab = "criteria" | "generator" | "weights" | "dematel" | "ranking" | "compare" | "matching" | "gurobi";

interface SidebarProps {
  activeTab: NavTab;
  setActiveTab: (tab: NavTab) => void;
  isOpen: boolean;
  setIsOpen: (open: boolean) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  setActiveTab,
  isOpen,
  setIsOpen,
}) => {
  const { role, switchRole } = useMCDM();

  const navGroups: Array<{
    label: string;
    items: Array<{ id: NavTab; label: string; icon: React.ReactNode }>;
  }> = [
    {
      label: "Data Setup",
      items: [
        { id: "criteria", label: "Criteria Definitions", icon: <Sliders className="w-5 h-5" /> },
        { id: "generator", label: "Data Generation", icon: <Sparkles className="w-5 h-5" /> },
      ],
    },
    {
      label: "MCDM Analysis",
      items: [
        { id: "weights", label: "Criteria Weights", icon: <Scale className="w-5 h-5" /> },
        { id: "dematel", label: "DEMATEL Causal", icon: <GitBranch className="w-5 h-5" /> },
        { id: "ranking", label: "MCDM Ranking", icon: <Award className="w-5 h-5" /> },
        { id: "compare", label: "Method Compare", icon: <BarChart3 className="w-5 h-5" /> },
      ],
    },
    {
      label: "Two-Sided Matching",
      items: [
        { id: "matching", label: "Partner Rankings", icon: <Handshake className="w-5 h-5" /> },
        { id: "gurobi", label: "Gurobi Matching", icon: <Link2 className="w-5 h-5" /> },
      ],
    },
  ];

  const isSupplier = role === "supplier";

  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-sm lg:hidden"
          onClick={() => setIsOpen(false)}
        />
      )}

      <aside
        className={cn(
          "fixed top-0 bottom-0 left-0 z-50 flex flex-col w-64 bg-white border-r border-slate-200 transition-transform duration-300 ease-in-out dark:bg-slate-900 dark:border-slate-800 lg:static lg:translate-x-0",
          isOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Brand header */}
        <div className="flex items-center gap-3 px-6 h-16 border-b border-slate-100 dark:border-slate-800">
          <div
            className={`flex items-center justify-center w-10 h-10 rounded-xl text-white font-bold shadow-md transition-colors ${
              isSupplier ? "bg-[#0f4662] shadow-[#0f4662]/30" : "bg-[#39466c] shadow-[#39466c]/30"
            }`}
          >
            <Database className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-base font-bold text-slate-900 dark:text-white leading-tight">
              MCDM Platform
            </h1>
            <p className="text-[11px] text-brand-600 dark:text-brand-400 font-medium">
              3rd-Party Decision Support
            </p>
          </div>
        </div>

        {/* 3rd-Party Entity Evaluation Selector */}
        <div className="p-3 border-b border-slate-100 dark:border-slate-800">
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400 dark:text-slate-500 mb-1.5 px-1">
            Target Evaluation Pool
          </div>
          <div className="flex rounded-lg p-0.5 bg-slate-100 dark:bg-slate-800">
            <button
              onClick={() => switchRole("supplier")}
              className={`flex-1 flex items-center justify-center gap-1.5 py-1.5 px-2 rounded-md text-xs font-semibold transition-all ${
                isSupplier
                  ? "bg-white text-[#0f4662] shadow-sm dark:bg-slate-700 dark:text-white"
                  : "text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
              }`}
              title="Neutral evaluation of Suppliers pool using Buyer criteria"
            >
              <Building2 className="w-3.5 h-3.5" />
              <span>Suppliers</span>
            </button>
            <button
              onClick={() => switchRole("buyer")}
              className={`flex-1 flex items-center justify-center gap-1.5 py-1.5 px-2 rounded-md text-xs font-semibold transition-all ${
                !isSupplier
                  ? "bg-white text-[#39466c] shadow-sm dark:bg-slate-700 dark:text-white"
                  : "text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
              }`}
              title="Neutral evaluation of Buyers pool using Supplier criteria"
            >
              <ShoppingCart className="w-3.5 h-3.5" />
              <span>Buyers</span>
            </button>
          </div>
        </div>

        {/* Navigation list */}
        <div className="flex-1 px-3 py-4 space-y-4 overflow-y-auto">
          {navGroups.map((group) => (
            <div key={group.label} className="space-y-1">
              <div className="px-3 pb-2 text-[11px] font-semibold tracking-wider text-slate-400 uppercase dark:text-slate-500">
                {group.label}
              </div>
              {group.items.map((item) => {
                const isActive = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => {
                      setActiveTab(item.id);
                      setIsOpen(false);
                    }}
                    className={cn(
                      "flex items-center gap-3 w-full px-3.5 py-2.5 rounded-lg text-sm font-semibold transition-all duration-150 text-left",
                      isActive
                        ? isSupplier
                          ? "bg-[#0f4662] text-white shadow-sm shadow-[#0f4662]/25"
                          : "bg-[#39466c] text-white shadow-sm shadow-[#39466c]/25"
                        : "text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-200"
                    )}
                  >
                    <span className={cn(isActive ? "text-white" : "text-slate-500 dark:text-slate-400")}>
                      {item.icon}
                    </span>
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </div>
          ))}
        </div>

        {/* Footer info */}
        <div className="p-4 border-t border-slate-100 dark:border-slate-800 text-[11px] text-slate-400 dark:text-slate-500 space-y-1">
          <div className="flex justify-between">
            <span>Platform Role:</span>
            <span className="font-semibold text-brand-600 dark:text-brand-400">
              3rd-Party Decision System
            </span>
          </div>
          <div className="flex justify-between">
            <span>Target Pool:</span>
            <span className="font-semibold capitalize text-slate-700 dark:text-slate-200">
              {role === "supplier" ? "Suppliers Pool" : "Buyers Pool"}
            </span>
          </div>
          <div className="flex justify-between">
            <span>Solvers:</span>
            <span className="font-mono text-slate-600 dark:text-slate-300">6 MCDM Engines</span>
          </div>
        </div>
      </aside>
    </>
  );
};
