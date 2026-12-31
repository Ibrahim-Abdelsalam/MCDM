import {
  CompanyListResponse,
  CompanyRecord,
  CompareRequest,
  CompareResponse,
  CompareWeightsRequest,
  CompareWeightsResponse,
  CompanyJudgmentsResponse,
  CriteriaResponse,
  CriterionDef,
  DatasetSolveRequest,
  DatasetSolveResponse,
  DatasetVikorCompareRequest,
  DatasetVikorCompareResponse,
  DEMATELRequest,
  DEMATELResponse,
  EntityRole,
  ExpertAveragesResponse,
  GenerateCompaniesRequest,
  LoadIntoPipelineRequest,
  LoadIntoPipelineResponse,
  MatchingHistoryEntry,
  MatchingIndustry,
  MatchingMarketRequest,
  MatchingScoresResponse,
  MatchingSolveRequest,
  MatchingSolveResponse,
  SheetPreviewResponse,
  SolveRequest,
  SolveResponse,
  WeightsRequest,
  WeightsResponse,
  WorkbookOverviewResponse,
  WorkbookSettings,
  WorkspaceVikorCompareRequest,
  WorkspaceTopsisCompareResponse,
  WorkspaceVikorCompareResponse,
} from "../types/api";

const API_BASE = "/api";

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let errorMsg = `Server error (${res.status})`;
    try {
      const errData = await res.json();
      if (errData.detail) {
        errorMsg = typeof errData.detail === "string" ? errData.detail : JSON.stringify(errData.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(errorMsg);
  }
  return res.json();
}

export const api = {
  getHealth: async (): Promise<{ status: string; version: string; methods: string[] }> => {
    const res = await fetch(`${API_BASE}/health`);
    return handleResponse(res);
  },

  getDemoData: async (): Promise<any> => {
    const res = await fetch(`${API_BASE}/demo-data`);
    return handleResponse(res);
  },

  computeWeights: async (data: WeightsRequest): Promise<WeightsResponse> => {
    const res = await fetch(`${API_BASE}/weights`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<WeightsResponse>(res);
  },

  getExpertAverages: async (entityType: EntityRole, seed: number): Promise<ExpertAveragesResponse> => {
    const res = await fetch(`${API_BASE}/weights/expert-averages?entity_type=${entityType}&seed=${seed}`);
    return handleResponse<ExpertAveragesResponse>(res);
  },

  solve: async (data: SolveRequest): Promise<SolveResponse> => {
    const res = await fetch(`${API_BASE}/solve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<SolveResponse>(res);
  },

  solveDataset: async (data: DatasetSolveRequest): Promise<DatasetSolveResponse> => {
    const res = await fetch(`${API_BASE}/solve/dataset`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<DatasetSolveResponse>(res);
  },

  // Takes the same inputs as the VIKOR comparison; vikor_v is not used
  solveWorkspaceTopsisCompare: async (
    data: Omit<WorkspaceVikorCompareRequest, "vikor_v">
  ): Promise<WorkspaceTopsisCompareResponse> => {
    const res = await fetch(`${API_BASE}/solve/topsis-compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<WorkspaceTopsisCompareResponse>(res);
  },

  solveWorkspaceFuzzyTopsisCompare: async (
    data: Omit<WorkspaceVikorCompareRequest, "vikor_v">
  ): Promise<WorkspaceTopsisCompareResponse> => {
    const res = await fetch(`${API_BASE}/solve/fuzzy-topsis-compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<WorkspaceTopsisCompareResponse>(res);
  },

  solveWorkspaceVikorCompare: async (
    data: WorkspaceVikorCompareRequest
  ): Promise<WorkspaceVikorCompareResponse> => {
    const res = await fetch(`${API_BASE}/solve/vikor-compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<WorkspaceVikorCompareResponse>(res);
  },

  solveDatasetVikorCompare: async (
    data: DatasetVikorCompareRequest
  ): Promise<DatasetVikorCompareResponse> => {
    const res = await fetch(`${API_BASE}/solve/dataset/vikor-compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<DatasetVikorCompareResponse>(res);
  },

  runDematel: async (data: DEMATELRequest): Promise<DEMATELResponse> => {
    const res = await fetch(`${API_BASE}/dematel`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<DEMATELResponse>(res);
  },

  compare: async (data: CompareRequest): Promise<CompareResponse> => {
    const res = await fetch(`${API_BASE}/compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<CompareResponse>(res);
  },

  compareWeights: async (data: CompareWeightsRequest): Promise<CompareWeightsResponse> => {
    const res = await fetch(`${API_BASE}/compare/weights`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<CompareWeightsResponse>(res);
  },

  getCriteria: async (entityType: EntityRole): Promise<CriteriaResponse> => {
    const res = await fetch(`${API_BASE}/criteria?entity_type=${entityType}`);
    return handleResponse<CriteriaResponse>(res);
  },

  addCriterion: async (entityType: EntityRole, data: CriterionDef): Promise<CriteriaResponse> => {
    const res = await fetch(`${API_BASE}/criteria?entity_type=${entityType}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<CriteriaResponse>(res);
  },

  deleteCriterion: async (entityType: EntityRole, name: string): Promise<CriteriaResponse> => {
    const res = await fetch(`${API_BASE}/criteria/${encodeURIComponent(name)}?entity_type=${entityType}`, {
      method: "DELETE",
    });
    return handleResponse<CriteriaResponse>(res);
  },

  updateCriterion: async (entityType: EntityRole, oldName: string, data: CriterionDef): Promise<CriteriaResponse> => {
    const res = await fetch(`${API_BASE}/criteria/${encodeURIComponent(oldName)}?entity_type=${entityType}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<CriteriaResponse>(res);
  },

  listCompanies: async (entityType: EntityRole): Promise<CompanyListResponse> => {
    const res = await fetch(`${API_BASE}/companies?entity_type=${entityType}`);
    return handleResponse<CompanyListResponse>(res);
  },

  saveCompany: async (data: CompanyRecord): Promise<CompanyRecord> => {
    const res = await fetch(`${API_BASE}/companies`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<CompanyRecord>(res);
  },

  deleteCompany: async (name: string, entityType: EntityRole): Promise<{ status: string; message: string }> => {
    const res = await fetch(`${API_BASE}/companies/${encodeURIComponent(name)}?entity_type=${entityType}`, {
      method: "DELETE",
    });
    return handleResponse<{ status: string; message: string }>(res);
  },

  generateCompanies: async (data: GenerateCompaniesRequest): Promise<CompanyListResponse> => {
    const res = await fetch(`${API_BASE}/companies/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<CompanyListResponse>(res);
  },

  getGeneratedWorkbook: async (
    seed: number = 42,
    tfnDelta: number = 1,
    initialSheet: string = "Criteria",
    pageSize: number = 100,
    nSuppliers: number = 15,
    nBuyers: number = 5,
    marketIndustry: string = "Automotive"
  ): Promise<WorkbookOverviewResponse> => {
    const params = new URLSearchParams({
      seed: String(seed),
      tfn_delta: String(tfnDelta),
      initial_sheet: initialSheet,
      page_size: String(pageSize),
      n_suppliers: String(nSuppliers),
      n_buyers: String(nBuyers),
      market_industry: marketIndustry,
    });
    const res = await fetch(`${API_BASE}/generator/workbook?${params.toString()}`);
    return handleResponse<WorkbookOverviewResponse>(res);
  },

  getGeneratorSheetPreview: async (
    sheetName: string,
    paramsObj: {
      seed: number;
      tfn_delta: number;
      n_suppliers?: number;
      n_buyers?: number;
      market_industry?: string;
      page?: number;
      page_size?: number;
      search?: string;
      sort_by?: string | null;
      sort_dir?: "asc" | "desc";
      year?: number | null;
      entity_type?: string | null;
      expert_id?: string | null;
      entity_id?: string | null;
      criterion?: string | null;
    }
  ): Promise<SheetPreviewResponse> => {
    const params = new URLSearchParams({
      seed: String(paramsObj.seed),
      tfn_delta: String(paramsObj.tfn_delta),
      n_suppliers: String(paramsObj.n_suppliers ?? 15),
      n_buyers: String(paramsObj.n_buyers ?? 5),
      market_industry: paramsObj.market_industry ?? "Automotive",
      page: String(paramsObj.page ?? 1),
      page_size: String(paramsObj.page_size ?? 100),
    });
    if (paramsObj.search) params.set("search", paramsObj.search);
    if (paramsObj.sort_by) params.set("sort_by", paramsObj.sort_by);
    if (paramsObj.sort_dir) params.set("sort_dir", paramsObj.sort_dir);
    if (paramsObj.year !== undefined && paramsObj.year !== null) params.set("year", String(paramsObj.year));
    if (paramsObj.entity_type) params.set("entity_type", paramsObj.entity_type);
    if (paramsObj.expert_id) params.set("expert_id", paramsObj.expert_id);
    if (paramsObj.entity_id) params.set("entity_id", paramsObj.entity_id);
    if (paramsObj.criterion) params.set("criterion", paramsObj.criterion);

    const res = await fetch(`${API_BASE}/generator/sheet/${encodeURIComponent(sheetName)}?${params.toString()}`);
    return handleResponse<SheetPreviewResponse>(res);
  },

  loadGeneratedIntoPipeline: async (data: LoadIntoPipelineRequest): Promise<LoadIntoPipelineResponse> => {
    const res = await fetch(`${API_BASE}/generator/load-into-pipeline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<LoadIntoPipelineResponse>(res);
  },

  getMatchingIndustries: async (workbook: WorkbookSettings, year: number): Promise<MatchingIndustry[]> => {
    const params = new URLSearchParams({
      year: String(year),
      seed: String(workbook.seed),
      tfn_delta: String(workbook.tfn_delta),
      n_suppliers: String(workbook.n_suppliers),
      n_buyers: String(workbook.n_buyers),
      market_industry: workbook.market_industry,
    });
    const res = await fetch(`${API_BASE}/matching/industries?${params.toString()}`);
    return handleResponse<MatchingIndustry[]>(res);
  },

  getMatchingScores: async (data: MatchingMarketRequest): Promise<MatchingScoresResponse> => {
    const res = await fetch(`${API_BASE}/matching/scores`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<MatchingScoresResponse>(res);
  },

  solveMatching: async (data: MatchingSolveRequest, signal?: AbortSignal): Promise<MatchingSolveResponse> => {
    const res = await fetch(`${API_BASE}/matching/solve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
      signal,
    });
    return handleResponse<MatchingSolveResponse>(res);
  },

  getMatchingHistory: async (limit = 100): Promise<MatchingHistoryEntry[]> => {
    const res = await fetch(`${API_BASE}/matching/history?limit=${limit}`);
    return handleResponse<MatchingHistoryEntry[]>(res);
  },

  // A company's experts with their matrices as generated, without the user's edits
  getCompanyJudgments: async (workbook: WorkbookSettings, companyId: string, year: number): Promise<CompanyJudgmentsResponse> => {
    const params = new URLSearchParams({
      company_id: companyId,
      year: String(year),
      seed: String(workbook.seed),
      tfn_delta: String(workbook.tfn_delta),
      n_suppliers: String(workbook.n_suppliers),
      n_buyers: String(workbook.n_buyers),
      market_industry: workbook.market_industry,
    });
    const res = await fetch(`${API_BASE}/matching/judgments?${params.toString()}`);
    return handleResponse<CompanyJudgmentsResponse>(res);
  },
};
