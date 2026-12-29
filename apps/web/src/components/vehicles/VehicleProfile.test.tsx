import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { mockApi, page, vehicleFixture } from "./testApi";
import { VehicleList } from "./VehicleList";
import { VehicleProfile } from "./VehicleProfile";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("VehicleProfile", () => {
  it("maskeli VIN gösterir ve kilometre düşüşü için onay ister", async () => {
    const calls = mockApi(({ method, path, body }) => {
      if (path === "/vehicles/car1" && method === "GET") return vehicleFixture();
      if (path === "/vehicles/car1" && method === "PATCH") {
        if (!body?.confirm_mileage_decrease) {
          return Response.json(
            { code: "mileage_decrease_confirmation_required", message: "Kilometre düşük." },
            { status: 409 },
          );
        }
        return vehicleFixture({ mileage_km: 40000 });
      }
      if (path.endsWith("/mileage-history") || path.endsWith("/maintenance-records")) {
        return page([]);
      }
      return undefined;
    });
    const user = userEvent.setup();
    render(<VehicleProfile vehicleId="car1" />);

    expect(await screen.findByText("••••1234")).toBeInTheDocument();
    expect(await screen.findByText("Henüz bakım kaydı yok.")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Yeni kilometre"), "40000");
    await user.click(screen.getByRole("button", { name: "Güncelle" }));
    expect(await screen.findByRole("dialog", { name: "Kilometre düşürülecek" })).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Onayla ve kaydet" }));

    expect(await screen.findByText("Kilometre güncellendi.")).toBeInTheDocument();
    const patches = calls.filter((call) => call.method === "PATCH");
    expect(patches.map((call) => call.body)).toEqual([
      { mileage_km: 40000 },
      { mileage_km: 40000, confirm_mileage_decrease: true },
    ]);
  });

  it("aracı onaydan sonra siler", async () => {
    const calls = mockApi(({ method, path }) => {
      if (path === "/vehicles/car1" && method === "GET") return vehicleFixture();
      if (path === "/vehicles/car1" && method === "DELETE") {
        return new Response(null, { status: 204 });
      }
      if (path.startsWith("/vehicles/car1/")) return page([]);
      return undefined;
    });
    const user = userEvent.setup();
    render(<VehicleProfile vehicleId="car1" />);
    await user.click(await screen.findByRole("button", { name: "Aracı sil" }));
    expect(calls.some((call) => call.method === "DELETE")).toBe(false);
    await user.click(screen.getByRole("button", { name: "Evet, sil" }));
    expect(calls.filter((call) => call.method === "DELETE")).toHaveLength(1);
  });

  it("bulunamayan araç için hata gösterir", async () => {
    mockApi();
    render(<VehicleProfile vehicleId="yok" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Kaynak bulunamadı.");
  });
});

describe("VehicleList", () => {
  it("boş listeyi gösterir", async () => {
    mockApi(({ path }) => (path === "/vehicles" ? page([]) : undefined));
    render(<VehicleList />);
    expect(await screen.findByText("Henüz aracınız yok")).toBeInTheDocument();
  });

  it("doğrulanmamış aracı işaretler", async () => {
    const pending = vehicleFixture({ variant_id: null, variant: null, variant_status: "pending" });
    mockApi(({ path }) => (path === "/vehicles" ? page([pending]) : undefined));
    render(<VehicleList />);
    expect(await screen.findByText("Doğrulanmadı")).toBeInTheDocument();
  });
});
