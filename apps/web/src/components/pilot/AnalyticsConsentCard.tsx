"use client";

import { useState } from "react";
import { FeedbackAlert, useAction } from "@/components/mechanic/shared";
import { Badge, Button, Card } from "@/components/ui";
import { pilotApi, type AnalyticsConsent } from "@/lib/pilot";
import { useResource } from "@/lib/useResource";

export function AnalyticsConsentCard() {
  const resource = useResource("analytics-consent", pilotApi.consent);
  const [updated, setUpdated] = useState<AnalyticsConsent | null>(null);
  const action = useAction();
  const consent = updated ?? resource.data;

  if (resource.status === "loading") {
    return <Card title="Pilot analitik izni" state="loading" stateMessage="İzin yükleniyor…" />;
  }
  if (!consent) {
    return (
      <Card
        title="Pilot analitik izni"
        state="error"
        stateMessage={resource.error ?? undefined}
        footer={
          <Button variant="secondary" onClick={resource.reload}>
            Tekrar dene
          </Button>
        }
      />
    );
  }

  function toggle() {
    if (!consent) return;
    void action.run(async () => {
      if (consent.granted) {
        await pilotApi.withdraw();
        setUpdated({ ...consent, granted: false, granted_at: null });
        return "Analitik izni kapatıldı ve kayıtlı olaylar silindi.";
      }
      setUpdated(await pilotApi.grant(consent.policy_version));
      return "Analitik izni açıldı.";
    });
  }

  return (
    <Card title="Pilot analitik izni">
      <p className="text-ink-muted">
        İzin verirseniz vaka, randevu ve onarım adımlarınız takma kimlikle pilot ölçümlerine
        eklenir. Ad, iletişim bilgisi, VIN, plaka ve konum bu kayıtlara yazılmaz. İzni
        kapattığınızda kayıtlı olaylar silinir.
      </p>
      <Badge tone={consent.granted ? "success" : "neutral"}>
        Durum: {consent.granted ? "Açık" : "Kapalı"}
      </Badge>
      <Button
        variant={consent.granted ? "secondary" : "primary"}
        onClick={toggle}
        state={action.busy ? "loading" : "idle"}
        stateMessage="Kaydediliyor…"
      >
        {consent.granted ? "İzni kapat" : "İzin ver"}
      </Button>
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
    </Card>
  );
}
