import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { mockApi, page, vehicleFixture, type Call } from "@/components/vehicles/testApi";
import type { DiagnosticCase } from "@/lib/cases";
import { CaseDetail } from "./CaseDetail";
import { CaseForm } from "./CaseForm";
import { CaseList } from "./CaseList";
import {
  attachmentFixture,
  caseFixture,
  cautionTriage,
  emergencyTriage,
  symptomCatalog,
} from "./testCases";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

afterEach(() => {
  vi.unstubAllGlobals();
  push.mockReset();
});

function api(handler: (call: Call) => unknown = () => undefined, vehicles = [vehicleFixture()]) {
  return mockApi((call) => {
    const result = handler(call);
    if (result !== undefined) return result;
    if (call.method !== "GET") return undefined;
    if (call.path === "/vehicles") return page(vehicles);
    if (call.path === "/vehicles/car1") return vehicleFixture();
    if (call.path === "/diagnostic-cases/symptom-catalog") return symptomCatalog;
    return undefined;
  });
}

const serverError = () =>
  Response.json({ code: "internal_error", message: "Sunucu hatası." }, { status: 500 });

describe("CaseForm", () => {
  it("yükleniyor ve hata durumlarını gösterir", async () => {
    api(({ path }) => (path === "/diagnostic-cases/symptom-catalog" ? serverError() : undefined));
    render(<CaseForm />);
    expect(screen.getByText("Form hazırlanıyor…")).toBeInTheDocument();
    expect(await screen.findByText("Sunucu hatası.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Tekrar dene" })).toBeInTheDocument();
  });

  it("araç yoksa boş durumu gösterir", async () => {
    api(undefined, []);
    render(<CaseForm />);
    expect(await screen.findByText("Önce bir araç ekleyin")).toBeInTheDocument();
  });

  it("boş gönderimi engeller ve başarılı bildirimi gösterir", async () => {
    const calls = api(({ method, path }) =>
      method === "POST" && path === "/diagnostic-cases" ? caseFixture() : undefined,
    );
    const user = userEvent.setup();
    render(<CaseForm />);

    await user.click(await screen.findByRole("button", { name: "Değerlendir" }));
    expect(screen.getByText("En az bir belirti seçin veya sorunu anlatın.")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);

    await user.click(screen.getByText("Konfor", { selector: "summary span" }));
    await user.click(screen.getByLabelText("Klima çalışmıyor"));
    await user.selectOptions(screen.getByLabelText("Klima çalışmıyor ne zaman oluyor"), "idle");
    await user.click(screen.getByRole("button", { name: "Değerlendir" }));

    expect(await screen.findByText("Bildiriminiz kaydedildi")).toBeInTheDocument();
    expect(screen.getByText("Yapabileceğiniz güvenli kontroller")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")?.body).toMatchObject({
      vehicle_id: "car1",
      mileage_km: 50000,
      symptoms: [{ code: "ac_not_working", severity: "medium", when: "idle" }],
    });
  });

  it("kritik sonuçta tam ekran uyarı diğer eylemleri gizler", async () => {
    api(({ method, path }) =>
      method === "POST" && path === "/diagnostic-cases"
        ? caseFixture({ triage: emergencyTriage })
        : undefined,
    );
    const user = userEvent.setup();
    render(<CaseForm />);
    await user.type(
      await screen.findByLabelText("Sorunu kendi cümlelerinizle anlatın"),
      "Fren yok",
    );
    await user.click(screen.getByRole("button", { name: "Değerlendir" }));

    const alert = await screen.findByRole("alertdialog", { name: "Acil durum: hemen durun" });
    expect(within(alert).getByRole("link", { name: "112'yi ara" })).toHaveAttribute(
      "href",
      "tel:112",
    );
    expect(screen.queryByRole("link", { name: "Vaka ayrıntılarına git" })).toBeNull();
    expect(screen.queryByText("Yapabileceğiniz güvenli kontroller")).toBeNull();

    await user.click(within(alert).getByRole("button", { name: "Uyarıyı okudum, vakayı göster" }));
    expect(screen.getByRole("link", { name: "Vaka ayrıntılarına git" })).toBeInTheDocument();
  });

  it("ek soru yanıtı kritik seviyeye çıkarırsa uyarı açılır", async () => {
    const calls = api(({ method, path }) => {
      if (method === "POST" && path === "/diagnostic-cases") {
        return caseFixture({ triage: cautionTriage });
      }
      if (method === "POST" && path === "/diagnostic-cases/c1/triage") return emergencyTriage;
      return undefined;
    });
    const user = userEvent.setup();
    render(<CaseForm />);
    await user.type(
      await screen.findByLabelText("Sorunu kendi cümlelerinizle anlatın"),
      "Koku var",
    );
    await user.click(screen.getByRole("button", { name: "Değerlendir" }));
    await user.click(await screen.findByLabelText("Benzin"));
    await user.click(screen.getByRole("button", { name: "Yanıtları gönder" }));
    expect(await screen.findByRole("alertdialog")).toBeInTheDocument();
    expect(calls.at(-1)?.body).toEqual({ answers: { smell_type: "fuel" } });
  });

  it("gönderim hatasını gösterir ve dosya için onay ister", async () => {
    api(({ method }) => (method === "POST" ? serverError() : undefined));
    const user = userEvent.setup({ applyAccept: false });
    render(<CaseForm />);
    await user.type(await screen.findByLabelText("Sorunu kendi cümlelerinizle anlatın"), "Klima");
    const input = screen.getByLabelText("Fotoğraf veya ses dosyası");

    await user.upload(input, new File(["x"], "virus.exe", { type: "application/x-msdownload" }));
    expect(screen.getByText(/virus\.exe: Yalnızca fotoğraf/)).toBeInTheDocument();

    await user.upload(input, new File(["png"], "foto.png", { type: "image/png" }));
    await user.click(screen.getByRole("button", { name: "Değerlendir" }));
    expect(screen.getByText("Dosyaları yüklemek için onay verin.")).toBeInTheDocument();

    await user.click(screen.getByRole("checkbox", { name: /onay veriyorum/ }));
    await user.click(screen.getByRole("button", { name: "Değerlendir" }));
    expect(await screen.findByText("Bildirim gönderilemedi")).toBeInTheDocument();
  });
});

describe("CaseList", () => {
  it("boş durumu ve vakaları gösterir", async () => {
    api(({ path }) => (path === "/diagnostic-cases" ? page([]) : undefined));
    const { unmount } = render(<CaseList />);
    expect(await screen.findByText("Henüz arıza bildiriminiz yok")).toBeInTheDocument();
    unmount();

    api(({ path }) =>
      path === "/diagnostic-cases" ? page([caseFixture({ triage: emergencyTriage })]) : undefined,
    );
    render(<CaseList />);
    expect(await screen.findByText("Sentetik açıklama")).toBeInTheDocument();
    expect(screen.getByText("Çok acil")).toBeInTheDocument();
  });
});

describe("CaseDetail", () => {
  it("kritik vakada önce tam ekran uyarıyı gösterir", async () => {
    api(({ path }) =>
      path === "/diagnostic-cases/c1" ? caseFixture({ triage: emergencyTriage }) : undefined,
    );
    const user = userEvent.setup();
    render(<CaseDetail caseId="c1" />);
    const alert = await screen.findByRole("alertdialog");
    expect(screen.queryByRole("button", { name: "Düzenle" })).toBeNull();
    await user.click(within(alert).getByRole("button", { name: "Uyarıyı okudum, vakayı göster" }));
    expect(screen.getByRole("button", { name: "Düzenle" })).toBeInTheDocument();
  });

  it("ek onayını yönetir, vakayı düzenler ve siler", async () => {
    let current: DiagnosticCase = caseFixture({
      attachments: [attachmentFixture({ consent_status: "pending" })],
    });
    const calls = api(({ method, path, body }) => {
      if (path === "/diagnostic-cases/c1" && method === "GET") return current;
      if (path === "/diagnostic-cases/c1/attachments/a1" && method === "PATCH") {
        return attachmentFixture();
      }
      if (path === "/diagnostic-cases/c1" && method === "PATCH") {
        current = caseFixture({ description: String(body?.description) });
        return current;
      }
      if (path === "/diagnostic-cases/c1" && method === "DELETE") {
        return new Response(null, { status: 204 });
      }
      return undefined;
    });
    const user = userEvent.setup();
    render(<CaseDetail caseId="c1" />);

    await user.click(await screen.findByRole("button", { name: "Onay ver" }));
    expect(await screen.findByRole("button", { name: "Görüntüle" })).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({ consent_status: "granted" });

    await user.click(screen.getByRole("button", { name: "Düzenle" }));
    const description = screen.getByLabelText("Sorunu kendi cümlelerinizle anlatın");
    await user.clear(description);
    await user.type(description, "Yeni açıklama");
    await user.click(screen.getByRole("button", { name: "Kaydet ve yeniden değerlendir" }));
    expect(await screen.findByText("Yeni açıklama")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Vakayı sil" }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Sil" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/vakalar"));
  });
});
