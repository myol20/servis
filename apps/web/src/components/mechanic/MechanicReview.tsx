"use client";

import { useState } from "react";
import { Button, Card, EmptyState, Select, Textarea } from "@/components/ui";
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

function ReviewCard({ initial }: { initial: MechanicProfile }) {
  const [profile, setProfile] = useState(initial);
  const [note, setNote] = useState("");
  const action = useAction();
  const status = profile.verification_status;

  function review(kind: "verify" | "suspend") {
    void action.run(async () => {
      setProfile(await adminMechanicApi.review(profile.id, kind, note.trim()));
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
      <p className="font-medium">{verificationLabels[status]}</p>
      <p className="break-words whitespace-pre-wrap">{profile.credentials_summary}</p>
      <p className="text-caption text-ink-muted">
        {profile.specialties.map((s) => s.label).join(", ") || "Uzmanlık seçilmedi"}
      </p>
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
  const resource = useResource(`review-${status}`, (signal) =>
    adminMechanicApi.list(status, signal),
  );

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
      {resource.data?.map((profile) => (
        <ReviewCard key={profile.id} initial={profile} />
      ))}
    </div>
  );
}
