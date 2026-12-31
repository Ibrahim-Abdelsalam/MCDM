import { JudgmentEdit, MatchingSolver, RankingMethod, TerminatedPair, WorkbookSettings } from "../types/api";

// Everything the user can change on the Matching page. The generated workbook itself never changes
export interface MatchingSettings {
  year: number;
  // null: the first industry that has both sides
  industry: string | null;
  weightSource: "fuzzy_ahp" | "crisp_ahp";
  // Oldest year first
  yearWeights: number[];
  // null until the user has compared the methods and chosen one
  method: RankingMethod | null;
  buyerPlaces: number;
  supplierPlaces: number;
  // Companies with another number of places than their side
  companyPlaces: Record<string, number>;
  // Weight of the buyers' satisfaction
  omega: number;
  // MILP engine for the 0-1 model; Gale-Shapley always runs
  solver: MatchingSolver;
  // null: the pairs of the workbook's Terminated_Pairs sheet
  terminatedPairs: TerminatedPair[] | null;
  judgments: JudgmentEdit[];
}

export const DEFAULT_MATCHING_SETTINGS: MatchingSettings = {
  year: 2023,
  industry: null,
  weightSource: "fuzzy_ahp",
  yearWeights: [0.2, 0.3, 0.5],
  method: null,
  buyerPlaces: 4,
  supplierPlaces: 2,
  companyPlaces: {},
  omega: 0.5,
  solver: "highs",
  terminatedPairs: null,
  judgments: [],
};

// The TFN spread is left out: it does not change the companies, their judgments or their pairs
export const workbookKey = (w: WorkbookSettings): string =>
  [w.seed, w.n_suppliers, w.n_buyers, w.market_industry].join("|");

const STORAGE_PREFIX = "mcdm-matching:";
const stored = new Map<string, MatchingSettings>();

// Settings saved in this browser for a workbook. The same object is returned until they are saved again
export const readMatchingSettings = (key: string): MatchingSettings => {
  const known = stored.get(key);
  if (known) return known;
  let settings = DEFAULT_MATCHING_SETTINGS;
  try {
    const text = localStorage.getItem(STORAGE_PREFIX + key);
    if (text) settings = { ...DEFAULT_MATCHING_SETTINGS, ...JSON.parse(text) };
  } catch (err) {
    console.warn("Could not read the saved matching settings:", err);
  }
  stored.set(key, settings);
  return settings;
};

export const writeMatchingSettings = (key: string, settings: MatchingSettings): void => {
  stored.set(key, settings);
  try {
    localStorage.setItem(STORAGE_PREFIX + key, JSON.stringify(settings));
  } catch (err) {
    console.warn("Could not save the matching settings:", err);
  }
};
