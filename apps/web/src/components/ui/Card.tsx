import { useId, type HTMLAttributes, type ReactNode } from "react";
import { cn, type StateProps } from "./state";
import { StateContent } from "./StateContent";

export interface CardProps extends Omit<HTMLAttributes<HTMLElement>, "title">, StateProps {
  title?: ReactNode;
  footer?: ReactNode;
}

export function Card({
  title,
  footer,
  state = "idle",
  stateMessage,
  className,
  children,
  ...rest
}: CardProps) {
  const titleId = useId();
  return (
    <section
      aria-labelledby={title ? titleId : undefined}
      aria-busy={state === "loading" || undefined}
      data-state={state}
      className={cn(
        "flex min-w-0 flex-col gap-space-sm rounded-card border bg-surface p-space-md sm:p-space-lg",
        state === "error"
          ? "border-danger-border"
          : state === "success"
            ? "border-success-border"
            : "border-surface-border",
        className,
      )}
      {...rest}
    >
      {title && (
        <h2 id={titleId} className="text-title">
          {title}
        </h2>
      )}
      <StateContent state={state} stateMessage={stateMessage}>
        {children}
      </StateContent>
      {footer && <div className="mt-auto pt-space-xs">{footer}</div>}
    </section>
  );
}
