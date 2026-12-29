"use client";

import Link from "next/link";
import { Card, EmptyState } from "@/components/ui";
import { useResource } from "@/lib/useResource";
import { formatKm, selectionLabel, variantLabel, vehicleApi, vehicleTitle } from "@/lib/vehicles";
import { ErrorCard, LinkButton, StatusBadge } from "./shared";

export function VehicleList() {
  const vehicles = useResource("vehicles", (signal) => vehicleApi.list(signal));

  if (vehicles.status === "loading") {
    return <Card state="loading" stateMessage="Araçlarınız yükleniyor…" />;
  }
  if (vehicles.status === "error") {
    return <ErrorCard message={vehicles.error} onRetry={vehicles.reload} />;
  }
  const items = vehicles.data ?? [];
  if (items.length === 0) {
    return (
      <EmptyState
        title="Henüz aracınız yok"
        description="Başlamak için ilk aracınızı ekleyin."
        action={<LinkButton href="/araclar/yeni">Araç ekle</LinkButton>}
      />
    );
  }

  return (
    <div className="flex flex-col gap-space-md">
      <LinkButton href="/araclar/yeni">Araç ekle</LinkButton>
      <ul className="grid gap-space-md sm:grid-cols-2">
        {items.map((vehicle) => (
          <li key={vehicle.id}>
            <Link
              href={`/araclar/${vehicle.id}`}
              className="flex h-full flex-col gap-space-xs rounded-card border border-surface-border bg-surface p-space-md shadow-sm hover:border-brand-500"
            >
              <span className="text-title">{vehicleTitle(vehicle)}</span>
              <StatusBadge status={vehicle.variant_status} />
              <span className="text-caption text-ink-muted">
                {vehicle.variant
                  ? `${vehicle.variant.make_name} ${vehicle.variant.model_name} / ${variantLabel(vehicle.variant)}`
                  : selectionLabel(vehicle.verification?.selection ?? {})}
              </span>
              <span className="text-caption">
                Kilometre: {formatKm(vehicle.mileage_km)}
                {vehicle.plate_masked && ` · Plaka ${vehicle.plate_masked}`}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
