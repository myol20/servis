"use client";

import { CatalogAdmin } from "./CatalogAdmin";
import { VehicleList } from "./VehicleList";
import { VehicleProfile } from "./VehicleProfile";
import { VehicleShell } from "./VehicleShell";
import { VehicleWizard } from "./VehicleWizard";

export function VehiclesPage() {
  return (
    <VehicleShell
      title="Araçlarım"
      description="Kayıtlı araçlarınız, doğrulama durumları ve kilometreleri."
    >
      {() => <VehicleList />}
    </VehicleShell>
  );
}

export function NewVehiclePage() {
  return (
    <VehicleShell title="Araç ekle" narrow>
      {() => <VehicleWizard />}
    </VehicleShell>
  );
}

export function VehicleDetailPage({ vehicleId }: { vehicleId: string }) {
  return (
    <VehicleShell title="Araç profili">
      {() => <VehicleProfile vehicleId={vehicleId} />}
    </VehicleShell>
  );
}

export function CatalogAdminPage() {
  return (
    <VehicleShell title="Katalog yönetimi" requireAdmin>
      {() => <CatalogAdmin />}
    </VehicleShell>
  );
}
