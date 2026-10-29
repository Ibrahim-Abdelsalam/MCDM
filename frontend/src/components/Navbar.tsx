import React, { useEffect, useState } from "react";
import { Moon, Sun, Menu, CheckCircle2, AlertCircle } from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { api } from "../lib/api";

interface NavbarProps {
  onToggleSidebar: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({ onToggleSidebar }) => {
  const { theme, toggleTheme } = useTheme();
  const [backendStatus, setBackendStatus] = useState<"checking" | "online" | "offline">("checking");

  useEffect(() => {
    api
      .getHealth()
      .then(() => setBackendStatus("online"))
      .catch(() => setBackendStatus("offline"));
  }, []);

  return (
    <header className="sticky top-0 z-30 flex items-center justify-between h-16 px-4 md:px-8 bg-white/80 backdrop-blur border-b border-slate-200 dark:bg-slate-900/80 dark:border-slate-800">
      <div className="flex items-center gap-3">
        <button
          onClick={onToggleSidebar}
          className="p-2 -ml-2 rounded-lg text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
          aria-label="Toggle navigation"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="hidden sm:flex items-center gap-2">
          <span className="font-semibold text-slate-800 dark:text-slate-200 text-sm">
            Bidirectional Evaluation Engine
          </span>
          <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300 font-mono">
            v1.0.0
          </span>
        </div>
      </div>

      <div className="flex items-center gap-3.5">
        {/* Backend health status badge */}
        <div className="flex items-center gap-1.5 px-2.5 py-1 text-xs rounded-full border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-800/60">
          {backendStatus === "online" ? (
            <>
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 animate-pulse" />
              <span className="text-emerald-700 dark:text-emerald-400 font-medium">FastAPI Ready</span>
            </>
          ) : backendStatus === "offline" ? (
            <>
              <AlertCircle className="w-3.5 h-3.5 text-rose-500" />
              <span className="text-rose-700 dark:text-rose-400 font-medium">Backend Offline</span>
            </>
          ) : (
            <span className="text-slate-400 font-medium">Checking...</span>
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
