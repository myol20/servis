import { apiRequest, fetchAll, type Page } from "./api";
import type { ChronicFault } from "./chronic";

export interface User {
  id: string;
  name: string;
  email: string;
  roles: string[];
  mfa_pending?: boolean;
}

export interface Make {
  id: string;
  name: string;
  country: string | null;
}

export interface Model {
  id: string;
  make_id: string;
  name: string;
}

export interface Variant {
  id: string;
  model_id: string;
  model_year: number;
  generation: string | null;
  body_type: string | null;
  engine_code: string | null;
  engine_displacement: number | null;
  fuel_type: string | null;
  transmission: string | null;
  market: string | null;
  notes: string | null;
}

export interface VariantSummary extends Variant {
  make_id: string;
  make_name: string;
  model_name: string;
}

export type VariantStatus = "verified" | "pending" | "rejected";
export type VerificationReason = "unknown" | "not_listed" | "unsure";
export type RequestStatus = "pending" | "approved" | "rejected" | "cancelled";

export type Selection = Partial<{
  make_id: string;
  make_name: string;
  model_id: string;
  model_name: string;
  model_year: number;
  generation: string;
  body_type: string;
  engine_code: string;
  engine_displacement: number;
  fuel_type: string;
  transmission: string;
  market: string;
}>;

export interface Vehicle {
  id: string;
  nickname: string | null;
  mileage_km: number | null;
  variant_id: string | null;
  variant_status: VariantStatus;
  variant: VariantSummary | null;
  verification: {
    id: string;
    status: RequestStatus;
    reason: VerificationReason;
    selection: Selection;
    details: string | null;
    review_note: string | null;
  } | null;
  vin_masked: string | null;
  plate_masked: string | null;
  created_at: string;
}

export type VehicleCreate = Omit<Selection, "make_name" | "model_name"> & {
  variant_id?: string;
  verification_reason?: VerificationReason;
  verification_details?: string;
  nickname?: string;
  mileage_km?: number;
  vin?: string;
  plate?: string;
};

export interface VehicleUpdate {
  nickname?: string | null;
  mileage_km?: number;
  confirm_mileage_decrease?: boolean;
  vin?: string | null;
  plate?: string | null;
  make_id?: string;
  model_id?: string;
  verification_reason?: VerificationReason;
  verification_details?: string;
}

export interface MileageEntry {
  id: string;
  mileage_km: number;
  previous_mileage_km: number | null;
  decrease_confirmed: boolean;
  created_at: string;
}

export const maintenanceTypes = {
  periodic: "Periyodik bakım",
  oil_change: "Yağ değişimi",
  brakes: "Fren",
  tires: "Lastik",
  battery: "Akü",
  inspection: "Muayene",
  repair: "Onarım",
  other: "Diğer",
} as const;

export type MaintenanceType = keyof typeof maintenanceTypes;

export interface MaintenanceInput {
  performed_on: string;
  mileage_km: number | null;
  maintenance_type: MaintenanceType;
  notes: string | null;
}

export interface MaintenanceRecord extends MaintenanceInput {
  id: string;
  vehicle_id: string;
  chronic_fault: ChronicFault | null;
}

export interface VinDecodeResult {
  enabled: boolean;
  suggestion: Record<string, string | number | null> | null;
  candidates: VariantSummary[];
}

export interface ImportReport {
  dry_run: boolean;
  total_rows: number;
  valid_rows: number;
  created_rows: number;
  failed_rows: number;
  errors: { row: number; field: string | null; code: string; message: string }[];
}

export interface VariantRequest {
  id: string;
  vehicle_id: string;
  reason: VerificationReason;
  selection: Selection;
  details: string | null;
  status: RequestStatus;
  variant_id: string | null;
  review_note: string | null;
  created_at: string;
}

export interface CatalogEntry {
  make: string;
  model: string;
  model_year: number;
  generation: string | null;
  body_type: string;
  engine_code: string | null;
  engine_displacement: number | null;
  fuel_type: string;
  transmission: string;
  market: string;
}

export type ReviewAction =
  | { action: "approve"; variant_id: string; review_note?: string }
  | { action: "reject"; review_note: string }
  | { action: "create_variant"; new_variant: CatalogEntry; review_note?: string };

export const fuelLabels: Record<string, string> = {
  petrol: "Benzin",
  diesel: "Dizel",
  lpg: "LPG",
  cng: "CNG",
  hybrid: "Hibrit",
  electric: "Elektrik",
};

export const transmissionLabels: Record<string, string> = {
  manual: "Manuel",
  automatic: "Otomatik",
  cvt: "CVT",
  dct: "Çift kavramalı (DCT)",
};

export const reasonLabels: Record<VerificationReason, string> = {
  unknown: "Bilmiyorum",
  not_listed: "Listede yok",
  unsure: "Emin değilim",
};

export const statusLabels: Record<VariantStatus, string> = {
  verified: "Doğrulandı",
  pending: "Doğrulanmadı",
  rejected: "Doğrulanamadı",
};

export const fuelLabel = (value: string | null | undefined) =>
  value ? (fuelLabels[value] ?? value) : "Belirtilmemiş";

export const transmissionLabel = (value: string | null | undefined) =>
  value ? (transmissionLabels[value] ?? value) : "Belirtilmemiş";

export function engineLabel(code?: string | null, displacement?: number | null): string {
  if (!code && displacement) return `${(displacement / 1000).toFixed(1)} L · ${displacement} cm³`;
  const parts = [code, displacement ? `${displacement} cm³` : null].filter(Boolean);
  return parts.length ? parts.join(" · ") : "Belirtilmemiş";
}

export function bodyLabel(generation?: string | null, body?: string | null): string {
  const parts = [generation, body].filter(Boolean);
  return parts.length ? parts.join(" · ") : "Belirtilmemiş";
}

export function variantLabel(variant: Variant): string {
  return [
    variant.model_year,
    bodyLabel(variant.generation, variant.body_type),
    engineLabel(variant.engine_code, variant.engine_displacement),
    fuelLabel(variant.fuel_type),
    transmissionLabel(variant.transmission),
    variant.market,
  ]
    .filter(Boolean)
    .join(" / ");
}

export function selectionLabel(selection: Selection): string {
  const parts = [
    selection.make_name,
    selection.model_name,
    selection.model_year,
    selection.generation,
    selection.body_type,
    selection.engine_code,
    selection.engine_displacement ? `${selection.engine_displacement} cm³` : null,
    selection.fuel_type ? fuelLabel(selection.fuel_type) : null,
    selection.transmission ? transmissionLabel(selection.transmission) : null,
    selection.market,
  ].filter(Boolean);
  return parts.length ? parts.join(" / ") : "Katalog bilgisi seçilmedi";
}

export function vehicleTitle(vehicle: Vehicle): string {
  if (vehicle.nickname) return vehicle.nickname;
  if (vehicle.variant) return `${vehicle.variant.make_name} ${vehicle.variant.model_name}`;
  const selection = vehicle.verification?.selection ?? {};
  const name = [selection.make_name, selection.model_name].filter(Boolean).join(" ");
  return name || "Tanımlanmamış araç";
}

export const formatKm = (value: number | null) =>
  value === null ? "Girilmedi" : `${value.toLocaleString("tr-TR")} km`;

export function parseKm(value: string): number | null | undefined {
  const trimmed = value.trim();
  if (!trimmed) return null;
  // Accepts "125000" as well as grouped input such as "125.000" and "125 000".
  if (!/^(\d+|\d{1,3}([.\s]\d{3})+)$/.test(trimmed)) return undefined;
  const km = Number(trimmed.replace(/[.\s]/g, ""));
  return km <= 5_000_000 ? km : undefined;
}

export const OLDEST_MODEL_YEAR = 1950;

export function parseModelYear(value: string): number | null | undefined {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const year = /^\d{4}$/.test(trimmed) ? Number(trimmed) : 0;
  return year >= OLDEST_MODEL_YEAR && year <= new Date().getFullYear() ? year : undefined;
}

export const modelYearError = () =>
  `${OLDEST_MODEL_YEAR} ile ${new Date().getFullYear()} arasında bir yıl girin.`;

/** Under 1.000 km per year of age is unusual enough to ask the owner to confirm. */
export function isLowMileage(km: number, modelYear: number): boolean {
  const age = new Date().getFullYear() - modelYear;
  return age >= 2 && km < age * 1000;
}

export const isValidVin = (value: string) =>
  /^[A-HJ-NPR-Z0-9]{17}$/.test(value.replace(/[\s-]/g, "").toUpperCase());

export const isValidPlate = (value: string) =>
  /^[A-Z0-9]{5,12}$/.test(value.replace(/[\s-]/g, "").toUpperCase());

const q = encodeURIComponent;

export const vehicleApi = {
  me: (signal?: AbortSignal) => apiRequest<User>("/auth/me", { signal }),
  login: (email: string, password: string) =>
    apiRequest<User>("/auth/login", { method: "POST", body: { email, password } }),
  logout: () => apiRequest<void>("/auth/logout", { method: "POST" }),

  makes: (signal?: AbortSignal) => fetchAll<Make>("/vehicle-catalog/makes", signal),
  models: (makeId: string, signal?: AbortSignal) =>
    fetchAll<Model>(`/vehicle-catalog/models?make_id=${q(makeId)}`, signal),
  variants: (modelId: string, year?: number, signal?: AbortSignal) =>
    fetchAll<Variant>(
      `/vehicle-catalog/variants?model_id=${q(modelId)}${year ? `&year=${year}` : ""}`,
      signal,
    ),

  list: (signal?: AbortSignal) => fetchAll<Vehicle>("/vehicles", signal),
  get: (id: string, signal?: AbortSignal) => apiRequest<Vehicle>(`/vehicles/${q(id)}`, { signal }),
  create: (body: VehicleCreate) => apiRequest<Vehicle>("/vehicles", { method: "POST", body }),
  update: (id: string, body: VehicleUpdate) =>
    apiRequest<Vehicle>(`/vehicles/${q(id)}`, { method: "PATCH", body }),
  remove: (id: string) => apiRequest<void>(`/vehicles/${q(id)}`, { method: "DELETE" }),

  mileageHistory: (id: string, signal?: AbortSignal) =>
    apiRequest<Page<MileageEntry>>(`/vehicles/${q(id)}/mileage-history?limit=50`, { signal }),
  maintenance: (id: string, signal?: AbortSignal) =>
    fetchAll<MaintenanceRecord>(`/vehicles/${q(id)}/maintenance-records`, signal),
  addMaintenance: (id: string, body: MaintenanceInput) =>
    apiRequest<MaintenanceRecord>(`/vehicles/${q(id)}/maintenance-records`, {
      method: "POST",
      body,
    }),
  removeMaintenance: (id: string, recordId: string) =>
    apiRequest<void>(`/vehicles/${q(id)}/maintenance-records/${q(recordId)}`, {
      method: "DELETE",
    }),

  vinStatus: (signal?: AbortSignal) =>
    apiRequest<{ enabled: boolean }>("/vehicles/vin-decode", { signal }),
  decodeVin: (vin: string) =>
    apiRequest<VinDecodeResult>("/vehicles/vin-decode", { method: "POST", body: { vin } }),

  importCatalog: (format: "csv" | "json", content: string, dryRun: boolean) =>
    apiRequest<ImportReport>("/admin/vehicle-catalog/import", {
      method: "POST",
      body: { format, content, dry_run: dryRun },
    }),
  variantRequests: (status: RequestStatus, signal?: AbortSignal) =>
    fetchAll<VariantRequest>(`/admin/variant-requests?status=${status}`, signal),
  reviewRequest: (id: string, body: ReviewAction) =>
    apiRequest<VariantRequest>(`/admin/variant-requests/${q(id)}`, { method: "PATCH", body }),
};
