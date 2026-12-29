"use client";

import { VehicleShell } from "@/components/vehicles/VehicleShell";
import { CaseDetail } from "./CaseDetail";
import { CaseForm } from "./CaseForm";
import { CaseList } from "./CaseList";

export function CasesPage() {
  return <VehicleShell title="Vakalarım">{() => <CaseList />}</VehicleShell>;
}

export function NewCasePage({ vehicleId }: { vehicleId?: string }) {
  return (
    <VehicleShell title="Arıza bildir">{() => <CaseForm vehicleId={vehicleId} />}</VehicleShell>
  );
}

export function CaseDetailPage({ caseId }: { caseId: string }) {
  return (
    <VehicleShell title="Vaka ayrıntıları">{() => <CaseDetail caseId={caseId} />}</VehicleShell>
  );
}
