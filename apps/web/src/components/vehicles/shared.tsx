import Link from "next/link";
import type { ReactNode } from "react";
import { Badge, Button, Card, type BadgeTone } from "@/components/ui";
import { statusLabels, type VariantStatus } from "@/lib/vehicles";

const tones: Record<VariantStatus, BadgeTone> = {
  verified: "success",
  pending: "warning",
  rejected: "danger",
};

export function StatusBadge({ status }: { status: VariantStatus }) {
  return (
    <Badge dot tone={tones[status]}>
      {statusLabels[status]}
    </Badge>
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
      ? "bg-brand-600 text-white hover:bg-brand-700"
      : "border border-surface-border bg-surface-raised text-ink hover:border-surface-control";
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
