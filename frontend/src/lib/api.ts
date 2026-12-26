import type {
  Campaign,
  CampaignCreatePayload,
  CreatorProfile,
  CreatorsListResponse,
  EvaluationSummaryResponse,
  HealthResponse,
  PlanResponse,
  PlanSummaryItem,
  RateCardResponse,
  RiskTolerance,
  TrendsResponse,
} from "./types";

const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim().replace(/\/+$/, "");
const BASE_URL = configuredBaseUrl || (import.meta.env.DEV ? "/api/v1" : "");

export const apiConnectionHint = import.meta.env.DEV
  ? "Check that the local FastAPI server is running."
  : "Check the hosted FastAPI service and its connection settings.";

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(status: number, message: string, detail: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (!import.meta.env.DEV && !BASE_URL.startsWith("https://")) {
    throw new Error("Set VITE_API_BASE_URL to the hosted HTTPS API URL ending in /api/v1 and redeploy the frontend.");
  }

  const headers = new Headers(init?.headers);
  if (init?.body != null && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers,
  });

  if (!res.ok) {
    let detail: unknown = null;
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      detail = body?.detail ?? body;
      if (typeof detail === "string") {
        message = detail;
      } else if (detail && typeof detail === "object" && "message" in detail) {
        const dObj = detail as { message?: string; reasons?: string[] };
        message = dObj.reasons?.length
          ? `${dObj.message ?? "Constraint error"} ${dObj.reasons.join(" ")}`
          : dObj.message ?? message;
      }
    } catch {
      // ignore json parse failure
    }
    throw new ApiError(res.status, message, detail);
  }

  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  rateCard: () => request<RateCardResponse>("/rate-card"),
  creators: (params?: {
    category?: string;
    price_band?: string;
    fit_tier?: string;
    risk_level?: string;
    exclude_avoid?: boolean;
    search?: string;
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== "" && v !== false) {
          qs.set(k, String(v));
        }
      });
    }
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<CreatorsListResponse>(`/creators${suffix}`);
  },
  creator: (channelId: string) =>
    request<{ data_label: string; creator: CreatorProfile }>(`/creators/${encodeURIComponent(channelId)}`),
  trends: (params?: { limit?: number; label?: string }) => {
    const qs = new URLSearchParams();
    if (params?.limit) qs.set("limit", String(params.limit));
    if (params?.label) qs.set("label", params.label);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<TrendsResponse>(`/trends${suffix}`);
  },
  evaluationSummary: () => request<EvaluationSummaryResponse>("/evaluation/summary"),
  listCampaigns: () => request<Campaign[]>("/campaigns"),
  getCampaign: (id: number) => request<Campaign>(`/campaigns/${id}`),
  createCampaign: (payload: CampaignCreatePayload) =>
    request<Campaign>("/campaigns", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listCampaignPlans: (campaignId: number) =>
    request<PlanSummaryItem[]>(`/campaigns/${campaignId}/plans`),
  generatePlan: (
    campaignId: number,
    payload?: {
      exclude_creator_ids?: string[];
      include_creator_ids?: string[];
      exclude_flagged_anomalies?: boolean;
      preferred_categories?: string[];
      risk_tolerance?: RiskTolerance;
      budget_inr_override?: number;
    }
  ) =>
    request<PlanResponse>(`/campaigns/${campaignId}/plans`, {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    }),
  getPlan: (planId: number) => request<PlanResponse>(`/plans/${planId}`),
  editPlan: (
    planId: number,
    payload: {
      instruction: string;
      budget_inr?: number;
      risk_tolerance?: RiskTolerance;
      exclude_creator_ids?: string[];
      include_creator_ids?: string[];
      exclude_flagged_anomalies?: boolean;
      preferred_categories?: string[];
      max_mega_creators?: number;
      min_creators?: number;
      max_posts_per_creator?: number;
    }
  ) =>
    request<PlanResponse>(`/plans/${planId}/edit`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  approvePlan: (
    planId: number,
    payload: {
      approved_by: string;
      expected_revision: number;
      manager_note?: string;
      confirm_no_real_payment: boolean;
    }
  ) =>
    request<PlanResponse>(`/plans/${planId}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
