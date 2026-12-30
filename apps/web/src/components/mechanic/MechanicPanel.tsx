"use client";

import { useState, type FormEvent } from "react";
import { LevelBadge } from "@/components/cases/TriageView";
import { ChronicCaption, chronicColumn, chronicFilter } from "@/components/chronic";
import { AppointmentBadge, AssignmentBadge } from "@/components/status";
import {
  Alert,
  Button,
  Card,
  DataTable,
  EmptyState,
  Input,
  RowLink,
  Select,
  Textarea,
  type TableColumn,
} from "@/components/ui";
import { ErrorCard } from "@/components/vehicles/shared";
import { formatBytes, formatDate } from "@/lib/cases";
import {
  assignmentLabels,
  documentLabels,
  mechanicApi,
  scopeLabels,
  specialtyLabels,
  verificationLabels,
  type DocumentType,
  type MechanicCaseSummary,
  type MechanicProfile,
} from "@/lib/mechanic";
import { useResource } from "@/lib/useResource";
import { FeedbackAlert, useAction } from "./shared";

function ProfileForm({
  profile,
  onSaved,
}: {
  profile: MechanicProfile | null;
  onSaved: (next: MechanicProfile) => void;
}) {
  const [summary, setSummary] = useState(profile?.credentials_summary ?? "");
  const [specialties, setSpecialties] = useState(profile?.specialties.map((s) => s.code) ?? []);
  const [attempted, setAttempted] = useState(false);
  const action = useAction();

  function submit(event: FormEvent) {
    event.preventDefault();
    setAttempted(true);
    if (!summary.trim() || specialties.length === 0) return;
    void action.run(async () => {
      onSaved(await mechanicApi.saveProfile(summary.trim(), specialties));
      return "Profiliniz kaydedildi.";
    });
  }

  return (
    <form className="flex flex-col gap-space-md" onSubmit={submit} noValidate>
      <Textarea
        label="Deneyim ve yetkinlik özeti"
        maxLength={1000}
        value={summary}
        onChange={(event) => setSummary(event.target.value)}
        state={attempted && !summary.trim() ? "error" : "idle"}
        stateMessage={attempted && !summary.trim() ? "Bu alan zorunludur." : undefined}
      />
      <fieldset className="flex flex-col gap-space-xs">
        <legend className="font-medium">Uzmanlık alanları</legend>
        <div className="grid gap-space-xs sm:grid-cols-2">
          {Object.entries(specialtyLabels).map(([code, label]) => (
            <label
              key={code}
              className="flex min-h-11 cursor-pointer items-center gap-space-sm rounded-control border border-surface-border bg-surface-muted px-space-sm has-checked:border-brand-400 has-checked:bg-brand-500/15"
            >
              <input
                type="checkbox"
                className="size-4 shrink-0 accent-brand-500"
                checked={specialties.includes(code)}
                onChange={(event) =>
                  setSpecialties((prev) =>
                    event.target.checked ? [...prev, code] : prev.filter((c) => c !== code),
                  )
                }
              />
              {label}
            </label>
          ))}
        </div>
        {attempted && specialties.length === 0 && (
          <p role="alert" className="text-caption text-danger">
            En az bir uzmanlık alanı seçin.
          </p>
        )}
      </fieldset>
      {profile?.verification_status === "verified" && (
        <p className="text-caption text-ink-muted">
          Profili değiştirirseniz yeniden doğrulama gerekir.
        </p>
      )}
      <Button type="submit" state={action.busy ? "loading" : "idle"} stateMessage="Kaydediliyor…">
        Profili kaydet
      </Button>
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
    </form>
  );
}

function Documents({
  profile,
  onChange,
}: {
  profile: MechanicProfile;
  onChange: (next: MechanicProfile) => void;
}) {
  const [type, setType] = useState<DocumentType>("qualification");
  const [file, setFile] = useState<File | null>(null);
  const [inputKey, setInputKey] = useState(0);
  const action = useAction();

  function upload() {
    if (!file) return;
    void action.run(async () => {
      const document = await mechanicApi.uploadDocument(file, type);
      onChange({ ...profile, documents: [...profile.documents, document] });
      setFile(null);
      setInputKey((key) => key + 1);
      return "Belgeniz yüklendi.";
    });
  }

  return (
    <Card title="Doğrulama belgeleri">
      {profile.documents.length === 0 ? (
        <p className="text-ink-muted">Henüz belge yüklemediniz.</p>
      ) : (
        <ul className="list-disc pl-space-lg">
          {profile.documents.map((document) => (
            <li key={document.id}>
              {documentLabels[document.document_type]} · {formatBytes(document.size_bytes)}
            </li>
          ))}
        </ul>
      )}
      <Select
        label="Belge türü"
        value={type}
        onChange={(event) => setType((event.target.value || "qualification") as DocumentType)}
        options={(Object.keys(documentLabels) as DocumentType[]).map((value) => ({
          value,
          label: documentLabels[value],
        }))}
      />
      <Input
        key={inputKey}
        label="Belge dosyası"
        hint="PDF, JPEG veya PNG. Belgeler özel depoda saklanır."
        type="file"
        accept=".pdf,.jpg,.jpeg,.png"
        onChange={(event) => setFile(event.target.files?.[0] ?? null)}
      />
      <Button
        onClick={upload}
        disabled={!file}
        state={action.busy ? "loading" : "idle"}
        stateMessage="Yükleniyor…"
      >
        Belgeyi yükle
      </Button>
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
    </Card>
  );
}

const vehicleText = (item: MechanicCaseSummary) =>
  item.vehicle_label ?? "Araç bilgisi paylaşılmadı";

const inboxColumns: TableColumn<MechanicCaseSummary>[] = [
  {
    key: "vehicle",
    header: "Araç",
    primary: true,
    sortValue: vehicleText,
    cell: (item) => (
      <div className="flex flex-col gap-space-2xs">
        <RowLink href={`/usta/vakalar/${encodeURIComponent(item.case_id)}`}>
          {vehicleText(item)}
        </RowLink>
        <span className="text-caption text-ink-muted">
          {item.branch_name} · Paylaşılan:{" "}
          {item.shared_scopes.map((scope) => scopeLabels[scope]).join(", ")}
        </span>
        <ChronicCaption fault={item.chronic_fault} />
      </div>
    ),
  },
  {
    key: "status",
    header: "Görev",
    sortValue: (item) => assignmentLabels[item.status],
    cell: (item) => <AssignmentBadge status={item.status} />,
  },
  {
    key: "severity",
    header: "Güvenlik",
    cell: (item) =>
      item.severity ? (
        <LevelBadge level={item.severity} />
      ) : (
        <span className="text-ink-muted">Paylaşılmadı</span>
      ),
  },
  chronicColumn(),
  {
    key: "appointment",
    header: "Randevu",
    sortValue: (item) => Date.parse(item.appointment.requested_at),
    cell: (item) => (
      <span className="flex flex-col items-end gap-space-2xs text-caption md:items-start">
        {formatDate(item.appointment.requested_at)}
        <AppointmentBadge status={item.appointment.status} />
      </span>
    ),
  },
];

function Inbox() {
  const resource = useResource("mechanic-inbox", (signal) => mechanicApi.cases(signal));
  if (resource.status === "loading") {
    return <Card title="Vaka kutusu" state="loading" stateMessage="Vakalar yükleniyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  if (resource.data.length === 0) {
    return (
      <EmptyState
        title="Vaka kutunuz boş"
        description="Size atanan ve araç sahibinin paylaşım onayı verdiği vakalar burada görünür."
        action={
          <Button variant="secondary" onClick={resource.reload}>
            Yenile
          </Button>
        }
      />
    );
  }
  return (
    <Card title="Vaka kutusu">
      <DataTable
        caption="Vaka kutusu"
        rows={resource.data}
        columns={inboxColumns}
        rowKey={(item) => item.assignment_id}
        searchText={(item) => `${vehicleText(item)} ${item.branch_name}`}
        filters={[
          {
            label: "Görev",
            options: Object.entries(assignmentLabels).map(([value, label]) => ({ value, label })),
            matches: (item, value) => item.status === value,
          },
          chronicFilter(),
        ]}
        initialSort={{ key: "appointment", direction: "asc" }}
      />
    </Card>
  );
}

function Metrics({ profile }: { profile: MechanicProfile }) {
  const m = profile.metrics;
  const rows: [string, string | number][] = [
    ["Atanan vaka", m.assigned],
    ["Tamamlanan", m.completed],
    [
      "Ortalama yanıt süresi",
      m.average_response_minutes === null ? "Veri yok" : `${m.average_response_minutes} dk`,
    ],
    ["Teyit edilen sonuç", `${m.confirmed_outcomes} / ${m.outcomes}`],
  ];
  return (
    <Card title="Hizmet özeti">
      <dl className="grid grid-cols-2 gap-space-sm sm:grid-cols-4">
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt className="text-caption text-ink-muted">{label}</dt>
            <dd className="text-title">{value}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

function Panel({ initial }: { initial: MechanicProfile | null }) {
  const [profile, setProfile] = useState(initial);
  const [editing, setEditing] = useState(false);

  if (!profile) {
    return (
      <Card title="Usta profili oluşturun">
        <p className="text-ink-muted">
          Vaka alabilmek için profilinizi oluşturup doğrulama belgesi yükleyin.
        </p>
        <ProfileForm profile={null} onSaved={setProfile} />
      </Card>
    );
  }

  const status = profile.verification_status;
  return (
    <div className="flex flex-col gap-space-md">
      <Alert
        title={verificationLabels[status]}
        tone={status === "verified" ? "success" : status === "pending" ? "warning" : "error"}
      >
        {status === "verified"
          ? profile.branches.length
            ? `Bağlı şubeler: ${profile.branches.map((b) => b.name).join(", ")}`
            : "Henüz bir şubeye bağlı değilsiniz. Servis yöneticiniz sizi şubeye eklemelidir."
          : `Bu durumda vaka alamaz ve göremezsiniz.${profile.review_note ? ` Not: ${profile.review_note}` : ""}`}
      </Alert>
      {status === "verified" && (
        <>
          <Inbox />
          <Metrics profile={profile} />
        </>
      )}
      {status === "pending" && <Documents profile={profile} onChange={setProfile} />}
      {status !== "suspended" && (
        <Card title="Usta profili">
          {editing ? (
            <ProfileForm
              profile={profile}
              onSaved={(next) => {
                setProfile(next);
                setEditing(false);
              }}
            />
          ) : (
            <>
              <p className="break-words whitespace-pre-wrap">{profile.credentials_summary}</p>
              <p className="text-caption text-ink-muted">
                {profile.specialties.map((s) => s.label).join(", ") || "Uzmanlık seçilmedi"}
              </p>
              <Button variant="secondary" onClick={() => setEditing(true)}>
                Profili düzenle
              </Button>
            </>
          )}
        </Card>
      )}
    </div>
  );
}

export function MechanicPanel() {
  const resource = useResource("mechanic-profile", (signal) => mechanicApi.profile(signal));
  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Usta paneli yükleniyor…" />;
  }
  if (resource.status === "error") {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  return <Panel initial={resource.data} />;
}
