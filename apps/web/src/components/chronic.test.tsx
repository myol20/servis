import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CaseDetail } from "@/components/cases/CaseDetail";
import { CaseList } from "@/components/cases/CaseList";
import { caseFixture, symptomCatalog } from "@/components/cases/testCases";
import { MechanicPanel } from "@/components/mechanic/MechanicPanel";
import { mechanicCaseFixture, profileFixture } from "@/components/mechanic/testMechanic";
import { mockApi, page, vehicleFixture } from "@/components/vehicles/testApi";
import { VehicleProfile } from "@/components/vehicles/VehicleProfile";
import type { ChronicFault } from "@/lib/chronic";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

afterEach(() => {
  vi.unstubAllGlobals();
});

const fault: ChronicFault = {
  fault_id: "f1",
  title: "SENTETİK Klima kaydı",
  note: "SENTETİK demo notu.",
  is_synthetic: true,
};
const cases = [
  caseFixture({ description: "Klima soğutmuyor", chronic_fault: fault }),
  caseFixture({ id: "c2", description: "Tüketim arttı" }),
];

async function filterChronic(table: HTMLElement) {
  const user = userEvent.setup();
  expect(within(table).getAllByRole("row")).toHaveLength(3);
  const scope = table.parentElement as HTMLElement;
  await user.selectOptions(within(scope).getByLabelText("Kronik arıza"), "yes");
  const filtered = within(scope).getByRole("table");
  expect(within(filtered).getAllByRole("row")).toHaveLength(2);
  expect(within(filtered).getByText("Kronik Arıza")).toBeInTheDocument();
}

describe("kronik arıza gösterimi", () => {
  it("vaka geçmişinde rozet ve filtre gösterir", async () => {
    mockApi(({ path }) => {
      if (path === "/diagnostic-cases") return page(cases);
      if (path === "/vehicles") return page([vehicleFixture()]);
    });
    render(<CaseList />);
    await filterChronic(await screen.findByRole("table", { name: "Vakalarım" }));
  });

  it("araç profilinde vaka ve bakım kayıtlarını filtreler", async () => {
    const record = {
      id: "r1",
      vehicle_id: "car1",
      performed_on: "2026-01-01",
      mileage_km: 1000,
      maintenance_type: "battery",
      notes: "SENTETİK not",
      chronic_fault: fault,
    };
    const calls = mockApi(({ path }) => {
      if (path === "/vehicles/car1") return vehicleFixture();
      if (path === "/diagnostic-cases") return page(cases);
      if (path.endsWith("/mileage-history")) return page([]);
      if (path.endsWith("/maintenance-records")) {
        return page([record, { ...record, id: "r2", chronic_fault: null }]);
      }
    });
    render(<VehicleProfile vehicleId="car1" />);
    await filterChronic(await screen.findByRole("table", { name: "Vaka geçmişi" }));
    await filterChronic(await screen.findByRole("table", { name: "Bakım geçmişi" }));
    const request = calls.find((call) => call.path === "/diagnostic-cases");
    expect(request?.query.get("vehicle_id")).toBe("car1");
    expect(screen.getByRole("link", { name: "Ustaya Sor" })).toHaveAttribute(
      "href",
      "/ustaya-sor?arac=car1",
    );
  });

  it("vaka ayrıntısında demo etiketiyle kısa notu gösterir", async () => {
    mockApi(({ path }) => {
      if (path === "/diagnostic-cases/symptom-catalog") return symptomCatalog;
      if (path === "/diagnostic-cases/c1") return cases[0];
      if (path === "/vehicles/car1") return vehicleFixture();
    });
    render(<CaseDetail caseId="c1" />);
    expect(await screen.findByText("SENTETİK demo notu.")).toBeInTheDocument();
    expect(screen.getByText("Demo verisi")).toBeInTheDocument();
  });

  it("usta kutusunda rozet ve filtre gösterir", async () => {
    mockApi(({ path }) => {
      if (path === "/mechanic/profile") return profileFixture();
      if (path === "/mechanic/cases") {
        return page([
          mechanicCaseFixture({ chronic_fault: fault }),
          mechanicCaseFixture({ case_id: "c2", assignment_id: "a2" }),
        ]);
      }
    });
    render(<MechanicPanel />);
    await filterChronic(await screen.findByRole("table", { name: "Vaka kutusu" }));
  });
});
