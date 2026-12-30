"use client";

import { VehicleShell } from "@/components/vehicles/VehicleShell";
import { ServiceSearch } from "./ServiceSearch";

export function ServicesPage({ caseId }: { caseId?: string }) {
  return (
    <VehicleShell
      title="Servis bul"
      description="Yalnızca doğrulanmış ve aktif servisler listelenir."
    >
      {() => <ServiceSearch caseId={caseId} />}
    </VehicleShell>
  );
}
