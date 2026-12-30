"use client";

import { useEffect, useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import type { StateProps } from "./state";
import { StateContent } from "./StateContent";

export interface ModalProps extends StateProps {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children?: ReactNode;
  footer?: ReactNode;
}

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  state = "idle",
  stateMessage,
}: ModalProps) {
  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement as HTMLElement | null;
    const dialog = dialogRef.current;
    const first = dialog?.querySelector<HTMLElement>(FOCUSABLE);
    (first ?? dialog)?.focus();
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = overflow;
      previous?.focus();
    };
  }, [open]);

  if (!open) return null;

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape") {
      event.stopPropagation();
      onClose();
      return;
    }
    if (event.key !== "Tab" || !dialogRef.current) return;
    const items = Array.from(dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE));
    const first = items[0];
    const last = items[items.length - 1];
    if (!first || !last) {
      event.preventDefault();
      return;
    }
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-space-md">
      <div aria-hidden="true" className="absolute inset-0 bg-black/70" onClick={onClose} />
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descId : undefined}
        aria-busy={state === "loading" || undefined}
        data-state={state}
        tabIndex={-1}
        onKeyDown={handleKeyDown}
        className="relative flex max-h-full w-full max-w-lg flex-col gap-space-md overflow-y-auto rounded-card border border-surface-border bg-surface p-space-md shadow-xl sm:p-space-lg"
      >
        <div className="flex items-start justify-between gap-space-md">
          <h2 id={titleId} className="text-title">
            {title}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Pencereyi kapat"
            className="min-h-10 min-w-10 rounded-control text-xl text-ink-muted hover:bg-surface-raised hover:text-ink"
          >
            <span aria-hidden="true">×</span>
          </button>
        </div>
        {description && (
          <p id={descId} className="text-ink-muted">
            {description}
          </p>
        )}
        <StateContent state={state} stateMessage={stateMessage}>
          {children}
        </StateContent>
        {footer && <div className="flex flex-wrap justify-end gap-space-sm">{footer}</div>}
      </div>
    </div>
  );
}
