import { apiRequest } from "./api";

export interface AnalyticsConsent {
  purpose: "analytics";
  granted: boolean;
  granted_at: string | null;
  policy_version: string;
}

export type KpiUnit = "ratio" | "count" | "seconds" | "score";

export interface Kpi {
  key: string;
  label: string;
  unit: KpiUnit;
  value: number | null;
  numerator: number | null;
  sample_size: number;
  target: number | null;
}

export interface PilotDashboardData {
  generated_at: string;
  start: string | null;
  end: string | null;
  event_count: number;
  participant_count: number;
  kpis: Kpi[];
}

export type ReviewKind = "routing" | "triage";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export const pilotApi = {
  consent: (signal?: AbortSignal) =>
    apiRequest<AnalyticsConsent>("/consents/analytics", { signal }),
  grant: (policyVersion: string) =>
    apiRequest<AnalyticsConsent>("/consents/analytics", {
      method: "POST",
      body: { granted: true, policy_version: policyVersion },
    }),
  withdraw: () => apiRequest<void>("/consents/analytics", { method: "DELETE" }),
  satisfaction: (caseId: string, score: number) =>
    apiRequest<void>(`/diagnostic-cases/${encodeURIComponent(caseId)}/satisfaction`, {
      method: "POST",
      body: { score },
    }),
  review: (caseId: string, kind: ReviewKind, failed: boolean) =>
    apiRequest<void>(`/admin/pilot/cases/${encodeURIComponent(caseId)}/reviews`, {
      method: "POST",
      body: { kind, failed },
    }),
  kpis: (lastWeek: boolean, signal?: AbortSignal) => {
    if (!lastWeek) return apiRequest<PilotDashboardData>("/admin/pilot/kpis", { signal });
    const start = new Date(Date.now() - WEEK_MS).toISOString();
    const query = new URLSearchParams({ start });
    return apiRequest<PilotDashboardData>(`/admin/pilot/kpis?${query}`, { signal });
  },
};

const number = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 1 });
const percent = new Intl.NumberFormat("tr-TR", { style: "percent", maximumFractionDigits: 1 });

export function formatKpi(unit: KpiUnit, value: number): string {
  switch (unit) {
    case "ratio":
      return percent.format(value);
    case "count":
      return number.format(value);
    case "score":
      return `${number.format(value)} / 5`;
    case "seconds":
      if (value < 60) return `${number.format(value)} sn`;
      if (value < 3600) return `${number.format(value / 60)} dk`;
      return `${number.format(value / 3600)} sa`;
  }
}
