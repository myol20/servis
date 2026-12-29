import { expect, test } from "@playwright/test";
import { caseFixture, emergencyTriage, symptomCatalog } from "../src/components/cases/testCases";

const list = (items: unknown[]) => ({ items, total: items.length, limit: 500, offset: 0 });

const vehicle = {
  id: "car1",
  nickname: "Sentetik Araç",
  mileage_km: 50000,
  variant_id: null,
  variant_status: "pending",
  variant: null,
  verification: null,
  vin_masked: null,
  plate_masked: null,
  created_at: "2026-01-01T00:00:00Z",
};

test("kritik arıza bildirimi tam ekran uyarı gösterir", async ({ page, baseURL }) => {
  let created: Record<string, unknown> | null = null;
  const result = caseFixture({ triage: emergencyTriage });

  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const headers = {
      "access-control-allow-origin": baseURL ?? "",
      "access-control-allow-credentials": "true",
      "access-control-allow-headers": "content-type,x-file-extension",
      "access-control-allow-methods": "GET,POST,PATCH,DELETE",
    };
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname.replace("/api/v1", "");
    let body: unknown;
    if (path === "/auth/me") {
      body = { id: "u1", name: "Sentetik", email: "s@example.com", roles: ["vehicle_owner"] };
    } else if (path === "/vehicles") {
      body = list([vehicle]);
    } else if (path === "/vehicles/car1") {
      body = vehicle;
    } else if (path === "/diagnostic-cases/symptom-catalog") {
      body = symptomCatalog;
    } else if (path === "/diagnostic-cases" && request.method() === "POST") {
      created = request.postDataJSON();
      body = result;
    } else if (path === "/diagnostic-cases") {
      body = list(created ? [result] : []);
    } else if (path === "/diagnostic-cases/c1") {
      body = result;
    } else {
      return route.fulfill({ status: 404, headers, json: { code: "not_found", message: "" } });
    }
    return route.fulfill({ status: 200, headers, json: body });
  });

  const overflow = () =>
    page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );

  await page.goto("/vakalar");
  await page.getByRole("link", { name: "Arıza bildir" }).click();
  await page.locator("summary", { hasText: "Fren" }).click();
  await page.getByLabel("Fren tutmuyor", { exact: true }).check();
  await page.getByLabel("Sorunu kendi cümlelerinizle anlatın").fill("Fren pedalı dibe iniyor");
  expect(await overflow()).toBeLessThanOrEqual(0);
  await page.getByRole("button", { name: "Değerlendir" }).click();

  const alert = page.getByRole("alertdialog", { name: "Acil durum: hemen durun" });
  await expect(alert).toBeVisible();
  const box = await alert.boundingBox();
  const viewport = page.viewportSize();
  expect(box?.width).toBe(viewport?.width);
  expect(box?.height).toBe(viewport?.height);
  await expect(alert.getByRole("link", { name: "112'yi ara" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Vaka ayrıntılarına git" })).toHaveCount(0);
  expect(created).toMatchObject({
    vehicle_id: "car1",
    symptoms: [{ code: "brake_failure" }],
    description: "Fren pedalı dibe iniyor",
  });

  await alert.getByRole("button", { name: "Uyarıyı okudum, vakayı göster" }).click();
  await page.getByRole("link", { name: "Vaka ayrıntılarına git" }).click();
  await expect(page.getByRole("alertdialog")).toBeVisible();
  await page.getByRole("button", { name: "Uyarıyı okudum, vakayı göster" }).click();
  await expect(page.getByRole("button", { name: "Düzenle" })).toBeVisible();
  expect(await overflow()).toBeLessThanOrEqual(0);
});
