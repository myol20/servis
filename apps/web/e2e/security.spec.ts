import { expect, test, type Page } from "@playwright/test";

async function mock(page: Page, baseURL: string | undefined, handler: (path: string) => unknown) {
  await page.route("**/api/v1/**", async (route) => {
    const request = route.request();
    const headers = {
      "access-control-allow-origin": baseURL ?? "",
      "access-control-allow-credentials": "true",
      "access-control-allow-headers": "content-type",
      "access-control-allow-methods": "GET,POST,PATCH,DELETE",
    };
    if (request.method() === "OPTIONS") return route.fulfill({ status: 204, headers });
    const body = handler(new URL(request.url()).pathname.replace("/api/v1", ""));
    if (body === null) return route.fulfill({ status: 204, headers });
    if (body === undefined) {
      return route.fulfill({ status: 404, headers, json: { code: "not_found", message: "" } });
    }
    return route.fulfill({ status: 200, headers, json: body });
  });
}

test("güvenlik başlıkları gönderilir ve CSP ihlali olmaz", async ({ page, baseURL }) => {
  await mock(page, baseURL, (path) =>
    path === "/health" ? { status: "ok", version: "0.1.0", db: "ok" } : undefined,
  );
  const violations: string[] = [];
  page.on("console", (message) => {
    if (message.text().includes("Content Security Policy")) violations.push(message.text());
  });

  const response = await page.goto("/");
  const headers = response?.headers() ?? {};
  expect(headers["strict-transport-security"]).toContain("max-age=31536000");
  expect(headers["content-security-policy"]).toMatch(/script-src 'self' 'nonce-[^']+'/);
  expect(headers["x-frame-options"]).toBe("DENY");
  await expect(page.getByText("Sistem çalışıyor.")).toBeVisible();
  await page.goto("/tasarim");
  await page.getByRole("button", { name: "Örnek pencereyi aç" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  expect(violations).toEqual([]);
});

test("enjekte edilen satır içi betik çalışmaz", async ({ page, baseURL }) => {
  await mock(page, baseURL, () => undefined);
  await page.goto("/");
  const executed = await page.evaluate(async () => {
    const holder = document.createElement("div");
    holder.innerHTML = '<img src="x" onerror="window.__xss = true">';
    document.body.appendChild(holder);
    await new Promise((resolve) => setTimeout(resolve, 300));
    return (window as unknown as { __xss?: boolean }).__xss === true;
  });
  expect(executed).toBe(false);
});

test("iki adımlı doğrulama ve hesap silme akışı", async ({ page, baseURL }) => {
  await mock(page, baseURL, (path) => {
    if (path === "/auth/me") {
      return {
        id: "u1",
        name: "Sentetik",
        email: "admin@example.com",
        roles: ["vehicle_owner", "platform_admin"],
        mfa_pending: true,
      };
    }
    if (path === "/auth/mfa") return { required: true, enabled: true, verified: false };
    if (path === "/auth/mfa/verify") return null;
    if (path === "/privacy/export") return { export_version: "1" };
    if (path === "/privacy/account-deletion") return null;
  });

  await page.goto("/hesap");
  await page.getByLabel("Doğrulama kodu").fill("123456");
  await page.getByRole("button", { name: "Doğrula" }).click();

  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Verilerimi indir" }).click();
  expect((await download).suggestedFilename()).toBe("verilerim.json");

  await page.getByRole("button", { name: "Hesabı sil" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Parola").fill("Sentetik-Parola-2026");
  await dialog.getByLabel("Onay metni").fill("HESABIMI SIL");
  await dialog.getByRole("button", { name: "Kalıcı olarak sil" }).click();
  await expect(page.getByRole("heading", { name: "Hesabınız silindi" })).toBeVisible();
});
