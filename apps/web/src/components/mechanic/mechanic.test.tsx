import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { mockApi, page } from "@/components/vehicles/testApi";
import { plainText, type ShareScope } from "@/lib/mechanic";
import { AssignmentManager } from "./AssignmentManager";
import { MechanicCaseDetail } from "./MechanicCaseDetail";
import { MechanicPanel } from "./MechanicPanel";
import { MechanicReview } from "./MechanicReview";
import { OwnerHandover } from "./OwnerHandover";
import {
  mechanicCaseFixture,
  messageFixture,
  outcomeFixture,
  ownerAssignmentFixture,
  profileFixture,
} from "./testMechanic";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

afterEach(() => {
  vi.unstubAllGlobals();
  push.mockReset();
});

const fail = (status: number, message: string) => Response.json({ code: "x", message }, { status });

describe("plainText", () => {
  it("kaçışlanmış metni tek seferde çözer", () => {
    expect(plainText("&amp;lt;b&amp;gt; &lt;i&gt; &quot;&#x27;")).toBe("&lt;b&gt; <i> \"'");
  });
});

describe("MechanicPanel", () => {
  it("vaka kutusunu gösterir", async () => {
    mockApi(({ path }) => {
      if (path === "/mechanic/profile") return profileFixture();
      if (path === "/mechanic/cases") return page([mechanicCaseFixture()]);
    });
    render(<MechanicPanel />);
    expect(screen.getByText("Usta paneli yükleniyor…")).toBeInTheDocument();
    const link = await screen.findByRole("link", { name: /Sentetik Marka A/ });
    expect(link).toHaveAttribute("href", "/usta/vakalar/c1");
  });

  it("boş vaka kutusunu gösterir", async () => {
    mockApi(({ path }) => {
      if (path === "/mechanic/profile") return profileFixture();
      if (path === "/mechanic/cases") return page([]);
    });
    render(<MechanicPanel />);
    expect(await screen.findByText("Vaka kutunuz boş")).toBeInTheDocument();
  });

  it("doğrulanmamış ustaya vaka kutusunu göstermez", async () => {
    const calls = mockApi(({ path }) =>
      path === "/mechanic/profile" ? profileFixture({ verification_status: "pending" }) : undefined,
    );
    render(<MechanicPanel />);
    expect(await screen.findByText("Doğrulama bekliyor")).toBeInTheDocument();
    expect(screen.getByText("Doğrulama belgeleri")).toBeInTheDocument();
    expect(calls.some((call) => call.path === "/mechanic/cases")).toBe(false);
  });

  it("profil yoksa oluşturma formunu açar", async () => {
    const calls = mockApi(({ path, method }) =>
      path === "/mechanic/profile" && method === "POST"
        ? profileFixture({ verification_status: "pending", documents: [] })
        : undefined,
    );
    const user = userEvent.setup();
    render(<MechanicPanel />);
    await user.type(await screen.findByLabelText("Deneyim ve yetkinlik özeti"), "SENTETİK");
    await user.click(screen.getByLabelText("Motor"));
    await user.click(screen.getByRole("button", { name: "Profili kaydet" }));
    expect(await screen.findByText("Doğrulama bekliyor")).toBeInTheDocument();
    expect(calls.at(-1)?.body).toEqual({
      credentials_summary: "SENTETİK",
      specialties: ["engine"],
    });
  });

  it("hatayı gösterir", async () => {
    mockApi(() => fail(500, "Sunucu hatası."));
    render(<MechanicPanel />);
    expect(await screen.findByText("Sunucu hatası.")).toBeInTheDocument();
  });
});

describe("MechanicCaseDetail", () => {
  it("vakayı kabul eder, mesaj gönderir ve sonuç girer", async () => {
    let current = mechanicCaseFixture();
    const calls = mockApi(({ path, method, body }) => {
      if (path === "/mechanic/cases/c1" && method === "PATCH") {
        current = mechanicCaseFixture({ status: "accepted", can_message: true });
        return current;
      }
      if (path === "/mechanic/cases/c1") return current;
      if (path === "/mechanic/cases/c1/messages" && method === "POST") {
        return messageFixture({
          id: "msg2",
          mine: true,
          sender: "mechanic",
          kind: "question",
          body: "Ne zaman?",
        });
      }
      if (path === "/mechanic/cases/c1/messages") return page([messageFixture()]);
      if (path === "/mechanic/cases/c1/fault-options") {
        return [{ fault_id: "f1", title: "SENTETİK Arıza", is_synthetic: true }];
      }
      if (path === "/mechanic/cases/c1/repair-outcome" && body) {
        current = mechanicCaseFixture({ status: "completed", outcome: outcomeFixture() });
        return current.outcome;
      }
    });
    const user = userEvent.setup();
    const { container } = render(<MechanicCaseDetail caseId="c1" />);

    await user.click(await screen.findByRole("button", { name: "Vakayı kabul et" }));
    expect(await screen.findByText("Vakayı kabul ettiniz.")).toBeInTheDocument();
    expect(screen.getAllByText("Araç sahibi bu bilgiyi paylaşmadı.")).toHaveLength(2);

    expect(await screen.findByText("<img src=x onerror=alert(1)> Merhaba")).toBeInTheDocument();
    expect(container.querySelector("img")).toBeNull();

    await user.selectOptions(screen.getByLabelText("Mesaj türü"), "question");
    await user.type(screen.getByLabelText("Mesajınız"), "Ne zaman?");
    await user.click(screen.getByRole("button", { name: "Gönder" }));
    expect(await screen.findByText("Mesajınız gönderildi.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      body: "Ne zaman?",
      kind: "question",
    });

    await user.click(screen.getByRole("button", { name: "Sonucu kaydet" }));
    expect(screen.getAllByText("Bu alan zorunludur.")).toHaveLength(2);

    await screen.findByRole("option", { name: "SENTETİK Arıza" });
    await user.selectOptions(screen.getByLabelText("Bilgi tabanı kaydı (isteğe bağlı)"), "f1");
    await user.type(screen.getByLabelText("Teşhis"), "SENTETİK teşhis");
    await user.type(screen.getByLabelText("İş özeti"), "SENTETİK iş");
    await user.type(screen.getByLabelText("Kullanılan parçalar (isteğe bağlı)"), "Filtre");
    await user.click(screen.getByLabelText("Arıza giderildi"));
    await user.click(screen.getByRole("button", { name: "Sonucu kaydet" }));
    expect(await screen.findByText("Araç sahibinin teyidi bekleniyor")).toBeInTheDocument();
    expect(calls.find((c) => c.path.endsWith("/repair-outcome"))?.body).toEqual({
      confirmed_fault_id: "f1",
      diagnosis_summary: "SENTETİK teşhis",
      work_summary: "SENTETİK iş",
      parts: [{ name: "Filtre", quantity: 1 }],
      resolved: true,
    });
  });

  it("erişim kalkınca içeriği gizler", async () => {
    mockApi(({ path, method }) => {
      if (path === "/mechanic/cases/c1") {
        return mechanicCaseFixture({ status: "accepted", can_message: true });
      }
      if (path.endsWith("/messages") && method === "POST") return fail(404, "Kaynak bulunamadı.");
      if (path.endsWith("/messages")) return page([]);
      if (path.endsWith("/fault-options")) return [];
    });
    const user = userEvent.setup();
    render(<MechanicCaseDetail caseId="c1" />);
    await user.type(await screen.findByLabelText("Mesajınız"), "Merhaba");
    await user.click(screen.getByRole("button", { name: "Gönder" }));
    expect(await screen.findByText("Vakaya erişilemiyor")).toBeInTheDocument();
    expect(screen.queryByText("SENTETİK açıklama")).not.toBeInTheDocument();
  });

  it("rate limit hatasını gösterir", async () => {
    mockApi(({ path, method }) => {
      if (path === "/mechanic/cases/c1") {
        return mechanicCaseFixture({ status: "accepted", can_message: true });
      }
      if (path.endsWith("/messages") && method === "POST") return fail(429, "Çok fazla istek.");
      if (path.endsWith("/messages")) return page([]);
      if (path.endsWith("/fault-options")) return [];
    });
    const user = userEvent.setup();
    render(<MechanicCaseDetail caseId="c1" />);
    await user.type(await screen.findByLabelText("Mesajınız"), "Merhaba");
    await user.click(screen.getByRole("button", { name: "Gönder" }));
    expect(await screen.findByText("Çok fazla istek.")).toBeInTheDocument();
    expect(screen.getByLabelText("Mesajınız")).toHaveValue("Merhaba");
  });
});

describe("OwnerHandover", () => {
  const BASE = "/diagnostic-cases/c1/assignments";

  it("boş ve hata durumlarını gösterir", async () => {
    let broken = true;
    mockApi(({ path }) =>
      path === BASE ? (broken ? fail(500, "Sunucu hatası.") : []) : undefined,
    );
    const user = userEvent.setup();
    render(<OwnerHandover caseId="c1" />);
    expect(screen.getByText("Usta bilgileri yükleniyor…")).toBeInTheDocument();
    expect(await screen.findByText("Sunucu hatası.")).toBeInTheDocument();
    broken = false;
    await user.click(screen.getByRole("button", { name: "Tekrar dene" }));
    expect(await screen.findByText("Henüz usta atanmadı")).toBeInTheDocument();
  });

  it("paylaşımı açar ve geri alır", async () => {
    const calls = mockApi(({ path, body }) => {
      if (path === BASE) return [ownerAssignmentFixture()];
      if (path === `${BASE}/a1/shares`) return ownerAssignmentFixture(body?.scopes as ShareScope[]);
    });
    const user = userEvent.setup();
    render(<OwnerHandover caseId="c1" />);
    await user.click(await screen.findByLabelText("Belirtiler"));
    await user.click(screen.getByLabelText("İletişim"));
    await user.click(screen.getByRole("button", { name: "İzinleri kaydet" }));
    expect(await screen.findByText("Paylaşım izinleriniz kaydedildi.")).toBeInTheDocument();
    expect(calls.at(-1)?.body).toEqual({
      scopes: ["symptoms", "contact"],
      policy_version: "case-share-v1",
    });
    await user.click(screen.getByRole("button", { name: "Tüm izinleri geri al" }));
    expect(await screen.findByText(/Tüm paylaşım izinleri geri alındı/)).toBeInTheDocument();
    expect(calls.at(-1)?.body?.scopes).toEqual([]);
    expect(screen.getByLabelText("İletişim")).not.toBeChecked();
  });

  it("onarım sonucunu teyit eder", async () => {
    const item = ownerAssignmentFixture(["symptoms"], {
      status: "completed",
      outcome: outcomeFixture(),
    });
    mockApi(({ path }) => {
      if (path === BASE) return [item];
      if (path.endsWith("/messages")) return page([]);
      if (path.endsWith("/decision")) {
        return { ...item, outcome: outcomeFixture({ customer_confirmed: true }) };
      }
    });
    const user = userEvent.setup();
    render(<OwnerHandover caseId="c1" />);
    await user.click(await screen.findByRole("button", { name: "Sonucu teyit et" }));
    expect(await screen.findByText("Onarım sonucunu teyit ettiniz.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sonucu teyit et" })).not.toBeInTheDocument();
  });
});

describe("yönetim ekranları", () => {
  it("servis yöneticisi usta atar", async () => {
    const base = "/service-management/branches/b1";
    const assignments: unknown[] = [];
    mockApi(({ path, method }) => {
      if (path === "/service-management/branches") {
        return page([{ id: "b1", name: "SENTETİK Şube A1", city: "İl", district: "İlçe" }]);
      }
      if (path === `${base}/mechanics`) {
        return page([
          {
            mechanic_id: "m1",
            name: "SENTETİK Usta",
            verification_status: "verified",
            specialties: [],
            assignable: true,
          },
        ]);
      }
      if (path === `${base}/appointments`) {
        return page([
          {
            id: "r1",
            branch_id: "b1",
            requested_at: "2026-12-30T09:00:00Z",
            confirmed_at: null,
            status: "requested",
            shared_items: [],
            created_at: "2026-12-29T09:00:00Z",
          },
        ]);
      }
      if (path === `${base}/assignments`) return page(assignments);
      if (path === `${base}/appointments/r1/assignments` && method === "POST") {
        const created = {
          id: "a1",
          appointment_id: "r1",
          mechanic_name: "SENTETİK Usta",
          status: "offered",
        };
        assignments.push(created);
        return created;
      }
    });
    const user = userEvent.setup();
    render(<AssignmentManager />);
    await user.selectOptions(await screen.findByLabelText("Atanacak usta"), "m1");
    await user.click(screen.getByRole("button", { name: "Ustaya ata" }));
    expect(await screen.findByRole("button", { name: "Atamayı iptal et" })).toBeInTheDocument();
  });

  it("yönetici ustayı doğrular", async () => {
    mockApi(({ path, method }) => {
      if (path === "/admin/mechanics")
        return page([profileFixture({ verification_status: "pending" })]);
      if (path === "/admin/mechanics/m1" && method === "PATCH") return profileFixture();
    });
    const user = userEvent.setup();
    render(<MechanicReview />);
    await user.click(await screen.findByRole("button", { name: "Doğrula" }));
    expect(await screen.findByText("Usta doğrulandı.")).toBeInTheDocument();
  });
});
