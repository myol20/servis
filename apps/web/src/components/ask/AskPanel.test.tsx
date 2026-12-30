import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  causeFixture,
  cautionTriage,
  emergencyTriage,
  triageFixture,
} from "@/components/cases/testCases";
import { mockApi, page, vehicleFixture } from "@/components/vehicles/testApi";
import type { AskAnswer } from "@/lib/ask";
import { AskPanel } from "./AskPanel";

afterEach(() => {
  vi.unstubAllGlobals();
});

function answerFixture(overrides: Partial<AskAnswer> = {}): AskAnswer {
  return {
    vehicle: {
      id: "car1",
      label: "Sentetik Marka A Model 1 2020",
      mileage_km: 50000,
      variant_verified: true,
    },
    status: "evaluated",
    answer_source: "local",
    reply: ["Kayıtlara baktım."],
    next_step: "Bir usta tarafından doğrulanması gerekir.",
    safety: triageFixture({ safe_checks: [] }),
    matches: [{ ...causeFixture(), seen_before: true }],
    questions: [],
    disclaimer: "Bu çıktı ön değerlendirmedir; kesin teşhis değildir.",
    engine_version: "1.0.0+test",
    kb_version: "kb-000001",
    ...overrides,
  };
}

const blockedAnswer = answerFixture({
  status: "blocked",
  reply: ["Burada duralım."],
  next_step: emergencyTriage.support,
  // Matches and checks must stay hidden even if a faulty response carried them.
  safety: { ...emergencyTriage, safe_checks: ["SENTETİK kontrol"] },
});

function api(answers: unknown[], vehicles = [vehicleFixture()]) {
  const queue = [...answers];
  return mockApi(({ method, path }) => {
    if (path === "/vehicles") return page(vehicles);
    if (method === "POST" && path.endsWith("/ask")) return queue.shift();
    return undefined;
  });
}

async function askQuestion(user: ReturnType<typeof userEvent.setup>, text: string) {
  await user.type(await screen.findByRole("textbox"), text);
  await user.click(screen.getByRole("button", { name: "Ustaya sor" }));
}

describe("AskPanel", () => {
  it("araç yoksa araç eklemeye yönlendirir", async () => {
    api([], []);
    render(<AskPanel />);
    expect(await screen.findByText("Önce bir araç ekleyin")).toBeInTheDocument();
  });

  it("boş soruyu göndermez ve örnek soruyu alana yazar", async () => {
    const calls = api([]);
    const user = userEvent.setup();
    render(<AskPanel />);
    await user.click(await screen.findByRole("button", { name: "Ustaya sor" }));
    expect(screen.getByText("Bir soru yazın.")).toBeInTheDocument();
    expect(calls.some((call) => call.method === "POST")).toBe(false);
    await user.click(screen.getByRole("button", { name: "Araç sabahları zor çalışıyor" }));
    expect(screen.getByLabelText("Sorunuz")).toHaveValue("Araç sabahları zor çalışıyor");
  });

  it("yanıtta araç, güven bandı, kaynak, kronik eşleşme ve sonraki adımı gösterir", async () => {
    const calls = api([answerFixture()]);
    const user = userEvent.setup();
    render(<AskPanel vehicleId="car1" />);
    await askQuestion(user, "Klima soğutmuyor");

    const card = await screen.findByRole("article", { name: "Usta yanıtı" });
    expect(within(card).getByText("Otomatik yanıt")).toBeInTheDocument();
    expect(within(card).getByText(/Sentetik Marka A Model 1 2020 · 50\.000 km/)).toBeVisible();
    expect(within(card).getByText("Güven: Orta")).toBeInTheDocument();
    expect(within(card).getByText("Kronik Arıza")).toBeInTheDocument();
    expect(within(card).getByText(/SENTETİK Kaynak/)).toBeInTheDocument();
    expect(within(card).getByText("Bir usta tarafından doğrulanması gerekir.")).toBeVisible();
    expect(card.textContent).not.toMatch(/%|yüzde/i);
    expect(calls.at(-1)).toMatchObject({
      path: "/vehicles/car1/ask",
      body: { question: "Klima soğutmuyor", history: [], answers: {} },
    });
  });

  it("kritik soruda tam ekran uyarı açar, neden ve kontrol göstermez, konuyu kapatır", async () => {
    api([blockedAnswer]);
    const user = userEvent.setup();
    render(<AskPanel />);
    await askQuestion(user, "Fren tutmuyor");

    const alert = await screen.findByRole("alertdialog", { name: "Acil durum: hemen durun" });
    expect(within(alert).getByRole("link", { name: "112'yi ara" })).toHaveAttribute(
      "href",
      "tel:112",
    );
    await user.click(within(alert).getByRole("button", { name: "Uyarıyı okudum, yanıtı göster" }));

    const card = screen.getByRole("article", { name: "Usta yanıtı" });
    expect(within(card).getByText("Aracı güvenli bir yerde durdurun.")).toBeInTheDocument();
    expect(within(card).queryByText(/SENTETİK/)).toBeNull();
    expect(within(card).queryByText("Yapabileceğiniz güvenli kontroller")).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Yeni konu başlat" }));
    expect(screen.getByLabelText("Sorunuz")).toHaveValue("");
  });

  it("ek soru yanıtını aynı soruyla, devam sorusunu geçmişle gönderir", async () => {
    const calls = api([
      answerFixture({
        status: "safety_questions_pending",
        safety: cautionTriage,
        matches: [],
        questions: cautionTriage.follow_up_questions,
      }),
      answerFixture(),
      answerFixture(),
    ]);
    const user = userEvent.setup();
    render(<AskPanel />);
    await askQuestion(user, "Koku var");
    expect(await screen.findByText("Güvenlik sorusu")).toBeInTheDocument();
    await user.click(screen.getByLabelText("Hiçbiri"));
    await user.click(screen.getByRole("button", { name: "Yanıtları gönder" }));
    expect(await screen.findByText("Güven: Orta")).toBeInTheDocument();
    expect(screen.getAllByRole("article", { name: "Usta yanıtı" })).toHaveLength(1);

    await askQuestion(user, "Peki klima?");
    expect(await screen.findAllByRole("article", { name: "Usta yanıtı" })).toHaveLength(2);
    expect(calls.filter((call) => call.method === "POST").map((call) => call.body)).toEqual([
      { question: "Koku var", history: [], answers: {} },
      { question: "Koku var", history: [], answers: { smell_type: "other" } },
      { question: "Peki klima?", history: ["Koku var"], answers: { smell_type: "other" } },
    ]);
  });

  it("hata olursa soruyu korur", async () => {
    api([Response.json({ code: "x", message: "Çok fazla istek." }, { status: 429 })]);
    const user = userEvent.setup();
    render(<AskPanel />);
    await askQuestion(user, "Klima");
    expect(await screen.findByText("Çok fazla istek.")).toBeInTheDocument();
    expect(screen.getByLabelText("Sorunuz")).toHaveValue("Klima");
  });
});
