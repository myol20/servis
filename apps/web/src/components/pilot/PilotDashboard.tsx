"use client";

import { useState, type FormEvent } from "react";
import { FeedbackAlert, useAction } from "@/components/mechanic/shared";
import { Alert, Button, Card, EmptyState, Input, Select } from "@/components/ui";
import { ErrorCard } from "@/components/vehicles/shared";
import { VehicleShell } from "@/components/vehicles/VehicleShell";
import { formatKpi, pilotApi, type Kpi, type ReviewKind } from "@/lib/pilot";
import { useResource } from "@/lib/useResource";

function KpiCard({ kpi }: { kpi: Kpi }) {
  return (
    <Card title={kpi.label} className="min-w-0">
      <p className="text-heading break-words tabular-nums">
        {kpi.value === null ? "Veri yok" : formatKpi(kpi.unit, kpi.value)}
      </p>
      <dl className="grid grid-cols-[auto_1fr] gap-x-space-sm gap-y-space-2xs text-caption">
        <dt className="text-ink-muted">Örneklem</dt>
        <dd>
          {kpi.unit === "ratio" && kpi.numerator !== null
            ? `${kpi.numerator} / ${kpi.sample_size}`
            : kpi.sample_size}
        </dd>
        <dt className="text-ink-muted">Hedef</dt>
        <dd>{kpi.target === null ? "Karar bekliyor" : formatKpi(kpi.unit, kpi.target)}</dd>
      </dl>
    </Card>
  );
}

function ReviewForm({ onSaved }: { onSaved: () => void }) {
  const [caseId, setCaseId] = useState("");
  const [kind, setKind] = useState<ReviewKind | "">("");
  const [result, setResult] = useState("");
  const action = useAction();

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!kind || !result) return;
    void action.run(async () => {
      await pilotApi.review(caseId.trim(), kind, result === "failed");
      setCaseId("");
      setResult("");
      onSaved();
      return "İnceleme kaydedildi.";
    });
  }

  return (
    <Card title="Vaka incelemesi kaydet">
      <p className="text-caption text-ink-muted">
        Yalnızca analitik izni veren kullanıcıların vakaları kaydedilir. Triyaj kaçırma şüphesi
        izinden bağımsız olarak olay müdahale sürecine bildirilir.
      </p>
      <form className="grid gap-space-md sm:grid-cols-2" onSubmit={submit}>
        <div className="sm:col-span-2">
          <Input
            label="Vaka kimliği"
            required
            autoComplete="off"
            value={caseId}
            onChange={(event) => setCaseId(event.target.value)}
          />
        </div>
        <Select
          label="İnceleme türü"
          required
          value={kind}
          onChange={(event) => setKind(event.target.value as ReviewKind | "")}
          options={[
            { value: "routing", label: "Yönlendirme" },
            { value: "triage", label: "Güvenlik triyajı" },
          ]}
        />
        <Select
          label="Sonuç"
          required
          value={result}
          onChange={(event) => setResult(event.target.value)}
          options={[
            { value: "passed", label: "Doğru" },
            { value: "failed", label: "Hatalı" },
          ]}
        />
        <div className="sm:col-span-2">
          <Button
            type="submit"
            disabled={!caseId.trim() || !kind || !result}
            state={action.busy ? "loading" : "idle"}
            stateMessage="Kaydediliyor…"
          >
            İncelemeyi kaydet
          </Button>
        </div>
      </form>
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
    </Card>
  );
}

export function PilotDashboard() {
  const [period, setPeriod] = useState("");
  const resource = useResource(`pilot-${period}`, (signal) =>
    pilotApi.kpis(period === "week", signal),
  );
  const data = resource.data;
  const misses = data?.kpis.find((kpi) => kpi.key === "triage_misses")?.value ?? 0;

  return (
    <div className="flex flex-col gap-space-md">
      <p className="text-ink-muted">
        Göstergeler yalnızca analitik izni veren kullanıcıların takma kimlikli olaylarından
        hesaplanır.
      </p>
      <div className="flex flex-col gap-space-sm sm:flex-row sm:items-end">
        <div className="w-full sm:max-w-xs">
          <Select
            label="Dönem"
            placeholder="Tüm kayıtlar"
            value={period}
            onChange={(event) => setPeriod(event.target.value)}
            options={[{ value: "week", label: "Son 7 gün" }]}
          />
        </div>
        <Button
          variant="secondary"
          disabled={resource.status === "loading"}
          onClick={resource.reload}
        >
          Yenile
        </Button>
      </div>
      {resource.status === "loading" && (
        <Card state="loading" stateMessage="Pilot göstergeleri yükleniyor…" />
      )}
      {resource.status === "error" && (
        <ErrorCard message={resource.error} onRetry={resource.reload} />
      )}
      {data && data.event_count === 0 && (
        <EmptyState
          title="Henüz pilot verisi yok"
          description="Seçilen dönemde analitik olayı bulunmuyor."
        />
      )}
      {data && data.event_count > 0 && (
        <>
          {misses > 0 && (
            <Alert title="Güvenlik triyajı kaçırma kaydı var" tone="error">
              Pilot durdurma kriteri oluştu. Pilotu durdurun ve olay müdahale sürecini başlatın.
            </Alert>
          )}
          <Card title="Özet" state="success" stateMessage="Pilot göstergeleri güncellendi.">
            <p>
              {data.event_count} olay · {data.participant_count} katılımcı
            </p>
          </Card>
          <div className="grid grid-cols-1 gap-space-md sm:grid-cols-2 lg:grid-cols-3">
            {data.kpis.map((kpi) => (
              <KpiCard key={kpi.key} kpi={kpi} />
            ))}
          </div>
        </>
      )}
      <ReviewForm onSaved={resource.reload} />
    </div>
  );
}

export function PilotPage() {
  return (
    <VehicleShell title="Pilot panosu" requireAdmin>
      {() => <PilotDashboard />}
    </VehicleShell>
  );
}
