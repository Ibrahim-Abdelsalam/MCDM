import {
  CompareRequest,
  CompareResponse,
  DEMATELRequest,
  DEMATELResponse,
  SolveRequest,
  SolveResponse,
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
};
