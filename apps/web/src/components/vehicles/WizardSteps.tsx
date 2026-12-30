import { cn } from "@/components/ui";

/** Progress of the vehicle wizard; titles are visible from ``md`` and always read aloud. */
export function WizardSteps({
  titles,
  doneCount,
  current,
}: {
  titles: string[];
  doneCount: number;
  current: number;
}) {
  return (
    <div className="flex flex-col gap-space-xs">
      <p className="text-caption text-ink-muted">
        Adım {current + 1} / {titles.length}
      </p>
      <ol aria-label="Kayıt adımları" className="flex gap-space-2xs">
        {titles.map((title, index) => {
          const active = index === current;
          const done = !active && index < doneCount;
          return (
            <li
              key={title}
              aria-current={active ? "step" : undefined}
              className="relative flex min-w-0 flex-1 flex-col gap-space-2xs"
            >
              <span
                aria-hidden="true"
                className={cn(
                  "h-1.5 rounded-full",
                  done ? "bg-success" : active ? "bg-brand-400" : "bg-surface-raised",
                )}
              />
              <span
                className={cn(
                  "sr-only text-caption md:not-sr-only md:truncate",
                  active ? "font-semibold text-ink" : done ? "text-success" : "text-ink-muted",
                )}
              >
                {title}
                {done && <span className="sr-only"> (tamamlandı)</span>}
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
