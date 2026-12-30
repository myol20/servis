import { apiRequest, fetchAll } from "./api";

export interface Option {
  code: string;
  label: string;
}

export interface Coordinates {
  lat: number;
  lon: number;
}

export interface LocationConsent {
  granted: boolean;
  policy_version: string;
}

export interface ServiceCatalog {
  specialties: Option[];
  regions: { city: string; districts: string[] }[];
  location_consent: LocationConsent;
  max_radius_km: number;
  default_radius_km: number;
}

export interface BranchSummary {
  id: string;
  name: string;
  company_name: string;
  address: string | null;
  city: string;
  district: string;
  phone: string | null;
  hours: Record<string, { open: string; close: string }> | null;
  specialties: Option[];
  service_area_km: number | null;
  capacity_per_day: number | null;
  is_open_now: boolean | null;
  is_synthetic: boolean;
  coordinates: Coordinates | null;
  distance_km: number | null;
}

export interface SponsoredBranch extends BranchSummary {
  label: string;
}

export interface SearchResponse {
  mode: "nearby" | "region";
  organic: BranchSummary[];
  sponsored: SponsoredBranch[];
  total: number;
  limit: number;
  offset: number;
}

export interface MapBranch extends BranchSummary {
  sponsored_label: string | null;
}

export interface ServiceMapData {
  items: MapBranch[];
  total: number;
}

export interface DayAvailability {
  date: string;
  open: string | null;
  close: string | null;
  remaining: number;
}

export interface BranchDetail extends BranchSummary {
  availability: DayAvailability[];
}

export const shareFieldLabels = {
  vehicle: "Araç bilgisi",
  symptoms: "Belirtiler",
  description: "Açıklama",
  phone: "Telefon numaram",
} as const;
export type ShareField = keyof typeof shareFieldLabels;

export interface AppointmentDraft {
  case_id: string;
  branch_id: string;
  requested_at: string;
  share_fields: ShareField[];
}

export interface SharedItem {
  field: string;
  label: string;
  value: string;
}

export interface AppointmentPreview {
  branch_id: string;
  branch_name: string;
  company_name: string;
  requested_at: string;
  items: SharedItem[];
  policy_version: string;
  preview_hash: string;
}

export const appointmentStatusLabels = {
  requested: "Onay bekliyor",
  confirmed: "Onaylandı",
  rejected: "Reddedildi",
  cancelled: "İptal edildi",
} as const;

export interface Appointment {
  id: string;
  case_id: string;
  branch_id: string;
  branch_name: string;
  requested_at: string;
  confirmed_at: string | null;
  status: keyof typeof appointmentStatusLabels;
  consent_active: boolean;
  shared_items: SharedItem[];
  created_at: string;
}

export const weekdayLabels: Record<string, string> = {
  mon: "Pzt",
  tue: "Sal",
  wed: "Çar",
  thu: "Per",
  fri: "Cum",
  sat: "Cmt",
  sun: "Paz",
};

export const formatDistance = (km: number) =>
  `${km.toLocaleString("tr-TR", { maximumFractionDigits: 1 })} km`;

/** Service opening hours are expressed in Türkiye time (UTC+3). */
export const serviceDateTime = (day: string, time: string) => `${day}T${time}:00+03:00`;

function query(values: Record<string, string | number | undefined>) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) {
    if (value !== undefined && value !== "") params.set(key, String(value));
  }
  return params.toString();
}

const q = encodeURIComponent;

export const serviceApi = {
  catalog: (signal?: AbortSignal) => apiRequest<ServiceCatalog>("/services/catalog", { signal }),
  grantLocation: (policy_version: string) =>
    apiRequest<LocationConsent>("/services/location-consent", {
      method: "POST",
      body: { granted: true, policy_version },
    }),
  withdrawLocation: () => apiRequest<void>("/services/location-consent", { method: "DELETE" }),
  nearby: (origin: Coordinates, radius_km: number, specialty: string, signal?: AbortSignal) =>
    apiRequest<SearchResponse>(
      `/services/nearby?${query({ lat: origin.lat, lon: origin.lon, radius_km, specialty, limit: 50 })}`,
      { signal },
    ),
  byRegion: (city: string, district: string, specialty: string, signal?: AbortSignal) =>
    apiRequest<SearchResponse>(
      `/services/search?${query({ city, district, specialty, limit: 50 })}`,
      { signal },
    ),
  /** Branch positions only; the user's location is never part of this request. */
  map: (signal?: AbortSignal) => apiRequest<ServiceMapData>("/services/map", { signal }),
  detail: (id: string, signal?: AbortSignal) =>
    apiRequest<BranchDetail>(`/services/${q(id)}`, { signal }),
  preview: (body: AppointmentDraft) =>
    apiRequest<AppointmentPreview>("/appointments/preview", { method: "POST", body }),
  book: (draft: AppointmentDraft, preview: AppointmentPreview) =>
    apiRequest<Appointment>("/appointments", {
      method: "POST",
      body: {
        ...draft,
        consent_granted: true,
        policy_version: preview.policy_version,
        preview_hash: preview.preview_hash,
      },
    }),
  appointments: (signal?: AbortSignal) => fetchAll<Appointment>("/appointments", signal),
  cancel: (id: string) =>
    apiRequest<Appointment>(`/appointments/${q(id)}/cancel`, { method: "POST" }),
};

export function currentPosition(): Promise<Coordinates> {
  return new Promise((resolve, reject) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      reject(new Error("unsupported"));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) =>
        resolve({
          lat: Number(coords.latitude.toFixed(5)),
          lon: Number(coords.longitude.toFixed(5)),
        }),
      reject,
      { enableHighAccuracy: false, timeout: 10_000, maximumAge: 60_000 },
    );
  });
}
