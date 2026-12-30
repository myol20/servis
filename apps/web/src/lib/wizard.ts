import {
  bodyLabel,
  engineLabel,
  fuelLabel,
  transmissionLabel,
  type Make,
  type Model,
  type Variant,
  type VehicleCreate,
} from "./vehicles";

export type StepKey =
  "make" | "model" | "year" | "body" | "engine" | "fuel" | "transmission" | "market";

export const stepOrder: StepKey[] = [
  "make",
  "model",
  "year",
  "body",
  "engine",
  "fuel",
  "transmission",
  "market",
];

export const stepTitles: Record<StepKey, string> = {
  make: "Marka",
  model: "Model",
  year: "Model yılı",
  body: "Kasa",
  engine: "Motor",
  fuel: "Yakıt",
  transmission: "Şanzıman",
  market: "Pazar",
};

export interface Choice {
  step: StepKey;
  value: string;
  label: string;
}

export interface Option {
  value: string;
  label: string;
}

type VariantStep = Exclude<StepKey, "make" | "model">;

const key = (...parts: Array<string | number | null>) => JSON.stringify(parts);

const variantSteps: Record<VariantStep, (variant: Variant) => Option> = {
  year: (v) => ({ value: String(v.model_year), label: String(v.model_year) }),
  body: (v) => ({
    value: key(v.generation, v.body_type),
    label: bodyLabel(v.generation, v.body_type),
  }),
  engine: (v) => ({
    value: key(v.engine_code, v.engine_displacement),
    label: engineLabel(v.engine_code, v.engine_displacement),
  }),
  fuel: (v) => ({ value: key(v.fuel_type), label: fuelLabel(v.fuel_type) }),
  transmission: (v) => ({ value: key(v.transmission), label: transmissionLabel(v.transmission) }),
  market: (v) => ({ value: key(v.market), label: v.market ?? "Belirtilmemiş" }),
};

const isSynthetic = (make: Make) => /^sentetik\b/i.test(make.name);

const isVariantStep = (step: StepKey): step is VariantStep => step in variantSteps;

export function matchingVariants(variants: Variant[], choices: Choice[]): Variant[] {
  const modelId = choices.find((choice) => choice.step === "model")?.value;
  return variants.filter(
    (variant) =>
      variant.model_id === modelId &&
      choices.every(
        (choice) =>
          !isVariantStep(choice.step) || variantSteps[choice.step](variant).value === choice.value,
      ),
  );
}

export function optionsFor(
  step: StepKey,
  choices: Choice[],
  catalog: { makes: Make[]; models: Model[]; variants: Variant[] },
): Option[] {
  if (step === "make") {
    // Synthetic test makes only exist in development; keep them after the real ones.
    return [...catalog.makes]
      .sort((a, b) => Number(isSynthetic(a)) - Number(isSynthetic(b)))
      .map((make) => ({ value: make.id, label: make.name }));
  }
  if (step === "model") {
    const makeId = choices.find((choice) => choice.step === "make")?.value;
    return catalog.models
      .filter((model) => model.make_id === makeId)
      .map((model) => ({ value: model.id, label: model.name }));
  }
  const unique = new Map<string, Option>();
  for (const variant of matchingVariants(catalog.variants, choices)) {
    const option = variantSteps[step](variant);
    unique.set(option.value, option);
  }
  const options = [...unique.values()];
  return step === "year"
    ? options.sort((a, b) => Number(b.value) - Number(a.value))
    : options.sort((a, b) => a.label.localeCompare(b.label, "tr", { numeric: true }));
}

/** Next step to ask, or null once the selection identifies a single variant. */
export function nextStep(choices: Choice[], variants: Variant[]): StepKey | null {
  const next = stepOrder[choices.length];
  if (!next) return null;
  if (next === "market" && matchingVariants(variants, choices).length <= 1) return null;
  return next;
}

export function selectedVariant(choices: Choice[], variants: Variant[]): Variant | null {
  if (nextStep(choices, variants) !== null) return null;
  const matches = matchingVariants(variants, choices);
  return matches.length === 1 ? (matches[0] ?? null) : null;
}

export function selectionPayload(choices: Choice[], variants: Variant[]): VehicleCreate {
  const payload: VehicleCreate = {};
  for (const choice of choices) {
    if (choice.step === "make") payload.make_id = choice.value;
    if (choice.step === "model") payload.model_id = choice.value;
  }
  const sample = matchingVariants(variants, choices)[0];
  if (!sample) return payload;
  const chosen = new Set(choices.map((choice) => choice.step));
  const copy = <K extends keyof VehicleCreate & keyof Variant>(field: K) => {
    const value = sample[field];
    if (value !== null) (payload as Record<string, unknown>)[field] = value;
  };
  if (chosen.has("year")) copy("model_year");
  if (chosen.has("body")) {
    copy("generation");
    copy("body_type");
  }
  if (chosen.has("engine")) {
    copy("engine_code");
    copy("engine_displacement");
  }
  if (chosen.has("fuel")) copy("fuel_type");
  if (chosen.has("transmission")) copy("transmission");
  if (chosen.has("market")) copy("market");
  return payload;
}

export function choicesForVariant(
  variant: Variant & { make_id: string; make_name: string; model_name: string },
): Choice[] {
  const steps = stepOrder.filter(isVariantStep);
  return [
    { step: "make", value: variant.make_id, label: variant.make_name },
    { step: "model", value: variant.model_id, label: variant.model_name },
    ...steps.map((step) => ({ step, ...variantSteps[step](variant) })),
  ];
}
