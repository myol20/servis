"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Alert, Button, Card, EmptyState, Select } from "@/components/ui";
import { ErrorCard, LinkButton } from "@/components/vehicles/shared";
import { errorMessage } from "@/lib/api";
import { caseApi, isCritical, type DiagnosticCase, type SymptomCatalog } from "@/lib/cases";
import { useResource } from "@/lib/useResource";
import { parseKm, vehicleApi, vehicleTitle, type Vehicle } from "@/lib/vehicles";
import { AttachmentPicker } from "./AttachmentPicker";
import { CaseFields, type CaseDraft } from "./CaseFields";
import { CriticalAlert, TriageView } from "./TriageView";

export function validateDraft(draft: CaseDraft) {
  const mileage = parseKm(draft.mileage);
  const empty =
    draft.symptoms.length === 0 && draft.warningLights.length === 0 && !draft.description.trim();
  return {
    mileage,
    mileageError: mileage === undefined ? "Geçerli bir kilometre değeri girin." : null,
    contentError: empty ? "En az bir belirti seçin veya sorunu anlatın." : null,
  };
}

export function draftPayload(draft: CaseDraft, mileage: number | null) {
  return {
    description: draft.description.trim() || null,
    mileage_km: mileage,
    symptoms: draft.symptoms,
    warning_lights: draft.warningLights,
  };
}

function SubmittedCase({
  initial,
  uploadErrors,
}: {
  initial: DiagnosticCase;
  uploadErrors: string[];
}) {
  const [triage, setTriage] = useState(initial.triage);
  const [acknowledged, setAcknowledged] = useState<string | null>(null);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [triage.id]);

  if (isCritical(triage.level) && acknowledged !== triage.id) {
    return <CriticalAlert triage={triage} onAcknowledge={() => setAcknowledged(triage.id)} />;
  }

  return (
    <div className="flex flex-col gap-space-md">
      <Alert
        title="Bildiriminiz kaydedildi"
        state="success"
        stateMessage="Güvenlik değerlendirmesi tamamlandı."
      />
      {uploadErrors.length > 0 && (
        <Alert title="Bazı dosyalar yüklenemedi" tone="warning">
          <ul className="list-disc pl-space-md">
            {uploadErrors.map((message) => (
              <li key={message}>{message}</li>
            ))}
          </ul>
        </Alert>
      )}
      <TriageView
        triage={triage}
        onAnswer={async (answers) => setTriage(await caseApi.triage(initial.id, answers))}
      />
      <div className="flex flex-wrap gap-space-sm">
        <LinkButton href={`/vakalar/${initial.id}`}>Vaka ayrıntılarına git</LinkButton>
        <LinkButton href="/vakalar" variant="secondary">
          Vakalarım
        </LinkButton>
      </div>
    </div>
  );
}

function Form({
  vehicles,
  catalog,
  initialVehicleId,
}: {
  vehicles: Vehicle[];
  catalog: SymptomCatalog;
  initialVehicleId?: string;
}) {
  const preset =
    vehicles.find((v) => v.id === initialVehicleId) ?? (vehicles.length === 1 ? vehicles[0] : null);
  const [vehicleId, setVehicleId] = useState(preset?.id ?? "");
  const [draft, setDraft] = useState<CaseDraft>({
    mileage: preset?.mileage_km?.toString() ?? "",
    description: "",
    symptoms: [],
    warningLights: [],
  });
  const [files, setFiles] = useState<File[]>([]);
  const [consent, setConsent] = useState(false);
  const [attempted, setAttempted] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ created: DiagnosticCase; errors: string[] } | null>(null);

  if (result) return <SubmittedCase initial={result.created} uploadErrors={result.errors} />;

  const check = validateDraft(draft);
  const vehicleError = vehicleId ? null : "Bir araç seçin.";
  const consentError = files.length > 0 && !consent ? "Dosyaları yüklemek için onay verin." : null;

  function chooseVehicle(id: string) {
    setVehicleId(id);
    const vehicle = vehicles.find((v) => v.id === id);
    setDraft((prev) => ({ ...prev, mileage: vehicle?.mileage_km?.toString() ?? "" }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setAttempted(true);
    if (vehicleError || check.mileageError || check.contentError || consentError) return;
    setError(null);
    setBusy("Değerlendiriliyor…");
    try {
      const created = await caseApi.create({
        vehicle_id: vehicleId,
        ...draftPayload(draft, check.mileage ?? null),
      });
      const critical = isCritical(created.triage.level);
      // A critical warning is shown before any upload starts.
      if (critical) setResult({ created, errors: [] });
      const errors: string[] = [];
      for (const [index, file] of files.entries()) {
        setBusy(`Dosyalar yükleniyor (${index + 1}/${files.length})…`);
        try {
          await caseApi.upload(created.id, file, true);
        } catch (caught) {
          errors.push(`${file.name}: ${errorMessage(caught)}`);
        }
      }
      setResult({ created, errors });
    } catch (caught) {
      setError(errorMessage(caught));
      setBusy(null);
    }
  }

  return (
    <form className="flex flex-col gap-space-md" onSubmit={submit} noValidate>
      <Card title="Araç">
        <Select
          label="Hangi araçta sorun var?"
          required
          options={vehicles.map((v) => ({ value: v.id, label: vehicleTitle(v) }))}
          value={vehicleId}
          onChange={(e) => chooseVehicle(e.target.value)}
          state={attempted && vehicleError ? "error" : "idle"}
          stateMessage={vehicleError ?? undefined}
        />
      </Card>
      <CaseFields
        catalog={catalog}
        draft={draft}
        onChange={setDraft}
        mileageError={attempted ? check.mileageError : null}
        contentError={attempted ? check.contentError : null}
      />
      <Card title="Ek dosyalar (isteğe bağlı)">
        <AttachmentPicker
          catalog={catalog}
          files={files}
          onChange={setFiles}
          consent={consent}
          onConsentChange={setConsent}
        />
        {attempted && consentError && (
          <Alert title="Onay gerekli" tone="error">
            {consentError}
          </Alert>
        )}
      </Card>
      {error && (
        <Alert title="Bildirim gönderilemedi" tone="error">
          {error}
        </Alert>
      )}
      <Button
        type="submit"
        className="w-full sm:w-auto"
        state={busy ? "loading" : "idle"}
        stateMessage={busy ?? undefined}
      >
        Değerlendir
      </Button>
    </form>
  );
}

export function CaseForm({ vehicleId }: { vehicleId?: string }) {
  const resource = useResource("case-form", async (signal) => {
    const [vehicles, catalog] = await Promise.all([
      vehicleApi.list(signal),
      caseApi.catalog(signal),
    ]);
    return { vehicles, catalog };
  });

  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Form hazırlanıyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  const { vehicles, catalog } = resource.data;
  if (vehicles.length === 0) {
    return (
      <EmptyState
        title="Önce bir araç ekleyin"
        description="Arıza bildirimi yapabilmek için kayıtlı bir aracınız olmalı."
        action={<LinkButton href="/araclar/yeni">Araç ekle</LinkButton>}
      />
    );
  }
  if (catalog.categories.length === 0) {
    return (
      <EmptyState
        title="Belirti listesi boş"
        description="Şu anda seçilebilecek belirti bulunmuyor."
      />
    );
  }
  return <Form vehicles={vehicles} catalog={catalog} initialVehicleId={vehicleId} />;
}
