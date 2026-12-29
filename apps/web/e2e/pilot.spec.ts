import { expect, test } from "@playwright/test";

test("pilot panosu ve analitik izni", async ({ page, baseURL }) => {
  let granted = false;
  let reviewed = false;
  const consent = () => ({
    purpose: "analytics",
    granted,
    granted_at: null,
    policy_version: "analytics-v1",
  });
  const headers = {
    "access-control-allow-origin": baseURL ?? "",
    "access-control-allow-credentials": "true",
    "access-control-allow-headers": "content-type",
    "access-control-allow-methods": "GET,POST,PATCH,DELETE",
  };
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const method = request.method();
    if (method === "OPTIONS") return route.fulfill({ status: 204, headers });
    const path = new URL(request.url()).pathname.replace("/api/v1", "");
    if (path === "/auth/me") {
      return route.fulfill({
        headers,
        json: {
          id: "u1",
          name: "Sentetik",
          email: "a@example.com",
          roles: ["vehicle_owner", "platform_admin"],
        },
      });
    }
    if (path === "/consents/analytics") {
      if (method === "DELETE") {
        granted = false;
        return route.fulfill({ status: 204, headers });
      }
      if (method === "POST") granted = true;
      return route.fulfill({ headers, json: consent() });
    }
    if (path === "/admin/pilot/cases/c1/reviews") {
      reviewed = true;
      return route.fulfill({ status: 204, headers });
    }
    if (path === "/admin/pilot/kpis") {
      return route.fulfill({
        headers,
        json: {
          generated_at: "2026-01-10T00:00:00Z",
          start: null,
          end: null,
          event_count: reviewed ? 1 : 0,
          participant_count: reviewed ? 1 : 0,
          kpis: [
            {
              key: "misrouting_rate",
              label: "Yanlış yönlendirme oranı",
              unit: "ratio",
              value: 0,
              numerator: 0,
              sample_size: 1,
              target: null,
            },
          ],
        },
      });
    }
    return route.fulfill({ status: 404, headers, json: { code: "not_found", message: "" } });
  });
  const overflow = () =>
    page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );

  await page.goto("/hesap");
  await page.getByRole("button", { name: "İzin ver" }).click();
  await expect(page.getByText("Durum: Açık")).toBeVisible();
  await page.getByRole("button", { name: "İzni kapat" }).click();
  await expect(page.getByText("Durum: Kapalı")).toBeVisible();

  await page.getByRole("link", { name: "Pilot panosu" }).click();
  await expect(page.getByText("Henüz pilot verisi yok")).toBeVisible();
  await page.getByLabel(/Vaka kimliği/).fill("c1");
  await page.getByLabel(/İnceleme türü/).selectOption("routing");
  await page.getByLabel(/Sonuç/).selectOption("passed");
  await page.getByRole("button", { name: "İncelemeyi kaydet" }).click();
  await expect(page.getByText("Karar bekliyor")).toBeVisible();
  expect(await overflow()).toBeLessThanOrEqual(0);
});
