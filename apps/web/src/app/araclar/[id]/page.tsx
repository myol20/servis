import { VehicleDetailPage } from "@/components/vehicles/pages";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <VehicleDetailPage vehicleId={id} />;
}
