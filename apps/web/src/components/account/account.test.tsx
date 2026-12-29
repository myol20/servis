import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { mockApi } from "@/components/vehicles/testApi";
import { contentSecurityPolicy } from "@/lib/security";
import { AccountPage } from "./AccountPage";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const owner = { id: "u1", name: "Sentetik", email: "s@example.com", roles: ["vehicle_owner"] };
const noContent = () => new Response(null, { status: 204 });
const failure = (status: number, code: string, message: string) =>
  Response.json({ code, message }, { status });

describe("AccountPage", () => {
  it("verileri indirir", async () => {
    const calls = mockApi(({ path }) => {
      if (path === "/auth/me") return owner;
      if (path === "/privacy/export") return { export_version: "1" };
    });
    URL.createObjectURL = vi.fn(() => "blob:veriler");
    URL.revokeObjectURL = vi.fn();
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    const user = userEvent.setup();
    render(<AccountPage />);

    await user.click(await screen.findByRole("button", { name: "Verilerimi indir" }));
    expect(await screen.findByText("Verileriniz hazırlandı")).toBeInTheDocument();
    expect(click).toHaveBeenCalled();
    expect(calls.some((call) => call.path === "/privacy/export")).toBe(true);
  });

  it("indirme hatasını gösterir", async () => {
    mockApi(({ path }) => {
      if (path === "/auth/me") return owner;
      if (path === "/privacy/export") return failure(429, "too_many_requests", "Çok fazla istek.");
    });
    const user = userEvent.setup();
    render(<AccountPage />);
    await user.click(await screen.findByRole("button", { name: "Verilerimi indir" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Çok fazla istek.");
  });

  it("hesabı onayla siler", async () => {
    const calls = mockApi(({ path, body }) => {
      if (path === "/auth/me") return owner;
      if (path === "/privacy/account-deletion") {
        return body?.password === "dogru-parola"
          ? noContent()
          : failure(400, "invalid_credentials", "Parola hatalı.");
      }
    });
    const user = userEvent.setup();
    render(<AccountPage />);
    await user.click(await screen.findByRole("button", { name: "Hesabı sil" }));
    const dialog = within(screen.getByRole("dialog"));
    const confirm = dialog.getByRole("button", { name: "Kalıcı olarak sil" });
    expect(confirm).toBeDisabled();

    await user.type(dialog.getByLabelText(/Parola/), "yanlis");
    await user.type(dialog.getByLabelText(/Onay metni/), "HESABIMI SIL");
    await user.click(confirm);
    expect(await dialog.findByRole("alert")).toHaveTextContent("Parola hatalı.");

    await user.clear(dialog.getByLabelText(/Parola/));
    await user.type(dialog.getByLabelText(/Parola/), "dogru-parola");
    await user.click(confirm);
    expect(await screen.findByRole("heading", { name: "Hesabınız silindi" })).toBeInTheDocument();
    expect(calls.at(-1)?.body).toEqual({ password: "dogru-parola", confirmation: "HESABIMI SIL" });
  });
});

describe("MfaGate", () => {
  const staff = { ...owner, roles: ["vehicle_owner", "mechanic"], mfa_pending: true };

  it("kurulumu tamamlayınca sayfayı açar", async () => {
    mockApi(({ path }) => {
      if (path === "/auth/me") return staff;
      if (path === "/auth/mfa") return { required: true, enabled: false, verified: false };
      if (path === "/auth/mfa/enroll") return { secret: "ABCDEF", otpauth_uri: "otpauth://totp/x" };
      if (path === "/auth/mfa/confirm") return { recovery_codes: ["aaaa-bbbb"] };
    });
    const user = userEvent.setup();
    render(<AccountPage />);
    await user.type(await screen.findByLabelText(/Parola/), "parola");
    expect(screen.queryByText("Hesap bilgileri")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Kurulumu başlat" }));
    expect(await screen.findByText("ABCDEF")).toBeInTheDocument();
    await user.type(screen.getByLabelText(/Doğrulama kodu/), "123456");
    await user.click(screen.getByRole("button", { name: "Etkinleştir" }));
    expect(await screen.findByText("aaaa-bbbb")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /devam et/ }));
    expect(await screen.findByText("Hesap bilgileri")).toBeInTheDocument();
  });

  it("hatalı kodu bildirir ve doğru kodla devam eder", async () => {
    mockApi(({ path, body }) => {
      if (path === "/auth/me") return staff;
      if (path === "/auth/mfa") return { required: true, enabled: true, verified: false };
      if (path === "/auth/mfa/verify") {
        return body?.code === "654321"
          ? noContent()
          : failure(400, "invalid_mfa_code", "Doğrulama kodu geçersiz.");
      }
    });
    const user = userEvent.setup();
    render(<AccountPage />);
    const input = await screen.findByLabelText(/Doğrulama kodu/);
    await user.type(input, "000000");
    await user.click(screen.getByRole("button", { name: "Doğrula" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Doğrulama kodu geçersiz.");
    await user.clear(input);
    await user.type(input, "654321");
    await user.click(screen.getByRole("button", { name: "Doğrula" }));
    expect(await screen.findByText("Hesap bilgileri")).toBeInTheDocument();
  });
});

describe("contentSecurityPolicy", () => {
  it("üretimde satır içi betiğe izin vermez", () => {
    const csp = contentSecurityPolicy("n0nce", "https://api.example.com/x", false);
    expect(csp).toContain("script-src 'self' 'nonce-n0nce' 'strict-dynamic';");
    expect(csp).toContain("connect-src 'self' https://api.example.com;");
    expect(csp).toContain("frame-ancestors 'none'");
  });
});
