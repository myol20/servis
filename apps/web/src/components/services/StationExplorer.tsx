"use client";

import { useRef, useState } from "react";
import {
  Badge,
  Button,
  Card,
  DataTable,
  EmptyState,
  Select,
  type TableColumn,
} from "@/components/ui";
import { ErrorCard } from "@/components/vehicles/shared";
import { fitView, focusView, homeView, MAX_SCALE, project, type MapView } from "@/lib/mapView";
import { serviceApi, weekdayLabels, type BranchSummary, type MapBranch } from "@/lib/services";
import { useResource } from "@/lib/useResource";
import { TurkeyMap, type Station } from "./TurkeyMap";

interface Filters {
  city: string;
  district: string;
  specialty: string;
}

const noFilters: Filters = { city: "", district: "", specialty: "" };

const byName = (a: string, b: string) => a.localeCompare(b, "tr", { numeric: true });
const options = (values: string[]) =>
  [...new Set(values)].sort(byName).map((value) => ({ value, label: value }));

const matches = (branch: MapBranch, { city, district, specialty }: Filters) =>
  (!city || branch.city === city) &&
  (!district || branch.district === district) &&
  (!specialty || branch.specialties.some((item) => item.code === specialty));

const toStations = (branches: MapBranch[]): Station[] =>
  branches.flatMap((branch) =>
    branch.coordinates ? [{ branch, point: project(branch.coordinates) }] : [],
  );

function hoursText(hours: BranchSummary["hours"]): string | null {
  if (!hours) return null;
  return Object.entries(weekdayLabels)
    .flatMap(([key, label]) => {
      const day = hours[key];
      return day ? [`${label} ${day.open}–${day.close}`] : [];
    })
    .join(", ");
}

function StationBadges({ branch }: { branch: MapBranch }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-space-2xs">
      <Badge dot tone="success">
        Doğrulanmış
      </Badge>
      {branch.sponsored_label && <Badge tone="warning">{branch.sponsored_label}</Badge>}
    </span>
  );
}

function StationDetail({ branch, onBook }: { branch: MapBranch | null; onBook: () => void }) {
  if (!branch) {
    return (
      <Card title="İstasyon ayrıntısı">
        <p className="text-ink-muted">
          Haritadan bir istasyon veya listeden bir satır seçin. Şube bilgileri burada görünür.
        </p>
      </Card>
    );
  }
  const facts = [
    ["Adres", branch.address],
    ["Uzmanlık", branch.specialties.map((item) => item.label).join(", ")],
    ["Çalışma saatleri", hoursText(branch.hours)],
    ["Telefon", branch.phone],
    ["Hizmet alanı", branch.service_area_km ? `${branch.service_area_km} km` : null],
  ].filter((fact): fact is [string, string] => Boolean(fact[1]));
  return (
    <Card title={branch.name} className="border-brand-400">
      <div className="flex flex-wrap items-center gap-space-xs">
        <StationBadges branch={branch} />
        {branch.is_open_now !== null && (
          <Badge dot tone={branch.is_open_now ? "success" : "neutral"}>
            {branch.is_open_now ? "Şu an açık" : "Şu an kapalı"}
          </Badge>
        )}
        {branch.is_synthetic && <Badge>Sentetik test verisi</Badge>}
      </div>
      <p className="text-caption break-words text-ink-muted">
        {branch.company_name} · {branch.district}, {branch.city}
      </p>
      <dl className="flex flex-col gap-space-xs">
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt className="text-caption text-ink-muted">{label}</dt>
            <dd className="break-words">{value}</dd>
          </div>
        ))}
      </dl>
      {!branch.coordinates && (
        <p className="text-caption text-ink-muted">Bu şubenin harita konumu henüz girilmemiş.</p>
      )}
      <Button onClick={onBook} aria-label={`${branch.name} için randevu iste`}>
        Randevu iste
      </Button>
      <p className="text-caption text-ink-muted">
        Bilgileriniz, siz önizlemeyi görüp onaylamadan servisle paylaşılmaz.
      </p>
    </Card>
  );
}

function Explorer({
  branches,
  total,
  onBook,
}: {
  branches: MapBranch[];
  total: number;
  onBook: (branch: BranchSummary) => void;
}) {
  const [filters, setFilters] = useState(noFilters);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [view, setView] = useState<MapView>(homeView);
  const mapRef = useRef<HTMLDivElement>(null);

  const visible = branches.filter((branch) => matches(branch, filters));
  const stations = toStations(visible);
  const selected = visible.find((branch) => branch.id === selectedId) ?? null;
  const missing = visible.length - stations.length;

  function filter(change: Partial<Filters>) {
    const next = { ...filters, ...change };
    setFilters(next);
    const remaining = branches.filter((branch) => matches(branch, next));
    if (!remaining.some((branch) => branch.id === selectedId)) setSelectedId(null);
    const points = toStations(remaining).map((station) => station.point);
    setView(next.city ? fitView(points, points.length > 1 ? MAX_SCALE : 5) : homeView);
  }

  function select(id: string) {
    setSelectedId(id);
    const station = stations.find(({ branch }) => branch.id === id);
    if (!station) return;
    setView(
      focusView(
        station.point,
        stations.filter((item) => item !== station).map((item) => item.point),
      ),
    );
  }

  const columns: TableColumn<MapBranch>[] = [
    {
      key: "name",
      header: "Şube",
      primary: true,
      sortValue: (branch) => branch.name,
      cell: (branch) => (
        <button
          type="button"
          aria-pressed={branch.id === selectedId}
          onClick={() => {
            select(branch.id);
            mapRef.current?.scrollIntoView?.({ block: "start", behavior: "smooth" });
          }}
          className="text-left font-semibold break-words after:absolute after:inset-0 after:content-[''] hover:text-brand-300 aria-pressed:text-brand-300"
        >
          {branch.name}
        </button>
      ),
    },
    {
      key: "region",
      header: "İl / ilçe",
      sortValue: (branch) => `${branch.city} ${branch.district}`,
      cell: (branch) => `${branch.city} / ${branch.district}`,
    },
    {
      key: "specialties",
      header: "Uzmanlık",
      cell: (branch) => (
        <span className="text-caption">
          {branch.specialties.map((item) => item.label).join(", ")}
        </span>
      ),
    },
    {
      key: "status",
      header: "Durum",
      cell: (branch) => <StationBadges branch={branch} />,
    },
  ];

  return (
    <div className="flex min-w-0 flex-col gap-space-lg">
      <div className="grid min-w-0 gap-space-lg xl:grid-cols-[minmax(0,1fr)_21rem] xl:items-start">
        <Card title="Türkiye servis haritası">
          <p className="text-caption text-ink-muted">
            Konumunuz istenmez ve kullanılmaz. Yalnızca doğrulanmış ve aktif şubeler gösterilir.
          </p>
          <div className="grid grid-cols-2 gap-space-sm sm:grid-cols-3">
            <Select
              label="İl"
              placeholder="Tüm iller"
              value={filters.city}
              options={options(branches.map((branch) => branch.city))}
              onChange={(event) => filter({ city: event.target.value, district: "" })}
            />
            <Select
              label="İlçe"
              placeholder={filters.city ? "Tüm ilçeler" : "Önce il seçin"}
              disabled={!filters.city}
              value={filters.district}
              options={options(
                branches
                  .filter((branch) => !filters.city || branch.city === filters.city)
                  .map((branch) => branch.district),
              )}
              onChange={(event) => filter({ district: event.target.value })}
            />
            <div className="col-span-2 sm:col-span-1">
              <Select
                label="Uzmanlık"
                placeholder="Tüm uzmanlıklar"
                value={filters.specialty}
                options={[
                  ...new Map(
                    branches.flatMap((branch) =>
                      branch.specialties.map((item) => [item.code, item.label] as const),
                    ),
                  ),
                ]
                  .map(([value, label]) => ({ value, label }))
                  .sort((a, b) => byName(a.label, b.label))}
                onChange={(event) => filter({ specialty: event.target.value })}
              />
            </div>
          </div>
          <div ref={mapRef} className="-mx-space-md min-w-0 scroll-mt-36 sm:mx-0 xl:scroll-mt-80">
            <TurkeyMap
              stations={stations}
              servedCities={new Set(branches.map((branch) => branch.city))}
              activeCity={filters.city}
              selectedId={selectedId}
              view={view}
              onViewChange={setView}
              onSelect={select}
              onCity={(city) => filter({ city, district: "" })}
            />
          </div>
          <p role="status" className="text-caption text-ink-muted">
            {visible.length} şube gösteriliyor
            {missing > 0 && `; ${missing} şubenin harita konumu yok, listede bulabilirsiniz`}
            {total > branches.length && `. Toplam ${total} şubenin ilk ${branches.length} kaydı`}.
          </p>
        </Card>
        <div aria-live="polite" className="min-w-0">
          <StationDetail branch={selected} onBook={() => selected && onBook(selected)} />
        </div>
      </div>
      <Card title="İstasyon listesi">
        <p className="text-caption text-ink-muted">
          Ada göre sıralanır; sponsorluk sıralamayı etkilemez.
        </p>
        {visible.length === 0 ? (
          <EmptyState
            title="Uygun servis bulunamadı"
            description="Bu ölçütlere uyan doğrulanmış ve aktif bir şube yok."
            action={
              <Button variant="secondary" onClick={() => filter(noFilters)}>
                Filtreleri temizle
              </Button>
            }
          />
        ) : (
          <div className="relative max-h-[36rem] overflow-y-auto pr-space-2xs">
            <DataTable
              caption="İstasyon listesi"
              rows={visible}
              columns={columns}
              rowKey={(branch) => branch.id}
              searchText={(branch) => `${branch.name} ${branch.city} ${branch.district}`}
              initialSort={{ key: "name", direction: "asc" }}
            />
          </div>
        )}
      </Card>
    </div>
  );
}

export function StationExplorer({ onBook }: { onBook: (branch: BranchSummary) => void }) {
  const resource = useResource("service-map", serviceApi.map);
  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Harita hazırlanıyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  if (resource.data.items.length === 0) {
    return (
      <EmptyState
        title="Haritada gösterilecek servis yok"
        description="Henüz doğrulanmış ve aktif bir şube bulunmuyor."
      />
    );
  }
  return <Explorer branches={resource.data.items} total={resource.data.total} onBook={onBook} />;
}
