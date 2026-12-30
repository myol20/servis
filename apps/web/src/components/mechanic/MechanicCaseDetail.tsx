"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";
import { LevelBadge } from "@/components/cases/TriageView";
import { ChronicNote } from "@/components/chronic";
import { AppointmentBadge, AssignmentBadge } from "@/components/status";
import { Alert, Button, Card, EmptyState, Select, Switch, Textarea } from "@/components/ui";
import { ErrorCard, LinkButton } from "@/components/vehicles/shared";
import {
  conditionLabels,
  formatBytes,
  formatDate,
  onsetLabels,
  severityLabels,
  type Attachment,
} from "@/lib/cases";
import { isGone, mechanicApi, type MechanicCase, type Part } from "@/lib/mechanic";
import { useResource } from "@/lib/useResource";
import { formatKm, fuelLabel, transmissionLabel } from "@/lib/vehicles";
import { MessageThread } from "./MessageThread";
import { FeedbackAlert, OutcomeSummary, outcomeState, useAction } from "./shared";

function Section({
  title,
  shared,
  children,
}: {
  title: string;
  shared: boolean;
  children: ReactNode;
}) {
  return (
    <Card title={title}>
      {shared ? children : <p className="text-ink-muted">Araç sahibi bu bilgiyi paylaşmadı.</p>}
    </Card>
  );
}

function SharedAttachment({ attachment, onGone }: { attachment: Attachment; onGone: () => void }) {
  const [preview, setPreview] = useState<string | null>(null);
  const action = useAction(onGone);
  const isImage = attachment.media_type.startsWith("image/");

  useEffect(() => {
    if (!preview) return;
    return () => URL.revokeObjectURL(preview);
  }, [preview]);

  return (
    <li className="flex flex-col gap-space-xs rounded-control border border-surface-border p-space-sm">
      <p className="font-medium">
        {isImage ? "Fotoğraf" : "Ses kaydı"} · {formatBytes(attachment.size_bytes)}
      </p>
      {preview ? (
        isImage ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={preview} alt="Vaka fotoğrafı" className="max-h-80 w-auto rounded-control" />
        ) : (
          <audio src={preview} controls className="w-full" aria-label="Vaka ses kaydı" />
        )
      ) : (
        <Button
          variant="secondary"
          state={action.busy ? "loading" : "idle"}
          stateMessage="Yükleniyor…"
          onClick={() =>
            action.run(async () => {
              const blob = await mechanicApi.attachment(attachment.case_id, attachment.id);
              setPreview(URL.createObjectURL(blob));
            })
          }
        >
          {isImage ? "Görüntüle" : "Dinle"}
        </Button>
      )}
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
    </li>
  );
}

function parseParts(value: string): Part[] {
  return value
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((name) => ({ name, quantity: 1 }));
}

function OutcomeForm({
  caseId,
  onSaved,
  onGone,
}: {
  caseId: string;
  onSaved: () => Promise<void>;
  onGone: () => void;
}) {
  const faults = useResource(`faults-${caseId}`, (signal) => mechanicApi.faults(caseId, signal));
  const [faultId, setFaultId] = useState("");
  const [diagnosis, setDiagnosis] = useState("");
  const [work, setWork] = useState("");
  const [parts, setParts] = useState("");
  const [resolved, setResolved] = useState(false);
  const [attempted, setAttempted] = useState(false);
  const action = useAction(onGone);

  const partList = parseParts(parts);
  const partsError =
    partList.length > 30 || partList.some((part) => part.name.length > 120)
      ? "En fazla 30 parça, her biri en fazla 120 karakter olabilir."
      : null;

  function submit(event: FormEvent) {
    event.preventDefault();
    setAttempted(true);
    if (!diagnosis.trim() || !work.trim() || partsError) return;
    void action.run(async () => {
      await mechanicApi.recordOutcome(caseId, {
        confirmed_fault_id: faultId || null,
        diagnosis_summary: diagnosis.trim(),
        work_summary: work.trim(),
        parts: partList,
        resolved,
      });
      await onSaved();
    });
  }

  const required = (value: string) =>
    attempted && !value.trim()
      ? { state: "error" as const, stateMessage: "Bu alan zorunludur." }
      : {};

  return (
    <Card title="Teşhis ve onarım sonucu">
      <form className="flex flex-col gap-space-md" onSubmit={submit} noValidate>
        <Select
          label="Bilgi tabanı kaydı (isteğe bağlı)"
          placeholder="Kayıt seçme"
          value={faultId}
          onChange={(event) => setFaultId(event.target.value)}
          state={
            faults.status === "loading" ? "loading" : faults.status === "error" ? "error" : "idle"
          }
          stateMessage={faults.error ?? undefined}
          options={(faults.data ?? []).map((fault) => ({
            value: fault.fault_id,
            label: fault.title,
          }))}
        />
        <Textarea
          label="Teşhis"
          maxLength={4000}
          value={diagnosis}
          onChange={(event) => setDiagnosis(event.target.value)}
          {...required(diagnosis)}
        />
        <Textarea
          label="İş özeti"
          maxLength={4000}
          value={work}
          onChange={(event) => setWork(event.target.value)}
          {...required(work)}
        />
        <Textarea
          label="Kullanılan parçalar (isteğe bağlı)"
          hint="Her satıra bir parça yazın."
          rows={3}
          value={parts}
          onChange={(event) => setParts(event.target.value)}
          state={attempted && partsError ? "error" : "idle"}
          stateMessage={attempted && partsError ? partsError : undefined}
        />
        <label className="flex min-h-11 cursor-pointer items-center gap-space-sm">
          <Switch checked={resolved} onChange={(event) => setResolved(event.target.checked)} />
          Arıza giderildi
        </label>
        <p className="text-caption text-ink-muted">
          Kaydedilen sonuç değiştirilemez ve araç sahibinin teyidine gönderilir.
        </p>
        <Button type="submit" state={action.busy ? "loading" : "idle"} stateMessage="Kaydediliyor…">
          Sonucu kaydet
        </Button>
        <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
      </form>
    </Card>
  );
}

function Detail({ initial, onGone }: { initial: MechanicCase; onGone: () => void }) {
  const router = useRouter();
  const [item, setItem] = useState(initial);
  const action = useAction(onGone);
  const id = item.case_id;
  const working = item.status === "accepted" || item.status === "in_progress";

  function apply(next: MechanicCase | null, message: string) {
    if (!next) {
      router.push("/usta");
      return;
    }
    setItem(next);
    return message;
  }

  const act = (kind: "accept" | "decline" | "start", message: string) =>
    action.run(async () => apply(await mechanicApi.act(id, kind), message));
  const decide = (kind: "confirm" | "reject", message: string) =>
    action.run(async () => apply(await mechanicApi.decideAppointment(id, kind), message));

  const { symptoms, vehicle, contact, attachments } = item;

  return (
    <div className="flex flex-col gap-space-md">
      <Card title={vehicle?.label ?? "Atanan vaka"}>
        <p className="text-caption text-ink-muted">
          {item.branch_name} · Atanma: {formatDate(item.assigned_at)}
        </p>
        <AssignmentBadge status={item.status} />
        {item.chronic_fault && <ChronicNote fault={item.chronic_fault} />}
        <p className="flex flex-wrap items-center gap-space-xs tabular-nums">
          Randevu: {formatDate(item.appointment.requested_at)}
          <AppointmentBadge status={item.appointment.status} />
        </p>
        <div className="flex flex-wrap gap-space-sm">
          {item.status === "offered" && (
            <>
              <Button disabled={action.busy} onClick={() => act("accept", "Vakayı kabul ettiniz.")}>
                Vakayı kabul et
              </Button>
              <Button variant="secondary" disabled={action.busy} onClick={() => act("decline", "")}>
                Reddet
              </Button>
            </>
          )}
          {item.status === "accepted" && (
            <Button disabled={action.busy} onClick={() => act("start", "Çalışma başlatıldı.")}>
              Çalışmaya başla
            </Button>
          )}
          {working && item.appointment.status === "requested" && (
            <>
              <Button
                variant="secondary"
                disabled={action.busy}
                onClick={() => decide("confirm", "Randevu onaylandı.")}
              >
                Randevuyu onayla
              </Button>
              <Button variant="ghost" disabled={action.busy} onClick={() => decide("reject", "")}>
                Randevuyu reddet
              </Button>
            </>
          )}
          <Button
            variant="ghost"
            disabled={action.busy}
            onClick={() =>
              action.run(async () => apply(await mechanicApi.case(id), "Vaka yenilendi."))
            }
          >
            Yenile
          </Button>
        </div>
        <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
      </Card>

      <Section title="Belirtiler" shared={symptoms !== null}>
        {symptoms && (
          <>
            <p className="flex flex-wrap items-center gap-space-xs">
              Güvenlik seviyesi: <LevelBadge level={symptoms.severity} />
            </p>
            {symptoms.symptoms.length > 0 && (
              <ul className="list-disc pl-space-lg">
                {symptoms.symptoms.map((s) => (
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
            )}
            {symptoms.warning_lights.length > 0 && (
              <p>Uyarı lambaları: {symptoms.warning_lights.join(", ")}</p>
            )}
            {symptoms.description && (
              <p className="break-words whitespace-pre-wrap">{symptoms.description}</p>
            )}
          </>
        )}
      </Section>

      <Section title="Araç" shared={vehicle !== null}>
        {vehicle && (
          <p className="break-words">
            {[
              vehicle.label,
              vehicle.generation,
              vehicle.body_type,
              vehicle.fuel_type && fuelLabel(vehicle.fuel_type),
              vehicle.transmission && transmissionLabel(vehicle.transmission),
              formatKm(vehicle.mileage_km),
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        )}
      </Section>

      <Section title="Ek dosyalar" shared={attachments !== null}>
        {attachments &&
          (attachments.length === 0 ? (
            <p className="text-ink-muted">Paylaşılabilir ek dosya yok.</p>
          ) : (
            <ul className="flex flex-col gap-space-sm">
              {attachments.map((attachment) => (
                <SharedAttachment key={attachment.id} attachment={attachment} onGone={onGone} />
              ))}
            </ul>
          ))}
      </Section>

      <Section title="İletişim" shared={contact !== null}>
        {contact && (
          <p className="break-words">
            {contact.name} · {contact.phone ?? "Telefon kayıtlı değil"}
          </p>
        )}
      </Section>

      {item.status === "offered" ? (
        <Alert title="Vakayı kabul edin">
          Mesajlaşma ve sonuç girişi vakayı kabul ettikten sonra açılır.
        </Alert>
      ) : (
        <MessageThread
          channel={mechanicApi.messages(id)}
          canSend={item.can_message}
          mechanic
          onGone={onGone}
        />
      )}

      {item.outcome ? (
        <Card title="Teşhis ve onarım sonucu">
          <OutcomeSummary outcome={item.outcome} />
          <Alert
            title={outcomeState(item.outcome)}
            tone={
              item.outcome.customer_confirmed
                ? "success"
                : item.outcome.customer_disputed_at
                  ? "warning"
                  : "info"
            }
          />
        </Card>
      ) : (
        working &&
        item.can_message && (
          <OutcomeForm
            caseId={id}
            onGone={onGone}
            onSaved={async () => setItem(await mechanicApi.case(id))}
          />
        )
      )}
    </div>
  );
}

export function MechanicCaseDetail({ caseId }: { caseId: string }) {
  const [gone, setGone] = useState(false);
  const onGone = useCallback(() => setGone(true), []);
  const resource = useResource(`mechanic-case-${caseId}`, async (signal) => {
    try {
      return await mechanicApi.case(caseId, signal);
    } catch (error) {
      if (isGone(error)) return null;
      throw error;
    }
  });

  const back = (
    <LinkButton href="/usta" variant="secondary">
      Vaka kutusuna dön
    </LinkButton>
  );
  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Vaka yükleniyor…" />;
  }
  if (resource.status === "error") {
    return (
      <>
        {back}
        <ErrorCard message={resource.error} onRetry={resource.reload} />
      </>
    );
  }
  if (gone || !resource.data) {
    return (
      <EmptyState
        title="Vakaya erişilemiyor"
        description="Vaka bulunamadı veya erişim izniniz kaldırıldı."
        action={back}
      />
    );
  }
  return (
    <div className="flex flex-col gap-space-md">
      {back}
      <Detail initial={resource.data} onGone={onGone} />
    </div>
  );
}
