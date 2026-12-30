"use client";

import { useState } from "react";
import { Card, Input, Select, Textarea } from "@/components/ui";
import {
  conditionLabels,
  onsetLabels,
  severityLabels,
  type Condition,
  type Onset,
  type Severity,
  type SymptomCatalog,
  type SymptomInput,
} from "@/lib/cases";

export interface CaseDraft {
  mileage: string;
  description: string;
  symptoms: SymptomInput[];
  warningLights: string[];
}

const options = (labels: Record<string, string>) =>
  Object.entries(labels).map(([value, label]) => ({ value, label }));

const checkClass =
  "flex min-h-11 cursor-pointer items-center gap-space-sm rounded-control border border-surface-border bg-surface-muted px-space-sm py-space-xs hover:border-surface-control has-checked:border-brand-400 has-checked:bg-brand-500/15";

export function CaseFields({
  catalog,
  draft,
  onChange,
  mileageError,
  contentError,
}: {
  catalog: SymptomCatalog;
  draft: CaseDraft;
  onChange: (draft: CaseDraft) => void;
  mileageError?: string | null;
  contentError?: string | null;
}) {
  const labels = new Map(
    catalog.categories.flatMap((c) => c.symptoms.map((s) => [s.code, s.label] as const)),
  );
  const selected = new Set(draft.symptoms.map((s) => s.code));
  const [initiallyOpen] = useState(
    () =>
      new Set(
        catalog.categories
          .filter((c) => c.symptoms.some((s) => selected.has(s.code)))
          .map((c) => c.code),
      ),
  );

  function toggleSymptom(code: string) {
    onChange({
      ...draft,
      symptoms: selected.has(code)
        ? draft.symptoms.filter((s) => s.code !== code)
        : [...draft.symptoms, { code, severity: "medium", when: null, onset: null }],
    });
  }

  function updateSymptom(code: string, patch: Partial<SymptomInput>) {
    onChange({
      ...draft,
      symptoms: draft.symptoms.map((s) => (s.code === code ? { ...s, ...patch } : s)),
    });
  }

  function toggleLight(code: string) {
    onChange({
      ...draft,
      warningLights: draft.warningLights.includes(code)
        ? draft.warningLights.filter((c) => c !== code)
        : [...draft.warningLights, code],
    });
  }

  return (
    <>
      <Card title="Belirtiler">
        <p className="text-ink-muted">
          Aracınızda fark ettiğiniz belirtileri seçin. Güvenlik açısından kritik belirtiler önce
          değerlendirilir.
        </p>
        <div className="flex flex-col gap-space-xs">
          {catalog.categories.map((category) => {
            const count = category.symptoms.filter((s) => selected.has(s.code)).length;
            return (
              <details
                key={category.code}
                className="group rounded-control border border-surface-border"
                open={initiallyOpen.has(category.code) || undefined}
              >
                <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-space-sm px-space-sm py-space-xs font-medium [&::-webkit-details-marker]:hidden">
                  <span>{category.label}</span>
                  <span className="flex items-center gap-space-xs text-caption text-ink-muted">
                    {count > 0 ? `${count} seçili` : category.critical ? "Güvenlik" : ""}
                    <span aria-hidden="true" className="transition-transform group-open:rotate-180">
                      ▾
                    </span>
                  </span>
                </summary>
                <fieldset className="grid gap-space-xs p-space-sm pt-0 sm:grid-cols-2">
                  <legend className="sr-only">{category.label}</legend>
                  {category.symptoms.map((symptom) => (
                    <label key={symptom.code} className={checkClass}>
                      <input
                        type="checkbox"
                        checked={selected.has(symptom.code)}
                        onChange={() => toggleSymptom(symptom.code)}
                        className="size-4 shrink-0 accent-brand-500"
                      />
                      {symptom.label}
                    </label>
                  ))}
                </fieldset>
              </details>
            );
          })}
        </div>
      </Card>

      <Card
        title="Seçilen belirtiler"
        state={draft.symptoms.length === 0 ? "empty" : "idle"}
        stateMessage="Henüz belirti seçilmedi. Listeden seçebilir veya aşağıda anlatabilirsiniz."
      >
        {draft.symptoms.map((symptom) => {
          const label = labels.get(symptom.code) ?? symptom.code;
          return (
            <fieldset
              key={symptom.code}
              className="grid gap-space-sm rounded-control border border-surface-border p-space-sm sm:grid-cols-3"
            >
              <legend className="px-space-2xs font-medium">{label}</legend>
              <Select
                label="Şiddet"
                aria-label={`${label} şiddeti`}
                placeholder="Orta (varsayılan)"
                options={options(severityLabels)}
                value={symptom.severity}
                onChange={(e) =>
                  updateSymptom(symptom.code, {
                    severity: (e.target.value || "medium") as Severity,
                  })
                }
              />
              <Select
                label="Ne zaman oluyor?"
                aria-label={`${label} ne zaman oluyor`}
                placeholder="Belirtilmedi"
                options={options(conditionLabels)}
                value={symptom.when ?? ""}
                onChange={(e) =>
                  updateSymptom(symptom.code, {
                    when: (e.target.value || null) as Condition | null,
                  })
                }
              />
              <Select
                label="Ne zaman başladı?"
                aria-label={`${label} ne zaman başladı`}
                placeholder="Belirtilmedi"
                options={options(onsetLabels)}
                value={symptom.onset ?? ""}
                onChange={(e) =>
                  updateSymptom(symptom.code, { onset: (e.target.value || null) as Onset | null })
                }
              />
            </fieldset>
          );
        })}
      </Card>

      <Card title="Uyarı lambaları">
        <fieldset className="grid gap-space-xs sm:grid-cols-2">
          <legend className="mb-space-xs text-ink-muted">
            Gösterge panelinde yanan uyarıları seçin.
          </legend>
          {catalog.warning_lights.map((light) => (
            <label key={light.code} className={checkClass}>
              <input
                type="checkbox"
                checked={draft.warningLights.includes(light.code)}
                onChange={() => toggleLight(light.code)}
                className="size-4 shrink-0 accent-brand-500"
              />
              {light.label}
            </label>
          ))}
        </fieldset>
      </Card>

      <Card title="Açıklama">
        <Textarea
          label="Sorunu kendi cümlelerinizle anlatın"
          hint="Kişisel bilgilerinizi (telefon, adres, plaka) yazmayın."
          maxLength={2000}
          value={draft.description}
          onChange={(e) => onChange({ ...draft, description: e.target.value })}
          state={contentError ? "error" : "idle"}
          stateMessage={contentError ?? undefined}
        />
        <Input
          label="Güncel kilometre"
          inputMode="numeric"
          value={draft.mileage}
          onChange={(e) => onChange({ ...draft, mileage: e.target.value })}
          state={mileageError ? "error" : "idle"}
          stateMessage={mileageError ?? undefined}
        />
      </Card>
    </>
  );
}
