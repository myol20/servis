import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { caseFixture } from "@/components/cases/testCases";
import { mockApi, page, type Call } from "@/components/vehicles/testApi";
import type { Appointment } from "@/lib/services";
import { ServiceSearch } from "./ServiceSearch";
import {
  appointmentFixture,
  branchDetail,
  mapFixture,
  previewFixture,
  searchFixture,
  serviceCatalog,
} from "./testServices";

afterEach(() => {
  vi.unstubAllGlobals();
  Reflect.deleteProperty(navigator, "geolocation");
});

function geolocation(ok = true) {
  const getCurrentPosition = vi.fn((success: PositionCallback, failure: PositionErrorCallback) => {
    if (ok) {
      success({ coords: { latitude: 39, longitude: 35 } } as GeolocationPosition);
    } else {
      failure({ code: 1 } as GeolocationPositionError);
    }
  });
  Object.defineProperty(navigator, "geolocation", {
    value: { getCurrentPosition },
    configurable: true,
  });
  return getCurrentPosition;
}

function api(handler: (call: Call) => unknown = () => undefined) {
  let appointments: Appointment[] = [];
  return mockApi((call) => {
    const result = handler(call);
    if (result !== undefined) return result;
    const { method, path } = call;
    if (path === "/services/catalog") return serviceCatalog;
    if (path === "/services/location-consent" && method === "POST") {
      return { granted: true, policy_version: "location-v1" };
    }
    if (path === "/services/location-consent" && method === "DELETE") {
      return new Response(null, { status: 204 });
    }
    if (path === "/services/map") return mapFixture;
    if (path === "/services/nearby") return searchFixture("nearby");
    if (path === "/services/search") return searchFixture("region");
    if (path === "/services/b1") return branchDetail;
    if (path === "/diagnostic-cases") return page([caseFixture()]);
    if (path === "/appointments/preview") return previewFixture;
    if (path === "/appointments" && method === "POST") {
      appointments = [appointmentFixture];
      return appointmentFixture;
    }
    if (path === "/appointments") return page(appointments);
    if (path === "/appointments/a1/cancel") {
      appointments = [{ ...appointmentFixture, status: "cancelled", consent_active: false }];
      return appointments[0];
    }
    return undefined;
  });
}

async function openSearch(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole("button", { name: "Yakınımda veya il/ilçe ile ara" }));
}

const serverError = () =>
  Response.json({ code: "internal_error", message: "Sunucu hatası." }, { status: 500 });

describe("ServiceSearch", () => {
  it("yükleniyor ve hata durumlarını gösterir", async () => {
    api(({ path }) => (path === "/services/catalog" ? serverError() : undefined));
    render(<ServiceSearch />);
    expect(screen.getByText("Servis araması hazırlanıyor…")).toBeInTheDocument();
    expect(await screen.findByText("Sunucu hatası.")).toBeInTheDocument();
  });

  it("izin olmadan konum istemez ve il/ilçe ile arar", async () => {
    const locate = geolocation();
    const calls = api();
    const user = userEvent.setup();
    render(<ServiceSearch />);
    await openSearch(user);

    await user.click(await screen.findByRole("button", { name: "İl/ilçe ile ara" }));
    await user.click(screen.getByRole("button", { name: "Servisleri ara" }));
    expect(screen.getByText("Bir il seçin.")).toBeInTheDocument();
    await user.selectOptions(screen.getByRole("combobox", { name: "İl" }), "SENTETİK İl 1");
    await user.selectOptions(screen.getByLabelText("İlçe"), "SENTETİK İlçe 1");
    await user.selectOptions(screen.getByLabelText("Uzmanlık"), "engine");
    await user.click(screen.getByRole("button", { name: "Servisleri ara" }));

    expect(await screen.findByText("2 doğrulanmış servis bulundu.")).toBeInTheDocument();
    expect(screen.queryByText("Harita görünümü")).not.toBeInTheDocument();
    expect(locate).not.toHaveBeenCalled();
    const search = calls.find((c) => c.path === "/services/search");
    expect(Object.fromEntries(search?.query ?? [])).toMatchObject({
      city: "SENTETİK İl 1",
      district: "SENTETİK İlçe 1",
      specialty: "engine",
    });
    expect(calls.some((c) => c.query.has("lat") || c.path === "/services/nearby")).toBe(false);
    expect(calls.some((c) => c.path === "/services/location-consent")).toBe(false);
  });

  it("izinle yakın servisleri harita ve ayrı sponsorlu bölümle gösterir", async () => {
    const locate = geolocation();
    const calls = api();
    const user = userEvent.setup();
    render(<ServiceSearch />);
    await openSearch(user);

    const start = await screen.findByRole("button", { name: "Konum izni ver ve ara" });
    expect(locate).not.toHaveBeenCalled();
    await user.click(start);

    expect(await screen.findByText("Harita görünümü")).toBeInTheDocument();
    expect(calls.find((c) => c.path === "/services/location-consent")?.body).toEqual({
      granted: true,
      policy_version: "location-v1",
    });
    const nearby = calls.find((c) => c.path === "/services/nearby");
    expect(nearby?.query.get("lat")).toBe("39");
    expect(nearby?.query.get("radius_km")).toBe("10");

    const sponsored = screen.getByRole("region", { name: "Sponsorlu servisler" });
    expect(within(sponsored).getByText("Sponsorlu")).toBeInTheDocument();
    const organic = screen.getByRole("region", { name: "Yakındaki servisler" });
    expect(within(organic).queryByText("Sponsorlu")).not.toBeInTheDocument();
    expect(
      within(organic)
        .getAllByRole("heading", { level: 3 })
        .map((h) => h.textContent),
    ).toEqual(["1. SENTETİK Şube A1", "2. SENTETİK Şube B1"]);

    const marker = screen.getByRole("button", { name: "2. SENTETİK Şube B1, 3 km" });
    await user.click(marker);
    expect(marker).toHaveAttribute("aria-pressed", "true");

    await user.click(screen.getByRole("button", { name: "Konum iznini geri al" }));
    expect(await screen.findByText("Konum izniniz geri alındı.")).toBeInTheDocument();
    expect(screen.queryByText("Harita görünümü")).not.toBeInTheDocument();
  });

  it("tarayıcı konumu reddederse il/ilçe aramasına geçer", async () => {
    geolocation(false);
    const calls = api();
    const user = userEvent.setup();
    render(<ServiceSearch />);
    await openSearch(user);
    await user.click(await screen.findByRole("button", { name: "Konum izni ver ve ara" }));
    expect(await screen.findByText(/Konumunuz alınamadı/)).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "İl" })).toBeInTheDocument();
    expect(calls.some((c) => c.path === "/services/nearby")).toBe(false);
  });

  it("boş ve hatalı arama sonuçlarını gösterir", async () => {
    let fail = true;
    api(({ path }) => {
      if (path !== "/services/nearby") return undefined;
      if (fail) return serverError();
      return { ...searchFixture(), organic: [], sponsored: [], total: 0 };
    });
    geolocation();
    const user = userEvent.setup();
    render(<ServiceSearch />);
    await openSearch(user);
    await user.click(await screen.findByRole("button", { name: "Konum izni ver ve ara" }));
    expect(await screen.findByText("Sunucu hatası.")).toBeInTheDocument();
    fail = false;
    await user.click(screen.getByRole("button", { name: "Tekrar dene" }));
    expect(await screen.findByText("Uygun servis bulunamadı")).toBeInTheDocument();
  });

  it("harita görünümüyle açılır ve kendiliğinden konum istemez", async () => {
    const locate = geolocation();
    const calls = api(({ path }) =>
      path === "/services/catalog"
        ? { ...serviceCatalog, location_consent: { granted: true, policy_version: "location-v1" } }
        : undefined,
    );
    const user = userEvent.setup();
    render(<ServiceSearch />);
    const map = await screen.findByRole("group", { name: "Türkiye servis haritası" });
    await user.click(within(map).getByRole("button", { name: /İstasyon İzmir/ }));
    await user.click(
      screen.getByRole("button", { name: "SENTETİK İstasyon İzmir için randevu iste" }),
    );
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    expect(locate).not.toHaveBeenCalled();
    expect(calls.some((c) => c.query.has("lat") || c.path === "/services/nearby")).toBe(false);
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("randevuyu yalnızca önizleme ve açık onaydan sonra gönderir", async () => {
    const calls = api();
    const user = userEvent.setup();
    render(<ServiceSearch caseId="c1" />);
    await openSearch(user);
    await user.click(await screen.findByRole("button", { name: "İl/ilçe ile ara" }));
    await user.selectOptions(screen.getByRole("combobox", { name: "İl" }), "SENTETİK İl 1");
    await user.click(screen.getByRole("button", { name: "Servisleri ara" }));
    await user.click(
      await screen.findByRole("button", { name: "SENTETİK Şube A1 için randevu iste" }),
    );

    const dialog = await screen.findByRole("dialog");
    expect(await within(dialog).findByLabelText("Telefon numaram")).not.toBeChecked();
    await user.click(within(dialog).getByRole("button", { name: "Paylaşılacak bilgileri incele" }));
    expect(await within(dialog).findByText("Klima çalışmıyor")).toBeInTheDocument();

    const send = within(dialog).getByRole("button", { name: "Onayla ve talebi gönder" });
    expect(send).toBeDisabled();
    const bookings = () => calls.filter((c) => c.method === "POST" && c.path === "/appointments");
    expect(bookings()).toHaveLength(0);

    await user.click(within(dialog).getByLabelText(/paylaşılmasını onaylıyorum/));
    await user.click(send);
    expect(await screen.findByText("Randevu talebiniz iletildi")).toBeInTheDocument();
    expect(bookings()[0]?.body).toEqual({
      case_id: "c1",
      branch_id: "b1",
      requested_at: "2099-01-05T08:00:00+03:00",
      share_fields: ["vehicle", "symptoms", "description"],
      consent_granted: true,
      policy_version: "appointment-share-v1",
      preview_hash: "abc",
    });

    await user.click(await screen.findByRole("button", { name: "İptal et ve onayı geri al" }));
    expect(await screen.findByText(/İptal edildi/)).toBeInTheDocument();
  });
});
