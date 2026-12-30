import { expect, test } from "@playwright/test";

test("ana sayfa açılır ve temel bölümleri gösterir", async ({ page }) => {
  await page.route("**/api/v1/health", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      headers: { "access-control-allow-origin": "*" },
      body: JSON.stringify({ status: "ok", version: "0.1.0", db: "ok" }),
    }),
  );

  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));

  await page.goto("/");

  await expect(page).toHaveTitle("Akıllı Oto Servis");
  await expect(page.locator("html")).toHaveAttribute("lang", "tr");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Aracınızdaki sorunu");
  await expect(page.getByRole("heading", { name: "Nasıl çalışır?" })).toBeVisible();
  await expect(page.getByText("Sistem çalışıyor.")).toBeVisible();

  await page.goto("/tasarim");
  await page.getByRole("button", { name: "Örnek pencereyi aç" }).click();
  await expect(page.getByRole("dialog", { name: "Örnek pencere" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden();

  expect(errors).toEqual([]);
});

test("API erişilemediğinde hata durumu gösterilir", async ({ page }) => {
  await page.route("**/api/v1/health", (route) => route.abort());
  await page.goto("/");
  await expect(
    page.getByRole("alert").filter({ hasText: "Sunucuya şu anda ulaşılamıyor." }),
  ).toBeVisible();
});
