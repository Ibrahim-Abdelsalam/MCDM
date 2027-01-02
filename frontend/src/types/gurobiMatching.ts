import { WorkbookSettings } from "./api";

export type CapacitySetting = number | Record<string, number> | null;

export interface GurobiMatchingRequest extends WorkbookSettings {
  year: number;
  industry: string | null;
  omega: number;
  q_b: CapacitySetting;
  q_s: CapacitySetting;
}

export interface MatchedPair {
  buyer_id: string;
  supplier_id: string;
  u: number;
  v: number;
  w: number;
  supplier_is_buyers_choice: number;
  buyer_is_suppliers_choice: number;
}

interface MatchingCompany {
  entity_id: string;
  industry: string;
  country: string;
  company_size: string;
  qualified: boolean;
  capacity?: number;
}

export interface MatchingRun {
  id: string;
  created_at: string;
  status: "solved" | "failed";
  request: GurobiMatchingRequest;
  inputs: {
    industries: string[];
    skipped_industries: string[];
    buyers: MatchingCompany[];
    suppliers: MatchingCompany[];
    capacities?: { buyer: Record<string, number>; supplier: Record<string, number> };
    effective_capacities?: { buyer: Record<string, number>; supplier: Record<string, number> };
    pairs: Array<{ buyer_id: string; supplier_id: string; u: number; v: number; terminated: boolean }>;
    terminated_pairs: Array<{ industry: string; buyer_id: string; supplier_id: string; end_year: number }>;
    assumptions: Record<string, string | number>;
  } | null;
  input_hash: string | null;
  result: {
    Z: number;
    buyer_satisfaction: number;
    supplier_satisfaction: number;
    pairs: MatchedPair[];
    unmatched_buyers: string[];
    unmatched_suppliers: string[];
    other_optimal_matchings: MatchedPair[][];
    check_problems: string[];
  } | null;
  metrics: Record<string, number> | null;
  solver: Record<string, string | number> | null;
  error: { stage: string; type: string; message: string; traceback: string } | null;
  environment: Record<string, string>;
  timing: Record<string, number>;
  note: string;
  history_error?: string;
}

export interface MatchingRunSummary {
  id: string;
  created_at: string;
  status: "solved" | "failed";
  request: GurobiMatchingRequest;
  Z: number | null;
  matched_pairs: number | null;
  error_stage: string | null;
  error_message: string | null;
  total_seconds: number;
  note: string;
}

export interface MatchingHistory {
  runs: MatchingRunSummary[];
  unreadable_files: string[];
}
