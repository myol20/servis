"use client";

import { useState, type FormEvent } from "react";
import { FeedbackAlert, useAction } from "@/components/mechanic/shared";
import { Button, Card, Select } from "@/components/ui";
import { pilotApi } from "@/lib/pilot";
import { useResource } from "@/lib/useResource";

const scores = [1, 2, 3, 4, 5].map((score) => ({ value: String(score), label: `${score} / 5` }));

/** Shown only to owners who granted analytics consent. */
export function SatisfactionCard({ caseId }: { caseId: string }) {
  const consent = useResource("analytics-consent", pilotApi.consent);
  const [score, setScore] = useState("");
  const [sent, setSent] = useState(false);
  const action = useAction();

  if (!consent.data?.granted) return null;

  function submit(event: FormEvent) {
    event.preventDefault();
    void action.run(async () => {
      await pilotApi.satisfaction(caseId, Number(score));
      setSent(true);
      return "Değerlendirmeniz kaydedildi.";
    });
  }

  return (
    <Card title="Memnuniyet">
      {!sent && (
        <form className="flex flex-col gap-space-sm sm:flex-row sm:items-end" onSubmit={submit}>
          <div className="w-full sm:max-w-xs">
            <Select
              label="Bu vakadaki deneyiminiz"
              hint="1 en düşük, 5 en yüksek."
              required
              value={score}
              onChange={(event) => setScore(event.target.value)}
              options={scores}
            />
          </div>
          <Button
            type="submit"
            disabled={!score}
            state={action.busy ? "loading" : "idle"}
            stateMessage="Gönderiliyor…"
          >
            Gönder
          </Button>
        </form>
      )}
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
    </Card>
  );
}
