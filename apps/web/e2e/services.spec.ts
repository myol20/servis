import { expect, test } from "@playwright/test";
import { caseFixture } from "../src/components/cases/testCases";
import {
  appointmentFixture,
  branchDetail,
  mapFixture,
  previewFixture,
  searchFixture,
  serviceCatalog,
} from "../src/components/services/testServices";

const list = (items: unknown[]) => ({ items, total: items.length, limit: 500, offset: 0 });

test.use({ geolocation: { latitude: 39, longitude: 35 }, permissions: ["geolocation"] });

test("servis arama ve onaylı randevu", async ({ page, baseURL }) => {
  const requests: URL[] = [];
  let booked: Record<string, unknown> | null = null;

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const headers = {
      "access-control-allow-origin": baseURL ?? "",
      "access-control-allow-credentials": "true",
      "access-control-allow-headers": "content-type",
      "access-control-allow-methods": "GET,POST,PATCH,DELETE",
    };
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers });
    const url = new URL(request.url());
    requests.push(url);
    const path = url.pathname.replace("/api/v1", "");
    let body: unknown;
    if (path === "/auth/me") {
      body = { id: "u1", name: "Sentetik", email: "s@example.com", roles: ["vehicle_owner"] };
    } else if (path === "/services/catalog") {
      body = serviceCatalog;
    } else if (path === "/services/location-consent") {
      body = { granted: true, policy_version: "location-v1" };
    } else if (path === "/services/map") {
      body = mapFixture;
    } else if (path === "/services/nearby") {
      body = searchFixture("nearby");
    } else if (path === "/services/search") {
      body = searchFixture("region");
    } else if (path === "/services/b1") {
      body = branchDetail;
    } else if (path === "/diagnostic-cases") {
      body = list([caseFixture()]);
    } else if (path === "/appointments/preview") {
      body = previewFixture;
    } else if (path === "/appointments" && request.method() === "POST") {
      booked = request.postDataJSON();
      body = appointmentFixture;
    } else if (path === "/appointments") {
      body = list(booked ? [appointmentFixture] : []);
    } else {
      return route.fulfill({ status: 404, headers, json: { code: "not_found", message: "" } });
    }
    return route.fulfill({ status: 200, headers, json: body });
  });

  const overflow = () =>
    page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );

  await page.goto("/servisler?vaka=c1");
  // The location permission is granted to this browser, yet the map must never use it.
  await page.evaluate(() => {
    const original = navigator.geolocation.getCurrentPosition.bind(navigator.geolocation);
    navigator.geolocation.getCurrentPosition = (...args) => {
      document.body.dataset.konum = "istendi";
      original(...args);
    };
  });
  const map = page.getByRole("group", { name: "Türkiye servis haritası" });
  await map.getByRole("button", { name: /İstasyon İzmir/ }).click();
  const card = page.getByRole("region", { name: "SENTETİK İstasyon İzmir" });
  await expect(card.getByText("Sponsorlu")).toBeVisible();
  await expect(card.getByRole("button", { name: /için randevu iste/ })).toBeVisible();
  await page.getByRole("button", { name: "Tüm Türkiye" }).click();
  await page.getByRole("combobox", { name: "İl", exact: true }).selectOption("Ankara");
  await expect(page.getByText(/^2 şube gösteriliyor/)).toBeVisible();
  await expect(page.locator("body")).not.toHaveAttribute("data-konum");
  expect(requests.some((url) => url.searchParams.has("lat"))).toBe(false);
  expect(await overflow()).toBeLessThanOrEqual(0);

  await page.getByRole("button", { name: "Yakınımda veya il/ilçe ile ara" }).click();
  await page.getByRole("button", { name: "İl/ilçe ile ara" }).click();
  await page.getByRole("combobox", { name: "İl", exact: true }).selectOption("SENTETİK İl 1");
  await page.getByRole("button", { name: "Servisleri ara" }).click();
  await expect(page.getByRole("region", { name: "Bölgedeki servisler" })).toBeVisible();
  expect(requests.some((url) => url.searchParams.has("lat"))).toBe(false);
  expect(await overflow()).toBeLessThanOrEqual(0);

  await page.getByRole("button", { name: "Konum izni ver ve ara" }).click();
  await expect(page.getByRole("heading", { name: "Harita görünümü" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Sponsorlu servisler" })).toBeVisible();
  expect(await overflow()).toBeLessThanOrEqual(0);

  await page.getByRole("button", { name: "SENTETİK Şube A1 için randevu iste" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Paylaşılacak bilgileri incele" }).click();
  const send = dialog.getByRole("button", { name: "Onayla ve talebi gönder" });
  await expect(send).toBeDisabled();
  expect(booked).toBeNull();
  await dialog.getByLabel("Bu bilgilerin seçtiğim servisle paylaşılmasını onaylıyorum.").check();
  await send.click();
  await expect(page.getByText("Randevu talebiniz iletildi")).toBeVisible();
  expect(booked).toMatchObject({ case_id: "c1", branch_id: "b1", consent_granted: true });
  expect(await overflow()).toBeLessThanOrEqual(0);
});
