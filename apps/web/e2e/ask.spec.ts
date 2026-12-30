import { expect, test } from "@playwright/test";

const vehicle = {
  id: "car1",
  make: "Sentetik Marka A",
  model: "Model 1",
  model_year: 2020,
  mileage_km: 50000,
  variant_status: "verified",
};

const safety = {
  level: "emergency",
  title: "Acil durum: hemen durun",
  message: "Ciddi bir güvenlik riski olabilir.",
  drive_advice: "Aracı kesinlikle kullanmayın.",
  safe_stop: ["Aracı güvenli bir yerde durdurun."],
  support: "Çekici çağırın ve servise ulaştırın.",
  emergency_call: "Can güvenliği riski varsa 112'yi arayın.",
  reasons: [{ rule_id: "BRK-001", category: "brakes", level: "emergency", text: "Fren arızası" }],
  rules_version: "test-1",
  diagnosis_allowed: false,
  safe_checks: [],
};

test("Ustaya Sor kritik soruda güvenlik uyarısını öne çıkarır", async ({ page, baseURL }) => {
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
    let body: unknown;
    if (path === "/auth/me") {
      body = { id: "u1", name: "Sentetik", email: "s@example.com", roles: ["vehicle_owner"] };
    } else if (path === "/vehicles") {
      body = { items: [vehicle], total: 1, limit: 100, offset: 0 };
    } else if (path === "/vehicles/car1/ask") {
      body = {
        vehicle: {
          id: "car1",
          label: "Sentetik Marka A Model 1 2020",
          mileage_km: 50000,
          variant_verified: true,
        },
        status: "blocked",
        answer_source: "local",
        reply: ["Burada duralım."],
        next_step: "112'yi arayın.",
        safety,
        matches: [],
        questions: [],
        disclaimer: "Ön değerlendirmedir.",
        engine_version: "1.0.0+test",
        kb_version: "kb-000001",
      };
    } else {
      return route.fulfill({ status: 404, headers, json: { code: "not_found", message: "" } });
    }
    return route.fulfill({ status: 200, headers, json: body });
  });

  await page.goto("/ustaya-sor");
  await page.getByLabel("Sorunuz").fill("Fren tutmuyor");
  await page.getByRole("button", { name: "Ustaya sor", exact: true }).click();

  const alert = page.getByRole("alertdialog");
  await expect(alert).toBeVisible();
  await expect(alert.getByRole("link", { name: "112'yi ara" })).toHaveAttribute("href", "tel:112");
  const box = await alert.boundingBox();
  const viewport = page.viewportSize();
  expect(box?.width).toBeGreaterThanOrEqual((viewport?.width ?? 0) - 20);

  await alert.getByRole("button", { name: "Uyarıyı okudum, yanıtı göster" }).click();
  await expect(page.getByRole("article", { name: "Usta yanıtı" })).toBeVisible();
  await expect(page.getByLabel("Sorunuz")).toHaveCount(0);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
});
