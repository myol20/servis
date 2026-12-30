"use client";

import { useState, type FormEvent } from "react";
import { AppointmentBadge } from "@/components/status";
import {
  Alert,
  Badge,
  Button,
  Card,
  cn,
  DataTable,
  EmptyState,
  Select,
  type TableColumn,
} from "@/components/ui";
import { ErrorCard } from "@/components/vehicles/shared";
import { errorMessage } from "@/lib/api";
import { formatDate } from "@/lib/cases";
import {
  appointmentStatusLabels,
  currentPosition,
  formatDistance,
  serviceApi,
  type Appointment,
  type BranchSummary,
  type Coordinates,
  type ServiceCatalog,
} from "@/lib/services";
import { useResource } from "@/lib/useResource";
import { AppointmentDialog } from "./AppointmentDialog";
import { ServiceMap } from "./ServiceMap";
import { StationExplorer } from "./StationExplorer";

type Mode = "choose" | "nearby" | "region";

type Search =
  | { mode: "nearby"; origin: Coordinates; radiusKm: number; specialty: string }
  | { mode: "region"; city: string; district: string; specialty: string };

function BranchCard({
  branch,
  rank,
  sponsoredLabel,
  selected = false,
  onBook,
}: {
  branch: BranchSummary;
  rank?: number;
  sponsoredLabel?: string;
  selected?: boolean;
  onBook: () => void;
}) {
  return (
    <li
      id={rank ? `servis-${branch.id}` : undefined}
      className={cn(
        "flex min-w-0 flex-col gap-space-xs rounded-card border bg-surface p-space-md",
        selected ? "border-brand-400 ring-2 ring-brand-400" : "border-surface-border",
      )}
    >
      <div className="flex flex-wrap items-center gap-space-xs">
        {sponsoredLabel && <Badge tone="warning">{sponsoredLabel}</Badge>}
        {branch.is_open_now !== null && (
          <Badge dot tone={branch.is_open_now ? "success" : "neutral"}>
            {branch.is_open_now ? "Şu an açık" : "Şu an kapalı"}
          </Badge>
        )}
        {branch.is_synthetic && <Badge>Sentetik test verisi</Badge>}
        {branch.distance_km !== null && (
          <span className="ml-auto font-semibold tabular-nums">
            {formatDistance(branch.distance_km)}
          </span>
        )}
      </div>
      <h3 className="text-title break-words">
        {rank ? `${rank}. ` : ""}
        {branch.name}
      </h3>
      <p className="text-caption text-ink-muted">
        {branch.company_name} · {branch.district}, {branch.city}
      </p>
      {branch.address && <p className="break-words">{branch.address}</p>}
      <p className="text-caption">{branch.specialties.map((s) => s.label).join(", ")}</p>
      <p className="text-caption text-ink-muted">
        {[branch.service_area_km ? `Hizmet alanı ${branch.service_area_km} km` : null, branch.phone]
          .filter(Boolean)
          .join(" · ")}
      </p>
      <Button
        variant={sponsoredLabel ? "secondary" : "primary"}
        onClick={onBook}
        aria-label={`${branch.name} için randevu iste${sponsoredLabel ? " (sponsorlu)" : ""}`}
      >
        Randevu iste
      </Button>
    </li>
  );
}

function Results({ search, onBook }: { search: Search; onBook: (branch: BranchSummary) => void }) {
  const key =
    search.mode === "nearby"
      ? `nearby-${search.origin.lat}-${search.origin.lon}-${search.radiusKm}-${search.specialty}`
      : `region-${search.city}-${search.district}-${search.specialty}`;
  const resource = useResource(key, (signal) =>
    search.mode === "nearby"
      ? serviceApi.nearby(search.origin, search.radiusKm, search.specialty, signal)
      : serviceApi.byRegion(search.city, search.district, search.specialty, signal),
  );
  const [selectedId, setSelectedId] = useState<string | null>(null);

  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Servisler aranıyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  const { organic, sponsored, total } = resource.data;
  if (organic.length === 0) {
    return (
      <EmptyState
        title="Uygun servis bulunamadı"
        description="Bu ölçütlere uyan doğrulanmış ve aktif bir servis yok. Aramayı genişletmeyi deneyin."
      />
    );
  }

  return (
    <div className="flex flex-col gap-space-lg">
      <p role="status" className="font-medium text-success">
        {total} doğrulanmış servis bulundu.
      </p>
      <div
        className={cn(
          "grid gap-space-lg",
          search.mode === "nearby" && "xl:grid-cols-[minmax(0,1fr)_minmax(0,26rem)] xl:items-start",
        )}
      >
        {search.mode === "nearby" && (
          <div className="min-w-0 xl:sticky xl:top-20 xl:order-last">
            <ServiceMap
              origin={search.origin}
              radiusKm={search.radiusKm}
              branches={organic}
              selectedId={selectedId}
              onSelect={(id) => {
                setSelectedId(id);
                document.getElementById(`servis-${id}`)?.scrollIntoView?.({ block: "nearest" });
              }}
            />
          </div>
        )}
        <div className="flex min-w-0 flex-col gap-space-lg">
          {sponsored.length > 0 && (
            <section
              aria-labelledby="sponsorlu-baslik"
              className="flex flex-col gap-space-sm rounded-card border-2 border-dashed border-warning-border bg-warning-soft p-space-md"
            >
              <h2 id="sponsorlu-baslik" className="text-title">
                Sponsorlu servisler
              </h2>
              <p className="text-caption text-ink-muted">
                Bu bölüm tanıtım amaçlıdır ve aşağıdaki servis sıralamasını etkilemez.
              </p>
              <ul className="flex flex-col gap-space-sm">
                {sponsored.map((branch) => (
                  <BranchCard
                    key={branch.id}
                    branch={branch}
                    sponsoredLabel={branch.label}
                    onBook={() => onBook(branch)}
                  />
                ))}
              </ul>
            </section>
          )}
          <section aria-labelledby="sonuc-baslik" className="flex flex-col gap-space-sm">
            <h2 id="sonuc-baslik" className="text-title">
              {search.mode === "nearby" ? "Yakındaki servisler" : "Bölgedeki servisler"}
            </h2>
            <p className="text-caption text-ink-muted">
              {search.mode === "nearby"
                ? "Mesafeye göre en yakından uzağa sıralanır."
                : "Ada göre sıralanır."}
            </p>
            <ol className="flex flex-col gap-space-sm">
              {organic.map((branch, index) => (
                <BranchCard
                  key={branch.id}
                  branch={branch}
                  rank={index + 1}
                  selected={branch.id === selectedId}
                  onBook={() => onBook(branch)}
                />
              ))}
            </ol>
          </section>
        </div>
      </div>
    </div>
  );
}

function MyAppointments({ version }: { version: number }) {
  const resource = useResource(`appointments-${version}`, serviceApi.appointments);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function cancel(item: Appointment) {
    setBusyId(item.id);
    setError(null);
    try {
      await serviceApi.cancel(item.id);
      resource.reload();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusyId(null);
    }
  }

  const columns: TableColumn<Appointment>[] = [
    {
      key: "branch",
      header: "Servis",
      primary: true,
      sortValue: (item) => item.branch_name,
      cell: (item) => <span className="font-medium break-words">{item.branch_name}</span>,
    },
    {
      key: "requested",
      header: "Randevu",
      sortValue: (item) => Date.parse(item.requested_at),
      cell: (item) => formatDate(item.requested_at),
    },
    {
      key: "status",
      header: "Durum",
      sortValue: (item) => appointmentStatusLabels[item.status],
      cell: (item) => <AppointmentBadge status={item.status} />,
    },
    {
      key: "consent",
      header: "Paylaşım onayı",
      cell: (item) =>
        item.consent_active ? (
          <Button
            variant="secondary"
            onClick={() => cancel(item)}
            state={busyId === item.id ? "loading" : "idle"}
            stateMessage="İptal ediliyor…"
          >
            İptal et ve onayı geri al
          </Button>
        ) : (
          <span className="text-ink-muted">Kapalı</span>
        ),
    },
  ];

  if (resource.status === "loading") {
    return <Card title="Randevularım" state="loading" stateMessage="Randevular yükleniyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  return (
    <Card title="Randevularım">
      {error && (
        <Alert title="Randevu iptal edilemedi" tone="error">
          {error}
        </Alert>
      )}
      {resource.data.length === 0 ? (
        <p className="text-ink-muted">Henüz randevu talebiniz yok.</p>
      ) : (
        <DataTable
          caption="Randevularım"
          rows={resource.data}
          columns={columns}
          rowKey={(item) => item.id}
          searchText={(item) => item.branch_name}
          filters={[
            {
              label: "Durum",
              options: Object.entries(appointmentStatusLabels).map(([value, label]) => ({
                value,
                label,
              })),
              matches: (item, value) => item.status === value,
            },
          ]}
          initialSort={{ key: "requested", direction: "desc" }}
        />
      )}
    </Card>
  );
}

function Search({ catalog, caseId }: { catalog: ServiceCatalog; caseId?: string }) {
  const [view, setView] = useState<"map" | "search">("map");
  const [mode, setMode] = useState<Mode>("choose");
  const [consent, setConsent] = useState(catalog.location_consent);
  const [origin, setOrigin] = useState<Coordinates | null>(null);
  const [locating, setLocating] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [specialty, setSpecialty] = useState("");
  const [radiusKm, setRadiusKm] = useState(catalog.default_radius_km);
  const [city, setCity] = useState("");
  const [district, setDistrict] = useState("");
  const [search, setSearch] = useState<Search | null>(null);
  const [booking, setBooking] = useState<BranchSummary | null>(null);
  const [booked, setBooked] = useState<Appointment | null>(null);
  const [version, setVersion] = useState(0);

  const districts = catalog.regions.find((r) => r.city === city)?.districts ?? [];
  const radii = [5, 10, 25, 50, 100].filter((r) => r <= catalog.max_radius_km);

  function switchToRegion(message: string | null = null) {
    setMode("region");
    setOrigin(null);
    setSearch(null);
    setNotice(message);
    setError(null);
  }

  async function startNearby() {
    setLocating(true);
    setError(null);
    setNotice(null);
    try {
      if (!consent.granted) setConsent(await serviceApi.grantLocation(consent.policy_version));
    } catch (caught) {
      setError(errorMessage(caught));
      setLocating(false);
      return;
    }
    try {
      const position = await currentPosition();
      setOrigin(position);
      setMode("nearby");
      setSearch({ mode: "nearby", origin: position, radiusKm, specialty });
    } catch {
      switchToRegion("Konumunuz alınamadı. İl ve ilçe seçerek arama yapabilirsiniz.");
    } finally {
      setLocating(false);
    }
  }

  async function withdraw() {
    setError(null);
    try {
      await serviceApi.withdrawLocation();
      setConsent({ ...consent, granted: false });
      switchToRegion("Konum izniniz geri alındı.");
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (mode === "nearby" && origin) {
      setSearch({ mode: "nearby", origin, radiusKm, specialty });
    } else if (city) {
      setSearch({ mode: "region", city, district, specialty });
    } else {
      setError("Bir il seçin.");
      return;
    }
    setError(null);
  }

  const searchView = (
    <>
      {notice && (
        <Alert title="İl/ilçe araması" onDismiss={() => setNotice(null)}>
          {notice}
        </Alert>
      )}
      {mode === "choose" ? (
        <Card title="Servisleri nasıl arayalım?">
          <p>
            Konum izni verirseniz size en yakın doğrulanmış servisleri sıralarız. Konumunuz yalnızca
            arama sırasında kullanılır; kaydedilmez ve loglanmaz.
          </p>
          <div className="flex flex-wrap gap-space-sm">
            <Button
              onClick={startNearby}
              state={locating ? "loading" : "idle"}
              stateMessage="Konum alınıyor…"
            >
              {consent.granted ? "Konumumla ara" : "Konum izni ver ve ara"}
            </Button>
            <Button variant="secondary" disabled={locating} onClick={() => switchToRegion()}>
              İl/ilçe ile ara
            </Button>
          </div>
          {error && (
            <Alert title="İşlem tamamlanamadı" tone="error">
              {error}
            </Alert>
          )}
        </Card>
      ) : (
        <Card title={mode === "nearby" ? "Yakın servis araması" : "İl/ilçe ile arama"}>
          <form className="flex flex-col gap-space-md" onSubmit={submit} noValidate>
            <div className="grid gap-space-md sm:grid-cols-2">
              {mode === "region" ? (
                <>
                  <Select
                    label="İl"
                    required
                    value={city}
                    stateMessage={
                      catalog.regions.length === 0 ? "Henüz listelenen servis yok." : undefined
                    }
                    onChange={(event) => {
                      setCity(event.target.value);
                      setDistrict("");
                    }}
                    options={catalog.regions.map((r) => ({ value: r.city, label: r.city }))}
                  />
                  {city && (
                    <Select
                      label="İlçe"
                      placeholder="Tüm ilçeler"
                      value={district}
                      onChange={(event) => setDistrict(event.target.value)}
                      options={districts.map((d) => ({ value: d, label: d }))}
                    />
                  )}
                </>
              ) : (
                <Select
                  label="Arama yarıçapı"
                  required
                  value={String(radiusKm)}
                  onChange={(event) =>
                    setRadiusKm(Number(event.target.value) || catalog.default_radius_km)
                  }
                  options={radii.map((r) => ({ value: String(r), label: `${r} km` }))}
                />
              )}
              <Select
                label="Uzmanlık"
                placeholder="Tüm uzmanlıklar"
                value={specialty}
                onChange={(event) => setSpecialty(event.target.value)}
                options={catalog.specialties.map((s) => ({ value: s.code, label: s.label }))}
              />
            </div>
            {error && (
              <Alert title="İşlem tamamlanamadı" tone="error">
                {error}
              </Alert>
            )}
            <div className="flex flex-wrap gap-space-sm">
              <Button type="submit">Servisleri ara</Button>
              {mode === "nearby" ? (
                <Button variant="secondary" onClick={() => switchToRegion()}>
                  İl/ilçe ile ara
                </Button>
              ) : (
                <Button
                  variant="secondary"
                  onClick={startNearby}
                  state={locating ? "loading" : "idle"}
                  stateMessage="Konum alınıyor…"
                >
                  {consent.granted ? "Konumumla ara" : "Konum izni ver ve ara"}
                </Button>
              )}
            </div>
          </form>
        </Card>
      )}
      {consent.granted && (
        <Button variant="ghost" onClick={withdraw}>
          Konum iznini geri al
        </Button>
      )}
      {search && <Results search={search} onBook={setBooking} />}
    </>
  );

  return (
    <div className="flex flex-col gap-space-lg">
      {booked && (
        <Alert title="Randevu talebiniz iletildi" tone="success" onDismiss={() => setBooked(null)}>
          {booked.branch_name} · {formatDate(booked.requested_at)}. Servis talebinizi
          değerlendirecek.
        </Alert>
      )}
      <div role="group" aria-label="Görünüm" className="flex flex-wrap gap-space-xs">
        {(
          [
            ["map", "Türkiye haritası"],
            ["search", "Yakınımda veya il/ilçe ile ara"],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            aria-pressed={view === value}
            onClick={() => setView(value)}
            className={cn(
              "min-h-11 rounded-control border px-space-md font-medium",
              view === value
                ? "border-brand-400 bg-brand-500/15 text-brand-200"
                : "border-surface-border bg-surface text-ink-muted hover:text-ink",
            )}
          >
            {label}
          </button>
        ))}
      </div>
      {view === "map" ? <StationExplorer onBook={setBooking} /> : searchView}
      <MyAppointments version={version} />
      {booking && (
        <AppointmentDialog
          branch={booking}
          caseId={caseId}
          onClose={() => setBooking(null)}
          onBooked={(appointment) => {
            setBooking(null);
            setBooked(appointment);
            setVersion((v) => v + 1);
            document.getElementById("icerik")?.scrollIntoView?.({ block: "start" });
          }}
        />
      )}
    </div>
  );
}

export function ServiceSearch({ caseId }: { caseId?: string }) {
  const catalog = useResource("service-catalog", serviceApi.catalog);
  if (catalog.status === "loading") {
    return <Card state="loading" stateMessage="Servis araması hazırlanıyor…" />;
  }
  if (catalog.status === "error" || !catalog.data) {
    return <ErrorCard message={catalog.error} onRetry={catalog.reload} />;
  }
  return <Search catalog={catalog.data} caseId={caseId} />;
}
