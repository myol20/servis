import type {
  Appointment,
  AppointmentPreview,
  BranchDetail,
  BranchSummary,
  SearchResponse,
  ServiceCatalog,
} from "@/lib/services";

export const serviceCatalog: ServiceCatalog = {
  specialties: [
    { code: "engine", label: "Motor" },
    { code: "brakes", label: "Fren" },
  ],
  regions: [{ city: "SENTETİK İl 1", districts: ["SENTETİK İlçe 1", "SENTETİK İlçe 2"] }],
  location_consent: { granted: false, policy_version: "location-v1" },
  max_radius_km: 100,
  default_radius_km: 10,
};

export function branchFixture(overrides: Partial<BranchSummary> = {}): BranchSummary {
  return {
    id: "b1",
    name: "SENTETİK Şube A1",
    company_name: "SENTETİK Servis Şirketi A",
    address: "SENTETİK Adres 1",
    city: "SENTETİK İl 1",
    district: "SENTETİK İlçe 1",
    phone: "0000 000 0001",
    hours: { mon: { open: "08:00", close: "18:00" } },
    specialties: [{ code: "engine", label: "Motor" }],
    service_area_km: 20,
    capacity_per_day: 5,
    is_open_now: true,
    is_synthetic: true,
    coordinates: { lat: 39.009, lon: 35 },
    distance_km: 1,
    ...overrides,
  };
}

const first = branchFixture();
const second = branchFixture({
  id: "b2",
  name: "SENTETİK Şube B1",
  company_name: "SENTETİK Servis Şirketi B",
  coordinates: { lat: 39, lon: 35.035 },
  distance_km: 3,
});

export function searchFixture(mode: SearchResponse["mode"] = "nearby"): SearchResponse {
  const shape = (b: BranchSummary) =>
    mode === "nearby" ? b : { ...b, coordinates: null, distance_km: null };
  return {
    mode,
    organic: [shape(first), shape(second)],
    sponsored: [{ ...shape(second), label: "Sponsorlu" }],
    total: 2,
    limit: 50,
    offset: 0,
  };
}

export const branchDetail: BranchDetail = {
  ...first,
  availability: [{ date: "2099-01-05", open: "08:00", close: "18:00", remaining: 5 }],
};

export const previewFixture: AppointmentPreview = {
  branch_id: "b1",
  branch_name: first.name,
  company_name: first.company_name,
  requested_at: "2099-01-05T05:00:00Z",
  items: [
    { field: "name", label: "Ad soyad", value: "Sentetik Kullanıcı" },
    { field: "symptoms", label: "Belirtiler", value: "Klima çalışmıyor" },
  ],
  policy_version: "appointment-share-v1",
  preview_hash: "abc",
};

export const appointmentFixture: Appointment = {
  id: "a1",
  case_id: "c1",
  branch_id: "b1",
  branch_name: first.name,
  requested_at: previewFixture.requested_at,
  confirmed_at: null,
  status: "requested",
  consent_active: true,
  shared_items: previewFixture.items,
  created_at: "2026-01-01T00:00:00Z",
};
