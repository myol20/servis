import { apiBlob, apiRequest, fetchAll } from "./api";
import type { ChronicFault } from "./chronic";

export type TriageLevel = "normal" | "caution" | "urgent" | "emergency";
export type CaseStatus = "open" | "closed";
export type ConsentStatus = "pending" | "granted" | "revoked";

export const severityLabels = { low: "Hafif", medium: "Orta", high: "Şiddetli" } as const;
export type Severity = keyof typeof severityLabels;

export const conditionLabels = {
  always: "Her zaman",
  cold_start: "Soğuk çalıştırmada",
  warm_engine: "Motor ısınınca",
  idle: "Rölantide",
  acceleration: "Hızlanırken",
  braking: "Fren yaparken",
  turning: "Dönüşlerde",
  high_speed: "Yüksek hızda",
} as const;
export type Condition = keyof typeof conditionLabels;

export const onsetLabels = {
  today: "Bugün",
  this_week: "Bu hafta",
  this_month: "Bu ay",
  longer: "Daha uzun süredir",
} as const;
export type Onset = keyof typeof onsetLabels;

export const levelLabels: Record<TriageLevel, string> = {
  normal: "Normal",
  caution: "Dikkat",
  urgent: "Acil",
  emergency: "Çok acil",
};

export const consentLabels: Record<ConsentStatus, string> = {
  pending: "Onay bekliyor",
  granted: "Onaylı",
  revoked: "Onay geri alındı",
};

export const isCritical = (level: TriageLevel) => level === "urgent" || level === "emergency";

export interface CatalogOption {
  code: string;
  label: string;
}

export interface SymptomCatalog {
  rules_version: string;
  categories: { code: string; label: string; critical: boolean; symptoms: CatalogOption[] }[];
  warning_lights: CatalogOption[];
  attachment_max_bytes: number;
  attachment_media_types: string[];
  attachment_extensions: string[];
}

export interface SymptomInput {
  code: string;
  severity: Severity;
  when?: Condition | null;
  onset?: Onset | null;
}

export interface CaseSymptom extends SymptomInput {
  label: string;
}

export interface FollowUpQuestion {
  id: string;
  text: string;
  options: { id: string; label: string }[];
}

export interface TriageResult {
  id: string;
  case_id: string;
  level: TriageLevel;
  matched_rule_ids: string[];
  rules_version: string;
  reasons: { rule_id: string; category: string; level: TriageLevel; text: string }[];
  title: string;
  message: string;
  drive_advice: string;
  safe_stop: string[];
  support: string;
  emergency_call: string | null;
  follow_up_questions: FollowUpQuestion[];
  safe_checks: string[];
  diagnosis_allowed: boolean;
  created_at: string;
}

export interface Attachment {
  id: string;
  case_id: string;
  media_type: string;
  size_bytes: number;
  consent_status: ConsentStatus;
  consent_updated_at: string | null;
  created_at: string;
}

export interface CaseSummary {
  id: string;
  vehicle_id: string;
  description: string | null;
  mileage_km: number | null;
  status: CaseStatus;
  severity: TriageLevel;
  chronic_fault: ChronicFault | null;
  created_at: string;
  updated_at: string;
}

export interface DiagnosticCase extends CaseSummary {
  symptoms: CaseSymptom[];
  warning_lights: string[];
  triage_answers: Record<string, string>;
  attachments: Attachment[];
  triage: TriageResult;
}

export interface CaseCreate {
  vehicle_id: string;
  description?: string | null;
  mileage_km?: number | null;
  symptoms: SymptomInput[];
  warning_lights: string[];
}

export type CaseUpdate = Partial<Omit<CaseCreate, "vehicle_id">> & { status?: CaseStatus };

export const confidenceLabels = { low: "Düşük", medium: "Orta", high: "Yüksek" } as const;
export type ConfidenceBand = keyof typeof confidenceLabels;

export const sourceTypeLabels: Record<string, string> = {
  manufacturer_bulletin: "Üretici bülteni",
  licensed_provider: "Lisanslı sağlayıcı",
  service_record: "Servis kaydı",
  public_foreign: "Yabancı kamuya açık kaynak",
  forum_or_social: "Forum / sosyal medya",
  synthetic: "Sentetik test verisi",
};

export type EvaluationStatus =
  | "blocked"
  | "safety_questions_pending"
  | "missing_variant"
  | "insufficient_data"
  | "no_knowledge"
  | "inconclusive"
  | "evaluated";

export interface MatchReason {
  rule: string;
  text: string;
}

export interface SuggestionSource {
  id: string;
  source_name: string;
  source_type: string;
  source_url: string | null;
  document_reference: string | null;
  published_at: string;
}

export interface PossibleCause {
  rank: number;
  fault_id: string;
  knowledge_version_id: string;
  revision: number;
  title: string;
  description: string;
  severity: "low" | "medium" | "high" | "critical";
  evidence_level: ConfidenceBand;
  is_synthetic: boolean;
  confidence_band: ConfidenceBand;
  explanation: string;
  why_matched: MatchReason[];
  caveats: MatchReason[];
  source_ids: string[];
  sources: SuggestionSource[];
  next_step: string;
  safe_user_actions: string[];
  professional_actions: string[];
  published_at: string;
}

export interface Evaluation {
  case_id: string;
  status: EvaluationStatus;
  message: string;
  referral: string;
  safety: Pick<
    TriageResult,
    | "level"
    | "rules_version"
    | "title"
    | "message"
    | "drive_advice"
    | "support"
    | "emergency_call"
    | "reasons"
    | "diagnosis_allowed"
  >;
  possible_causes: PossibleCause[];
  need_more_information: FollowUpQuestion[];
  disclaimer: string;
  engine_version: string;
  kb_version: string | null;
}

export interface EvaluateRequest {
  fault_codes: string[];
  answers: Record<string, string>;
}

export function parseFaultCodes(value: string): { codes: string[]; error: string | null } {
  const codes = [
    ...new Set(
      value
        .split(/[\s,;]+/)
        .filter(Boolean)
        .map((code) => code.toUpperCase()),
    ),
  ];
  if (codes.some((code) => !/^[A-Z0-9-]{2,16}$/.test(code))) {
    return { codes, error: "Arıza kodları yalnızca harf, rakam ve tire içerebilir." };
  }
  if (codes.length > 20) return { codes, error: "En fazla 20 arıza kodu girebilirsiniz." };
  return { codes, error: null };
}

const fallbackTypes: Record<string, string> = {
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  webp: "image/webp",
  mp3: "audio/mpeg",
  wav: "audio/wav",
  ogg: "audio/ogg",
  oga: "audio/ogg",
  opus: "audio/ogg",
  m4a: "audio/mp4",
  webm: "audio/webm",
  weba: "audio/webm",
};

export function fileExtension(file: File): string {
  const dot = file.name.lastIndexOf(".");
  return dot < 0 ? "" : file.name.slice(dot + 1).toLowerCase();
}

export function validateFile(file: File, catalog: SymptomCatalog): string | null {
  if (!catalog.attachment_extensions.includes(fileExtension(file))) {
    return "Yalnızca fotoğraf (JPEG, PNG, WebP) ve ses dosyaları yüklenebilir.";
  }
  if (file.size === 0) return "Dosya boş.";
  if (file.size > catalog.attachment_max_bytes) {
    return `Dosya en fazla ${formatBytes(catalog.attachment_max_bytes)} olabilir.`;
  }
  return null;
}

export function formatBytes(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1).replace(/\.0$/, "")} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export const formatDate = (value: string) =>
  new Date(value).toLocaleString("tr-TR", { dateStyle: "medium", timeStyle: "short" });

const q = encodeURIComponent;
const base = "/diagnostic-cases";
const casePath = (id: string) => `${base}/${q(id)}`;
const filePath = (id: string, attachmentId: string) =>
  `${casePath(id)}/attachments/${q(attachmentId)}`;

export const caseApi = {
  catalog: (signal?: AbortSignal) =>
    apiRequest<SymptomCatalog>(`${base}/symptom-catalog`, { signal }),
  list: (signal?: AbortSignal) => fetchAll<CaseSummary>(base, signal),
  forVehicle: (vehicleId: string, signal?: AbortSignal) =>
    fetchAll<CaseSummary>(`${base}?vehicle_id=${q(vehicleId)}`, signal),
  get: (id: string, signal?: AbortSignal) => apiRequest<DiagnosticCase>(casePath(id), { signal }),
  create: (body: CaseCreate) => apiRequest<DiagnosticCase>(base, { method: "POST", body }),
  update: (id: string, body: CaseUpdate) =>
    apiRequest<DiagnosticCase>(casePath(id), { method: "PATCH", body }),
  remove: (id: string) => apiRequest<void>(casePath(id), { method: "DELETE" }),
  triage: (id: string, answers: Record<string, string> = {}) =>
    apiRequest<TriageResult>(`${casePath(id)}/triage`, { method: "POST", body: { answers } }),
  evaluate: (id: string, body: EvaluateRequest) =>
    apiRequest<Evaluation>(`${casePath(id)}/evaluate`, { method: "POST", body }),

  upload: (id: string, file: File, consent: boolean) => {
    const extension = fileExtension(file);
    return apiRequest<Attachment>(`${casePath(id)}/attachments?consent=${consent}`, {
      method: "POST",
      raw: {
        body: file,
        headers: {
          "Content-Type":
            file.type && file.type !== "video/webm"
              ? file.type
              : (fallbackTypes[extension] ?? "application/octet-stream"),
          "X-File-Extension": extension,
        },
      },
    });
  },
  setConsent: (id: string, attachmentId: string, consent_status: "granted" | "revoked") =>
    apiRequest<Attachment>(filePath(id, attachmentId), {
      method: "PATCH",
      body: { consent_status },
    }),
  removeAttachment: (id: string, attachmentId: string) =>
    apiRequest<void>(filePath(id, attachmentId), { method: "DELETE" }),
  download: async (id: string, attachmentId: string) => {
    const { url } = await apiRequest<{ url: string; expires_at: string }>(
      `${filePath(id, attachmentId)}/download-url`,
      { method: "POST" },
    );
    return apiBlob(url);
  },
};
