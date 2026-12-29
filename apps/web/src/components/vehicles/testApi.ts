import { vi } from "vitest";
import type { Variant, Vehicle } from "@/lib/vehicles";

export const baseVariant: Variant = {
  id: "v1",
  model_id: "m1",
  model_year: 2020,
  generation: "Sentetik Nesil 1",
  body_type: "Sentetik Kasa X",
  engine_code: "SNT-100",
  engine_displacement: 1400,
  fuel_type: "petrol",
  transmission: "manual",
  market: "TR",
  notes: null,
};

export const catalog = {
  makes: [
    { id: "a", name: "Sentetik Marka A", country: null },
    { id: "b", name: "Sentetik Marka B", country: null },
  ],
  models: [
    { id: "m1", make_id: "a", name: "Model 1" },
    { id: "m2", make_id: "b", name: "Model 2" },
  ],
  variants: [
    baseVariant,
    { ...baseVariant, id: "v2", transmission: "automatic" },
    { ...baseVariant, id: "v3", engine_code: "SNT-200", fuel_type: "diesel" },
    { ...baseVariant, id: "v4", model_year: 2021, body_type: "Sentetik Kasa Y" },
    { ...baseVariant, id: "v5", model_id: "m2" },
  ] as Variant[],
};

export function vehicleFixture(overrides: Partial<Vehicle> = {}): Vehicle {
  return {
    id: "car1",
    nickname: null,
    mileage_km: 50000,
    variant_id: "v1",
    variant_status: "verified",
    variant: { ...baseVariant, make_id: "a", make_name: "Sentetik Marka A", model_name: "Model 1" },
    verification: null,
    vin_masked: "••••1234",
    plate_masked: null,
    created_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

export const page = <T>(items: T[]) => ({ items, total: items.length, limit: 500, offset: 0 });

export interface Call {
  method: string;
  path: string;
  query: URLSearchParams;
  body: Record<string, unknown> | undefined;
}

type Handler = (call: Call) => unknown;

export function mockApi(handler: Handler = () => undefined) {
  const calls: Call[] = [];
  const fetchMock = vi.fn(async (input: string, init?: RequestInit) => {
    const url = new URL(input);
    const call: Call = {
      method: init?.method ?? "GET",
      path: url.pathname.replace("/api/v1", ""),
      query: url.searchParams,
      body: typeof init?.body === "string" ? JSON.parse(init.body) : undefined,
    };
    calls.push(call);
    let result = handler(call);
    if (result === undefined) result = defaultHandler(call);
    if (result instanceof Response) return result;
    if (result === undefined) {
      return Response.json({ code: "not_found", message: "Kaynak bulunamadı." }, { status: 404 });
    }
    return Response.json(result);
  });
  vi.stubGlobal("fetch", fetchMock);
  return calls;
}

function defaultHandler({ method, path, query }: Call): unknown {
  if (method !== "GET") return undefined;
  if (path === "/vehicle-catalog/makes") return page(catalog.makes);
  if (path === "/vehicle-catalog/models") {
    return page(catalog.models.filter((model) => model.make_id === query.get("make_id")));
  }
  if (path === "/vehicle-catalog/variants") {
    return page(catalog.variants.filter((variant) => variant.model_id === query.get("model_id")));
  }
  if (path === "/vehicles/vin-decode") return { enabled: false };
  if (path === "/consents/analytics") {
    return {
      purpose: "analytics",
      granted: false,
      granted_at: null,
      policy_version: "analytics-v1",
    };
  }
  return undefined;
}
