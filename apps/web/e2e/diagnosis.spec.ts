import { expect, test } from "@playwright/test";
import { caseFixture, evaluationFixture, symptomCatalog } from "../src/components/cases/testCases";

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

test("öneri kartı gösterilir ve ustaya aktarılır", async ({ page, baseURL }) => {
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const headers = {
      "access-control-allow-origin": baseURL ?? "",
      "access-control-allow-credentials": "true",
      "access-control-allow-headers": "content-type",
      "access-control-allow-methods": "GET,POST",
    };
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname.replace("/api/v1", "");
    const routes: Record<string, unknown> = {
      "/auth/me": { id: "u1", name: "Sentetik", email: "s@example.com", roles: ["vehicle_owner"] },
      "/vehicles/car1": vehicle,
      "/diagnostic-cases/symptom-catalog": symptomCatalog,
      "/diagnostic-cases/c1": caseFixture(),
      "/diagnostic-cases/c1/evaluate": evaluationFixture(),
    };
    const body = routes[path];
    if (body === undefined) {
      return route.fulfill({ status: 404, headers, json: { code: "not_found", message: "" } });
    }
    return route.fulfill({ status: 200, headers, json: body });
  });

  await page.goto("/vakalar/c1");
  await page.getByRole("button", { name: "Olası nedenleri değerlendir" }).click();
  await expect(page.getByText("Güven: Orta")).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
  await page.getByRole("button", { name: "Ustaya aktar" }).click();
  await expect(page.getByRole("dialog", { name: "Ustaya aktar" })).toBeVisible();
});
