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
} from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";

interface NavbarProps {
  onToggleSidebar: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({ onToggleSidebar }) => {
  const { theme, toggleTheme } = useTheme();
  const { role, switchRole } = useMCDM();
  const [backendStatus, setBackendStatus] = useState<"checking" | "online" | "offline">("checking");
  const [switching, setSwitching] = useState(false);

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
    </header>
  );
};
