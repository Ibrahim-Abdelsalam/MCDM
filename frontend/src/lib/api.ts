import {
  CompanyListResponse,
  CompanyRecord,
  CompareRequest,
  CompareResponse,
  CriteriaResponse,
  CriterionDef,
  DEMATELRequest,
  DEMATELResponse,
  EntityRole,
  ExpertAveragesResponse,
  GenerateCompaniesRequest,
  SolveRequest,
  SolveResponse,
  WeightSchemeListResponse,
  WeightSchemeRecord,
  WeightsRequest,
  WeightsResponse,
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

  listWeightSchemes: async (entityType: EntityRole): Promise<WeightSchemeListResponse> => {
    const res = await fetch(`${API_BASE}/weight-schemes?entity_type=${entityType}`);
    return handleResponse<WeightSchemeListResponse>(res);
  },

  saveWeightScheme: async (data: WeightSchemeRecord): Promise<WeightSchemeRecord> => {
    const res = await fetch(`${API_BASE}/weight-schemes`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    return handleResponse<WeightSchemeRecord>(res);
  },

  deleteWeightScheme: async (name: string, entityType: EntityRole): Promise<{ status: string; message: string }> => {
    const res = await fetch(`${API_BASE}/weight-schemes/${encodeURIComponent(name)}?entity_type=${entityType}`, {
      method: "DELETE",
    });
    return handleResponse<{ status: string; message: string }>(res);
  },
};
