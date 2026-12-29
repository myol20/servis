"use client";

import Link from "next/link";
import { Card, EmptyState } from "@/components/ui";
import { ErrorCard, LinkButton } from "@/components/vehicles/shared";
import { caseApi, formatDate } from "@/lib/cases";
import { useResource } from "@/lib/useResource";
import { vehicleApi, vehicleTitle } from "@/lib/vehicles";
import { LevelBadge } from "./TriageView";

export function CaseList() {
  const resource = useResource("cases", async (signal) => {
    const [cases, vehicles] = await Promise.all([caseApi.list(signal), vehicleApi.list(signal)]);
    return { cases, names: new Map(vehicles.map((v) => [v.id, vehicleTitle(v)])) };
  });

  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Vakalarınız yükleniyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  const { cases, names } = resource.data;
  if (cases.length === 0) {
    return (
      <EmptyState
        title="Henüz arıza bildiriminiz yok"
        description="Aracınızdaki belirtileri bildirerek güvenlik değerlendirmesi alabilirsiniz."
        action={<LinkButton href="/vakalar/yeni">Arıza bildir</LinkButton>}
      />
    );
  }

  return (
    <div className="flex flex-col gap-space-md">
      <LinkButton href="/vakalar/yeni">Arıza bildir</LinkButton>
      <ul className="grid gap-space-md sm:grid-cols-2">
        {cases.map((item) => (
          <li key={item.id}>
            <Link
              href={`/vakalar/${item.id}`}
              className="flex h-full flex-col gap-space-xs rounded-card border border-surface-border bg-surface p-space-md shadow-sm hover:border-brand-500"
            >
              <span className="text-title">{names.get(item.vehicle_id) ?? "Araç"}</span>
              <LevelBadge level={item.severity} />
              <span className="line-clamp-2 break-words">
                {item.description ?? "Seçilen belirtilerle oluşturuldu"}
              </span>
              <span className="text-caption text-ink-muted">
                {formatDate(item.created_at)} · {item.status === "open" ? "Açık" : "Kapalı"}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
