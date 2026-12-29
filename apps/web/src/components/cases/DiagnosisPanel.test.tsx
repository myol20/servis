import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { mockApi, vehicleFixture } from "@/components/vehicles/testApi";
import { CaseDetail } from "./CaseDetail";
import { DiagnosisPanel } from "./DiagnosisPanel";
import {
  caseFixture,
  causeFixture,
  emergencyTriage,
  evaluationFixture,
  symptomCatalog,
} from "./testCases";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

afterEach(() => vi.unstubAllGlobals());

const EVALUATE = "/diagnostic-cases/c1/evaluate";

function setup() {
  const user = userEvent.setup();
  render(<DiagnosisPanel item={caseFixture()} vehicle="Sentetik Marka A Model 1" />);
  return user;
}

describe("DiagnosisPanel", () => {
  it("boş, yükleniyor ve başarılı durumları gösterir", async () => {
    const calls = mockApi(({ path }) => (path === EVALUATE ? evaluationFixture() : undefined));
    const user = setup();
    expect(screen.getByText(/Henüz değerlendirme yapılmadı/)).toBeInTheDocument();

    await user.type(screen.getByLabelText("Arıza kodu (isteğe bağlı)"), "snt-001");
    await user.click(screen.getByRole("button", { name: "Olası nedenleri değerlendir" }));

    expect(await screen.findByText("1. SENTETİK Örnek Kayıt")).toBeInTheDocument();
    expect(calls[0]?.body).toEqual({ fault_codes: ["SNT-001"], answers: {} });
    expect(screen.getByText("Güven: Orta")).toBeInTheDocument();
    expect(screen.getByText("Neden eşleşti?")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "SENTETİK Kaynak" })).toHaveAttribute(
      "href",
      "https://example.com/sentetik",
    );
    expect(screen.getByText("Bir usta tarafından doğrulanması gerekir.")).toBeInTheDocument();
    expect(screen.getByText(/kb-000001/)).toBeInTheDocument();
  });

  it("yükleniyor durumunu gösterir", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise(() => undefined)),
    );
    const user = setup();
    await user.click(screen.getByRole("button", { name: "Olası nedenleri değerlendir" }));
    expect(screen.getByText("Olası nedenler değerlendiriliyor…")).toBeInTheDocument();
  });

  it("hatadan sonra tekrar dener", async () => {
    let fail = true;
    mockApi(({ path }) => {
      if (path !== EVALUATE) return undefined;
      if (fail) return Response.json({ code: "x", message: "Sunucu hatası." }, { status: 500 });
      return evaluationFixture();
    });
    const user = setup();
    await user.click(screen.getByRole("button", { name: "Olası nedenleri değerlendir" }));
    expect(await screen.findByText("Sunucu hatası.")).toBeInTheDocument();
    fail = false;
    await user.click(screen.getByRole("button", { name: "Tekrar dene" }));
    expect(await screen.findByText("1. SENTETİK Örnek Kayıt")).toBeInTheDocument();
  });

  it("geçersiz arıza kodunu göndermez", async () => {
    const calls = mockApi();
    const user = setup();
    await user.type(screen.getByLabelText("Arıza kodu (isteğe bağlı)"), "!!");
    await user.click(screen.getByRole("button", { name: "Olası nedenleri değerlendir" }));
    expect(screen.getByText(/yalnızca harf, rakam ve tire/)).toBeInTheDocument();
    expect(calls).toHaveLength(0);
  });

  it("bilgi yoksa yönlendirmeyi gösterir", async () => {
    mockApi(() =>
      evaluationFixture({
        status: "no_knowledge",
        message: "Bu araç ve belirtiler için doğrulanmış bilgi bulunamadı.",
        possible_causes: [],
        kb_version: null,
      }),
    );
    const user = setup();
    await user.click(screen.getByRole("button", { name: "Olası nedenleri değerlendir" }));
    expect(await screen.findByText(/doğrulanmış bilgi bulunamadı/)).toBeInTheDocument();
    expect(screen.getByText(/bir ustaya veya servise/)).toBeInTheDocument();
  });

  it("ayırt edici soru yanıtlarını gönderir", async () => {
    const question = {
      id: "symptom.window_issue",
      text: "Şu belirti de var mı: Cam?",
      options: [
        { id: "yes", label: "Evet" },
        { id: "no", label: "Hayır" },
      ],
    };
    const calls = mockApi(({ body }) =>
      Object.keys((body?.answers as object) ?? {}).length
        ? evaluationFixture()
        : evaluationFixture({
            status: "insufficient_data",
            message: "Yeterli bilgi yok.",
            possible_causes: [],
            need_more_information: [question],
          }),
    );
    const user = setup();
    await user.click(screen.getByRole("button", { name: "Olası nedenleri değerlendir" }));
    await user.click(await screen.findByLabelText("Evet"));
    await user.click(screen.getByRole("button", { name: "Yanıtlarla yeniden değerlendir" }));
    expect(await screen.findByText("1. SENTETİK Örnek Kayıt")).toBeInTheDocument();
    expect(calls.at(-1)?.body).toEqual({
      fault_codes: [],
      answers: { "symptom.window_issue": "yes" },
    });
  });

  it("ustaya aktar özetini açar ve kopyalar", async () => {
    mockApi(() => evaluationFixture());
    const user = setup();
    await user.click(screen.getByRole("button", { name: "Olası nedenleri değerlendir" }));
    await user.click(await screen.findByRole("button", { name: "Ustaya aktar" }));
    const dialog = screen.getByRole("dialog", { name: "Ustaya aktar" });
    const summary = within(dialog).getByLabelText<HTMLTextAreaElement>("Vaka özeti");
    expect(summary.value).toContain("Olası neden: SENTETİK Örnek Kayıt");
    await user.click(within(dialog).getByRole("button", { name: "Özeti kopyala" }));
    expect(await within(dialog).findByText("Özet kopyalandı")).toBeInTheDocument();
  });

  it("engellenen yanıtta neden göstermez", async () => {
    mockApi(() =>
      evaluationFixture({
        status: "blocked",
        safety: emergencyTriage,
        possible_causes: [causeFixture()],
      }),
    );
    const user = setup();
    await user.click(screen.getByRole("button", { name: "Olası nedenleri değerlendir" }));
    expect(await screen.findByText("Acil durum: hemen durun")).toBeInTheDocument();
    expect(screen.queryByText(/SENTETİK Örnek Kayıt/)).toBeNull();
  });

  it("kritik vakada panel gösterilmez", async () => {
    mockApi(({ path }) => {
      if (path === "/diagnostic-cases/c1") return caseFixture({ triage: emergencyTriage });
      if (path === "/diagnostic-cases/symptom-catalog") return symptomCatalog;
      if (path === "/vehicles/car1") return vehicleFixture();
      return undefined;
    });
    const user = userEvent.setup();
    render(<CaseDetail caseId="c1" />);
    await user.click(await screen.findByRole("button", { name: "Uyarıyı okudum, vakayı göster" }));
    expect(screen.queryByText("Olası nedenler")).toBeNull();
  });
});
