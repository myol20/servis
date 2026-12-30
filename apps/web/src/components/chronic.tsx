import { Badge, Icon, type TableColumn, type TableFilter } from "@/components/ui";
import type { ChronicFault } from "@/lib/chronic";

interface WithChronic {
  chronic_fault: ChronicFault | null;
}

export function ChronicBadge() {
  return (
    <Badge tone="warning">
      <Icon name="history" className="size-3.5" />
      Kronik Arıza
    </Badge>
  );
}

/** Badge with the short note of the linked record; it never contains instructions. */
export function ChronicNote({ fault }: { fault: ChronicFault }) {
  return (
    <div className="flex flex-col gap-space-2xs rounded-control border border-warning-border bg-warning-soft p-space-sm">
      <div className="flex flex-wrap items-center gap-space-xs">
        <ChronicBadge />
        {fault.is_synthetic && <Badge>Demo verisi</Badge>}
      </div>
      <p className="font-semibold break-words">Daha önce karşılaşılan: {fault.title}</p>
      <p className="text-caption break-words text-ink-muted">{fault.note}</p>
    </div>
  );
}

export const chronicColumn = <T extends WithChronic>(): TableColumn<T> => ({
  key: "chronic",
  header: "Kronik arıza",
  cell: (row) =>
    row.chronic_fault ? <ChronicBadge /> : <span className="text-ink-muted">Yok</span>,
});

export const chronicFilter = <T extends WithChronic>(): TableFilter<T> => ({
  label: "Kronik arıza",
  options: [
    { value: "yes", label: "Kronik arıza var" },
    { value: "no", label: "Kronik arıza yok" },
  ],
  matches: (row, value) => (row.chronic_fault !== null) === (value === "yes"),
});

/** Short line under the main cell of a table row. */
export function ChronicCaption({ fault }: { fault: ChronicFault | null }) {
  if (!fault) return null;
  return (
    <span className="text-caption break-words text-ink-muted">
      Daha önce karşılaşılan: {fault.title}
      {fault.is_synthetic && " (demo verisi)"}
    </span>
  );
}
