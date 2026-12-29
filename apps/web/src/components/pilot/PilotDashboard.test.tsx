import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { mockApi } from "@/components/vehicles/testApi";
import { formatKpi, type PilotDashboardData } from "@/lib/pilot";
import { AnalyticsConsentCard } from "./AnalyticsConsentCard";
import { PilotDashboard, PilotPage } from "./PilotDashboard";
import { SatisfactionCard } from "./SatisfactionCard";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const KPIS = "/admin/pilot/kpis";
const noContent = () => new Response(null, { status: 204 });
const consent = {
  purpose: "analytics",
  granted: false,
  granted_at: null,
  policy_version: "analytics-v1",
};

const empty: PilotDashboardData = {
  generated_at: "2026-01-10T00:00:00Z",
  start: null,
  end: null,
  event_count: 0,
  participant_count: 0,
  kpis: [],
};

const filled: PilotDashboardData = {
  ...empty,
  event_count: 12,
  participant_count: 3,
  kpis: [
    {
      key: "misrouting_rate",
      label: "Yanlış yönlendirme oranı",
      unit: "ratio",
      value: 0.25,
      numerator: 1,
      sample_size: 4,
      target: null,
    },
    {
      key: "triage_misses",
      label: "Güvenlik triyajı kaçırma",
      unit: "count",
      value: 1,
      numerator: 1,
      sample_size: 2,
      target: 0,
    },
    {
      key: "top3_hit_rate",
      label: "Top-3 isabet",
      unit: "ratio",
      value: null,
      numerator: 0,
      sample_size: 0,
      target: null,
    },
  ],
};

describe("PilotDashboard", () => {
  it("yükleniyor ve boş durumunu gösterir", async () => {
    mockApi(({ path }) => (path === KPIS ? empty : undefined));
    render(<PilotDashboard />);
    expect(screen.getByText("Pilot göstergeleri yükleniyor…")).toBeInTheDocument();
    expect(await screen.findByText("Henüz pilot verisi yok")).toBeInTheDocument();
  });

  it("hatadan sonra yeniden dener ve göstergeleri gösterir", async () => {
    let fail = true;
    mockApi(({ path }) => {
      if (path !== KPIS) return undefined;
      if (fail) return Response.json({ code: "x", message: "Sunucu hatası." }, { status: 500 });
      return filled;
    });
    const user = userEvent.setup();
    render(<PilotDashboard />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Sunucu hatası.");
    fail = false;
    await user.click(screen.getByRole("button", { name: "Tekrar dene" }));
    expect(await screen.findByText("Pilot göstergeleri güncellendi.")).toBeInTheDocument();
    expect(screen.getByText("%25")).toBeInTheDocument();
    expect(screen.getByText("1 / 4")).toBeInTheDocument();
    expect(screen.getByText("Veri yok")).toBeInTheDocument();
    expect(screen.getAllByText("Karar bekliyor")).toHaveLength(2);
    expect(screen.getByText("Güvenlik triyajı kaçırma kaydı var")).toBeInTheDocument();
  });

  it("dönem seçer ve inceleme kaydeder", async () => {
    const calls = mockApi(({ path }) => {
      if (path === KPIS) return filled;
      if (path === "/admin/pilot/cases/c1/reviews") return noContent();
    });
    const user = userEvent.setup();
    render(<PilotDashboard />);
    await screen.findByText("%25");
    await user.selectOptions(screen.getByLabelText("Dönem"), "week");
    await screen.findByText("%25");
    expect(calls.some((call) => call.path === KPIS && call.query.has("start"))).toBe(true);

    await user.type(screen.getByLabelText(/Vaka kimliği/), "c1");
    await user.selectOptions(screen.getByLabelText(/İnceleme türü/), "triage");
    await user.selectOptions(screen.getByLabelText(/Sonuç/), "failed");
    await user.click(screen.getByRole("button", { name: "İncelemeyi kaydet" }));
    expect(await screen.findByText("İnceleme kaydedildi.")).toBeInTheDocument();
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({
      kind: "triage",
      failed: true,
    });
  });

  it("yönetici olmayan kullanıcıya kapalıdır", async () => {
    const calls = mockApi(({ path }) =>
      path === "/auth/me"
        ? { id: "u1", name: "S", email: "s@example.com", roles: ["vehicle_owner"] }
        : undefined,
    );
    render(<PilotPage />);
    expect(await screen.findByText("Yetkiniz yok")).toBeInTheDocument();
    expect(calls.some((call) => call.path === KPIS)).toBe(false);
  });

  it("birimleri biçimlendirir", () => {
    expect(formatKpi("seconds", 30)).toBe("30 sn");
    expect(formatKpi("seconds", 1500)).toBe("25 dk");
    expect(formatKpi("seconds", 7200)).toBe("2 sa");
    expect(formatKpi("score", 4.5)).toBe("4,5 / 5");
  });
});

describe("Analitik izni ve memnuniyet", () => {
  it("izni açar ve kapatır", async () => {
    const calls = mockApi(({ path, method }) => {
      if (path !== "/consents/analytics") return undefined;
      if (method === "POST") return { ...consent, granted: true };
      if (method === "DELETE") return noContent();
    });
    const user = userEvent.setup();
    render(<AnalyticsConsentCard />);
    expect(await screen.findByText("Durum: Kapalı")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "İzin ver" }));
    expect(await screen.findByText("Durum: Açık")).toBeInTheDocument();
    expect(calls.at(-1)?.body).toEqual({ granted: true, policy_version: "analytics-v1" });
    await user.click(screen.getByRole("button", { name: "İzni kapat" }));
    expect(await screen.findByText("Durum: Kapalı")).toBeInTheDocument();
  });

  it("izin kapalıyken memnuniyet kartını gizler", async () => {
    const calls = mockApi();
    const { container } = render(<SatisfactionCard caseId="c1" />);
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    expect(container).toBeEmptyDOMElement();
  });

  it("izin açıkken puanı gönderir", async () => {
    const calls = mockApi(({ path }) => {
      if (path === "/consents/analytics") return { ...consent, granted: true };
      if (path === "/diagnostic-cases/c1/satisfaction") return noContent();
    });
    const user = userEvent.setup();
    render(<SatisfactionCard caseId="c1" />);
    await user.selectOptions(await screen.findByLabelText(/Bu vakadaki deneyiminiz/), "4");
    await user.click(screen.getByRole("button", { name: "Gönder" }));
    expect(await screen.findByText("Değerlendirmeniz kaydedildi.")).toBeInTheDocument();
    expect(calls.at(-1)?.body).toEqual({ score: 4 });
  });
});
