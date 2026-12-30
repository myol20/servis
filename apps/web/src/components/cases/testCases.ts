import type {
  Attachment,
  DiagnosticCase,
  Evaluation,
  PossibleCause,
  SymptomCatalog,
  TriageResult,
} from "@/lib/cases";

export const symptomCatalog: SymptomCatalog = {
  rules_version: "test-1",
  categories: [
    {
      code: "brakes",
      label: "Fren",
      critical: true,
      symptoms: [{ code: "brake_failure", label: "Fren tutmuyor" }],
    },
    {
      code: "comfort",
      label: "Konfor",
      critical: false,
      symptoms: [{ code: "ac_not_working", label: "Klima çalışmıyor" }],
    },
  ],
  warning_lights: [{ code: "oil_pressure", label: "Yağ basıncı uyarısı" }],
  attachment_max_bytes: 1024 * 1024,
  attachment_media_types: ["image/png", "audio/mpeg"],
  attachment_extensions: ["mp3", "png"],
};

export function triageFixture(overrides: Partial<TriageResult> = {}): TriageResult {
  return {
    id: "t1",
    case_id: "c1",
    level: "normal",
    matched_rule_ids: ["CMF-001"],
    rules_version: "test-1",
    reasons: [
      { rule_id: "CMF-001", category: "comfort", level: "normal", text: "Konfor belirtisi" },
    ],
    title: "Kritik bir belirti algılanmadı",
    message: "Acil bir güvenlik riski algılanmadı.",
    drive_advice: "Belirti şiddetlenirse durun.",
    safe_stop: [],
    support: "Sorun devam ederse servise danışın.",
    emergency_call: null,
    follow_up_questions: [],
    safe_checks: ["Kullanım kılavuzuna göz atabilirsiniz."],
    diagnosis_allowed: true,
    created_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

export const emergencyTriage = triageFixture({
  id: "t2",
  level: "emergency",
  matched_rule_ids: ["BRK-001"],
  reasons: [{ rule_id: "BRK-001", category: "brakes", level: "emergency", text: "Fren arızası" }],
  title: "Acil durum: hemen durun",
  message: "Ciddi bir güvenlik riski olabilir.",
  drive_advice: "Aracı kesinlikle kullanmayın.",
  safe_stop: ["Aracı güvenli bir yerde durdurun."],
  support: "Çekici çağırın ve servise ulaştırın.",
  emergency_call: "Can güvenliği riski varsa 112'yi arayın.",
  safe_checks: [],
  diagnosis_allowed: false,
});

export const cautionTriage = triageFixture({
  id: "t3",
  level: "caution",
  title: "Dikkat gerekiyor",
  safe_checks: [],
  diagnosis_allowed: false,
  follow_up_questions: [
    {
      id: "smell_type",
      text: "Koku neye benziyor?",
      options: [
        { id: "fuel", label: "Benzin" },
        { id: "other", label: "Hiçbiri" },
      ],
    },
  ],
});

export function attachmentFixture(overrides: Partial<Attachment> = {}): Attachment {
  return {
    id: "a1",
    case_id: "c1",
    media_type: "image/png",
    size_bytes: 2048,
    consent_status: "granted",
    consent_updated_at: "2026-01-01T00:00:00Z",
    created_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

export function caseFixture(overrides: Partial<DiagnosticCase> = {}): DiagnosticCase {
  const triage = overrides.triage ?? triageFixture();
  return {
    id: "c1",
    vehicle_id: "car1",
    description: "Sentetik açıklama",
    mileage_km: 50000,
    status: "open",
    severity: triage.level,
    chronic_fault: null,
    symptoms: [
      {
        code: "ac_not_working",
        label: "Klima çalışmıyor",
        severity: "medium",
        when: null,
        onset: null,
      },
    ],
    warning_lights: [],
    triage_answers: {},
    attachments: [],
    triage,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

export function causeFixture(overrides: Partial<PossibleCause> = {}): PossibleCause {
  return {
    rank: 1,
    fault_id: "f1",
    knowledge_version_id: "kv1",
    revision: 1,
    title: "SENTETİK Örnek Kayıt",
    description: "SENTETİK yer tutucu açıklama.",
    severity: "low",
    evidence_level: "medium",
    is_synthetic: true,
    confidence_band: "medium",
    explanation: "Birden fazla gösterge bu kayıtla örtüşüyor.",
    why_matched: [{ rule: "symptom.ac_not_working", text: "Birincil belirti eşleşmesi: Klima" }],
    caveats: [],
    source_ids: ["s1"],
    sources: [
      {
        id: "s1",
        source_name: "SENTETİK Kaynak",
        source_type: "synthetic",
        source_url: "https://example.com/sentetik",
        document_reference: null,
        published_at: "2026-01-01",
      },
    ],
    next_step: "Bir usta tarafından doğrulanması gerekir.",
    safe_user_actions: [],
    professional_actions: ["SENTETİK uzman adımı"],
    published_at: "2026-01-03T00:00:00Z",
    ...overrides,
  };
}

export function evaluationFixture(overrides: Partial<Evaluation> = {}): Evaluation {
  return {
    case_id: "c1",
    status: "evaluated",
    message: "Eşleşen olası nedenler sıralandı.",
    referral: "Aracınızı bir ustaya veya servise kontrol ettirin.",
    safety: triageFixture(),
    possible_causes: [causeFixture()],
    need_more_information: [],
    disclaimer: "Bu çıktı ön değerlendirmedir; kesin teşhis değildir.",
    engine_version: "1.0.0+test",
    kb_version: "kb-000001",
    ...overrides,
  };
}
