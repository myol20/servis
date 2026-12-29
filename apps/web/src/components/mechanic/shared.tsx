"use client";

import { useState } from "react";
import { Alert } from "@/components/ui";
import { errorMessage } from "@/lib/api";
import { formatDate } from "@/lib/cases";
import { isGone, plainText, type RepairOutcome } from "@/lib/mechanic";

export interface Feedback {
  ok: boolean;
  message: string;
}

export function FeedbackAlert({
  feedback,
  onDismiss,
}: {
  feedback: Feedback | null;
  onDismiss: () => void;
}) {
  if (!feedback) return null;
  return (
    <Alert
      title={feedback.ok ? "Tamamlandı" : "İşlem tamamlanamadı"}
      tone={feedback.ok ? "success" : "error"}
      onDismiss={onDismiss}
    >
      {feedback.message}
    </Alert>
  );
}

export function useAction(onGone?: () => void) {
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback | null>(null);

  async function run(action: () => Promise<string | void>) {
    setBusy(true);
    setFeedback(null);
    try {
      const message = await action();
      if (message) setFeedback({ ok: true, message });
    } catch (error) {
      if (onGone && isGone(error)) onGone();
      else setFeedback({ ok: false, message: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  return { busy, run, feedback, dismiss: () => setFeedback(null) };
}

export function OutcomeSummary({ outcome }: { outcome: RepairOutcome }) {
  return (
    <div className="flex flex-col gap-space-sm">
      <p className="text-caption text-ink-muted">
        {formatDate(outcome.created_at)} · {outcome.resolved ? "Arıza giderildi" : "Arıza sürüyor"}
      </p>
      {outcome.confirmed_fault_title && (
        <div>
          <h3 className="font-semibold">Bilgi tabanı kaydı</h3>
          <p className="break-words">{outcome.confirmed_fault_title}</p>
        </div>
      )}
      <div>
        <h3 className="font-semibold">Teşhis</h3>
        <p className="break-words whitespace-pre-wrap">{plainText(outcome.diagnosis_summary)}</p>
      </div>
      <div>
        <h3 className="font-semibold">Yapılan iş</h3>
        <p className="break-words whitespace-pre-wrap">{plainText(outcome.work_summary)}</p>
      </div>
      {outcome.parts.length > 0 && (
        <div>
          <h3 className="font-semibold">Parçalar</h3>
          <ul className="list-disc pl-space-lg">
            {outcome.parts.map((part, index) => (
              <li key={index} className="break-words">
                {plainText(part.name)} × {part.quantity}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export function outcomeState(outcome: RepairOutcome): string {
  if (outcome.customer_confirmed) return "Araç sahibi teyit etti";
  if (outcome.customer_disputed_at) return "Araç sahibi itiraz etti";
  return "Araç sahibinin teyidi bekleniyor";
}
