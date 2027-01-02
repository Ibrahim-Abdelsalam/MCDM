import React, { useEffect, useState } from "react";
import {
  Sparkles,
  Download,
  FileSpreadsheet,
  Search,
  Dices,
  RotateCcw,
  Wand2,
  AlertCircle,
  Layers,
  Database,
  Users,
  ShieldCheck,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  Filter,
  X,
  Table2,
  Eye,
  Upload,
} from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { api } from "../lib/api";
import { NavTab } from "../components/Sidebar";
import {
  LoadIntoPipelineResponse,
  SheetPreviewResponse,
  SheetSummary,
  WorkbookOverview,
} from "../types/api";
import { PageHeader } from "../components/PageHeader";
import { WorkbookVisualOverview } from "../components/WorkbookVisualOverview";

const CATEGORY_COLORS: Record<string, string> = {
  "Entities & Criteria":
    "bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-800",
  "Ratings & Qualification":
    "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800",
  "Expert Panel & AHP":
    "bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-950/50 dark:text-purple-300 dark:border-purple-800",
  "DEMATEL & Fuzzy TOPSIS":
    "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:border-indigo-800",
  "Matching Inputs":
    "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800",
  Configuration:
    "bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
};

// Used until the first workbook arrives; the API then reports its own limits
const DEFAULT_SIZE_LIMITS: WorkbookOverview["size_limits"] = {
  min: 5,
  max_suppliers: 500,
  max_buyers: 200,
  default_suppliers: 15,
  default_buyers: 5,
  default_industry: "Automotive",
};

interface GeneratorPageProps {
  onNavigateTab?: (tab: NavTab) => void;
}

export const GeneratorPage: React.FC<GeneratorPageProps> = ({ onNavigateTab }) => {
  const { tfnDelta, role, loadGeneratedWorkbookScenario, generatorSizes, setGeneratorSizes } = useMCDM();

  // Generator parameters
  const [seed, setSeed] = useState<number>(generatorSizes.seed);
  const [delta, setDelta] = useState<number>(tfnDelta ?? 1);
  // Kept as text so a number can be cleared and retyped; checked when the workbook is generated
  const [supplierCount, setSupplierCount] = useState<string>(String(generatorSizes.suppliers));
  const [buyerCount, setBuyerCount] = useState<string>(String(generatorSizes.buyers));
  const [marketIndustry, setMarketIndustry] = useState<string>(generatorSizes.industry);

  // Workbook overview & sheets state
  const [overview, setOverview] = useState<WorkbookOverview | null>(null);
  const [sheets, setSheets] = useState<SheetSummary[]>([]);
  const [activeSheet, setActiveSheet] = useState<string>("Criteria");
  const [sheetPreview, setSheetPreview] = useState<SheetPreviewResponse | null>(null);
  const [showAllSheetsDirectory, setShowAllSheetsDirectory] = useState<boolean>(false);
  const [showColumnStats, setShowColumnStats] = useState<boolean>(true);
  const [selectedCategory, setSelectedCategory] = useState<string>("ALL");

  // Table pagination, sorting, and filtering
  const [page, setPage] = useState<number>(1);
  const [pageSize, setPageSize] = useState<number>(100);
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [debouncedSearch, setDebouncedSearch] = useState<string>("");
  const [sortBy, setSortBy] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [filterYear, setFilterYear] = useState<number | null>(null);
  const [filterEntityType, setFilterEntityType] = useState<string | null>(null);
  const [filterExpertId, setFilterExpertId] = useState<string | null>(null);
  const [filterEntityId, setFilterEntityId] = useState<string | null>(null);
  const [filterCriterion, setFilterCriterion] = useState<string | null>(null);

  // Loading & notification states
  const [loadingWorkbook, setLoadingWorkbook] = useState<boolean>(false);
  const [loadingSheet, setLoadingSheet] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Load a generated scenario into the pipeline
  const [loadYear, setLoadYear] = useState<number>(2023);
  // Empty until the workbook arrives, then its first industry
  const [loadIndustry, setLoadIndustry] = useState<string>("");
  const [loadCount, setLoadCount] = useState<string>("");
  const [loadingScenario, setLoadingScenario] = useState<boolean>(false);
  const [loadedScenario, setLoadedScenario] = useState<LoadIntoPipelineResponse | null>(null);

  // Debounce search input
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchQuery);
      setPage(1);
    }, 220);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const sizeLimits = overview?.size_limits ?? DEFAULT_SIZE_LIMITS;

  // Initial workbook fetch
  const fetchWorkbookOverview = async (
    targetSeed: number = seed,
    targetDelta: number = delta,
    targetSuppliers: string = supplierCount,
    targetBuyers: string = buyerCount,
    targetIndustry: string = marketIndustry
  ) => {
    const suppliers = Number(targetSuppliers);
    const buyers = Number(targetBuyers);
    const inRange = (value: number, max: number) => Number.isInteger(value) && value >= sizeLimits.min && value <= max;
    if (targetSuppliers.trim() === "" || !inRange(suppliers, sizeLimits.max_suppliers)) {
      setError(`Suppliers must be a whole number from ${sizeLimits.min} to ${sizeLimits.max_suppliers}.`);
      return;
    }
    if (targetBuyers.trim() === "" || !inRange(buyers, sizeLimits.max_buyers)) {
      setError(`Buyers must be a whole number from ${sizeLimits.min} to ${sizeLimits.max_buyers}.`);
      return;
    }
    setLoadingWorkbook(true);
    setError(null);
    try {
      const res = await api.getGeneratedWorkbook(targetSeed, targetDelta, activeSheet, pageSize, suppliers, buyers, targetIndustry);
      setOverview(res.overview);
      setSheets(res.sheets);
      setSheetPreview(res.initial_preview);
      setPage(1);
      setGeneratorSizes({
        seed: res.overview.seed,
        tfnDelta: res.overview.tfn_delta,
        suppliers: res.overview.supplier_count,
        buyers: res.overview.buyer_count,
        industry: res.overview.market_industry,
      });
      // Another market can lack the industry chosen for the last one
      setLoadIndustry("");
    } catch (err: any) {
      setError(err.message || "Failed to generate workbook preview.");
    } finally {
      setLoadingWorkbook(false);
    }
  };

  useEffect(() => {
    fetchWorkbookOverview(seed, delta);
  }, []);

  // Fetch individual sheet whenever activeSheet, page, pageSize, sort, or filters change
  useEffect(() => {
    if (!overview) return;
    let cancelled = false;
    const fetchSheet = async () => {
      setLoadingSheet(true);
      try {
        const res = await api.getGeneratorSheetPreview(activeSheet, {
          seed: overview.seed,
          tfn_delta: overview.tfn_delta,
          n_suppliers: overview.supplier_count,
          n_buyers: overview.buyer_count,
          market_industry: overview.market_industry,
          page,
          page_size: pageSize,
          search: debouncedSearch,
          sort_by: sortBy,
          sort_dir: sortDir,
          year: filterYear,
          entity_type: filterEntityType,
          expert_id: filterExpertId,
          entity_id: filterEntityId,
          criterion: filterCriterion,
        });
        if (!cancelled) {
          setSheetPreview(res);
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(err.message || `Failed to load sheet ${activeSheet}`);
        }
      } finally {
        if (!cancelled) {
          setLoadingSheet(false);
        }
      }
    };
    fetchSheet();
    return () => {
      cancelled = true;
    };
  }, [
    activeSheet,
    page,
    pageSize,
    debouncedSearch,
    sortBy,
    sortDir,
    filterYear,
    filterEntityType,
    filterExpertId,
    filterEntityId,
    filterCriterion,
  ]);

  const handleSelectSheet = (sheetName: string) => {
    setActiveSheet(sheetName);
    setPage(1);
    setSortBy(null);
    setSortDir("asc");
    setSearchQuery("");
    setDebouncedSearch("");
    setFilterYear(null);
    setFilterEntityType(null);
    setFilterExpertId(null);
    setFilterEntityId(null);
    setFilterCriterion(null);
  };

  const handleToggleSort = (col: string) => {
    if (sortBy === col) {
      if (sortDir === "asc") setSortDir("desc");
      else {
        setSortBy(null);
        setSortDir("asc");
      }
    } else {
      setSortBy(col);
      setSortDir("asc");
    }
    setPage(1);
  };

  const handleClearFilters = () => {
    setSearchQuery("");
    setDebouncedSearch("");
    setFilterYear(null);
    setFilterEntityType(null);
    setFilterExpertId(null);
    setFilterEntityId(null);
    setFilterCriterion(null);
    setSortBy(null);
    setPage(1);
  };

  const handleRollRandomSeed = () => {
    const randomSeed = Math.floor(Math.random() * 900000) + 1000;
    setSeed(randomSeed);
    fetchWorkbookOverview(randomSeed, delta);
  };

  const handleResetBenchmarkSeed = () => {
    const suppliers = String(sizeLimits.default_suppliers);
    const buyers = String(sizeLimits.default_buyers);
    setSeed(42);
    setDelta(1);
    setSupplierCount(suppliers);
    setBuyerCount(buyers);
    setMarketIndustry(sizeLimits.default_industry);
    fetchWorkbookOverview(42, 1, suppliers, buyers, sizeLimits.default_industry);
  };

  const handleResetCompanyCounts = () => {
    const suppliers = String(sizeLimits.default_suppliers);
    const buyers = String(sizeLimits.default_buyers);
    setSupplierCount(suppliers);
    setBuyerCount(buyers);
    setMarketIndustry(sizeLimits.default_industry);
    fetchWorkbookOverview(seed, delta, suppliers, buyers, sizeLimits.default_industry);
  };

  // The most companies of the selected pool that the active workbook can load
  const poolSize = overview ? (role === "supplier" ? overview.supplier_count : overview.buyer_count) : 0;

  const handleLoadScenario = async () => {
    if (!overview) return;
    const loadsAll = loadCount.trim() === "";
    const count = Number(loadCount);
    if (!loadsAll && (!Number.isInteger(count) || count < 2 || count > poolSize)) {
      setError(`Max companies must be blank to load all, or a whole number from 2 to ${poolSize}.`);
      return;
    }
    setLoadingScenario(true);
    setError(null);
    setLoadedScenario(null);
    try {
      const res = await loadGeneratedWorkbookScenario({
        seed: overview.seed,
        tfn_delta: overview.tfn_delta,
        n_suppliers: overview.supplier_count,
        n_buyers: overview.buyer_count,
        market_industry: overview.market_industry,
        entity_type: role,
        year: loadYear,
        industry: loadIndustry || overview.expert_industries[0],
        count: loadsAll ? undefined : count,
        qualified_only: true,
        persist_companies: false,
      });
      setLoadedScenario(res);
    } catch (err: any) {
      setError(err.message || "Failed to load the scenario.");
    } finally {
      setLoadingScenario(false);
    }
  };

  // Downloads always describe the workbook on screen, not numbers typed since it was generated
  const activeWorkbookQuery = () =>
    new URLSearchParams({
      seed: String(overview?.seed ?? seed),
      tfn_delta: String(overview?.tfn_delta ?? delta),
      n_suppliers: String(overview?.supplier_count ?? generatorSizes.suppliers),
      n_buyers: String(overview?.buyer_count ?? generatorSizes.buyers),
      market_industry: overview?.market_industry ?? generatorSizes.industry,
    }).toString();

  const handleDownloadXlsx = () => {
    window.open(`/api/generator/export-xlsx?${activeWorkbookQuery()}`, "_blank");
  };

  const handleDownloadSheetCsv = (sheetName: string = activeSheet) => {
    window.open(`/api/generator/export-csv/${encodeURIComponent(sheetName)}?${activeWorkbookQuery()}`, "_blank");
  };

  const categories = ["ALL", ...Array.from(new Set(sheets.map((s) => s.category)))];
  const visibleSheets =
    selectedCategory === "ALL" ? sheets : sheets.filter((s) => s.category === selectedCategory);

  const hasActiveFilters =
    Boolean(searchQuery) ||
    filterYear !== null ||
    Boolean(filterEntityType) ||
    Boolean(filterExpertId) ||
    Boolean(filterEntityId) ||
    Boolean(filterCriterion) ||
    Boolean(sortBy);

  const formatCellValue = (col: string, val: any) => {
    if (val === null || val === undefined || val === "") {
      return <span className="text-slate-300 dark:text-slate-600 italic">null</span>;
    }
    if (typeof val === "boolean") {
      return val ? (
        <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800">
          TRUE
        </span>
      ) : (
        <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-bold bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800">
          FALSE
        </span>
      );
    }
    if (col === "gate_status") {
      const isPass = String(val).toUpperCase() === "PASS";
      return (
        <span
          className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-bold border ${
            isPass
              ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800"
              : "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800"
          }`}
        >
          {String(val)}
        </span>
      );
    }
    if (col === "CR" && typeof val === "number") {
      const ok = val <= 0.1;
      return (
        <span
          className={`font-mono font-semibold ${
            ok ? "text-emerald-700 dark:text-emerald-400" : "text-rose-600 dark:text-rose-400"
          }`}
        >
          {val.toFixed(4)}
        </span>
      );
    }
    if (typeof val === "number") {
      if (Number.isInteger(val)) {
        return <span className="font-mono">{val}</span>;
      }
      return <span className="font-mono">{ Number(val.toFixed(4)) }</span>;
    }
    return <span>{String(val)}</span>;
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Page Banner */}
      <PageHeader
        title="Synthetic Data Generation & Full Workbook Explorer"
        description="Deterministic MCDM platform workbook generator. Configure seed and fuzzy spread, inspect every sheet and row in the generated workbook, and export as Excel (.xlsx) or CSV."
        actions={
          <>
            <button
              onClick={handleDownloadXlsx}
              className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold bg-white text-slate-900 hover:bg-slate-100 rounded-lg transition-colors shadow-sm"
              title="Download byte-identical Excel workbook (.xlsx)"
            >
              <FileSpreadsheet className="w-4 h-4 text-emerald-600" />
              <span>Export Full Workbook (.xlsx)</span>
            </button>
            <button
              onClick={() => handleDownloadSheetCsv(activeSheet)}
              className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold bg-white/10 hover:bg-white/20 rounded-lg backdrop-blur border border-white/20 transition-colors shadow-sm"
              title={`Download ${activeSheet} sheet as CSV`}
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export {activeSheet} (.csv)</span>
            </button>
          </>
        }
      />

      {/* Error Alert */}
      {error && (
        <div className="flex items-center justify-between gap-2 p-4 text-sm text-rose-700 bg-rose-50 border border-rose-200 rounded-xl dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="p-1 hover:bg-rose-100 rounded">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Workbook Generator Parameters Card */}
      <div className="p-5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-xl bg-brand-50 text-brand-700 dark:bg-brand-950 dark:text-brand-300">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Workbook Generator Parameters
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Independent random streams give a byte-identical, reproducible workbook for any given seed, company numbers and industry
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => fetchWorkbookOverview(seed, delta)}
              disabled={loadingWorkbook}
              className="flex items-center gap-2 px-4 py-2 text-xs font-bold bg-brand-600 hover:bg-brand-700 text-white rounded-xl transition-all shadow-sm disabled:opacity-50"
            >
              <Wand2 className={`w-4 h-4 ${loadingWorkbook ? "animate-spin" : ""}`} />
              <span>{loadingWorkbook ? "Generating Workbook..." : "Generate Workbook"}</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
          {/* Seed Input */}
          <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/80 space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Random Seed
              </label>
              <span className="text-[11px] text-slate-400 font-mono">
                Active: #{overview?.seed ?? seed}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <input
                type="number"
                min={0}
                value={seed}
                onChange={(e) => {
                  const val = parseInt(e.target.value, 10);
                  setSeed(isNaN(val) ? 0 : Math.max(0, val));
                }}
                className="w-full px-3 py-1.5 text-sm font-mono font-bold bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
              <button
                type="button"
                onClick={handleRollRandomSeed}
                title="Roll a new random seed and regenerate"
                className="flex items-center gap-1 px-3 py-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 text-xs font-semibold transition-colors"
              >
                <Dices className="w-4 h-4" />
                <span>Roll</span>
              </button>
              <button
                type="button"
                onClick={handleResetBenchmarkSeed}
                title={`Reset to the benchmark workbook: seed 42, Δ 1, ${sizeLimits.default_suppliers} suppliers and ${sizeLimits.default_buyers} buyers in ${sizeLimits.default_industry}`}
                className="flex items-center gap-1 px-3 py-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 text-xs font-semibold transition-colors"
              >
                <RotateCcw className="w-4 h-4" />
                <span>Default 42</span>
              </button>
            </div>
          </div>

          {/* TFN Spread Delta Input */}
          <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/80 space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Fuzzy TFN Spread Parameter (Δ)
              </label>
              <span className="text-[11px] text-slate-400 font-mono">
                Config!B2: {overview?.tfn_delta ?? delta}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <input
                type="number"
                min={0}
                max={8}
                step={0.5}
                value={delta}
                onChange={(e) => {
                  const val = parseFloat(e.target.value);
                  setDelta(isNaN(val) ? 1 : Math.max(0, Math.min(8, val)));
                }}
                className="w-full px-3 py-1.5 text-sm font-mono font-bold bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
              <span className="text-xs text-slate-500 dark:text-slate-400 px-2 whitespace-nowrap">
                Default: 1.0 (k ± Δ)
              </span>
            </div>
          </div>

          {/* Number of Companies Inputs */}
          <div className="md:col-span-2 p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/80 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Companies and Industry
              </span>
              <span className="text-[11px] text-slate-400 font-mono">
                Active: {overview?.supplier_count ?? generatorSizes.suppliers} SUP / {overview?.buyer_count ?? generatorSizes.buyers} BUY / {overview?.market_industry ?? generatorSizes.industry}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <label className="flex items-center gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300">
                <span>Suppliers</span>
                <input
                  type="number"
                  min={sizeLimits.min}
                  max={sizeLimits.max_suppliers}
                  step={1}
                  value={supplierCount}
                  onChange={(e) => setSupplierCount(e.target.value)}
                  className="w-24 px-3 py-1.5 text-sm font-mono font-bold bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </label>
              <label className="flex items-center gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300">
                <span>Buyers</span>
                <input
                  type="number"
                  min={sizeLimits.min}
                  max={sizeLimits.max_buyers}
                  step={1}
                  value={buyerCount}
                  onChange={(e) => setBuyerCount(e.target.value)}
                  className="w-24 px-3 py-1.5 text-sm font-mono font-bold bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
              </label>
              <label className="flex items-center gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300">
                <span>Industry</span>
                <select
                  value={marketIndustry}
                  onChange={(e) => setMarketIndustry(e.target.value)}
                  className="px-3 py-1.5 text-sm font-bold bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                >
                  {(overview?.market_industries ?? [marketIndustry]).map((name) => (
                    <option key={name} value={name}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
              <button
                type="button"
                onClick={handleResetCompanyCounts}
                title={`Reset to ${sizeLimits.default_suppliers} suppliers and ${sizeLimits.default_buyers} buyers in ${sizeLimits.default_industry} and regenerate`}
                className="flex items-center gap-1 px-3 py-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 text-xs font-semibold transition-colors"
              >
                <RotateCcw className="w-4 h-4" />
                <span>
                  Default {sizeLimits.default_suppliers} / {sizeLimits.default_buyers}
                </span>
              </button>
              <span className="text-xs text-slate-500 dark:text-slate-400">
                Suppliers {sizeLimits.min}–{sizeLimits.max_suppliers}, buyers {sizeLimits.min}–{sizeLimits.max_buyers}. Companies deal with their own industry, so one industry gives the most possible pairs. Large markets need &ldquo;All industries&rdquo;. Click Generate Workbook to apply.
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Workbook Summary KPI Cards */}
      {overview && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm flex items-center gap-3.5">
            <div className="p-2.5 rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/60 dark:text-blue-400">
              <Layers className="w-5 h-5" />
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Workbook Structure
              </div>
              <div className="text-lg font-extrabold text-slate-900 dark:text-white font-mono">
                {overview.total_sheets} Sheets
              </div>
              <div className="text-xs text-slate-500 font-mono">
                {overview.total_rows.toLocaleString()} total rows
              </div>
            </div>
          </div>

          <div className="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm flex items-center gap-3.5">
            <div className="p-2.5 rounded-xl bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-400">
              <Database className="w-5 h-5" />
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Entities & Events
              </div>
              <div className="text-lg font-extrabold text-slate-900 dark:text-white font-mono">
                {overview.supplier_count} SUP / {overview.buyer_count} BUY
              </div>
              <div className="text-xs text-slate-500 font-mono">
                {overview.event_count} events • {overview.years[0]}–{overview.years[overview.years.length - 1]}
              </div>
            </div>
          </div>

          <div className="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm flex items-center gap-3.5">
            <div className="p-2.5 rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                2023 Gate Qualification
              </div>
              <div className="text-lg font-extrabold text-slate-900 dark:text-white font-mono">
                {overview.qualified_suppliers_2023}/{overview.total_active_suppliers_2023} SUP
              </div>
              <div className="text-xs text-slate-500 font-mono">
                {overview.qualified_buyers_2023}/{overview.total_active_buyers_2023} Buyers qualified
              </div>
            </div>
          </div>

          <div className="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm flex items-center gap-3.5">
            <div className="p-2.5 rounded-xl bg-purple-50 text-purple-600 dark:bg-purple-950/60 dark:text-purple-400">
              <Users className="w-5 h-5" />
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Expert Panel Consistency
              </div>
              <div className="text-lg font-extrabold text-slate-900 dark:text-white font-mono">
                {overview.expert_count} Experts
              </div>
              <div className="text-xs text-emerald-600 dark:text-emerald-400 font-mono font-semibold">
                Mean CR {overview.mean_expert_cr.toFixed(4)} (Max {overview.max_expert_cr.toFixed(4)})
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Workbook At a Glance Visuals */}
      {overview && sheets.length > 0 && (
        <WorkbookVisualOverview overview={overview} sheets={sheets} />
      )}

      {/* Load a Generated Scenario into the Pipeline */}
      {overview && (
        <div className="p-5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Upload className="w-4 h-4 text-brand-600 dark:text-brand-400" />
                <span>Load Scenario into Pipeline</span>
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Replaces the current company scores, judgments, weights and DEMATEL matrix with one scenario from workbook seed #{overview.seed}: an industry and a year. The {role}s are judged by the expert of every {role === "supplier" ? "buyer" : "supplier"} in that industry, 1 per company, who each keep their own matrix, as in AHP_Pairwise. The weights are the average of theirs. Enter a max number to load only the first ones by ID. Companies that failed a qualification gate that year are never loaded.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3 text-xs font-semibold text-slate-600 dark:text-slate-300">
              <label className="flex items-center gap-1.5">
                <span>Year</span>
                <select
                  value={loadYear}
                  onChange={(e) => setLoadYear(Number(e.target.value))}
                  className="px-2 py-1.5 font-mono bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg dark:text-white"
                >
                  {overview.years.map((y) => (
                    <option key={y} value={y}>
                      {y}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex items-center gap-1.5">
                <span>Industry</span>
                <select
                  value={loadIndustry || overview.expert_industries[0]}
                  onChange={(e) => setLoadIndustry(e.target.value)}
                  className="px-2 py-1.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg dark:text-white"
                >
                  {overview.expert_industries.map((name) => (
                    <option key={name} value={name}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex items-center gap-1.5">
                <span>Max companies</span>
                <input
                  type="number"
                  min={2}
                  max={poolSize}
                  placeholder="All"
                  value={loadCount}
                  onChange={(e) => setLoadCount(e.target.value)}
                  className="w-16 px-2 py-1.5 text-center font-mono bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg dark:text-white"
                />
              </label>
              <button
                type="button"
                onClick={handleLoadScenario}
                disabled={loadingScenario || loadingWorkbook}
                className="flex items-center gap-2 px-4 py-2 font-bold bg-brand-600 hover:bg-brand-700 text-white rounded-xl transition-all shadow-sm disabled:opacity-50"
              >
                <Upload className="w-4 h-4" />
                <span>
                  {loadingScenario
                    ? "Loading..."
                    : loadCount.trim() === ""
                    ? "Load All Qualified"
                    : `Load First ${loadCount.trim()}`}
                </span>
              </button>
            </div>
          </div>

          {loadedScenario && loadedScenario.entity_type === role && (
            <div className="flex flex-wrap items-center justify-between gap-3 p-3 text-xs text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-xl dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-900">
              <div className="space-y-1">
                <p className="font-bold">
                  Loaded {loadedScenario.summary.loaded_alternatives} of {loadedScenario.summary.total_qualified_in_year} qualified {loadedScenario.industry} {role}s for {loadedScenario.year} (seed #{loadedScenario.seed}). {loadedScenario.summary.excluded_unqualified_ids.length} failed a gate and were excluded.
                </p>
                <p>
                  Judgments from scenario {loadedScenario.scenario_id}: the {loadedScenario.summary.experts_in_panel} experts of all {loadedScenario.industry} {role === "supplier" ? "buyers" : "suppliers"}, 1 per company, each with their own matrix (CR up to {loadedScenario.summary.individual_cr_max.toFixed(4)}). The final weights are the market average of their Fuzzy AHP weights.
                </p>
              </div>
              {onNavigateTab && (
                <button
                  type="button"
                  onClick={() => onNavigateTab("ranking")}
                  className="px-3 py-1.5 font-bold bg-white text-emerald-800 border border-emerald-300 hover:bg-emerald-100 rounded-lg transition-colors dark:bg-slate-800 dark:text-emerald-300 dark:border-emerald-800 shrink-0"
                >
                  Open MCDM Ranking →
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {/* All Sheets Selector & Directory */}
      <div className="p-5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Table2 className="w-4 h-4 text-brand-600 dark:text-brand-400" />
              <span>Workbook Sheets Explorer ({sheets.length} Sheets in Output)</span>
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Click any sheet tab below to inspect its full rows, column statistics, and filters
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Category Filter Pills */}
            <div className="flex flex-wrap items-center gap-1 bg-slate-100 dark:bg-slate-800 p-1 rounded-xl">
              {categories.map((cat) => (
                <button
                  key={cat}
                  onClick={() => setSelectedCategory(cat)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition-colors ${
                    selectedCategory === cat
                      ? "bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm"
                      : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                  }`}
                >
                  {cat === "ALL" ? `All (${sheets.length})` : cat}
                </button>
              ))}
            </div>

            <button
              onClick={() => setShowAllSheetsDirectory((prev) => !prev)}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold border border-slate-200 dark:border-slate-700 rounded-xl hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 transition-colors"
            >
              <Eye className="w-3.5 h-3.5" />
              <span>{showAllSheetsDirectory ? "Hide Directory Table" : `Show All ${sheets.length} Sheets Table`}</span>
            </button>
          </div>
        </div>

        {/* Collapsible Full Sheet Directory Overview Table */}
        {showAllSheetsDirectory && (
          <div className="overflow-x-auto border border-slate-200 dark:border-slate-800 rounded-xl">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-50 dark:bg-slate-800/80 border-b border-slate-200 dark:border-slate-700 text-slate-500 dark:text-slate-400 uppercase text-[10px] tracking-wider">
                  <th className="py-2.5 px-3">#</th>
                  <th className="py-2.5 px-3">Sheet Name</th>
                  <th className="py-2.5 px-3">Category</th>
                  <th className="py-2.5 px-3 text-right">Rows</th>
                  <th className="py-2.5 px-3 text-right">Cols</th>
                  <th className="py-2.5 px-3">Columns Schema</th>
                  <th className="py-2.5 px-3">Description</th>
                  <th className="py-2.5 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {sheets.map((s, idx) => {
                  const isCurrent = s.name === activeSheet;
                  return (
                    <tr
                      key={s.name}
                      onClick={() => handleSelectSheet(s.name)}
                      className={`cursor-pointer transition-colors ${
                        isCurrent
                          ? "bg-brand-50/70 dark:bg-brand-950/30"
                          : "hover:bg-slate-50 dark:hover:bg-slate-800/50"
                      }`}
                    >
                      <td className="py-2 px-3 font-mono text-slate-400">{idx + 1}</td>
                      <td className="py-2 px-3 font-mono font-bold text-slate-900 dark:text-white whitespace-nowrap">
                        {s.name}
                      </td>
                      <td className="py-2 px-3 whitespace-nowrap">
                        <span
                          className={`inline-flex px-2 py-0.5 text-[10px] font-bold rounded-full border ${
                            CATEGORY_COLORS[s.category] ?? ""
                          }`}
                        >
                          {s.category}
                        </span>
                      </td>
                      <td className="py-2 px-3 text-right font-mono font-semibold text-slate-700 dark:text-slate-300">
                        {s.row_count.toLocaleString()}
                      </td>
                      <td className="py-2 px-3 text-right font-mono text-slate-500">{s.col_count}</td>
                      <td className="py-2 px-3 font-mono text-[11px] text-slate-500 dark:text-slate-400 max-w-xs truncate">
                        {s.columns.join(", ")}
                      </td>
                      <td className="py-2 px-3 text-slate-600 dark:text-slate-400 max-w-md">
                        {s.description}
                      </td>
                      <td
                        className="py-2 px-3 text-right whitespace-nowrap"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          onClick={() => handleSelectSheet(s.name)}
                          className="px-2 py-1 text-[11px] font-bold text-brand-700 dark:text-brand-300 hover:underline mr-2"
                        >
                          Preview
                        </button>
                        <button
                          onClick={() => handleDownloadSheetCsv(s.name)}
                          className="px-2 py-1 text-[11px] font-semibold text-slate-500 hover:text-slate-800 dark:hover:text-white"
                        >
                          CSV
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Sheet Selector Tabs Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-2">
          {visibleSheets.map((s) => {
            const isSelected = s.name === activeSheet;
            return (
              <button
                key={s.name}
                onClick={() => handleSelectSheet(s.name)}
                className={`flex flex-col justify-between p-2.5 rounded-xl border text-left transition-all ${
                  isSelected
                    ? "bg-[#0f4662] text-white border-[#0f4662] shadow-md shadow-[#0f4662]/20"
                    : "bg-slate-50/70 hover:bg-slate-100 text-slate-800 border-slate-200/80 dark:bg-slate-800/50 dark:hover:bg-slate-800 dark:text-slate-200 dark:border-slate-700/70"
                }`}
              >
                <div className="flex items-center justify-between gap-1 w-full">
                  <span className="text-xs font-mono font-bold truncate" title={s.name}>
                    {s.name}
                  </span>
                  <span
                    className={`text-[10px] font-mono px-1.5 py-0.5 rounded-md font-bold shrink-0 ${
                      isSelected
                        ? "bg-white/20 text-white"
                        : "bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 border border-slate-200/60 dark:border-slate-700"
                    }`}
                  >
                    {s.row_count.toLocaleString()}
                  </span>
                </div>
                <div
                  className={`text-[10px] mt-1 truncate ${
                    isSelected ? "text-slate-200" : "text-slate-400 dark:text-slate-500"
                  }`}
                >
                  {s.col_count} cols • {s.category}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Active Sheet Full Data Preview */}
      {sheetPreview && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm overflow-hidden">
          {/* Active Sheet Title & Metadata Header */}
          <div className="p-5 border-b border-slate-200 dark:border-slate-800 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h3 className="text-lg font-extrabold font-mono text-slate-900 dark:text-white">
                    {sheetPreview.sheet_name}
                  </h3>
                  <span
                    className={`px-2.5 py-0.5 text-xs font-bold rounded-full border ${
                      CATEGORY_COLORS[sheetPreview.category] ?? ""
                    }`}
                  >
                    {sheetPreview.category}
                  </span>
                  <span className="text-xs font-mono text-slate-500 dark:text-slate-400">
                    {sheetPreview.filtered_rows.toLocaleString()} of{" "}
                    {sheetPreview.total_rows.toLocaleString()} rows • {sheetPreview.columns.length}{" "}
                    columns
                  </span>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-400">
                  {sheetPreview.description}
                </p>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => setShowColumnStats((prev) => !prev)}
                  className="px-3 py-1.5 text-xs font-semibold rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors"
                >
                  {showColumnStats ? "Hide Column Stats" : "Show Column Stats"}
                </button>
                <button
                  onClick={() => handleDownloadSheetCsv(sheetPreview.sheet_name)}
                  className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-200 rounded-lg transition-colors"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Download CSV</span>
                </button>
              </div>
            </div>

            {/* Search & Contextual Column Filters Bar */}
            <div className="flex flex-wrap items-center gap-2.5 pt-1">
              {/* Global Search */}
              <div className="relative flex-1 min-w-[220px]">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder={`Search across all ${sheetPreview.columns.length} columns in ${sheetPreview.sheet_name}...`}
                  className="w-full pl-9 pr-8 py-1.5 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                />
                {searchQuery && (
                  <button
                    onClick={() => setSearchQuery("")}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>

              {/* Dynamic Filter: year */}
              {sheetPreview.filter_options.year && (
                <div className="flex items-center gap-1.5 bg-slate-50 dark:bg-slate-800 px-2.5 py-1 rounded-xl border border-slate-200 dark:border-slate-700">
                  <Filter className="w-3 h-3 text-slate-400" />
                  <span className="text-[11px] font-semibold text-slate-500">Year:</span>
                  <select
                    value={filterYear ?? ""}
                    onChange={(e) => {
                      setFilterYear(e.target.value ? Number(e.target.value) : null);
                      setPage(1);
                    }}
                    className="text-xs font-mono font-bold bg-transparent text-slate-800 dark:text-white focus:outline-none"
                  >
                    <option value="">All</option>
                    {sheetPreview.filter_options.year.map((yr: any) => (
                      <option key={yr} value={yr}>
                        {yr}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Dynamic Filter: entity_type */}
              {sheetPreview.filter_options.entity_type && (
                <div className="flex items-center gap-1.5 bg-slate-50 dark:bg-slate-800 px-2.5 py-1 rounded-xl border border-slate-200 dark:border-slate-700">
                  <span className="text-[11px] font-semibold text-slate-500">Entity Type:</span>
                  <select
                    value={filterEntityType ?? ""}
                    onChange={(e) => {
                      setFilterEntityType(e.target.value || null);
                      setPage(1);
                    }}
                    className="text-xs font-mono font-bold bg-transparent text-slate-800 dark:text-white focus:outline-none"
                  >
                    <option value="">All</option>
                    {sheetPreview.filter_options.entity_type.map((et: any) => (
                      <option key={et} value={et}>
                        {et}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Dynamic Filter: expert_id */}
              {sheetPreview.filter_options.expert_id && (
                <div className="flex items-center gap-1.5 bg-slate-50 dark:bg-slate-800 px-2.5 py-1 rounded-xl border border-slate-200 dark:border-slate-700">
                  <span className="text-[11px] font-semibold text-slate-500">Expert:</span>
                  <select
                    value={filterExpertId ?? ""}
                    onChange={(e) => {
                      setFilterExpertId(e.target.value || null);
                      setPage(1);
                    }}
                    className="text-xs font-mono font-bold bg-transparent text-slate-800 dark:text-white focus:outline-none"
                  >
                    <option value="">All ({sheetPreview.filter_options.expert_id.length})</option>
                    {sheetPreview.filter_options.expert_id.map((ex: any) => (
                      <option key={ex} value={ex}>
                        {ex}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Dynamic Filter: entity_id */}
              {sheetPreview.filter_options.entity_id && (
                <div className="flex items-center gap-1.5 bg-slate-50 dark:bg-slate-800 px-2.5 py-1 rounded-xl border border-slate-200 dark:border-slate-700">
                  <span className="text-[11px] font-semibold text-slate-500">Entity ID:</span>
                  <select
                    value={filterEntityId ?? ""}
                    onChange={(e) => {
                      setFilterEntityId(e.target.value || null);
                      setPage(1);
                    }}
                    className="text-xs font-mono font-bold bg-transparent text-slate-800 dark:text-white focus:outline-none"
                  >
                    <option value="">All ({sheetPreview.filter_options.entity_id.length})</option>
                    {sheetPreview.filter_options.entity_id.map((id: any) => (
                      <option key={id} value={id}>
                        {id}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Dynamic Filter: criterion or criterion_i */}
              {(sheetPreview.filter_options.criterion || sheetPreview.filter_options.criterion_i) && (
                <div className="flex items-center gap-1.5 bg-slate-50 dark:bg-slate-800 px-2.5 py-1 rounded-xl border border-slate-200 dark:border-slate-700">
                  <span className="text-[11px] font-semibold text-slate-500">Criterion:</span>
                  <select
                    value={filterCriterion ?? ""}
                    onChange={(e) => {
                      setFilterCriterion(e.target.value || null);
                      setPage(1);
                    }}
                    className="text-xs font-bold bg-transparent text-slate-800 dark:text-white focus:outline-none max-w-[180px]"
                  >
                    <option value="">All</option>
                    {(
                      sheetPreview.filter_options.criterion ??
                      sheetPreview.filter_options.criterion_i ??
                      []
                    ).map((c: any) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Rows per page */}
              <div className="flex items-center gap-1.5 bg-slate-50 dark:bg-slate-800 px-2.5 py-1 rounded-xl border border-slate-200 dark:border-slate-700">
                <span className="text-[11px] font-semibold text-slate-500">Rows/Page:</span>
                <select
                  value={pageSize}
                  onChange={(e) => {
                    setPageSize(Number(e.target.value));
                    setPage(1);
                  }}
                  className="text-xs font-mono font-bold bg-transparent text-slate-800 dark:text-white focus:outline-none"
                >
                  {[50, 100, 250, 500, 1000].map((sz) => (
                    <option key={sz} value={sz}>
                      {sz}
                    </option>
                  ))}
                </select>
              </div>

              {hasActiveFilters && (
                <button
                  onClick={handleClearFilters}
                  className="flex items-center gap-1 px-2.5 py-1 text-xs font-semibold text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/40 rounded-xl transition-colors"
                >
                  <X className="w-3.5 h-3.5" />
                  <span>Reset Filters</span>
                </button>
              )}
            </div>

            {/* Column Statistics Strip */}
            {showColumnStats && (
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-2 pt-1">
                {sheetPreview.columns.map((col) => {
                  const st = sheetPreview.column_stats[col];
                  if (!st) return null;
                  return (
                    <div
                      key={col}
                      className="p-2 rounded-xl bg-slate-50/80 dark:bg-slate-800/50 border border-slate-200/60 dark:border-slate-700/60 text-[11px]"
                    >
                      <div className="font-mono font-bold text-slate-800 dark:text-slate-200 truncate" title={col}>
                        {col}
                      </div>
                      {st.type === "numeric" ? (
                        <div className="text-[10px] font-mono text-slate-500 dark:text-slate-400 mt-0.5">
                          [{st.min ?? "–"} .. {st.max ?? "–"}] μ={st.mean ?? "–"}
                        </div>
                      ) : st.type === "boolean" ? (
                        <div className="text-[10px] font-mono text-slate-500 dark:text-slate-400 mt-0.5">
                          T: {st.true_count} • F: {st.false_count}
                        </div>
                      ) : (
                        <div className="text-[10px] font-mono text-slate-500 dark:text-slate-400 mt-0.5">
                          {st.distinct} distinct values
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Data Table */}
          <div className="relative overflow-x-auto max-h-[640px] overflow-y-auto">
            {loadingSheet && (
              <div className="absolute inset-0 z-20 bg-white/60 dark:bg-slate-900/60 backdrop-blur-[1px] flex items-center justify-center">
                <div className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-bold shadow-lg">
                  Loading {activeSheet}...
                </div>
              </div>
            )}

            <table className="w-full text-left border-collapse text-xs">
              <thead className="sticky top-0 z-10 bg-slate-100 dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 shadow-xs">
                <tr>
                  <th className="py-2.5 px-3 font-mono text-[10px] text-slate-400 uppercase w-12 text-center">
                    #
                  </th>
                  {sheetPreview.columns.map((col) => {
                    const isSorted = sortBy === col;
                    return (
                      <th
                        key={col}
                        onClick={() => handleToggleSort(col)}
                        className="py-2.5 px-3 font-mono text-[11px] font-bold text-slate-700 dark:text-slate-200 cursor-pointer hover:bg-slate-200/70 dark:hover:bg-slate-700/70 select-none whitespace-nowrap transition-colors"
                      >
                        <div className="flex items-center gap-1.5">
                          <span>{col}</span>
                          {isSorted ? (
                            sortDir === "asc" ? (
                              <ArrowUp className="w-3.5 h-3.5 text-brand-600 dark:text-brand-400" />
                            ) : (
                              <ArrowDown className="w-3.5 h-3.5 text-brand-600 dark:text-brand-400" />
                            )
                          ) : (
                            <ArrowUpDown className="w-3 h-3 text-slate-400 opacity-50" />
                          )}
                        </div>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                {sheetPreview.rows.length === 0 ? (
                  <tr>
                    <td
                      colSpan={sheetPreview.columns.length + 1}
                      className="py-12 text-center text-slate-400 dark:text-slate-500"
                    >
                      No rows match the active filter criteria in {sheetPreview.sheet_name}.
                    </td>
                  </tr>
                ) : (
                  sheetPreview.rows.map((row, rIdx) => {
                    const rowNumber = (sheetPreview.page - 1) * sheetPreview.page_size + rIdx + 1;
                    return (
                      <tr
                        key={rIdx}
                        className="hover:bg-slate-50/90 dark:hover:bg-slate-800/50 transition-colors"
                      >
                        <td className="py-2 px-3 font-mono text-[11px] text-slate-400 text-center bg-slate-50/40 dark:bg-slate-900/40">
                          {rowNumber}
                        </td>
                        {sheetPreview.columns.map((col) => (
                          <td
                            key={col}
                            className="py-2 px-3 text-slate-700 dark:text-slate-200 whitespace-nowrap"
                          >
                            {formatCellValue(col, row[col])}
                          </td>
                        ))}
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {/* Pagination Footer */}
          <div className="px-5 py-3 bg-slate-50 dark:bg-slate-800/60 border-t border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="text-slate-500 dark:text-slate-400 font-mono">
              Showing{" "}
              <strong className="text-slate-800 dark:text-slate-200">
                {sheetPreview.filtered_rows === 0
                  ? 0
                  : (sheetPreview.page - 1) * sheetPreview.page_size + 1}
              </strong>{" "}
              to{" "}
              <strong className="text-slate-800 dark:text-slate-200">
                {Math.min(sheetPreview.page * sheetPreview.page_size, sheetPreview.filtered_rows)}
              </strong>{" "}
              of{" "}
              <strong className="text-slate-800 dark:text-slate-200">
                {sheetPreview.filtered_rows.toLocaleString()}
              </strong>{" "}
              rows
              {sheetPreview.filtered_rows !== sheetPreview.total_rows &&
                ` (filtered from ${sheetPreview.total_rows.toLocaleString()})`}
            </div>

            <div className="flex items-center gap-1.5">
              <button
                onClick={() => setPage(1)}
                disabled={sheetPreview.page <= 1}
                className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 disabled:opacity-40 hover:bg-slate-100"
                title="First page"
              >
                <ChevronsLeft className="w-4 h-4" />
              </button>
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={sheetPreview.page <= 1}
                className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 disabled:opacity-40 hover:bg-slate-100"
                title="Previous page"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>

              <span className="px-3 py-1 font-mono font-bold text-slate-700 dark:text-slate-200">
                Page {sheetPreview.page} / {sheetPreview.total_pages}
              </span>

              <button
                onClick={() => setPage((p) => Math.min(sheetPreview.total_pages, p + 1))}
                disabled={sheetPreview.page >= sheetPreview.total_pages}
                className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 disabled:opacity-40 hover:bg-slate-100"
                title="Next page"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
              <button
                onClick={() => setPage(sheetPreview.total_pages)}
                disabled={sheetPreview.page >= sheetPreview.total_pages}
                className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 disabled:opacity-40 hover:bg-slate-100"
                title="Last page"
              >
                <ChevronsRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
