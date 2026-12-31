import { RankingMethod, WorkbookSettings } from "../types/api";

// Settings for the Partner Rankings page. The generated workbook itself never changes
export interface MatchingSettings {
  year: number;
  // null: the first industry that has both sides
  industry: string | null;
  weightSource: "fuzzy_ahp" | "crisp_ahp";
  // Oldest year first
  yearWeights: number[];
  sortMethod: RankingMethod;
}

export const DEFAULT_MATCHING_SETTINGS: MatchingSettings = {
  year: 2023,
  industry: null,
  weightSource: "fuzzy_ahp",
  yearWeights: [0.2, 0.3, 0.5],
  sortMethod: "TOPSIS",
};

// The TFN spread is left out: it does not change the companies or their judgments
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
    if (text) {
      const parsed = JSON.parse(text);
      settings = {
        year: parsed.year ?? DEFAULT_MATCHING_SETTINGS.year,
        industry: parsed.industry ?? DEFAULT_MATCHING_SETTINGS.industry,
        weightSource: parsed.weightSource ?? DEFAULT_MATCHING_SETTINGS.weightSource,
        yearWeights: Array.isArray(parsed.yearWeights) ? parsed.yearWeights : DEFAULT_MATCHING_SETTINGS.yearWeights,
        sortMethod: parsed.sortMethod ?? DEFAULT_MATCHING_SETTINGS.sortMethod,
      };
    }
  } catch (err) {
    console.warn("Could not read the saved partner ranking settings:", err);
  }
  stored.set(key, settings);
  return settings;
};

export const writeMatchingSettings = (key: string, settings: MatchingSettings): void => {
  stored.set(key, settings);
  try {
    localStorage.setItem(STORAGE_PREFIX + key, JSON.stringify(settings));
  } catch (err) {
    console.warn("Could not save the partner ranking settings:", err);
  }
};
