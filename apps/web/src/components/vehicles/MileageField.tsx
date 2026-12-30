"use client";

import { Input } from "@/components/ui";
import { formatKm } from "@/lib/vehicles";

const presets = [10_000, 50_000, 100_000, 150_000, 200_000];
const increments = [1_000, 5_000, 10_000];

const grouped = (value: number) => value.toLocaleString("tr-TR");

/** Free numeric input with shortcuts; with a known mileage they count up from it. */
export function MileageField({
  label,
  value,
  onChange,
  current = null,
  error,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  current?: number | null;
  error?: string;
}) {
  const options =
    current === null
      ? presets.map((km) => ({ km, text: grouped(km), name: `${formatKm(km)} seç` }))
      : increments.map((step) => ({
          km: current + step,
          text: `+${grouped(step)}`,
          name: `${grouped(step)} km ekle: ${formatKm(current + step)}`,
        }));

  return (
    <div className="flex flex-col gap-space-xs">
      <Input
        label={label}
        hint="Rakamla yazın veya hızlı seçin."
        inputMode="numeric"
        autoComplete="off"
        value={value}
        state={error ? "error" : "idle"}
        stateMessage={error}
        onChange={(event) => onChange(event.target.value)}
      />
      <div role="group" aria-label="Hızlı kilometre seçenekleri" className="flex flex-wrap gap-2">
        {options.map((option) => (
          <button
            key={option.km}
            type="button"
            aria-label={option.name}
            onClick={() => onChange(grouped(option.km))}
            className="min-h-10 rounded-full border border-surface-border bg-surface-muted px-space-sm text-caption tabular-nums hover:border-brand-400 hover:bg-brand-500/15"
          >
            {option.text}
          </button>
        ))}
      </div>
    </div>
  );
}
