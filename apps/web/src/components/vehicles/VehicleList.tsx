"use client";

import {
  Card,
  DataTable,
  EmptyState,
  RowLink,
  type TableColumn,
  type TableFilter,
} from "@/components/ui";
import { useResource } from "@/lib/useResource";
import {
  formatKm,
  selectionLabel,
  statusLabels,
  variantLabel,
  vehicleApi,
  vehicleTitle,
  type Vehicle,
} from "@/lib/vehicles";
import { ErrorCard, LinkButton, StatusBadge } from "./shared";

const variantText = (vehicle: Vehicle) =>
  vehicle.variant
    ? `${vehicle.variant.make_name} ${vehicle.variant.model_name} / ${variantLabel(vehicle.variant)}`
    : selectionLabel(vehicle.verification?.selection ?? {});

const columns: TableColumn<Vehicle>[] = [
  {
    key: "name",
    header: "Araç",
    primary: true,
    sortValue: vehicleTitle,
    cell: (vehicle) => (
      <div className="flex flex-col gap-space-2xs">
        <RowLink href={`/araclar/${vehicle.id}`}>{vehicleTitle(vehicle)}</RowLink>
        <span className="text-caption text-ink-muted">{variantText(vehicle)}</span>
      </div>
    ),
  },
  {
    key: "status",
    header: "Doğrulama",
    sortValue: (vehicle) => statusLabels[vehicle.variant_status],
    cell: (vehicle) => <StatusBadge status={vehicle.variant_status} />,
  },
  { key: "plate", header: "Plaka", cell: (vehicle) => vehicle.plate_masked ?? "Girilmedi" },
  {
    key: "mileage",
    header: "Kilometre",
    align: "right",
    sortValue: (vehicle) => vehicle.mileage_km,
    cell: (vehicle) => formatKm(vehicle.mileage_km),
  },
];

const filters: TableFilter<Vehicle>[] = [
  {
    label: "Doğrulama",
    options: Object.entries(statusLabels).map(([value, label]) => ({ value, label })),
    matches: (vehicle, value) => vehicle.variant_status === value,
  },
];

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
      <Card>
        <DataTable
          caption="Araçlarım"
          rows={items}
          columns={columns}
          rowKey={(vehicle) => vehicle.id}
          searchText={(vehicle) =>
            [vehicleTitle(vehicle), variantText(vehicle), vehicle.plate_masked].join(" ")
          }
          filters={filters}
        />
      </Card>
    </div>
  );
}
