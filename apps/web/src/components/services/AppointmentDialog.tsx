"use client";

import { useState, type FormEvent } from "react";
import { Alert, Button, Input, Modal, Select, Switch } from "@/components/ui";
import { LinkButton } from "@/components/vehicles/shared";
import { ApiError, errorMessage } from "@/lib/api";
import { caseApi, formatDate, isCritical, type CaseSummary } from "@/lib/cases";
import {
  serviceApi,
  serviceDateTime,
  shareFieldLabels,
  weekdayLabels,
  type Appointment,
  type AppointmentDraft,
  type AppointmentPreview,
  type BranchDetail,
  type BranchSummary,
  type ShareField,
} from "@/lib/services";
import { useResource } from "@/lib/useResource";

const caseLabel = (item: CaseSummary) =>
  `${formatDate(item.created_at)} · ${(item.description ?? "Belirti bildirimi").slice(0, 40)}`;

const dayLabel = (value: string) =>
  new Date(`${value}T12:00:00+03:00`).toLocaleDateString("tr-TR", {
    weekday: "long",
    day: "numeric",
    month: "long",
    timeZone: "Europe/Istanbul",
  });

function BookingForm({
  branch,
  cases,
  initialCaseId,
  onBooked,
}: {
  branch: BranchDetail;
  cases: CaseSummary[];
  initialCaseId?: string;
  onBooked: (appointment: Appointment) => void;
}) {
  const days = branch.availability.filter((day) => day.remaining > 0);
  const firstDay =
    days.find((day) => new Date(serviceDateTime(day.date, day.open ?? "10:00")) > new Date()) ??
    days[0];
  const [caseId, setCaseId] = useState(
    cases.find((c) => c.id === initialCaseId)?.id ??
      (cases.length === 1 ? (cases[0]?.id ?? "") : ""),
  );
  const [day, setDay] = useState(firstDay?.date ?? "");
  const [time, setTime] = useState(firstDay?.open ?? "10:00");
  const [fields, setFields] = useState<ShareField[]>(["vehicle", "symptoms", "description"]);
  const [review, setReview] = useState<{
    draft: AppointmentDraft;
    preview: AppointmentPreview;
  } | null>(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selectedCase = cases.find((c) => c.id === caseId);
  const selectedDay = days.find((d) => d.date === day);

  async function preview(event: FormEvent) {
    event.preventDefault();
    if (!caseId || !day || !time) {
      setError("Vaka, gün ve saat seçin.");
      return;
    }
    const draft: AppointmentDraft = {
      case_id: caseId,
      branch_id: branch.id,
      requested_at: serviceDateTime(day, time),
      share_fields: fields,
    };
    setBusy(true);
    setError(null);
    try {
      setReview({ draft, preview: await serviceApi.preview(draft) });
      setConsent(false);
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  async function book() {
    if (!review || !consent) return;
    setBusy(true);
    setError(null);
    try {
      onBooked(await serviceApi.book(review.draft, review.preview));
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 409) setReview(null);
      setError(errorMessage(caught));
      setBusy(false);
    }
  }

  if (days.length === 0) {
    return (
      <Alert title="Uygun randevu yok" tone="warning">
        Bu servisin önümüzdeki günlerde boş randevu kapasitesi bulunmuyor.
      </Alert>
    );
  }

  if (review) {
    const { preview: shown } = review;
    return (
      <div className="flex flex-col gap-space-md">
        <p>
          <strong>{shown.branch_name}</strong> ({shown.company_name}) ile{" "}
          {formatDate(shown.requested_at)} için yalnızca aşağıdaki bilgiler paylaşılacak:
        </p>
        <dl className="flex flex-col gap-space-xs rounded-control border border-surface-border bg-surface-muted p-space-md">
          {shown.items.map((item) => (
            <div key={item.field}>
              <dt className="text-caption font-semibold text-ink-muted">{item.label}</dt>
              <dd className="break-words whitespace-pre-wrap">{item.value}</dd>
            </div>
          ))}
        </dl>
        <label className="flex items-start gap-space-sm">
          <input
            type="checkbox"
            className="mt-1 size-5 shrink-0 accent-brand-500"
            checked={consent}
            onChange={(event) => setConsent(event.target.checked)}
          />
          <span>Bu bilgilerin seçtiğim servisle paylaşılmasını onaylıyorum.</span>
        </label>
        <p className="text-caption text-ink-muted">
          Onayınızı randevuyu iptal ederek istediğiniz zaman geri alabilirsiniz.
        </p>
        {error && (
          <Alert title="Randevu talebi gönderilemedi" tone="error">
            {error}
          </Alert>
        )}
        <div className="flex flex-wrap gap-space-sm">
          <Button
            onClick={book}
            disabled={!consent}
            state={busy ? "loading" : "idle"}
            stateMessage="Gönderiliyor…"
          >
            Onayla ve talebi gönder
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => setReview(null)}>
            Geri dön
          </Button>
        </div>
      </div>
    );
  }

  return (
    <form className="flex flex-col gap-space-md" onSubmit={preview} noValidate>
      {branch.hours && (
        <p className="text-caption text-ink-muted">
          Çalışma saatleri:{" "}
          {Object.entries(weekdayLabels)
            .filter(([key]) => branch.hours?.[key])
            .map(
              ([key, label]) =>
                `${label} ${branch.hours?.[key]?.open}–${branch.hours?.[key]?.close}`,
            )
            .join(", ")}
        </p>
      )}
      <Select
        label="Vaka"
        required
        value={caseId}
        onChange={(event) => setCaseId(event.target.value)}
        options={cases.map((c) => ({ value: c.id, label: caseLabel(c) }))}
      />
      {selectedCase && isCritical(selectedCase.severity) && (
        <Alert title="Güvenlik uyarısı" tone="warning">
          Bu vaka için aracı kullanmamanız önerildi. Can güvenliği riski varsa önce 112&apos;yi
          arayın; servise ulaşım için çekici desteği alın.
        </Alert>
      )}
      <div className="grid gap-space-md sm:grid-cols-2">
        <Select
          label="Gün"
          required
          value={day}
          onChange={(event) => {
            const next = days.find((d) => d.date === event.target.value);
            setDay(event.target.value);
            if (next?.open) setTime(next.open);
          }}
          options={days.map((d) => ({
            value: d.date,
            label: `${dayLabel(d.date)} (${d.remaining} boş)`,
          }))}
        />
        <Input
          label="Saat"
          type="time"
          required
          value={time}
          min={selectedDay?.open ?? undefined}
          max={selectedDay?.close ?? undefined}
          hint={selectedDay?.open ? `${selectedDay.open}–${selectedDay.close} arası` : undefined}
          onChange={(event) => setTime(event.target.value)}
        />
      </div>
      <fieldset className="flex flex-col gap-space-xs">
        <legend className="mb-space-xs font-medium">Paylaşılacak bilgiler</legend>
        <p className="text-caption text-ink-muted">Ad soyad her talepte paylaşılır.</p>
        {(Object.keys(shareFieldLabels) as ShareField[]).map((field) => (
          <label
            key={field}
            className="flex min-h-11 cursor-pointer items-center justify-between gap-space-sm rounded-control border border-surface-border bg-surface-muted px-space-sm"
          >
            {shareFieldLabels[field]}
            <Switch
              checked={fields.includes(field)}
              onChange={(event) =>
                setFields((prev) =>
                  event.target.checked ? [...prev, field] : prev.filter((f) => f !== field),
                )
              }
            />
          </label>
        ))}
      </fieldset>
      {error && (
        <Alert title="Devam edilemedi" tone="error">
          {error}
        </Alert>
      )}
      <Button type="submit" state={busy ? "loading" : "idle"} stateMessage="Hazırlanıyor…">
        Paylaşılacak bilgileri incele
      </Button>
    </form>
  );
}

export function AppointmentDialog({
  branch,
  caseId,
  onClose,
  onBooked,
}: {
  branch: BranchSummary;
  caseId?: string;
  onClose: () => void;
  onBooked: (appointment: Appointment) => void;
}) {
  const resource = useResource(`booking-${branch.id}`, async (signal) => {
    const [detail, cases] = await Promise.all([
      serviceApi.detail(branch.id, signal),
      caseApi.list(signal),
    ]);
    return { detail, cases: cases.filter((c) => c.status === "open") };
  });

  return (
    <Modal
      open
      onClose={onClose}
      title={`Randevu talebi: ${branch.name}`}
      state={resource.status === "ready" ? "idle" : resource.status}
      stateMessage={
        resource.status === "loading"
          ? "Randevu bilgileri yükleniyor…"
          : (resource.error ?? undefined)
      }
      footer={
        resource.status === "error" ? (
          <Button variant="secondary" onClick={resource.reload}>
            Tekrar dene
          </Button>
        ) : undefined
      }
    >
      {resource.data &&
        (resource.data.cases.length === 0 ? (
          <div className="flex flex-col gap-space-sm">
            <p>Randevu istemek için önce açık bir arıza bildirimi oluşturun.</p>
            <LinkButton href="/vakalar/yeni">Arıza bildir</LinkButton>
          </div>
        ) : (
          <BookingForm
            branch={resource.data.detail}
            cases={resource.data.cases}
            initialCaseId={caseId}
            onBooked={onBooked}
          />
        ))}
    </Modal>
  );
}
