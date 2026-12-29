import Link from "next/link";
import type { ReactNode } from "react";
import { Button, Card } from "@/components/ui";
import { statusLabels, type VariantStatus } from "@/lib/vehicles";

const tones: Record<VariantStatus, string> = {
  verified: "border-success-border bg-success-soft text-success",
  pending: "border-warning-border bg-warning-soft text-warning",
  rejected: "border-danger-border bg-danger-soft text-danger",
};

export function StatusBadge({ status }: { status: VariantStatus }) {
  return (
    <span
      className={`inline-flex w-fit items-center rounded-full border px-space-sm py-space-2xs text-caption font-semibold ${tones[status]}`}
    >
      {statusLabels[status]}
    </span>
  );
}

export function LinkButton({
  href,
  children,
  variant = "primary",
}: {
  href: string;
  children: ReactNode;
  variant?: "primary" | "secondary";
}) {
  const style =
    variant === "primary"
      ? "bg-brand-700 text-white hover:bg-brand-800"
      : "border border-surface-border bg-surface text-ink hover:bg-surface-muted";
  return (
    <Link
      href={href}
      className={`inline-flex min-h-11 w-fit items-center justify-center rounded-control px-space-md py-space-xs font-medium ${style}`}
    >
      {children}
    </Link>
  );
}

export function ErrorCard({ message, onRetry }: { message: string | null; onRetry: () => void }) {
  return (
    <Card
      state="error"
      stateMessage={message ?? undefined}
      footer={
        <Button variant="secondary" onClick={onRetry}>
          Tekrar dene
        </Button>
      }
    />
  );
}
