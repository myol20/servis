"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { ChronicNote } from "@/components/chronic";
import { SatisfactionCard } from "@/components/pilot/SatisfactionCard";
import { CaseStatusBadge } from "@/components/status";
import { Alert, Button, Card, Modal } from "@/components/ui";
import { ErrorCard, LinkButton } from "@/components/vehicles/shared";
import { errorMessage } from "@/lib/api";
import {
  caseApi,
  conditionLabels,
  consentLabels,
  formatBytes,
  formatDate,
  isCritical,
  onsetLabels,
  severityLabels,
  type Attachment,
  type DiagnosticCase,
  type SymptomCatalog,
} from "@/lib/cases";
import { useResource } from "@/lib/useResource";
import { formatKm, vehicleApi, vehicleTitle, type Vehicle } from "@/lib/vehicles";
import { AttachmentPicker } from "./AttachmentPicker";
import { CaseFields, type CaseDraft } from "./CaseFields";
import { draftPayload, validateDraft } from "./CaseForm";
import { DiagnosisPanel } from "./DiagnosisPanel";
import { CriticalAlert, TriageView } from "./TriageView";

function AttachmentItem({
  attachment,
  onChange,
  onRemove,
}: {
  attachment: Attachment;
  onChange: (next: Attachment) => void;
  onRemove: (id: string) => void;
}) {
  const [preview, setPreview] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { case_id: caseId, id } = attachment;
  const isImage = attachment.media_type.startsWith("image/");
  const kind = isImage ? "Fotoğraf" : "Ses kaydı";

  useEffect(() => {
    if (!preview) return;
    return () => URL.revokeObjectURL(preview);
  }, [preview]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  const granted = attachment.consent_status === "granted";
  return (
    <li className="flex flex-col gap-space-xs rounded-control border border-surface-border p-space-sm">
      <p className="font-medium">
        {kind} · {formatBytes(attachment.size_bytes)}
      </p>
      <p className="text-caption text-ink-muted">
        {consentLabels[attachment.consent_status]} · {formatDate(attachment.created_at)}
      </p>
      {preview &&
        granted &&
        (isImage ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={preview} alt="Vaka fotoğrafı" className="max-h-80 w-auto rounded-control" />
        ) : (
          <audio src={preview} controls className="w-full" aria-label="Vaka ses kaydı" />
        ))}
      <div className="flex flex-wrap gap-space-xs">
        {granted ? (
          <>
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() =>
                run(async () => setPreview(URL.createObjectURL(await caseApi.download(caseId, id))))
              }
            >
              {isImage ? "Görüntüle" : "Dinle"}
            </Button>
            <Button
              variant="ghost"
              disabled={busy}
              onClick={() =>
                run(async () => {
                  onChange(await caseApi.setConsent(caseId, id, "revoked"));
                  setPreview(null);
                })
              }
            >
              Onayı geri al
            </Button>
          </>
        ) : (
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() =>
              run(async () => onChange(await caseApi.setConsent(caseId, id, "granted")))
            }
          >
            Onay ver
          </Button>
        )}
        <Button
          variant="ghost"
          disabled={busy}
          onClick={() =>
            run(async () => {
              await caseApi.removeAttachment(caseId, id);
              onRemove(id);
            })
          }
        >
          Sil
        </Button>
      </div>
      {error && (
        <Alert title="İşlem tamamlanamadı" tone="error">
          {error}
        </Alert>
      )}
    </li>
  );
}

function Attachments({
  item,
  catalog,
  onChange,
}: {
  item: DiagnosticCase;
  catalog: SymptomCatalog;
  onChange: (attachments: Attachment[]) => void;
}) {
  const [files, setFiles] = useState<File[]>([]);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ ok: boolean; message: string } | null>(null);

  async function upload() {
    setBusy(true);
    setFeedback(null);
    const uploaded: Attachment[] = [];
    const failed: File[] = [];
    const errors: string[] = [];
    for (const file of files) {
      try {
        uploaded.push(await caseApi.upload(item.id, file, consent));
      } catch (caught) {
        failed.push(file);
        errors.push(`${file.name}: ${errorMessage(caught)}`);
      }
    }
    onChange([...item.attachments, ...uploaded]);
    setFiles(failed);
    if (failed.length === 0) setConsent(false);
    setFeedback(
      errors.length
        ? { ok: false, message: errors.join(" ") }
        : { ok: true, message: "Dosyalar yüklendi." },
    );
    setBusy(false);
  }

  return (
    <Card title="Ek dosyalar">
      {item.attachments.length === 0 ? (
        <p className="text-ink-muted">Bu vakaya eklenmiş dosya yok.</p>
      ) : (
        <ul className="flex flex-col gap-space-sm">
          {item.attachments.map((attachment) => (
            <AttachmentItem
              key={attachment.id}
              attachment={attachment}
              onChange={(next) =>
                onChange(item.attachments.map((a) => (a.id === next.id ? next : a)))
              }
              onRemove={(id) => onChange(item.attachments.filter((a) => a.id !== id))}
            />
          ))}
        </ul>
      )}
      <AttachmentPicker
        catalog={catalog}
        files={files}
        onChange={setFiles}
        consent={consent}
        onConsentChange={setConsent}
        limit={Math.max(0, 10 - item.attachments.length)}
      />
      {files.length > 0 && (
        <Button
          onClick={upload}
          disabled={!consent}
          state={busy ? "loading" : "idle"}
          stateMessage="Yükleniyor…"
        >
          Dosyaları yükle
        </Button>
      )}
      {feedback && (
        <Alert
          title={feedback.ok ? "Tamamlandı" : "Yükleme başarısız"}
          tone={feedback.ok ? "success" : "error"}
        >
          {feedback.message}
        </Alert>
      )}
    </Card>
  );
}

function EditCase({
  item,
  catalog,
  onSaved,
  onCancel,
}: {
  item: DiagnosticCase;
  catalog: SymptomCatalog;
  onSaved: (next: DiagnosticCase) => void;
  onCancel: () => void;
}) {
  const [draft, setDraft] = useState<CaseDraft>({
    mileage: item.mileage_km?.toString() ?? "",
    description: item.description ?? "",
    symptoms: item.symptoms.map(({ code, severity, when, onset }) => ({
      code,
      severity,
      when,
      onset,
    })),
    warningLights: item.warning_lights,
  });
  const [attempted, setAttempted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const check = validateDraft(draft);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setAttempted(true);
    if (check.mileageError || check.contentError) return;
    setBusy(true);
    setError(null);
    try {
      onSaved(await caseApi.update(item.id, draftPayload(draft, check.mileage ?? null)));
    } catch (caught) {
      setError(errorMessage(caught));
      setBusy(false);
    }
  }

  return (
    <form className="flex flex-col gap-space-md" onSubmit={submit} noValidate>
      <CaseFields
        catalog={catalog}
        draft={draft}
        onChange={setDraft}
        mileageError={attempted ? check.mileageError : null}
        contentError={attempted ? check.contentError : null}
      />
      {error && (
        <Alert title="Değişiklikler kaydedilemedi" tone="error">
          {error}
        </Alert>
      )}
      <div className="flex flex-wrap gap-space-sm">
        <Button type="submit" state={busy ? "loading" : "idle"} stateMessage="Değerlendiriliyor…">
          Kaydet ve yeniden değerlendir
        </Button>
        <Button variant="secondary" onClick={onCancel} disabled={busy}>
          Vazgeç
        </Button>
      </div>
    </form>
  );
}

function Detail({
  initial,
  catalog,
  vehicle,
}: {
  initial: DiagnosticCase;
  catalog: SymptomCatalog;
  vehicle: Vehicle;
}) {
  const router = useRouter();
  const [item, setItem] = useState(initial);
  const [acknowledged, setAcknowledged] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ ok: boolean; message: string } | null>(null);

  if (isCritical(item.triage.level) && acknowledged !== item.triage.id) {
    return (
      <CriticalAlert triage={item.triage} onAcknowledge={() => setAcknowledged(item.triage.id)} />
    );
  }

  if (editing) {
    return (
      <EditCase
        item={item}
        catalog={catalog}
        onCancel={() => setEditing(false)}
        onSaved={(next) => {
          setItem(next);
          setEditing(false);
          window.scrollTo(0, 0);
          setFeedback({ ok: true, message: "Vaka güncellendi ve yeniden değerlendirildi." });
        }}
      />
    );
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setFeedback(null);
    try {
      await action();
    } catch (caught) {
      setFeedback({ ok: false, message: errorMessage(caught) });
    } finally {
      setBusy(false);
    }
  }

  const lightLabels = new Map(catalog.warning_lights.map((w) => [w.code, w.label]));

  return (
    <div className="flex flex-col gap-space-md">
      <LinkButton href="/vakalar" variant="secondary">
        Vakalarıma dön
      </LinkButton>
      {feedback && (
        <Alert
          title={feedback.ok ? "Tamamlandı" : "İşlem tamamlanamadı"}
          tone={feedback.ok ? "success" : "error"}
          onDismiss={() => setFeedback(null)}
        >
          {feedback.message}
        </Alert>
      )}
      <div className="grid gap-space-md xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)] xl:items-start">
        <div className="flex min-w-0 flex-col gap-space-md">
          <TriageView
            triage={item.triage}
            onAnswer={async (answers) => {
              const triage = await caseApi.triage(item.id, answers);
              setItem((prev) => ({
                ...prev,
                triage,
                severity: triage.level,
                triage_answers: { ...prev.triage_answers, ...answers },
              }));
              setFeedback({ ok: true, message: "Yanıtlarınızla yeniden değerlendirildi." });
            }}
          />
          {item.triage.diagnosis_allowed && !isCritical(item.triage.level) && (
            <DiagnosisPanel
              key={`${item.triage.id}-${item.mileage_km ?? ""}`}
              item={item}
              vehicle={
                vehicle.variant
                  ? `${vehicle.variant.make_name} ${vehicle.variant.model_name} ${vehicle.variant.model_year}`
                  : vehicleTitle(vehicle)
              }
            />
          )}
          <div className="flex flex-wrap gap-space-sm">
            {item.status === "open" && (
              <LinkButton href={`/servisler?vaka=${encodeURIComponent(item.id)}`}>
                Bu vaka için servis bul
              </LinkButton>
            )}
            <LinkButton href={`/vakalar/${encodeURIComponent(item.id)}/usta`} variant="secondary">
              Usta desteği ve paylaşım
            </LinkButton>
          </div>
        </div>
        <div className="flex min-w-0 flex-col gap-space-md">
          <Card title={vehicleTitle(vehicle)}>
            <CaseStatusBadge status={item.status} />
            <p className="text-caption text-ink-muted tabular-nums">
              {formatDate(item.created_at)} · {formatKm(item.mileage_km)}
            </p>
            {item.chronic_fault && <ChronicNote fault={item.chronic_fault} />}
            {item.symptoms.length > 0 && (
              <div>
                <h3 className="font-semibold">Belirtiler</h3>
                <ul className="list-disc pl-space-lg">
                  {item.symptoms.map((s) => (
                    <li key={s.code}>
                      {s.label}{" "}
                      <span className="text-caption text-ink-muted">
                        (
                        {[
                          severityLabels[s.severity],
                          s.when && conditionLabels[s.when],
                          s.onset && onsetLabels[s.onset],
                        ]
                          .filter(Boolean)
                          .join(", ")}
                        )
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {item.warning_lights.length > 0 && (
              <div>
                <h3 className="font-semibold">Uyarı lambaları</h3>
                <p>{item.warning_lights.map((code) => lightLabels.get(code) ?? code).join(", ")}</p>
              </div>
            )}
            {item.description && (
              <div>
                <h3 className="font-semibold">Açıklama</h3>
                <p className="break-words whitespace-pre-wrap">{item.description}</p>
              </div>
            )}
            <div className="flex flex-wrap gap-space-sm">
              <Button variant="secondary" onClick={() => setEditing(true)} disabled={busy}>
                Düzenle
              </Button>
              <Button
                variant="ghost"
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    const status = item.status === "open" ? "closed" : "open";
                    setItem(await caseApi.update(item.id, { status }));
                    setFeedback({
                      ok: true,
                      message: status === "closed" ? "Vaka kapatıldı." : "Vaka yeniden açıldı.",
                    });
                  })
                }
              >
                {item.status === "open" ? "Vakayı kapat" : "Vakayı yeniden aç"}
              </Button>
            </div>
          </Card>
          <Attachments
            item={item}
            catalog={catalog}
            onChange={(attachments) => setItem((prev) => ({ ...prev, attachments }))}
          />
          <SatisfactionCard caseId={item.id} />
        </div>
      </div>
      <div>
        <Button variant="danger" onClick={() => setConfirmDelete(true)}>
          Vakayı sil
        </Button>
      </div>
      <Modal
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        title="Vaka silinsin mi?"
        description="Vaka ve ekli dosyalar kalıcı olarak silinir."
        footer={
          <>
            <Button variant="secondary" onClick={() => setConfirmDelete(false)}>
              Vazgeç
            </Button>
            <Button
              variant="danger"
              state={busy ? "loading" : "idle"}
              stateMessage="Siliniyor…"
              onClick={() =>
                run(async () => {
                  try {
                    await caseApi.remove(item.id);
                    router.push("/vakalar");
                  } catch (caught) {
                    setConfirmDelete(false);
                    throw caught;
                  }
                })
              }
            >
              Sil
            </Button>
          </>
        }
      />
    </div>
  );
}

export function CaseDetail({ caseId }: { caseId: string }) {
  const resource = useResource(`case-${caseId}`, async (signal) => {
    const [item, catalog] = await Promise.all([
      caseApi.get(caseId, signal),
      caseApi.catalog(signal),
    ]);
    const vehicle = await vehicleApi.get(item.vehicle_id, signal);
    return { item, catalog, vehicle };
  });

  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Vaka yükleniyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  const { item, catalog, vehicle } = resource.data;
  return <Detail initial={item} catalog={catalog} vehicle={vehicle} />;
}
