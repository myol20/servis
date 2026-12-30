"use client";

import type { ReactNode } from "react";
import { Alert } from "@/components/ui";
import { VehicleShell } from "@/components/vehicles/VehicleShell";
import { AssignmentManager } from "./AssignmentManager";
import { MechanicCaseDetail } from "./MechanicCaseDetail";
import { MechanicPanel } from "./MechanicPanel";
import { MechanicReview } from "./MechanicReview";
import { OwnerHandover } from "./OwnerHandover";

function RoleShell({
  title,
  role,
  children,
}: {
  title: string;
  role: string;
  children: ReactNode;
}) {
  return (
    <VehicleShell title={title}>
      {(user) =>
        user.roles.includes(role) ? (
          children
        ) : (
          <Alert title="Yetkiniz yok" tone="error">
            Bu sayfayı görüntüleme yetkiniz bulunmuyor.
          </Alert>
        )
      }
    </VehicleShell>
  );
}

export function MechanicPage() {
  return (
    <RoleShell title="Usta paneli" role="mechanic">
      <MechanicPanel />
    </RoleShell>
  );
}

export function MechanicCasePage({ caseId }: { caseId: string }) {
  return (
    <RoleShell title="Atanan vaka" role="mechanic">
      <MechanicCaseDetail caseId={caseId} />
    </RoleShell>
  );
}

export function OwnerHandoverPage({ caseId }: { caseId: string }) {
  return (
    <VehicleShell title="Usta desteği" narrow>
      {() => <OwnerHandover caseId={caseId} />}
    </VehicleShell>
  );
}

export function ManagerPage() {
  return (
    <RoleShell title="Servis yönetimi" role="service_manager">
      <AssignmentManager />
    </RoleShell>
  );
}

export function MechanicReviewPage() {
  return (
    <VehicleShell title="Usta doğrulama" requireAdmin>
      {() => <MechanicReview />}
    </VehicleShell>
  );
}
