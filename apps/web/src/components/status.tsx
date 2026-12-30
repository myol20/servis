import { Badge, type BadgeTone } from "@/components/ui";
import type { CaseStatus } from "@/lib/cases";
import {
  assignmentLabels,
  verificationLabels,
  type AssignmentStatus,
  type VerificationStatus,
} from "@/lib/mechanic";
import { appointmentStatusLabels, type Appointment } from "@/lib/services";

const verificationTones: Record<VerificationStatus, BadgeTone> = {
  verified: "success",
  pending: "warning",
  suspended: "danger",
};

const appointmentTones: Record<Appointment["status"], BadgeTone> = {
  requested: "warning",
  confirmed: "success",
  rejected: "danger",
  cancelled: "neutral",
};

const assignmentTones: Record<AssignmentStatus, BadgeTone> = {
  offered: "warning",
  accepted: "info",
  in_progress: "info",
  completed: "success",
  declined: "danger",
  cancelled: "neutral",
};

export const caseStatusLabels: Record<CaseStatus, string> = { open: "Açık", closed: "Kapalı" };

export function VerificationBadge({ status }: { status: VerificationStatus }) {
  return (
    <Badge dot tone={verificationTones[status]}>
      {verificationLabels[status]}
    </Badge>
  );
}

export function AppointmentBadge({ status }: { status: Appointment["status"] }) {
  return (
    <Badge dot tone={appointmentTones[status]}>
      {appointmentStatusLabels[status]}
    </Badge>
  );
}

export function AssignmentBadge({ status }: { status: AssignmentStatus }) {
  return (
    <Badge dot tone={assignmentTones[status]}>
      {assignmentLabels[status]}
    </Badge>
  );
}

export function CaseStatusBadge({ status }: { status: CaseStatus }) {
  return <Badge tone={status === "open" ? "info" : "neutral"}>{caseStatusLabels[status]}</Badge>;
}
