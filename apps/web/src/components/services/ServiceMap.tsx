import { Card } from "@/components/ui";
import { formatDistance, type BranchSummary, type Coordinates } from "@/lib/services";

interface Props {
  origin: Coordinates;
  radiusKm: number;
  branches: BranchSummary[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

/** Schematic map drawn locally; no external map provider is contacted (ADR-005). */
export function ServiceMap({ origin, radiusKm, branches, selectedId, onSelect }: Props) {
  const lonScale = Math.cos((origin.lat * Math.PI) / 180);
  const markers = branches.flatMap((branch, index) => {
    if (!branch.coordinates) return [];
    const dx = (branch.coordinates.lon - origin.lon) * 111.32 * lonScale;
    const dy = (branch.coordinates.lat - origin.lat) * 110.57;
    const clamp = (value: number) => Math.min(96, Math.max(4, value));
    return [
      {
        branch,
        rank: index + 1,
        left: clamp(50 + (dx / radiusKm) * 45),
        top: clamp(50 - (dy / radiusKm) * 45),
      },
    ];
  });

  return (
    <Card title="Harita görünümü">
      <div
        role="group"
        aria-label={`${radiusKm} km yarıçapındaki servislerin şematik haritası`}
        className="relative mx-auto aspect-square w-full max-w-md overflow-hidden rounded-card border border-surface-border bg-surface-muted"
      >
        <svg aria-hidden="true" viewBox="0 0 100 100" className="absolute inset-0 size-full">
          {[15, 30, 45].map((r) => (
            <circle
              key={r}
              cx="50"
              cy="50"
              r={r}
              fill="none"
              stroke="currentColor"
              strokeWidth="0.3"
              strokeDasharray="1.5 1.5"
              className="text-ink-muted"
            />
          ))}
          <path
            d="M50 5V95M5 50H95"
            stroke="currentColor"
            strokeWidth="0.2"
            className="text-ink-muted"
          />
          <text x="50" y="4" textAnchor="middle" fontSize="3.5" fill="currentColor">
            K
          </text>
          <circle cx="50" cy="50" r="2" className="fill-brand-400" />
        </svg>
        {markers.map(({ branch, rank, left, top }) => {
          const selected = branch.id === selectedId;
          return (
            <button
              key={branch.id}
              type="button"
              aria-pressed={selected}
              aria-label={`${rank}. ${branch.name}${branch.distance_km === null ? "" : `, ${formatDistance(branch.distance_km)}`}`}
              onClick={() => onSelect(branch.id)}
              style={{ left: `${left}%`, top: `${top}%` }}
              className={`absolute flex size-8 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-2 border-surface text-caption font-semibold shadow ${
                selected ? "z-10 bg-ink text-surface-base" : "bg-brand-600 text-white"
              }`}
            >
              {rank}
            </button>
          );
        })}
      </div>
      <p className="text-caption text-ink-muted">
        Ortadaki nokta konumunuzdur; dış çember {radiusKm} km sınırını gösterir. Numaralar listedeki
        sırayla aynıdır. Bu şematik görünüm dış bir harita servisine veri göndermez.
      </p>
    </Card>
  );
}
