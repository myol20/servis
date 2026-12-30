import type {
  CaseMessage,
  MechanicCase,
  MechanicProfile,
  OwnerAssignment,
  RepairOutcome,
  ShareScope,
} from "@/lib/mechanic";

const scopeLabels: Record<ShareScope, string> = {
  symptoms: "Belirtiler",
  attachments: "Ek dosyalar",
  vehicle: "Araç",
  contact: "İletişim",
};

const NOW = "2026-12-29T09:00:00Z";

export function profileFixture(overrides: Partial<MechanicProfile> = {}): MechanicProfile {
  return {
    id: "m1",
    user_id: "u2",
    name: "SENTETİK Usta",
    verification_status: "verified",
    credentials_summary: "SENTETİK deneyim",
    specialties: [{ code: "engine", label: "Motor" }],
    review_note: null,
    reviewed_at: NOW,
    branches: [{ id: "b1", name: "SENTETİK Şube A1" }],
    documents: [
      {
        id: "d1",
        document_type: "qualification",
        media_type: "application/pdf",
        size_bytes: 2048,
        created_at: NOW,
      },
    ],
    metrics: {
      assigned: 1,
      responded: 0,
      completed: 0,
      average_response_minutes: null,
      outcomes: 0,
      confirmed_outcomes: 0,
      disputed_outcomes: 0,
    },
    created_at: NOW,
    ...overrides,
  };
}

export function mechanicCaseFixture(overrides: Partial<MechanicCase> = {}): MechanicCase {
  return {
    case_id: "c1",
    assignment_id: "a1",
    status: "offered",
    branch_name: "SENTETİK Şube A1",
    assigned_at: NOW,
    shared_scopes: ["symptoms", "vehicle"],
    severity: "normal",
    vehicle_label: "Sentetik Marka A Model 1 2020",
    chronic_fault: null,
    appointment: { requested_at: NOW, confirmed_at: null, status: "requested" },
    can_message: false,
    symptoms: {
      severity: "normal",
      symptoms: [{ code: "ac_not_working", label: "Klima çalışmıyor", severity: "medium" }],
      warning_lights: [],
      description: "SENTETİK açıklama",
    },
    attachments: null,
    vehicle: {
      label: "Sentetik Marka A Model 1 2020",
      make: "Sentetik Marka A",
      model: "Model 1",
      model_year: 2020,
      generation: null,
      body_type: null,
      engine_code: "SNT-100",
      engine_displacement: 1400,
      fuel_type: "petrol",
      transmission: "manual",
      mileage_km: 50000,
    },
    contact: null,
    outcome: null,
    ...overrides,
  };
}

export function messageFixture(overrides: Partial<CaseMessage> = {}): CaseMessage {
  return {
    id: "msg1",
    assignment_id: "a1",
    sender: "owner",
    mine: false,
    kind: "message",
    body: "&lt;img src=x onerror=alert(1)&gt; Merhaba",
    created_at: NOW,
    ...overrides,
  };
}

export function outcomeFixture(overrides: Partial<RepairOutcome> = {}): RepairOutcome {
  return {
    id: "o1",
    assignment_id: "a1",
    confirmed_fault_id: "f1",
    confirmed_fault_title: "SENTETİK Arıza",
    diagnosis_summary: "SENTETİK teşhis",
    work_summary: "SENTETİK iş",
    parts: [{ name: "SENTETİK parça", quantity: 1 }],
    resolved: true,
    customer_confirmed: false,
    customer_confirmed_at: null,
    customer_disputed_at: null,
    created_at: NOW,
    ...overrides,
  };
}

export function ownerAssignmentFixture(
  granted: ShareScope[] = [],
  overrides: Partial<OwnerAssignment> = {},
): OwnerAssignment {
  return {
    id: "a1",
    case_id: "c1",
    branch_name: "SENTETİK Şube A1",
    mechanic_name: "SENTETİK Usta",
    mechanic_verified: true,
    status: "offered",
    assigned_at: NOW,
    responded_at: null,
    active: true,
    can_message: false,
    shares: (Object.keys(scopeLabels) as ShareScope[]).map((scope) => ({
      scope,
      label: scopeLabels[scope],
      description: `${scopeLabels[scope]} açıklaması`,
      granted: granted.includes(scope),
      granted_at: granted.includes(scope) ? NOW : null,
    })),
    policy_version: "case-share-v1",
    outcome: null,
    ...overrides,
  };
}
