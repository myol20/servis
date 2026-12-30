import { ApiError, apiBlob, apiRequest, fetchAll } from "./api";
import { fileExtension, type Attachment, type CaseSymptom, type TriageLevel } from "./cases";
import type { ChronicFault } from "./chronic";
import type { appointmentStatusLabels, SharedItem } from "./services";

export const verificationLabels = {
  pending: "Doğrulama bekliyor",
  verified: "Doğrulandı",
  suspended: "Askıya alındı",
} as const;
export type VerificationStatus = keyof typeof verificationLabels;

export const assignmentLabels = {
  offered: "Yanıt bekliyor",
  accepted: "Kabul edildi",
  declined: "Reddedildi",
  in_progress: "Çalışılıyor",
  completed: "Tamamlandı",
  cancelled: "İptal edildi",
} as const;
export type AssignmentStatus = keyof typeof assignmentLabels;

export const scopeLabels = {
  symptoms: "Belirtiler",
  attachments: "Ek dosyalar",
  vehicle: "Araç",
  contact: "İletişim",
} as const;
export type ShareScope = keyof typeof scopeLabels;

export const messageKindLabels = {
  message: "Mesaj",
  question: "Ek soru",
  offer: "Teklif",
} as const;
export type MessageKind = keyof typeof messageKindLabels;

export const documentLabels = {
  identity: "Kimlik belgesi",
  qualification: "Uzmanlık belgesi",
  other: "Diğer",
} as const;
export type DocumentType = keyof typeof documentLabels;

export const specialtyLabels: Record<string, string> = {
  general: "Genel bakım",
  engine: "Motor",
  transmission: "Şanzıman",
  brakes: "Fren",
  suspension: "Süspansiyon ve direksiyon",
  electrical: "Elektrik",
  climate: "Klima",
  tires: "Lastik",
  body: "Kaporta",
};

export interface MechanicDocument {
  id: string;
  document_type: DocumentType;
  media_type: string;
  size_bytes: number;
  created_at: string;
}

export interface MechanicProfile {
  id: string;
  user_id: string;
  name: string;
  verification_status: VerificationStatus;
  credentials_summary: string | null;
  specialties: { code: string; label: string }[];
  review_note: string | null;
  reviewed_at: string | null;
  branches: { id: string; name: string }[];
  documents: MechanicDocument[];
  metrics: {
    assigned: number;
    responded: number;
    completed: number;
    average_response_minutes: number | null;
    outcomes: number;
    confirmed_outcomes: number;
    disputed_outcomes: number;
  };
  created_at: string;
}

export interface CaseMessage {
  id: string;
  assignment_id: string;
  sender: "owner" | "mechanic";
  mine: boolean;
  kind: MessageKind;
  body: string;
  created_at: string;
}

export interface Part {
  name: string;
  quantity: number;
}

export interface RepairOutcome {
  id: string;
  assignment_id: string;
  confirmed_fault_id: string | null;
  confirmed_fault_title: string | null;
  diagnosis_summary: string;
  work_summary: string;
  parts: Part[];
  resolved: boolean;
  customer_confirmed: boolean;
  customer_confirmed_at: string | null;
  customer_disputed_at: string | null;
  created_at: string;
}

export interface OutcomeInput {
  confirmed_fault_id: string | null;
  diagnosis_summary: string;
  work_summary: string;
  parts: Part[];
  resolved: boolean;
}

export interface FaultOption {
  fault_id: string;
  title: string;
  is_synthetic: boolean;
}

export interface ShareState {
  scope: ShareScope;
  label: string;
  description: string;
  granted: boolean;
  granted_at: string | null;
}

export interface OwnerAssignment {
  id: string;
  case_id: string;
  branch_name: string;
  mechanic_name: string;
  mechanic_verified: boolean;
  status: AssignmentStatus;
  assigned_at: string;
  responded_at: string | null;
  active: boolean;
  can_message: boolean;
  shares: ShareState[];
  policy_version: string;
  outcome: RepairOutcome | null;
}

type AppointmentStatus = keyof typeof appointmentStatusLabels;

export interface MechanicCaseSummary {
  case_id: string;
  assignment_id: string;
  status: AssignmentStatus;
  branch_name: string;
  assigned_at: string;
  shared_scopes: ShareScope[];
  severity: TriageLevel | null;
  vehicle_label: string | null;
  chronic_fault: ChronicFault | null;
  appointment: { requested_at: string; confirmed_at: string | null; status: AppointmentStatus };
}

export interface MechanicCase extends MechanicCaseSummary {
  can_message: boolean;
  symptoms: {
    severity: TriageLevel;
    symptoms: CaseSymptom[];
    warning_lights: string[];
    description: string | null;
  } | null;
  attachments: Attachment[] | null;
  vehicle: {
    label: string;
    make: string | null;
    model: string | null;
    model_year: number | null;
    generation: string | null;
    body_type: string | null;
    engine_code: string | null;
    engine_displacement: number | null;
    fuel_type: string | null;
    transmission: string | null;
    mileage_km: number | null;
  } | null;
  contact: { name: string; phone: string | null } | null;
  outcome: RepairOutcome | null;
}

export interface ManagedBranch {
  id: string;
  name: string;
  city: string;
  district: string;
}

export interface BranchMechanic {
  mechanic_id: string;
  name: string;
  verification_status: VerificationStatus;
  specialties: string[];
  assignable: boolean;
}

export interface BranchAppointment {
  id: string;
  branch_id: string;
  requested_at: string;
  confirmed_at: string | null;
  status: AppointmentStatus;
  shared_items: SharedItem[];
  created_at: string;
}

export interface ManagedAssignment {
  id: string;
  appointment_id: string;
  branch_id: string;
  mechanic_id: string;
  mechanic_name: string;
  status: AssignmentStatus;
  assigned_at: string;
  responded_at: string | null;
}

const entities: Record<string, string> = {
  "&amp;": "&",
  "&lt;": "<",
  "&gt;": ">",
  "&quot;": '"',
  "&#x27;": "'",
};

/** Decodes API-escaped text for rendering as a plain React text node. */
export function plainText(escaped: string): string {
  return escaped.replace(/&(amp|lt|gt|quot|#x27);/g, (entity) => entities[entity] ?? entity);
}

export function isGone(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}

const q = encodeURIComponent;
const mechanicCase = (id: string) => `/mechanic/cases/${q(id)}`;
const owned = (caseId: string, assignmentId?: string) =>
  `/diagnostic-cases/${q(caseId)}/assignments${assignmentId ? `/${q(assignmentId)}` : ""}`;
const branch = (id: string) => `/service-management/branches/${q(id)}`;

export interface MessageChannel {
  key: string;
  list: (signal?: AbortSignal) => Promise<CaseMessage[]>;
  send: (body: string, kind: MessageKind) => Promise<CaseMessage>;
}

function channel(path: string): MessageChannel {
  return {
    key: path,
    list: (signal) => fetchAll<CaseMessage>(path, signal),
    send: (body, kind) => apiRequest<CaseMessage>(path, { method: "POST", body: { body, kind } }),
  };
}

const documentTypes: Record<string, string> = {
  pdf: "application/pdf",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
};

export const mechanicApi = {
  profile: async (signal?: AbortSignal): Promise<MechanicProfile | null> => {
    try {
      return await apiRequest<MechanicProfile>("/mechanic/profile", { signal });
    } catch (error) {
      if (isGone(error)) return null;
      throw error;
    }
  },
  saveProfile: (credentials_summary: string, specialties: string[]) =>
    apiRequest<MechanicProfile>("/mechanic/profile", {
      method: "POST",
      body: { credentials_summary, specialties },
    }),
  uploadDocument: (file: File, type: DocumentType) => {
    const extension = fileExtension(file);
    return apiRequest<MechanicDocument>(`/mechanic/documents?document_type=${type}`, {
      method: "POST",
      raw: {
        body: file,
        headers: {
          "Content-Type": file.type || documentTypes[extension] || "application/octet-stream",
          "X-File-Extension": extension || "none",
        },
      },
    });
  },
  document: (mechanicId: string, documentId: string) =>
    apiBlob(`/mechanics/${q(mechanicId)}/documents/${q(documentId)}/content`),
  cases: (signal?: AbortSignal) => fetchAll<MechanicCaseSummary>("/mechanic/cases", signal),
  case: (id: string, signal?: AbortSignal) =>
    apiRequest<MechanicCase>(mechanicCase(id), { signal }),
  act: (id: string, action: "accept" | "decline" | "start") =>
    apiRequest<MechanicCase | null>(mechanicCase(id), { method: "PATCH", body: { action } }),
  decideAppointment: (id: string, decision: "confirm" | "reject") =>
    apiRequest<MechanicCase | null>(`${mechanicCase(id)}/appointment`, {
      method: "PATCH",
      body: { decision },
    }),
  attachment: async (id: string, attachmentId: string) => {
    const { url } = await apiRequest<{ url: string }>(
      `${mechanicCase(id)}/attachments/${q(attachmentId)}/download-url`,
      { method: "POST" },
    );
    return apiBlob(url);
  },
  messages: (id: string) => channel(`${mechanicCase(id)}/messages`),
  faults: (id: string, signal?: AbortSignal) =>
    apiRequest<FaultOption[]>(`${mechanicCase(id)}/fault-options`, { signal }),
  recordOutcome: (id: string, body: OutcomeInput) =>
    apiRequest<RepairOutcome>(`${mechanicCase(id)}/repair-outcome`, { method: "POST", body }),
};

export const ownerHandoverApi = {
  assignments: (caseId: string, signal?: AbortSignal) =>
    apiRequest<OwnerAssignment[]>(owned(caseId), { signal }),
  share: (item: OwnerAssignment, scopes: ShareScope[]) =>
    apiRequest<OwnerAssignment>(`${owned(item.case_id, item.id)}/shares`, {
      method: "POST",
      body: { scopes, policy_version: item.policy_version },
    }),
  messages: (item: OwnerAssignment) => channel(`${owned(item.case_id, item.id)}/messages`),
  decide: (item: OwnerAssignment, decision: "confirm" | "dispute") =>
    apiRequest<OwnerAssignment>(`${owned(item.case_id, item.id)}/repair-outcome/decision`, {
      method: "POST",
      body: { decision },
    }),
};

export const managerApi = {
  branches: (signal?: AbortSignal) =>
    fetchAll<ManagedBranch>("/service-management/branches", signal),
  mechanics: (id: string, signal?: AbortSignal) =>
    fetchAll<BranchMechanic>(`${branch(id)}/mechanics`, signal),
  link: (id: string, email: string) =>
    apiRequest<BranchMechanic>(`${branch(id)}/mechanics`, { method: "POST", body: { email } }),
  unlink: (id: string, mechanicId: string) =>
    apiRequest<void>(`${branch(id)}/mechanics/${q(mechanicId)}`, { method: "DELETE" }),
  appointments: (id: string, signal?: AbortSignal) =>
    fetchAll<BranchAppointment>(`${branch(id)}/appointments`, signal),
  assignments: (id: string, signal?: AbortSignal) =>
    fetchAll<ManagedAssignment>(`${branch(id)}/assignments`, signal),
  assign: (id: string, appointmentId: string, mechanic_id: string) =>
    apiRequest<ManagedAssignment>(`${branch(id)}/appointments/${q(appointmentId)}/assignments`, {
      method: "POST",
      body: { mechanic_id },
    }),
  cancel: (id: string, assignmentId: string) =>
    apiRequest<ManagedAssignment>(`${branch(id)}/assignments/${q(assignmentId)}/cancel`, {
      method: "POST",
    }),
};

export const adminMechanicApi = {
  list: (status: VerificationStatus | "", signal?: AbortSignal) =>
    fetchAll<MechanicProfile>(`/admin/mechanics${status ? `?status=${status}` : ""}`, signal),
  review: (id: string, action: "verify" | "suspend", review_note?: string) =>
    apiRequest<MechanicProfile>(`/admin/mechanics/${q(id)}`, {
      method: "PATCH",
      body: { action, review_note: review_note || null },
    }),
};
