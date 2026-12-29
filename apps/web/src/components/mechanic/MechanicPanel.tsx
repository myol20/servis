"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, EmptyState, Input, Select, Textarea } from "@/components/ui";
import { ErrorCard } from "@/components/vehicles/shared";
import { formatBytes, formatDate, levelLabels } from "@/lib/cases";
import {
  assignmentLabels,
  documentLabels,
  mechanicApi,
  scopeLabels,
  specialtyLabels,
  verificationLabels,
  type DocumentType,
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
            <label key={code} className="flex min-h-11 items-center gap-space-sm">
              <input
                type="checkbox"
                className="size-5 shrink-0"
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
    <section aria-labelledby="vaka-kutusu" className="flex flex-col gap-space-sm">
      <h2 id="vaka-kutusu" className="text-title">
        Vaka kutusu
      </h2>
      <ul className="flex flex-col gap-space-sm">
        {resource.data.map((item) => (
          <li key={item.assignment_id}>
            <Link
              href={`/usta/vakalar/${encodeURIComponent(item.case_id)}`}
              className="flex flex-col gap-space-2xs rounded-card border border-surface-border bg-surface p-space-md hover:border-brand-700"
            >
              <span className="font-semibold break-words">
                {item.vehicle_label ?? "Araç bilgisi paylaşılmadı"}
              </span>
              <span className="text-caption text-ink-muted">
                {assignmentLabels[item.status]} · {item.branch_name}
                {item.severity && ` · Güvenlik: ${levelLabels[item.severity]}`}
              </span>
              <span className="text-caption text-ink-muted">
                Randevu: {formatDate(item.appointment.requested_at)} · Paylaşılan:{" "}
                {item.shared_scopes.map((scope) => scopeLabels[scope]).join(", ")}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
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
            <dd className="font-semibold">{value}</dd>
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
