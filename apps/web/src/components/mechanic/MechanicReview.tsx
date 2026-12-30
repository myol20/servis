"use client";

import { useState } from "react";
import { VerificationBadge } from "@/components/status";
import {
  Button,
  Card,
  DataTable,
  EmptyState,
  Select,
  Textarea,
  type TableColumn,
} from "@/components/ui";
import { ErrorCard } from "@/components/vehicles/shared";
import { formatBytes } from "@/lib/cases";
import {
  adminMechanicApi,
  documentLabels,
  mechanicApi,
  verificationLabels,
  type MechanicDocument,
  type MechanicProfile,
  type VerificationStatus,
} from "@/lib/mechanic";
import { useResource } from "@/lib/useResource";
import { FeedbackAlert, useAction } from "./shared";

const extensions: Record<string, string> = {
  "application/pdf": "pdf",
  "image/jpeg": "jpg",
  "image/png": "png",
};

const specialtyText = (profile: MechanicProfile) =>
  profile.specialties.map((s) => s.label).join(", ") || "Uzmanlık seçilmedi";

function ReviewCard({
  profile,
  onChange,
}: {
  profile: MechanicProfile;
  onChange: (next: MechanicProfile) => void;
}) {
  const [note, setNote] = useState("");
  const action = useAction();
  const status = profile.verification_status;

  function review(kind: "verify" | "suspend") {
    void action.run(async () => {
      onChange(await adminMechanicApi.review(profile.id, kind, note.trim()));
      setNote("");
      return kind === "verify" ? "Usta doğrulandı." : "Usta askıya alındı.";
    });
  }

  function download(document: MechanicDocument) {
    void action.run(async () => {
      const url = URL.createObjectURL(await mechanicApi.document(profile.id, document.id));
      const link = window.document.createElement("a");
      link.href = url;
      link.download = `belge-${document.id.slice(0, 8)}.${extensions[document.media_type] ?? "bin"}`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
  }

  return (
    <Card title={profile.name}>
      <VerificationBadge status={status} />
      <p className="break-words whitespace-pre-wrap">{profile.credentials_summary}</p>
      <p className="text-caption text-ink-muted">{specialtyText(profile)}</p>
      {profile.documents.length === 0 ? (
        <p className="text-ink-muted">Belge yüklenmemiş.</p>
      ) : (
        <div className="flex flex-wrap gap-space-xs">
          {profile.documents.map((document) => (
            <Button
              key={document.id}
              variant="ghost"
              disabled={action.busy}
              onClick={() => download(document)}
            >
              {documentLabels[document.document_type]} ({formatBytes(document.size_bytes)})
            </Button>
          ))}
        </div>
      )}
      <Textarea
        label="İnceleme notu"
        hint="Askıya almak için zorunludur."
        rows={2}
        maxLength={1000}
        value={note}
        onChange={(event) => setNote(event.target.value)}
      />
      <div className="flex flex-wrap gap-space-sm">
        {status !== "verified" && (
          <Button disabled={action.busy} onClick={() => review("verify")}>
            Doğrula
          </Button>
        )}
        {status !== "suspended" && (
          <Button
            variant="danger"
            disabled={action.busy || !note.trim()}
            onClick={() => review("suspend")}
          >
            Askıya al
          </Button>
        )}
      </div>
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
    </Card>
  );
}

export function MechanicReview() {
  const [status, setStatus] = useState<VerificationStatus | "">("pending");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [updates, setUpdates] = useState<Record<string, MechanicProfile>>({});
  const resource = useResource(`review-${status}`, (signal) =>
    adminMechanicApi.list(status, signal),
  );
  const profiles = (resource.data ?? []).map((item) => updates[item.id] ?? item);
  const selected = profiles.find((item) => item.id === selectedId) ?? profiles[0];

  const columns: TableColumn<MechanicProfile>[] = [
    {
      key: "name",
      header: "Usta",
      primary: true,
      sortValue: (item) => item.name,
      cell: (item) => <span className="font-medium break-words">{item.name}</span>,
    },
    { key: "specialties", header: "Uzmanlık", cell: specialtyText },
    {
      key: "documents",
      header: "Belge",
      align: "right",
      sortValue: (item) => item.documents.length,
      cell: (item) => item.documents.length,
    },
    {
      key: "status",
      header: "Doğrulama",
      sortValue: (item) => verificationLabels[item.verification_status],
      cell: (item) => <VerificationBadge status={item.verification_status} />,
    },
    {
      key: "actions",
      header: "İşlem",
      align: "right",
      cell: (item) => (
        <Button
          variant="ghost"
          aria-pressed={item === selected}
          aria-label={`${item.name} profilini incele`}
          onClick={() => setSelectedId(item.id)}
        >
          {item === selected ? "Seçili" : "İncele"}
        </Button>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-space-md">
      <Select
        label="Durum"
        placeholder="Tümü"
        value={status}
        onChange={(event) => setStatus(event.target.value as VerificationStatus | "")}
        options={(Object.keys(verificationLabels) as VerificationStatus[]).map((value) => ({
          value,
          label: verificationLabels[value],
        }))}
      />
      {resource.status === "loading" && <Card state="loading" stateMessage="Ustalar yükleniyor…" />}
      {resource.status === "error" && (
        <ErrorCard message={resource.error} onRetry={resource.reload} />
      )}
      {resource.data?.length === 0 && (
        <EmptyState title="Kayıt yok" description="Bu durumda usta bulunmuyor." />
      )}
      {profiles.length > 1 && (
        <Card>
          <DataTable
            caption="Usta profilleri"
            rows={profiles}
            columns={columns}
            rowKey={(item) => item.id}
            searchText={(item) => `${item.name} ${specialtyText(item)}`}
          />
        </Card>
      )}
      {selected && (
        <ReviewCard
          key={selected.id}
          profile={selected}
          onChange={(next) => setUpdates((prev) => ({ ...prev, [next.id]: next }))}
        />
      )}
    </div>
  );
}
