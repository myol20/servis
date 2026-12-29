"use client";

import { useState, type ChangeEvent } from "react";
import { Alert, Button, Card, EmptyState, Input, Select, Textarea } from "@/components/ui";
import { errorMessage } from "@/lib/api";
import { useResource } from "@/lib/useResource";
import {
  fuelLabels,
  reasonLabels,
  selectionLabel,
  transmissionLabels,
  variantLabel,
  vehicleApi,
  type CatalogEntry,
  type ImportReport,
  type ReviewAction,
  type VariantRequest,
} from "@/lib/vehicles";
import { ErrorCard } from "./shared";

const toOptions = (labels: Record<string, string>) =>
  Object.entries(labels).map(([value, label]) => ({ value, label }));

function ImportPanel() {
  const [format, setFormat] = useState<"csv" | "json">("csv");
  const [content, setContent] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<ImportReport | null>(null);

  function edit(next: string) {
    setContent(next);
    setReport(null);
    setError(null);
  }

  async function loadFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setFormat(file.name.toLowerCase().endsWith(".json") ? "json" : "csv");
    edit(await file.text());
  }

  async function run(dryRun: boolean) {
    setBusy(true);
    setError(null);
    try {
      setReport(await vehicleApi.importCatalog(format, content, dryRun));
    } catch (caught) {
      setReport(null);
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  const canApply = report?.dry_run === true && report.valid_rows > 0;

  return (
    <Card title="Katalog içe aktarma">
      <p className="text-caption text-ink-muted">
        Sütunlar: make, country, model, model_year, generation, body_type, engine_code,
        engine_displacement, fuel_type, transmission, market, notes. Önce doğrulama yapılır.
      </p>
      <div className="grid gap-space-sm sm:grid-cols-2">
        <Input label="Dosya seç" type="file" accept=".csv,.json" onChange={loadFile} />
        <Select
          label="Biçim"
          options={[
            { value: "csv", label: "CSV" },
            { value: "json", label: "JSON" },
          ]}
          value={format}
          onChange={(event) => {
            setFormat(event.target.value === "json" ? "json" : "csv");
            setReport(null);
          }}
        />
      </div>
      <Textarea
        label="İçerik"
        rows={8}
        className="font-mono text-caption"
        value={content}
        onChange={(event) => edit(event.target.value)}
      />
      <div className="flex flex-wrap gap-space-sm">
        <Button variant="secondary" disabled={busy || !content.trim()} onClick={() => run(true)}>
          Doğrula (dry-run)
        </Button>
        <Button disabled={busy || !canApply} onClick={() => run(false)}>
          İçe aktar
        </Button>
      </div>
      {busy && <p role="status">İşleniyor…</p>}
      {error && (
        <Alert title="İçe aktarma başarısız" tone="error">
          {error}
        </Alert>
      )}
      {report && (
        <div className="flex flex-col gap-space-sm">
          <Alert
            title={report.dry_run ? "Doğrulama tamamlandı" : "İçe aktarma tamamlandı"}
            tone={report.failed_rows ? "warning" : "success"}
          >
            {report.total_rows} satır ·{" "}
            {report.dry_run
              ? `${report.valid_rows} geçerli`
              : `${report.created_rows} varyant eklendi`}{" "}
            · {report.failed_rows} hatalı
            {report.dry_run && ". Veritabanı değiştirilmedi."}
          </Alert>
          {report.errors.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-caption">
                <caption className="sr-only">Satır hataları</caption>
                <thead>
                  <tr className="border-b border-surface-border">
                    <th className="p-space-xs">Satır</th>
                    <th className="p-space-xs">Alan</th>
                    <th className="p-space-xs">Hata</th>
                  </tr>
                </thead>
                <tbody>
                  {report.errors.map((item, index) => (
                    <tr key={`${item.row}-${index}`} className="border-b border-surface-border">
                      <td className="p-space-xs">{item.row}</td>
                      <td className="p-space-xs">{item.field ?? "—"}</td>
                      <td className="p-space-xs">{item.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}

type Mode = "approve" | "reject" | "create_variant";

function ApproveFields({
  request,
  value,
  onChange,
}: {
  request: VariantRequest;
  value: string;
  onChange: (id: string) => void;
}) {
  const [makeId, setMakeId] = useState(request.selection.make_id ?? "");
  const [modelId, setModelId] = useState(request.selection.model_id ?? "");
  const makes = useResource("makes", (signal) => vehicleApi.makes(signal));
  const models = useResource(makeId || null, (signal) => vehicleApi.models(makeId, signal));
  const variants = useResource(modelId || null, (signal) =>
    vehicleApi.variants(modelId, undefined, signal),
  );
  const stateOf = (status: string, enabled = true) =>
    !enabled ? "idle" : status === "loading" ? "loading" : status === "error" ? "error" : "idle";

  return (
    <div className="grid gap-space-sm sm:grid-cols-2">
      <Select
        label="Marka"
        options={(makes.data ?? []).map((make) => ({ value: make.id, label: make.name }))}
        state={stateOf(makes.status)}
        stateMessage={makes.error ?? undefined}
        value={makeId}
        onChange={(event) => {
          setMakeId(event.target.value);
          setModelId("");
          onChange("");
        }}
      />
      <Select
        label="Model"
        disabled={!makeId}
        options={(models.data ?? []).map((model) => ({ value: model.id, label: model.name }))}
        state={stateOf(models.status, !!makeId)}
        stateMessage={models.error ?? undefined}
        value={modelId}
        onChange={(event) => {
          setModelId(event.target.value);
          onChange("");
        }}
      />
      <div className="sm:col-span-2">
        <Select
          label="Varyant"
          disabled={!modelId}
          options={(variants.data ?? []).map((variant) => ({
            value: variant.id,
            label: variantLabel(variant),
          }))}
          state={stateOf(variants.status, !!modelId)}
          stateMessage={variants.error ?? undefined}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      </div>
    </div>
  );
}

const entryFields = [
  ["make", "Marka"],
  ["model", "Model"],
  ["model_year", "Model yılı"],
  ["generation", "Nesil"],
  ["body_type", "Kasa tipi"],
  ["engine_code", "Motor kodu"],
  ["engine_displacement", "Motor hacmi (cm³)"],
  ["market", "Pazar"],
] as const;

type EntryForm = Record<keyof CatalogEntry, string>;

function initialEntry(request: VariantRequest): EntryForm {
  const s = request.selection;
  return {
    make: s.make_name ?? "",
    model: s.model_name ?? "",
    model_year: s.model_year ? String(s.model_year) : "",
    generation: s.generation ?? "",
    body_type: s.body_type ?? "",
    engine_code: s.engine_code ?? "",
    engine_displacement: s.engine_displacement ? String(s.engine_displacement) : "",
    fuel_type: s.fuel_type ?? "",
    transmission: s.transmission ?? "",
    market: s.market ?? "TR",
  };
}

function RequestCard({
  request,
  onDone,
}: {
  request: VariantRequest;
  onDone: (message: string) => void;
}) {
  const [mode, setMode] = useState<Mode | null>(null);
  const [variantId, setVariantId] = useState("");
  const [note, setNote] = useState("");
  const [entry, setEntry] = useState<EntryForm>(() => initialEntry(request));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const setField = (field: keyof CatalogEntry, value: string) =>
    setEntry((current) => ({ ...current, [field]: value }));

  async function submit() {
    const reviewNote = note.trim() || undefined;
    let action: ReviewAction;
    let message: string;
    if (mode === "approve") {
      if (!variantId) return setError("Bir varyant seçin.");
      action = { action: "approve", variant_id: variantId, review_note: reviewNote };
      message = "Talep onaylandı.";
    } else if (mode === "reject") {
      if (!reviewNote) return setError("Ret gerekçesini yazın.");
      action = { action: "reject", review_note: reviewNote };
      message = "Talep reddedildi.";
    } else {
      const year = Number(entry.model_year);
      const displacement = entry.engine_displacement ? Number(entry.engine_displacement) : null;
      if (
        !entry.make.trim() ||
        !entry.model.trim() ||
        !Number.isInteger(year) ||
        year < 1886 ||
        !entry.body_type.trim() ||
        !entry.fuel_type ||
        !entry.transmission ||
        !entry.market.trim() ||
        (!entry.engine_code.trim() && !displacement)
      ) {
        return setError("Zorunlu varyant alanlarını doldurun.");
      }
      action = {
        action: "create_variant",
        review_note: reviewNote,
        new_variant: {
          make: entry.make.trim(),
          model: entry.model.trim(),
          model_year: year,
          generation: entry.generation.trim() || null,
          body_type: entry.body_type.trim(),
          engine_code: entry.engine_code.trim() || null,
          engine_displacement: displacement,
          fuel_type: entry.fuel_type,
          transmission: entry.transmission,
          market: entry.market.trim(),
        },
      };
      message = "Yeni varyant oluşturuldu ve talep onaylandı.";
    }
    setBusy(true);
    setError(null);
    try {
      await vehicleApi.reviewRequest(request.id, action);
      onDone(message);
    } catch (caught) {
      setError(errorMessage(caught));
      setBusy(false);
    }
  }

  return (
    <Card title={selectionLabel(request.selection)}>
      <p className="text-caption text-ink-muted">
        {reasonLabels[request.reason]} · {new Date(request.created_at).toLocaleString("tr-TR")}
      </p>
      {request.details && <p>{request.details}</p>}
      <div className="flex flex-wrap gap-space-xs">
        {(
          [
            ["approve", "Onayla"],
            ["create_variant", "Yeni varyant oluştur"],
            ["reject", "Reddet"],
          ] as const
        ).map(([value, label]) => (
          <Button
            key={value}
            variant={mode === value ? "primary" : "secondary"}
            aria-pressed={mode === value}
            onClick={() => {
              setMode(value);
              setError(null);
            }}
          >
            {label}
          </Button>
        ))}
      </div>
      {mode && (
        <div className="flex flex-col gap-space-sm border-t border-surface-border pt-space-sm">
          {mode === "approve" && (
            <ApproveFields request={request} value={variantId} onChange={setVariantId} />
          )}
          {mode === "create_variant" && (
            <div className="grid gap-space-sm sm:grid-cols-2">
              {entryFields.map(([field, label]) => (
                <Input
                  key={field}
                  label={label}
                  value={entry[field]}
                  onChange={(event) => setField(field, event.target.value)}
                />
              ))}
              <Select
                label="Yakıt"
                options={toOptions(fuelLabels)}
                value={entry.fuel_type}
                onChange={(event) => setField("fuel_type", event.target.value)}
              />
              <Select
                label="Şanzıman"
                options={toOptions(transmissionLabels)}
                value={entry.transmission}
                onChange={(event) => setField("transmission", event.target.value)}
              />
            </div>
          )}
          <Textarea
            label={mode === "reject" ? "Ret gerekçesi" : "İnceleme notu"}
            required={mode === "reject"}
            rows={2}
            maxLength={1000}
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
          {error && (
            <Alert title="İşlem tamamlanamadı" tone="error">
              {error}
            </Alert>
          )}
          <Button
            variant={mode === "reject" ? "danger" : "primary"}
            disabled={busy}
            onClick={submit}
          >
            Kararı kaydet
          </Button>
        </div>
      )}
    </Card>
  );
}

function ReviewQueue() {
  const queue = useResource("variant-requests", (signal) =>
    vehicleApi.variantRequests("pending", signal),
  );
  const [done, setDone] = useState<string | null>(null);
  const items = queue.data ?? [];

  return (
    <section aria-labelledby="queue-title" className="flex flex-col gap-space-md">
      <h2 id="queue-title" className="text-title">
        Doğrulama kuyruğu
      </h2>
      {done && (
        <Alert title="Kaydedildi" tone="success" onDismiss={() => setDone(null)}>
          {done}
        </Alert>
      )}
      {queue.status === "loading" && <Card state="loading" stateMessage="Talepler yükleniyor…" />}
      {queue.status === "error" && <ErrorCard message={queue.error} onRetry={queue.reload} />}
      {queue.status === "ready" && items.length === 0 && (
        <EmptyState title="Bekleyen talep yok" description="Tüm talepler incelendi." />
      )}
      {items.map((request) => (
        <RequestCard
          key={request.id}
          request={request}
          onDone={(message) => {
            setDone(message);
            queue.reload();
          }}
        />
      ))}
    </section>
  );
}

export function CatalogAdmin() {
  return (
    <div className="flex flex-col gap-space-xl">
      <ReviewQueue />
      <ImportPanel />
    </div>
  );
}
