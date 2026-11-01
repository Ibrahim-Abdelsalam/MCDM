import React, { useEffect, useState } from "react";
import {
  Moon,
  Sun,
  Menu,
  CheckCircle2,
  AlertCircle,
  Building2,
  ShoppingCart,
  ArrowLeftRight,
  RotateCcw,
  RefreshCw,
} from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";

interface NavbarProps {
  onToggleSidebar: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({ onToggleSidebar }) => {
  const { theme, toggleTheme } = useTheme();
  const { role, switchRole, globalReset } = useMCDM();
  const [backendStatus, setBackendStatus] = useState<"checking" | "online" | "offline">("checking");
  const [switching, setSwitching] = useState(false);
  const [showResetConfirm, setShowResetConfirm] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetSuccessNotice, setResetSuccessNotice] = useState(false);

  useEffect(() => {
    api
      .getHealth()
      .then(() => setBackendStatus("online"))
      .catch(() => setBackendStatus("offline"));
  }, []);

  const handleToggleRole = async () => {
    setSwitching(true);
    const nextRole = role === "supplier" ? "buyer" : "supplier";
    await switchRole(nextRole);
    setSwitching(false);
  };

  const isSupplier = role === "supplier";

  return (
    <header className="sticky top-0 z-30 flex items-center justify-between h-16 px-4 md:px-8 bg-white border-b border-slate-200 dark:bg-slate-900 dark:border-slate-800 shadow-sm">
      <div className="flex items-center gap-3">
        <button
          onClick={onToggleSidebar}
          className="p-2 -ml-2 rounded-lg text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
          aria-label="Toggle navigation"
        >
          <Menu className="w-5 h-5" />
        </button>

        {/* 3rd-Party Evaluation Perspective Switcher */}
        <div className="flex items-center gap-2">
          <button
            onClick={handleToggleRole}
            disabled={switching}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-semibold border transition-all shadow-sm ${
              isSupplier
                ? "bg-brand-50 text-brand-900 border-brand-200 hover:bg-brand-100 dark:bg-brand-950 dark:text-brand-100 dark:border-brand-800"
                : "bg-slate-100 text-slate-800 border-slate-300 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-100 dark:border-slate-700"
            }`}
            title="Click to toggle evaluation perspective between Suppliers and Buyers"
          >
            {isSupplier ? (
              <Building2 className="w-4 h-4 text-brand-700 dark:text-brand-300" />
            ) : (
              <ShoppingCart className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
            )}
            <span className="font-bold">
              {isSupplier ? "Evaluating: Suppliers Pool" : "Evaluating: Buyers Pool"}
            </span>
            <span className="text-[10px] opacity-75 font-normal hidden sm:inline">
              (3rd-Party Mode)
            </span>
            <ArrowLeftRight className={`w-3.5 h-3.5 opacity-60 ml-1 ${switching ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      <div className="flex items-center gap-3.5">
        {/* Reset Success Notice */}
        {resetSuccessNotice && (
          <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800 animate-in fade-in">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
            <span>System Reset Complete</span>
          </span>
        )}

        {/* Global Reset Button */}
        <button
          onClick={() => setShowResetConfirm(true)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 bg-white text-slate-700 hover:bg-rose-50 hover:text-rose-700 hover:border-rose-200 dark:bg-slate-900 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-rose-950/40 dark:hover:text-rose-300 dark:hover:border-rose-800 transition-all shadow-sm group"
          title="Reset entire system state to canonical baseline"
        >
          <RotateCcw className="w-3.5 h-3.5 text-slate-500 group-hover:text-rose-600 dark:text-slate-400 transition-transform group-hover:-rotate-90" />
          <span className="font-bold hidden sm:inline">Reset System</span>
        </button>

        {/* 3rd-Party Clearinghouse Badge */}
        <div className="hidden lg:flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-700 border border-slate-200 dark:bg-slate-800/80 dark:text-slate-300 dark:border-slate-700">
          <span className="w-2 h-2 rounded-full bg-brand-500 animate-pulse"></span>
          <span>Independent 3rd-Party Platform</span>
        </div>
        {/* Backend health status badge */}
        <div className="flex items-center gap-1.5 px-2.5 py-1 text-xs rounded-full border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-800/60">
          {backendStatus === "online" ? (
            <>
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 animate-pulse" />
              <span className="text-emerald-700 dark:text-emerald-400 font-medium hidden sm:inline">
                FastAPI Online
              </span>
            </>
          ) : backendStatus === "offline" ? (
            <>
              <AlertCircle className="w-3.5 h-3.5 text-rose-500" />
              <span className="text-rose-700 dark:text-rose-400 font-medium">Backend Offline</span>
            </>
          ) : (
            <span className="text-slate-400 font-medium">Connecting...</span>
          )}
        </div>

        {/* Theme toggle */}
        <button
          onClick={toggleTheme}
          className="flex items-center justify-center w-9 h-9 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 transition-colors shadow-sm"
          aria-label="Toggle theme"
        >
          {theme === "light" ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4 text-amber-400" />}
        </button>
      </div>

      {/* Global Reset Confirmation Modal */}
      {showResetConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-in fade-in duration-150">
          <div className="w-full max-w-md p-6 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-2xl space-y-4">
            <div className="flex items-center gap-3">
              <div className="p-3 bg-rose-50 dark:bg-rose-950/60 rounded-xl border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-400">
                <RotateCcw className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Global System Reset
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Restore pristine 3rd-party baseline state
                </p>
              </div>
            </div>

            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              This will reset all criteria, weights, alternatives, and comparison matrices back to the clean baseline defaults for the active{" "}
              <strong className="text-slate-900 dark:text-white capitalize">
                {role === "supplier" ? "Suppliers Pool" : "Buyers Pool"}
              </strong>. Any unsaved custom matrices or inconsistent judgments will be discarded.
            </p>

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
              <button
                onClick={() => setShowResetConfirm(false)}
                disabled={resetting}
                className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-xl transition-colors dark:text-slate-400 dark:hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                onClick={async () => {
                  setResetting(true);
                  try {
                    await globalReset();
                    setShowResetConfirm(false);
                    setResetSuccessNotice(true);
                    setTimeout(() => setResetSuccessNotice(false), 3500);
                  } catch (err) {
                    console.error("Global reset failed:", err);
                  } finally {
                    setResetting(false);
                  }
                }}
                disabled={resetting}
                className="flex items-center gap-2 px-4 py-2 text-xs font-bold text-white bg-rose-600 hover:bg-rose-700 rounded-xl transition-all shadow-md shadow-rose-600/25 disabled:opacity-50"
              >
                {resetting ? (
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <RotateCcw className="w-3.5 h-3.5" />
                )}
                <span>Confirm Reset</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </header>
  );
};
