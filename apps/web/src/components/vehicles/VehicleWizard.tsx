"use client";

import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import {
  Alert,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  Skeleton,
  Spinner,
  Textarea,
  cn,
} from "@/components/ui";
import { errorMessage } from "@/lib/api";
import { useResource } from "@/lib/useResource";
import {
  isValidPlate,
  formatKm,
  isLowMileage,
  isValidVin,
  modelYearError,
  parseKm,
  parseModelYear,
  reasonLabels,
  variantLabel,
  vehicleApi,
  type VariantSummary,
  type Vehicle,
  type VehicleCreate,
  type VerificationReason,
  type VinDecodeResult,
} from "@/lib/vehicles";
import {
  choicesForVariant,
  nextStep,
  optionsFor,
  selectedVariant,
  selectionPayload,
  stepOrder,
  stepTitles,
  type Choice,
  type Option,
  type StepKey,
} from "@/lib/wizard";
import { MileageField } from "./MileageField";
import { LinkButton, StatusBadge } from "./shared";
import { WizardSteps } from "./WizardSteps";

const reasonOptions = (Object.keys(reasonLabels) as VerificationReason[]).map((value) => ({
  value,
  label: reasonLabels[value],
}));

function VinLookup({
  onApply,
}: {
  onApply: (variant: VariantSummary, vin: string) => Promise<void>;
}) {
  const [vin, setVin] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<VinDecodeResult | null>(null);

  async function decode(event: FormEvent) {
    event.preventDefault();
    setResult(null);
    if (!isValidVin(vin)) {
      setError("VIN 17 karakter olmalı ve I, O, Q harflerini içermemeli.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      setResult(await vehicleApi.decodeVin(vin));
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  async function apply(candidate: VariantSummary) {
    setBusy(true);
    setError(null);
    try {
      await onApply(candidate, vin);
    } catch (caught) {
      setError(errorMessage(caught));
      setBusy(false);
    }
  }

  const suggestion = result?.suggestion
    ? Object.values(result.suggestion)
        .filter((value) => value !== null)
        .join(" · ")
    : null;

  return (
    <Card title="VIN ile öneri al (isteğe bağlı)">
      <form className="flex flex-col gap-space-sm sm:flex-row sm:items-end" onSubmit={decode}>
        <div className="flex-1">
          <Input
            label="VIN"
            autoComplete="off"
            maxLength={20}
            value={vin}
            onChange={(event) => setVin(event.target.value)}
          />
        </div>
        <Button type="submit" variant="secondary" disabled={busy}>
          {busy ? "Sorgulanıyor…" : "Öneri getir"}
        </Button>
      </form>
      {error && (
        <Alert title="Öneri alınamadı" tone="error">
          {error}
        </Alert>
      )}
      {result && !suggestion && (
        <Alert title="Öneri bulunamadı">Aracınızı aşağıdaki adımlarla seçebilirsiniz.</Alert>
      )}
      {result && suggestion && (
        <div className="flex flex-col gap-space-sm">
          <Alert title="VIN önerisi">
            {suggestion}. Bu yalnızca bir öneridir; seçiminiz otomatik değiştirilmez.
          </Alert>
          {result.candidates.length === 0 && (
            <p className="text-caption text-ink-muted">
              Katalogda bu öneriyle eşleşen varyant bulunamadı.
            </p>
          )}
          <ul className="flex flex-col gap-space-xs">
            {result.candidates.map((candidate) => (
              <li
                key={candidate.id}
                className="flex flex-col gap-space-xs rounded-control border border-surface-border p-space-sm sm:flex-row sm:items-center sm:justify-between"
              >
                <span>
                  {candidate.make_name} {candidate.model_name} / {variantLabel(candidate)}
                </span>
                <Button variant="secondary" disabled={busy} onClick={() => apply(candidate)}>
                  Bu öneriyi kullan
                </Button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}

/** Any other year: a catalogued one is selected, the rest goes to verification. */
function FreeYear({
  value,
  onChange,
  onSubmit,
}: {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (year: number) => void;
}) {
  const [error, setError] = useState<string | null>(null);

  function submit(event: FormEvent) {
    event.preventDefault();
    const year = parseModelYear(value);
    if (!year) {
      setError(modelYearError());
      return;
    }
    onSubmit(year);
  }

  return (
    <form
      className="flex flex-col gap-space-sm sm:flex-row sm:items-start"
      onSubmit={submit}
      noValidate
    >
      <div className="flex-1">
        <Input
          label="Yılı kendim yazacağım"
          hint="Katalogda olmayan yıl, doğrulama talebiyle kaydedilir."
          inputMode="numeric"
          maxLength={4}
          value={value}
          state={error ? "error" : "idle"}
          stateMessage={error ?? undefined}
          onChange={(event) => {
            setError(null);
            onChange(event.target.value);
          }}
        />
      </div>
      <Button type="submit" variant="secondary" className="sm:mt-7">
        Bu yılı kullan
      </Button>
    </form>
  );
}

const optionGrid: Partial<Record<StepKey, string>> = {
  make: "grid-cols-2 sm:grid-cols-3",
  model: "grid-cols-2 sm:grid-cols-3",
  year: "grid-cols-3 sm:grid-cols-5",
};

function StepPicker({
  step,
  options,
  freeYear,
  onChoose,
  onUnknown,
}: {
  step: StepKey;
  options: Option[];
  freeYear: ReactNode;
  onChoose: (option: Option) => void;
  onUnknown: (reason: VerificationReason) => void;
}) {
  return (
    <div className="flex flex-col gap-space-md">
      {options.length === 0 ? (
        <EmptyState
          title="Seçenek bulunamadı"
          description="Bu adım için katalogda kayıt yok. Aracınızı doğrulama için gönderebilirsiniz."
        />
      ) : (
        <ul
          aria-label={`${stepTitles[step]} seçenekleri`}
          className={cn("grid gap-space-xs", optionGrid[step] ?? "grid-cols-1 sm:grid-cols-2")}
        >
          {options.map((option) => (
            <li key={option.value}>
              <button
                type="button"
                onClick={() => onChoose(option)}
                className="min-h-12 w-full rounded-control border border-surface-border bg-surface-muted px-space-md py-space-sm text-left font-medium break-words tabular-nums transition-colors hover:border-brand-400 hover:bg-brand-500/15"
              >
                {option.label}
              </button>
            </li>
          ))}
        </ul>
      )}
      {step === "year" && freeYear}
      <div className="flex flex-col gap-space-xs border-t border-surface-border pt-space-md sm:flex-row sm:flex-wrap">
        <Button variant="secondary" onClick={() => onUnknown("unknown")}>
          Bilmiyorum
        </Button>
        <Button variant="ghost" onClick={() => onUnknown("not_listed")}>
          Listede yok / emin değilim
        </Button>
      </div>
    </div>
  );
}

export function VehicleWizard() {
  const [choices, setChoices] = useState<Choice[]>([]);
  const [reason, setReason] = useState<VerificationReason | null>(null);
  const [created, setCreated] = useState<Vehicle | null>(null);

  const [nickname, setNickname] = useState("");
  const [mileage, setMileage] = useState("");
  const [freeYear, setFreeYear] = useState("");
  const [lowMileage, setLowMileage] = useState<{ km: number; year: number } | null>(null);
  const [vin, setVin] = useState("");
  const [plate, setPlate] = useState("");
  const [details, setDetails] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const makeId = choices.find((choice) => choice.step === "make")?.value ?? null;
  const modelId = choices.find((choice) => choice.step === "model")?.value ?? null;

  const makes = useResource("makes", (signal) => vehicleApi.makes(signal));
  const models = useResource(makeId, (signal) => vehicleApi.models(makeId ?? "", signal));
  const variants = useResource(modelId, (signal) =>
    vehicleApi.variants(modelId ?? "", undefined, signal),
  );
  const vinStatus = useResource("vin-status", (signal) => vehicleApi.vinStatus(signal));

  const variantList = variants.data ?? [];
  const step = nextStep(choices, variantList);
  const variant = reason ? null : selectedVariant(choices, variantList);
  const chosenYear = choices.find((choice) => choice.step === "year")?.value ?? null;
  const showDetails = reason !== null || step === null;

  const headingRef = useRef<HTMLHeadingElement>(null);
  const stage = created ? "done" : showDetails ? "details" : step;
  const previousStage = useRef(stage);
  useEffect(() => {
    if (previousStage.current !== stage) {
      previousStage.current = stage;
      headingRef.current?.focus();
    }
  }, [stage]);

  function choose(option: Option) {
    if (!step) return;
    setChoices((current) => [...current, { step, ...option }]);
  }

  function chooseFreeYear(year: number) {
    const value = String(year);
    const known = variantList.some((item) => item.model_id === modelId && item.model_year === year);
    if (known) {
      choose({ value, label: value });
    } else {
      setReason("not_listed");
    }
  }

  function back() {
    setSaveError(null);
    if (reason) {
      setReason(null);
      return;
    }
    setChoices((current) => current.slice(0, -1));
  }

  function jumpTo(index: number) {
    setReason(null);
    setSaveError(null);
    setChoices((current) => current.slice(0, index));
  }

  async function applySuggestion(candidate: VariantSummary, suggestedVin: string) {
    setVin(suggestedVin);
    setReason(null);
    setChoices(choicesForVariant(candidate));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const nextErrors: Record<string, string> = {};
    const km = parseKm(mileage);
    const year = parseModelYear(chosenYear ?? freeYear);
    if (year === undefined && !chosenYear) nextErrors.year = modelYearError();
    if (km === undefined) nextErrors.mileage = "Geçerli bir kilometre değeri girin.";
    if (vin.trim() && !isValidVin(vin)) {
      nextErrors.vin = "VIN 17 karakter olmalı ve I, O, Q harflerini içermemeli.";
    }
    if (plate.trim() && !isValidPlate(plate)) nextErrors.plate = "Geçerli bir plaka girin.";
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) return;

    if (km !== null && km !== undefined && year && isLowMileage(km, year)) {
      setLowMileage({ km, year });
      return;
    }
    void save(km ?? null, year ?? null);
  }

  async function save(km: number | null, year: number | null) {
    setLowMileage(null);
    const body: VehicleCreate = selectionPayload(choices, variantList);
    if (variant) {
      body.variant_id = variant.id;
    } else {
      body.verification_reason = reason ?? "unknown";
      if (year) body.model_year = year;
      if (details.trim()) body.verification_details = details.trim();
    }
    if (nickname.trim()) body.nickname = nickname.trim();
    if (km !== null) body.mileage_km = km;
    if (vin.trim()) body.vin = vin.trim();
    if (plate.trim()) body.plate = plate.trim();

    setSaving(true);
    setSaveError(null);
    try {
      const vehicle = await vehicleApi.create(body);
      setVin("");
      setPlate("");
      setCreated(vehicle);
    } catch (caught) {
      setSaveError(errorMessage(caught));
    } finally {
      setSaving(false);
    }
  }

  if (created) {
    const pending = created.variant_status !== "verified";
    return (
      <Card
        state="success"
        stateMessage="Aracınız kaydedildi."
        footer={
          <div className="flex flex-wrap gap-space-sm">
            <LinkButton href={`/araclar/${created.id}`}>Araç profiline git</LinkButton>
            <LinkButton href="/araclar" variant="secondary">
              Araçlarım
            </LinkButton>
          </div>
        }
      >
        <h2 ref={headingRef} tabIndex={-1} className="text-title">
          Kayıt tamamlandı
        </h2>
        <StatusBadge status={created.variant_status} />
        {pending && (
          <p className="text-ink-muted">
            Araç bilgileriniz doğrulama kuyruğuna alındı. Doğrulama tamamlanana kadar varyanta özel
            değerlendirme yapılmaz.
          </p>
        )}
      </Card>
    );
  }

  const resource = step === "make" ? makes : step === "model" ? models : variants;
  // The market is only asked when it is needed to tell variants apart.
  const steps = stepOrder.filter(
    (key) => key !== "market" || step === key || choices.some((choice) => choice.step === key),
  );
  const waitingForSuggestion =
    showDetails && !reason && modelId !== null && variants.status !== "ready";

  return (
    <div className="flex flex-col gap-space-md">
      {vinStatus.data?.enabled && choices.length === 0 && !reason && (
        <VinLookup onApply={applySuggestion} />
      )}

      <WizardSteps
        titles={[...steps.map((key) => stepTitles[key]), "Bilgiler"]}
        doneCount={choices.length}
        current={showDetails ? steps.length : choices.length}
      />

      {choices.length > 0 && (
        <nav aria-label="Seçimleriniz">
          <ol className="flex flex-wrap gap-space-xs">
            {choices.map((choice, index) => (
              <li key={choice.step}>
                <button
                  type="button"
                  onClick={() => jumpTo(index)}
                  aria-label={`${stepTitles[choice.step]}: ${choice.label}. Değiştir`}
                  className="min-h-10 rounded-full border border-brand-400/40 bg-brand-500/15 px-space-sm text-caption text-brand-200 hover:bg-brand-500/25"
                >
                  {stepTitles[choice.step]}: {choice.label}
                </button>
              </li>
            ))}
          </ol>
        </nav>
      )}

      <Card>
        {!showDetails && step && (
          <>
            <h2 ref={headingRef} tabIndex={-1} className="text-title">
              {stepTitles[step]} seçin
            </h2>
            {resource.status === "loading" && (
              <>
                <Spinner showLabel label={`${stepTitles[step]} seçenekleri yükleniyor…`} />
                <Skeleton rows={4} />
              </>
            )}
            {resource.status === "error" && (
              <div className="flex flex-col gap-space-sm">
                <Alert title="Seçenekler yüklenemedi" tone="error">
                  {resource.error}
                </Alert>
                <div className="flex flex-wrap gap-space-xs">
                  <Button variant="secondary" onClick={resource.reload}>
                    Tekrar dene
                  </Button>
                  <Button variant="ghost" onClick={() => setReason("unknown")}>
                    Bilmiyorum
                  </Button>
                </div>
              </div>
            )}
            {resource.status === "ready" && (
              <StepPicker
                step={step}
                options={optionsFor(step, choices, {
                  makes: makes.data ?? [],
                  models: models.data ?? [],
                  variants: variantList,
                })}
                freeYear={
                  <FreeYear value={freeYear} onChange={setFreeYear} onSubmit={chooseFreeYear} />
                }
                onChoose={choose}
                onUnknown={setReason}
              />
            )}
          </>
        )}

        {showDetails && waitingForSuggestion && (
          <>
            {variants.status === "loading" ? (
              <Spinner showLabel label="Varyant bilgileri yükleniyor…" />
            ) : (
              <div className="flex flex-col gap-space-sm">
                <Alert title="Varyant bilgileri yüklenemedi" tone="error">
                  {variants.error}
                </Alert>
                <Button variant="secondary" onClick={variants.reload}>
                  Tekrar dene
                </Button>
              </div>
            )}
          </>
        )}

        {showDetails && !waitingForSuggestion && (
          <form className="flex flex-col gap-space-md" onSubmit={submit} noValidate>
            <h2 ref={headingRef} tabIndex={-1} className="text-title">
              Araç bilgileri
            </h2>
            {variant ? (
              <Alert title="Seçilen varyant" tone="info">
                {choices
                  .slice(0, 2)
                  .map((choice) => choice.label)
                  .join(" ")}{" "}
                / {variantLabel(variant)}
                {variant.notes && <span className="block text-caption">{variant.notes}</span>}
              </Alert>
            ) : (
              <>
                <Alert title="Doğrulama gerekiyor" tone="warning">
                  Araç varyantı tahmin edilmez. Aracınız “Doğrulanmadı” durumunda kaydedilir ve
                  inceleme için doğrulama kuyruğuna gönderilir.
                </Alert>
                <Select
                  label="Neden"
                  options={reasonOptions}
                  value={reason ?? "unknown"}
                  onChange={(event) =>
                    setReason((event.target.value || "unknown") as VerificationReason)
                  }
                />
                {!chosenYear && (
                  <Input
                    label="Model yılı (isteğe bağlı)"
                    inputMode="numeric"
                    maxLength={4}
                    value={freeYear}
                    state={errors.year ? "error" : "idle"}
                    stateMessage={errors.year}
                    onChange={(event) => setFreeYear(event.target.value)}
                  />
                )}
                <Textarea
                  label="Bildiğiniz ek bilgiler (isteğe bağlı)"
                  hint="Örneğin ruhsattaki motor bilgisi. VIN veya plakayı buraya yazmayın."
                  maxLength={1000}
                  value={details}
                  onChange={(event) => setDetails(event.target.value)}
                />
              </>
            )}
            <div className="grid gap-space-md sm:grid-cols-2">
              <Input
                label="Araç adı (isteğe bağlı)"
                maxLength={100}
                value={nickname}
                onChange={(event) => setNickname(event.target.value)}
              />
              <MileageField
                label="Kilometre (isteğe bağlı)"
                value={mileage}
                error={errors.mileage}
                onChange={setMileage}
              />
              <Input
                label="VIN (isteğe bağlı)"
                hint="Şifreli saklanır ve maskeli gösterilir."
                autoComplete="off"
                maxLength={20}
                value={vin}
                state={errors.vin ? "error" : "idle"}
                stateMessage={errors.vin}
                onChange={(event) => setVin(event.target.value)}
              />
              <Input
                label="Plaka (isteğe bağlı)"
                hint="Şifreli saklanır ve maskeli gösterilir."
                autoComplete="off"
                maxLength={16}
                value={plate}
                state={errors.plate ? "error" : "idle"}
                stateMessage={errors.plate}
                onChange={(event) => setPlate(event.target.value)}
              />
            </div>
            {saveError && (
              <Alert title="Araç kaydedilemedi" tone="error">
                {saveError}
              </Alert>
            )}
            <Button type="submit" state={saving ? "loading" : "idle"} stateMessage="Kaydediliyor…">
              Aracı kaydet
            </Button>
          </form>
        )}

        {(choices.length > 0 || reason) && (
          <div>
            <Button variant="ghost" onClick={back} disabled={saving}>
              Geri
            </Button>
          </div>
        )}
      </Card>
      <Modal
        open={lowMileage !== null}
        onClose={() => setLowMileage(null)}
        title="Kilometre düşük görünüyor"
        description={
          lowMileage
            ? `${lowMileage.year} model bir araç için ${formatKm(lowMileage.km)} düşük. Göstergedeki değerle aynıysa onaylayın.`
            : undefined
        }
        footer={
          <>
            <Button variant="secondary" onClick={() => setLowMileage(null)}>
              Düzelt
            </Button>
            <Button onClick={() => lowMileage && void save(lowMileage.km, lowMileage.year)}>
              Onayla ve kaydet
            </Button>
          </>
        }
      />
    </div>
  );
}
