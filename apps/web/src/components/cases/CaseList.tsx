"use client";

import { CaseStatusBadge, caseStatusLabels } from "@/components/status";
import {
  Card,
  DataTable,
  EmptyState,
  RowLink,
  type TableColumn,
  type TableFilter,
} from "@/components/ui";
import { ErrorCard, LinkButton } from "@/components/vehicles/shared";
import { caseApi, formatDate, levelLabels, type CaseSummary, type TriageLevel } from "@/lib/cases";
import { useResource } from "@/lib/useResource";
import { vehicleApi, vehicleTitle } from "@/lib/vehicles";
import { LevelBadge } from "./TriageView";

type CaseRow = CaseSummary & { vehicle: string };

const levelRank: Record<TriageLevel, number> = { normal: 0, caution: 1, urgent: 2, emergency: 3 };

const caseText = (item: CaseRow) => item.description ?? "Seçilen belirtilerle oluşturuldu";

const toOptions = (labels: Record<string, string>) =>
  Object.entries(labels).map(([value, label]) => ({ value, label }));

const columns: TableColumn<CaseRow>[] = [
  {
    key: "case",
    header: "Vaka",
    primary: true,
    cell: (item) => (
      <span className="line-clamp-2">
        <RowLink href={`/vakalar/${item.id}`}>{caseText(item)}</RowLink>
      </span>
    ),
  },
  {
    key: "vehicle",
    header: "Araç",
    sortValue: (item) => item.vehicle,
    cell: (item) => <span className="min-w-0 break-words">{item.vehicle}</span>,
  },
  {
    key: "level",
    header: "Güvenlik",
    sortValue: (item) => levelRank[item.severity],
    cell: (item) => <LevelBadge level={item.severity} />,
  },
  {
    key: "status",
    header: "Durum",
    sortValue: (item) => caseStatusLabels[item.status],
    cell: (item) => <CaseStatusBadge status={item.status} />,
  },
  {
    key: "created",
    header: "Tarih",
    align: "right",
    sortValue: (item) => Date.parse(item.created_at),
    cell: (item) => <span className="text-caption">{formatDate(item.created_at)}</span>,
  },
];

const filters: TableFilter<CaseRow>[] = [
  {
    label: "Güvenlik",
    options: toOptions(levelLabels),
    matches: (item, value) => item.severity === value,
  },
  {
    label: "Durum",
    options: toOptions(caseStatusLabels),
    matches: (item, value) => item.status === value,
  },
];

export function CaseList() {
  const resource = useResource("cases", async (signal) => {
    const [cases, vehicles] = await Promise.all([caseApi.list(signal), vehicleApi.list(signal)]);
    const names = new Map(vehicles.map((v) => [v.id, vehicleTitle(v)]));
    return cases.map((item) => ({ ...item, vehicle: names.get(item.vehicle_id) ?? "Araç" }));
  });

  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Vakalarınız yükleniyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  if (resource.data.length === 0) {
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
      <Card>
        <DataTable
          caption="Vakalarım"
          rows={resource.data}
          columns={columns}
          rowKey={(item) => item.id}
          searchText={(item) => `${caseText(item)} ${item.vehicle}`}
          filters={filters}
          initialSort={{ key: "created", direction: "desc" }}
        />
      </Card>
    </div>
  );
}
