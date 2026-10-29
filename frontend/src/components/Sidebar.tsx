import React from "react";
import {
  Sliders,
  Scale,
  Award,
  GitBranch,
  BarChart3,
  Database,
  Sparkles,
  BookOpen,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { cn } from "../lib/utils";

export type NavTab = "setup" | "weights" | "ranking" | "dematel" | "compare";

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
  const { loadDemoData } = useMCDM();

  const navItems: Array<{ id: NavTab; label: string; icon: React.ReactNode; badge?: string }> = [
    { id: "setup", label: "Setup Matrix", icon: <Sliders className="w-5 h-5" /> },
    { id: "weights", label: "Criteria Weights", icon: <Scale className="w-5 h-5" /> },
    { id: "ranking", label: "MCDM Ranking", icon: <Award className="w-5 h-5" /> },
    { id: "dematel", label: "DEMATEL Causal", icon: <GitBranch className="w-5 h-5" /> },
    { id: "compare", label: "Method Compare", icon: <BarChart3 className="w-5 h-5" /> },
  ];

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
          <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-brand-600 text-white font-bold shadow-md shadow-brand-600/30">
            <Database className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-base font-bold text-slate-900 dark:text-white leading-tight">
              MCDM DSS
            </h1>
            <p className="text-xs text-brand-600 dark:text-brand-400 font-medium">
              Decision Support System
            </p>
          </div>
        </div>

        {/* Navigation list */}
        <div className="flex-1 px-3 py-6 space-y-1.5 overflow-y-auto">
          <div className="px-3 pb-2 text-[11px] font-semibold tracking-wider text-slate-400 uppercase dark:text-slate-500">
            Analysis Pipeline
          </div>
          {navItems.map((item) => {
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
                    ? "bg-brand-600 text-white shadow-sm shadow-brand-600/25"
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

          <div className="pt-6 px-3 pb-2 text-[11px] font-semibold tracking-wider text-slate-400 uppercase dark:text-slate-500">
            One-Click Scenarios
          </div>

          <button
            onClick={() => {
              loadDemoData("supplier");
              setActiveTab("setup");
              setIsOpen(false);
            }}
            className="flex items-center gap-2.5 w-full px-3 py-2 text-xs font-medium text-slate-700 bg-slate-50 hover:bg-brand-50 hover:text-brand-700 rounded-lg border border-slate-200/80 transition-all dark:bg-slate-800/50 dark:text-slate-300 dark:border-slate-700/60 dark:hover:bg-slate-800 dark:hover:text-brand-400"
          >
            <Sparkles className="w-3.5 h-3.5 text-amber-500" />
            <span>Load 5-Supplier Scenario</span>
          </button>

          <button
            onClick={() => {
              loadDemoData("textbook");
              setActiveTab("setup");
              setIsOpen(false);
            }}
            className="flex items-center gap-2.5 w-full px-3 py-2 text-xs font-medium text-slate-700 bg-slate-50 hover:bg-brand-50 hover:text-brand-700 rounded-lg border border-slate-200/80 transition-all dark:bg-slate-800/50 dark:text-slate-300 dark:border-slate-700/60 dark:hover:bg-slate-800 dark:hover:text-brand-400"
          >
            <BookOpen className="w-3.5 h-3.5 text-blue-500" />
            <span>Load Textbook Example</span>
          </button>
        </div>

        {/* Footer info */}
        <div className="p-4 border-t border-slate-100 dark:border-slate-800 text-[11px] text-slate-400 dark:text-slate-500 space-y-1">
          <div className="flex justify-between">
            <span>Core Engines:</span>
            <span className="font-mono text-slate-600 dark:text-slate-300">6 Methods</span>
          </div>
          <div className="flex justify-between">
            <span>FastAPI:</span>
            <span className="font-mono text-emerald-600 dark:text-emerald-400 font-medium">Online</span>
          </div>
        </div>
      </aside>
    </>
  );
};
