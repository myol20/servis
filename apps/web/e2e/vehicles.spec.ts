import { expect, test } from "@playwright/test";

const variant = {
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

const list = (items: unknown[]) => ({ items, total: items.length, limit: 500, offset: 0 });

test("araç ekleme sihirbazı uçtan uca çalışır", async ({ page, baseURL }) => {
  let created: Record<string, unknown> | null = null;

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const headers = {
      "access-control-allow-origin": baseURL ?? "",
      "access-control-allow-credentials": "true",
      "access-control-allow-headers": "content-type",
      "access-control-allow-methods": "GET,POST,PATCH,DELETE",
    };
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname.replace("/api/v1", "");
    let body: unknown;
    if (path === "/auth/me") {
      body = { id: "u1", name: "Sentetik", email: "s@example.com", roles: ["vehicle_owner"] };
    } else if (path === "/vehicle-catalog/makes") {
      body = list([{ id: "a", name: "Sentetik Marka A", country: null }]);
    } else if (path === "/vehicle-catalog/models") {
      body = list([{ id: "m1", make_id: "a", name: "Model 1" }]);
    } else if (path === "/vehicle-catalog/variants") {
      body = list([variant, { ...variant, id: "v2", transmission: "automatic" }]);
    } else if (path === "/vehicles/vin-decode") {
      body = { enabled: false };
    } else if (path === "/vehicles" && request.method() === "POST") {
      created = request.postDataJSON();
      body = { id: "car1", variant_status: "verified" };
    } else if (path === "/vehicles") {
      body = list([]);
    } else {
      return route.fulfill({ status: 404, headers, json: { code: "not_found", message: "" } });
    }
    return route.fulfill({ status: 200, headers, json: body });
  });

  await page.goto("/araclar");
  await page.getByRole("link", { name: "Araç ekle" }).click();

  for (const name of [
    "Sentetik Marka A",
    "Model 1",
    "2020",
    "Sentetik Nesil 1 · Sentetik Kasa X",
    "SNT-100 · 1400 cm³",
    "Benzin",
    "Otomatik",
  ]) {
    await expect(page.getByRole("button", { name: "Bilmiyorum" })).toBeVisible();
    await page.getByRole("button", { name, exact: true }).click();
  }

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);

  await page.getByRole("button", { name: "Aracı kaydet" }).click();
  await expect(page.getByText("Aracınız kaydedildi.")).toBeVisible();
  expect(created).toMatchObject({ make_id: "a", model_id: "m1", variant_id: "v2" });
});
