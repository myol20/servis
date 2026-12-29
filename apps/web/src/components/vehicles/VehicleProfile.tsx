"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, Input, Modal, Select, Textarea } from "@/components/ui";
import { ApiError, errorMessage } from "@/lib/api";
import { useResource } from "@/lib/useResource";
import {
  formatKm,
  isValidPlate,
  isValidVin,
  maintenanceTypes,
  parseKm,
  reasonLabels,
  selectionLabel,
  variantLabel,
  vehicleApi,
  vehicleTitle,
  type MaintenanceType,
  type Vehicle,
  type VehicleUpdate,
} from "@/lib/vehicles";
import { ErrorCard, LinkButton, StatusBadge } from "./shared";

type Feedback = { tone: "success" | "error"; message: string } | null;

function FeedbackAlert({ feedback }: { feedback: Feedback }) {
  if (!feedback) return null;
  return (
    <Alert
      title={feedback.tone === "success" ? "Kaydedildi" : "İşlem tamamlanamadı"}
      tone={feedback.tone}
    >
      {feedback.message}
    </Alert>
  );
}

function MileageSection({
  vehicle,
  onChange,
}: {
  vehicle: Vehicle;
  onChange: (vehicle: Vehicle) => void;
}) {
  const history = useResource(`mileage-${vehicle.id}`, (signal) =>
    vehicleApi.mileageHistory(vehicle.id, signal),
  );
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);
  const [pending, setPending] = useState<{ km: number; message: string } | null>(null);

  async function save(km: number, confirm: boolean) {
    setBusy(true);
    setFeedback(null);
    try {
      const updated = await vehicleApi.update(vehicle.id, {
        mileage_km: km,
        ...(confirm ? { confirm_mileage_decrease: true } : {}),
      });
      onChange(updated);
      setValue("");
      setPending(null);
      setFeedback({ tone: "success", message: "Kilometre güncellendi." });
      history.reload();
    } catch (error) {
      if (error instanceof ApiError && error.code === "mileage_decrease_confirmation_required") {
        setPending({ km, message: error.message });
      } else {
        setPending(null);
        setFeedback({ tone: "error", message: errorMessage(error) });
      }
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const km = parseKm(value);
    if (km === null || km === undefined) {
      setFeedback({ tone: "error", message: "Geçerli bir kilometre değeri girin." });
      return;
    }
    void save(km, false);
  }

  const entries = history.data?.items ?? [];

  return (
    <Card title="Kilometre">
      <p className="text-title">{formatKm(vehicle.mileage_km)}</p>
      <form className="flex flex-col gap-space-sm sm:flex-row sm:items-end" onSubmit={submit}>
        <div className="flex-1">
          <Input
            label="Yeni kilometre"
            inputMode="numeric"
            value={value}
            onChange={(event) => setValue(event.target.value)}
          />
        </div>
        <Button type="submit" disabled={busy}>
          Güncelle
        </Button>
      </form>
      <FeedbackAlert feedback={feedback} />
      <h3 className="font-semibold">Kilometre geçmişi</h3>
      {history.status === "loading" && <p role="status">Geçmiş yükleniyor…</p>}
      {history.status === "error" && (
        <div className="flex flex-col gap-space-xs">
          <Alert title="Geçmiş yüklenemedi" tone="error">
            {history.error}
          </Alert>
          <Button variant="secondary" onClick={history.reload}>
            Tekrar dene
          </Button>
        </div>
      )}
      {history.status === "ready" && entries.length === 0 && (
        <p className="text-ink-muted">Henüz kilometre kaydı yok.</p>
      )}
      <ul className="flex flex-col divide-y divide-surface-border">
        {entries.map((entry) => (
          <li key={entry.id} className="flex flex-wrap justify-between gap-space-xs py-space-xs">
            <span>
              {formatKm(entry.mileage_km)}
              {entry.decrease_confirmed && (
                <span className="text-caption text-warning"> (onaylı düşüş)</span>
              )}
            </span>
            <span className="text-caption text-ink-muted">
              {new Date(entry.created_at).toLocaleString("tr-TR")}
            </span>
          </li>
        ))}
      </ul>
      <Modal
        open={pending !== null}
        onClose={() => setPending(null)}
        title="Kilometre düşürülecek"
        description={pending?.message}
        footer={
          <>
            <Button variant="secondary" onClick={() => setPending(null)}>
              Vazgeç
            </Button>
            <Button
              variant="danger"
              disabled={busy}
              onClick={() => pending && void save(pending.km, true)}
            >
              Onayla ve kaydet
            </Button>
          </>
        }
      />
    </Card>
  );
}

const maintenanceOptions = Object.entries(maintenanceTypes).map(([value, label]) => ({
  value,
  label,
}));

function MaintenanceSection({ vehicleId }: { vehicleId: string }) {
  const records = useResource(`maintenance-${vehicleId}`, (signal) =>
    vehicleApi.maintenance(vehicleId, signal),
  );
  const [date, setDate] = useState("");
  const [km, setKm] = useState("");
  const [type, setType] = useState("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const mileage = parseKm(km);
    if (!date || !type || mileage === undefined) {
      setFeedback({
        tone: "error",
        message: "Tarih ve bakım türünü seçin; kilometreyi sayı olarak girin.",
      });
      return;
    }
    setBusy(true);
    setFeedback(null);
    try {
      await vehicleApi.addMaintenance(vehicleId, {
        performed_on: date,
        mileage_km: mileage,
        maintenance_type: type as MaintenanceType,
        notes: notes.trim() || null,
      });
      setDate("");
      setKm("");
      setType("");
      setNotes("");
      setFeedback({ tone: "success", message: "Bakım kaydı eklendi." });
      records.reload();
    } catch (error) {
      setFeedback({ tone: "error", message: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  async function remove(recordId: string) {
    setFeedback(null);
    try {
      await vehicleApi.removeMaintenance(vehicleId, recordId);
      setFeedback({ tone: "success", message: "Bakım kaydı silindi." });
      records.reload();
    } catch (error) {
      setFeedback({ tone: "error", message: errorMessage(error) });
    }
  }

  const items = records.data ?? [];

  return (
    <Card title="Bakım geçmişi">
      <form className="grid gap-space-sm sm:grid-cols-3" onSubmit={submit} noValidate>
        <Input
          label="Bakım tarihi"
          type="date"
          required
          value={date}
          onChange={(event) => setDate(event.target.value)}
        />
        <Select
          label="Bakım türü"
          required
          options={maintenanceOptions}
          value={type}
          onChange={(event) => setType(event.target.value)}
        />
        <Input
          label="Bakım kilometresi"
          inputMode="numeric"
          value={km}
          onChange={(event) => setKm(event.target.value)}
        />
        <div className="sm:col-span-3">
          <Textarea
            label="Not"
            rows={2}
            maxLength={1000}
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
          />
        </div>
        <div className="sm:col-span-3">
          <Button type="submit" disabled={busy}>
            Bakım kaydı ekle
          </Button>
        </div>
      </form>
      <FeedbackAlert feedback={feedback} />
      {records.status === "loading" && <p role="status">Bakım kayıtları yükleniyor…</p>}
      {records.status === "error" && (
        <div className="flex flex-col gap-space-xs">
          <Alert title="Bakım kayıtları yüklenemedi" tone="error">
            {records.error}
          </Alert>
          <Button variant="secondary" onClick={records.reload}>
            Tekrar dene
          </Button>
        </div>
      )}
      {records.status === "ready" && items.length === 0 && (
        <p className="text-ink-muted">Henüz bakım kaydı yok.</p>
      )}
      <ul className="flex flex-col divide-y divide-surface-border">
        {items.map((record) => (
          <li
            key={record.id}
            className="flex flex-col gap-space-xs py-space-sm sm:flex-row sm:items-center sm:justify-between"
          >
            <div>
              <p className="font-medium">{maintenanceTypes[record.maintenance_type]}</p>
              <p className="text-caption text-ink-muted">
                {new Date(`${record.performed_on}T00:00:00`).toLocaleDateString("tr-TR")} ·{" "}
                {formatKm(record.mileage_km)}
              </p>
              {record.notes && <p className="text-caption">{record.notes}</p>}
            </div>
            <Button variant="ghost" onClick={() => remove(record.id)}>
              Sil
            </Button>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function EditSection({
  vehicle,
  onChange,
}: {
  vehicle: Vehicle;
  onChange: (vehicle: Vehicle) => void;
}) {
  const [nickname, setNickname] = useState(vehicle.nickname ?? "");
  const [vin, setVin] = useState("");
  const [plate, setPlate] = useState("");
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);

  async function save(body: VehicleUpdate, message: string) {
    setBusy(true);
    setFeedback(null);
    try {
      onChange(await vehicleApi.update(vehicle.id, body));
      setVin("");
      setPlate("");
      setFeedback({ tone: "success", message });
    } catch (error) {
      setFeedback({ tone: "error", message: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (vin.trim() && !isValidVin(vin)) {
      setFeedback({ tone: "error", message: "VIN 17 karakter olmalı ve I, O, Q içermemeli." });
      return;
    }
    if (plate.trim() && !isValidPlate(plate)) {
      setFeedback({ tone: "error", message: "Geçerli bir plaka girin." });
      return;
    }
    const body: VehicleUpdate = { nickname: nickname.trim() || null };
    if (vin.trim()) body.vin = vin.trim();
    if (plate.trim()) body.plate = plate.trim();
    void save(body, "Araç bilgileri güncellendi.");
  }

  return (
    <Card title="Bilgileri düzenle">
      <form className="flex flex-col gap-space-sm" onSubmit={submit} noValidate>
        <Input
          label="Araç adı"
          maxLength={100}
          value={nickname}
          onChange={(event) => setNickname(event.target.value)}
        />
        <div className="grid gap-space-sm sm:grid-cols-2">
          <div className="flex flex-col gap-space-xs">
            <Input
              label="Yeni VIN"
              hint={`Kayıtlı: ${vehicle.vin_masked ?? "yok"}`}
              autoComplete="off"
              maxLength={20}
              value={vin}
              onChange={(event) => setVin(event.target.value)}
            />
            {vehicle.vin_masked && (
              <Button
                variant="ghost"
                disabled={busy}
                onClick={() => save({ vin: null }, "VIN kaldırıldı.")}
              >
                VIN&apos;i kaldır
              </Button>
            )}
          </div>
          <div className="flex flex-col gap-space-xs">
            <Input
              label="Yeni plaka"
              hint={`Kayıtlı: ${vehicle.plate_masked ?? "yok"}`}
              autoComplete="off"
              maxLength={16}
              value={plate}
              onChange={(event) => setPlate(event.target.value)}
            />
            {vehicle.plate_masked && (
              <Button
                variant="ghost"
                disabled={busy}
                onClick={() => save({ plate: null }, "Plaka kaldırıldı.")}
              >
                Plakayı kaldır
              </Button>
            )}
          </div>
        </div>
        <FeedbackAlert feedback={feedback} />
        <Button type="submit" disabled={busy}>
          Bilgileri kaydet
        </Button>
      </form>
    </Card>
  );
}

function ProfileContent({ initial }: { initial: Vehicle }) {
  const router = useRouter();
  const [vehicle, setVehicle] = useState(initial);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);

  async function remove() {
    setBusy(true);
    try {
      await vehicleApi.remove(vehicle.id);
      router.push("/araclar");
    } catch (error) {
      setConfirmDelete(false);
      setFeedback({ tone: "error", message: errorMessage(error) });
      setBusy(false);
    }
  }

  async function resubmit() {
    setBusy(true);
    setFeedback(null);
    try {
      const previous = vehicle.verification;
      const selection = previous?.selection ?? {};
      const summary = [selectionLabel(selection), previous?.details].filter(Boolean).join(" — ");
      setVehicle(
        await vehicleApi.update(vehicle.id, {
          make_id: selection.make_id,
          model_id: selection.model_id,
          verification_reason: previous?.reason ?? "unknown",
          verification_details: summary.slice(0, 1000),
        }),
      );
      setFeedback({ tone: "success", message: "Doğrulama talebi yeniden gönderildi." });
    } catch (error) {
      setFeedback({ tone: "error", message: errorMessage(error) });
    } finally {
      setBusy(false);
    }
  }

  const verification = vehicle.verification;

  return (
    <div className="flex flex-col gap-space-md">
      <div className="flex flex-wrap gap-space-sm">
        <LinkButton href="/araclar" variant="secondary">
          Araçlarıma dön
        </LinkButton>
        <LinkButton href={`/vakalar/yeni?arac=${encodeURIComponent(vehicle.id)}`}>
          Arıza bildir
        </LinkButton>
      </div>
      <Card title={vehicleTitle(vehicle)}>
        <StatusBadge status={vehicle.variant_status} />
        <dl className="grid gap-space-sm sm:grid-cols-2">
          <div className="sm:col-span-2">
            <dt className="text-caption text-ink-muted">Varyant</dt>
            <dd>
              {vehicle.variant
                ? `${vehicle.variant.make_name} ${vehicle.variant.model_name} / ${variantLabel(vehicle.variant)}`
                : selectionLabel(verification?.selection ?? {})}
            </dd>
          </div>
          <div>
            <dt className="text-caption text-ink-muted">VIN</dt>
            <dd>{vehicle.vin_masked ?? "Girilmedi"}</dd>
          </div>
          <div>
            <dt className="text-caption text-ink-muted">Plaka</dt>
            <dd>{vehicle.plate_masked ?? "Girilmedi"}</dd>
          </div>
        </dl>
        {vehicle.variant_status === "pending" && verification && (
          <Alert title="Doğrulama bekleniyor" tone="warning">
            Neden: {reasonLabels[verification.reason]}. Varyant doğrulanana kadar varyanta özel
            değerlendirme yapılmaz.
          </Alert>
        )}
        {vehicle.variant_status === "rejected" && (
          <div className="flex flex-col gap-space-sm">
            <Alert title="Doğrulama talebi reddedildi" tone="warning">
              {verification?.review_note ?? "Varyant doğrulanamadı."}
            </Alert>
            <Button variant="secondary" disabled={busy} onClick={resubmit}>
              Yeniden doğrulama iste
            </Button>
          </div>
        )}
        <FeedbackAlert feedback={feedback} />
      </Card>
      <MileageSection vehicle={vehicle} onChange={setVehicle} />
      <MaintenanceSection vehicleId={vehicle.id} />
      <EditSection vehicle={vehicle} onChange={setVehicle} />
      <div>
        <Button variant="danger" onClick={() => setConfirmDelete(true)}>
          Aracı sil
        </Button>
      </div>
      <Modal
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        title="Araç silinsin mi?"
        description="Araç, kilometre ve bakım geçmişiyle birlikte kalıcı olarak silinir."
        footer={
          <>
            <Button variant="secondary" onClick={() => setConfirmDelete(false)}>
              Vazgeç
            </Button>
            <Button variant="danger" disabled={busy} onClick={remove}>
              Evet, sil
            </Button>
          </>
        }
      />
    </div>
  );
}

export function VehicleProfile({ vehicleId }: { vehicleId: string }) {
  const vehicle = useResource(`vehicle-${vehicleId}`, (signal) =>
    vehicleApi.get(vehicleId, signal),
  );
  if (vehicle.status === "loading") {
    return <Card state="loading" stateMessage="Araç profili yükleniyor…" />;
  }
  if (vehicle.status === "error" || !vehicle.data) {
    return <ErrorCard message={vehicle.error} onRetry={vehicle.reload} />;
  }
  return <ProfileContent key={vehicle.data.id} initial={vehicle.data} />;
}
