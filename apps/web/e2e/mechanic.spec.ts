import { expect, test, type Page } from "@playwright/test";
import {
  mechanicCaseFixture,
  messageFixture,
  outcomeFixture,
  ownerAssignmentFixture,
  profileFixture,
} from "../src/components/mechanic/testMechanic";
import type { ShareScope } from "../src/lib/mechanic";

const list = (items: unknown[]) => ({ items, total: items.length, limit: 500, offset: 0 });

async function mock(
  page: Page,
  baseURL: string | undefined,
  handler: (path: string, method: string, body: Record<string, unknown> | null) => unknown,
) {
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
    const data = request.postData();
    const body = handler(path, request.method(), data ? JSON.parse(data) : null);
    if (body === undefined) {
      return route.fulfill({ status: 404, headers, json: { code: "not_found", message: "" } });
    }
    return route.fulfill({ status: 200, headers, json: body });
  });
}

const overflow = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

test("usta paneli akışı", async ({ page, baseURL }) => {
  let current = mechanicCaseFixture();
  const messages = [messageFixture()];
  await mock(page, baseURL, (path, method, body) => {
    if (path === "/auth/me") {
      return {
        id: "u2",
        name: "Sentetik",
        email: "u@example.com",
        roles: ["vehicle_owner", "mechanic"],
      };
    }
    if (path === "/mechanic/profile") return profileFixture();
    if (path === "/mechanic/cases") return list([current]);
    if (path === "/mechanic/cases/c1") {
      if (method === "PATCH")
        current = mechanicCaseFixture({ status: "accepted", can_message: true });
      return current;
    }
    if (path === "/mechanic/cases/c1/messages") {
      if (method === "POST") {
        const sent = messageFixture({
          id: "msg2",
          mine: true,
          sender: "mechanic",
          body: String(body?.body),
        });
        messages.push(sent);
        return sent;
      }
      return list(messages);
    }
    if (path === "/mechanic/cases/c1/fault-options") return [];
    if (path === "/mechanic/cases/c1/repair-outcome") {
      current = mechanicCaseFixture({ status: "completed", outcome: outcomeFixture() });
      return current.outcome;
    }
  });

  await page.goto("/usta");
  await page.getByRole("link", { name: /Sentetik Marka A/ }).click();
  await page.getByRole("button", { name: "Vakayı kabul et" }).click();
  await expect(page.getByText("<img src=x onerror=alert(1)> Merhaba")).toBeVisible();
  await page.getByLabel("Mesajınız").fill("SENTETİK yanıt");
  await page.getByRole("button", { name: "Gönder" }).click();
  await expect(page.getByText("Mesajınız gönderildi.")).toBeVisible();
  expect(await overflow(page)).toBeLessThanOrEqual(0);
  await page.getByRole("textbox", { name: "Teşhis", exact: true }).fill("SENTETİK teşhis");
  await page.getByLabel("İş özeti").fill("SENTETİK iş");
  await page.getByRole("button", { name: "Sonucu kaydet" }).click();
  await expect(page.getByText("Araç sahibinin teyidi bekleniyor")).toBeVisible();
  expect(await overflow(page)).toBeLessThanOrEqual(0);
});

test("kullanıcı paylaşım ve teyit akışı", async ({ page, baseURL }) => {
  const base = "/diagnostic-cases/c1/assignments";
  let item = ownerAssignmentFixture([], { status: "completed", outcome: outcomeFixture() });
  await mock(page, baseURL, (path, _method, body) => {
    if (path === "/auth/me") {
      return { id: "u1", name: "Sentetik", email: "s@example.com", roles: ["vehicle_owner"] };
    }
    if (path === base) return [item];
    if (path === `${base}/a1/messages`) return list([messageFixture()]);
    if (path === `${base}/a1/shares`) {
      item = ownerAssignmentFixture(body?.scopes as ShareScope[], {
        status: "completed",
        outcome: item.outcome,
      });
      return item;
    }
    if (path === `${base}/a1/repair-outcome/decision`) {
      item = { ...item, outcome: outcomeFixture({ customer_confirmed: true }) };
      return item;
    }
  });

  await page.goto("/vakalar/c1/usta");
  await page.getByLabel("Belirtiler", { exact: true }).check();
  await page.getByRole("button", { name: "İzinleri kaydet" }).click();
  await expect(page.getByText("Paylaşım izinleriniz kaydedildi.")).toBeVisible();
  expect(await overflow(page)).toBeLessThanOrEqual(0);
  await page.getByRole("button", { name: "Tüm izinleri geri al" }).click();
  await expect(page.getByText("Paylaşım kapalı")).toBeVisible();
  await page.getByRole("button", { name: "Sonucu teyit et" }).click();
  await expect(page.getByText("Onarım sonucunu teyit ettiniz.")).toBeVisible();
  expect(await overflow(page)).toBeLessThanOrEqual(0);
});
