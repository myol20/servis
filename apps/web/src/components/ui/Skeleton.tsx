const widths = ["w-3/4", "w-1/2", "w-2/3", "w-5/6"];

/** Decorative placeholder; pair it with a status text for screen readers. */
export function Skeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div
      aria-hidden="true"
      className="flex animate-pulse flex-col gap-space-sm motion-reduce:animate-none"
    >
      {Array.from({ length: rows }, (_, index) => (
        <div
          key={index}
          className={`h-4 rounded bg-surface-raised ${widths[index % widths.length]}`}
        />
      ))}
    </div>
  );
}
