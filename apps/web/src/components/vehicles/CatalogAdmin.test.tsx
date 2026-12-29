import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CatalogAdmin } from "./CatalogAdmin";
import { mockApi, page } from "./testApi";

afterEach(() => {
  vi.unstubAllGlobals();
});

const request = {
  id: "r1",
  vehicle_id: "car1",
  reason: "unsure",
  selection: { make_id: "a", make_name: "Sentetik Marka A", model_id: "m1", model_name: "Model 1" },
  details: null,
  status: "pending",
  variant_id: null,
  review_note: null,
  created_at: "2026-01-01T00:00:00Z",
};

describe("CatalogAdmin", () => {
  it("içe aktarmadan önce dry-run raporu gösterir", async () => {
    const calls = mockApi(({ path, body }) => {
      if (path === "/admin/variant-requests") return page([]);
      if (path === "/admin/vehicle-catalog/import") {
        const dryRun = body?.dry_run === true;
        return {
          dry_run: dryRun,
          total_rows: 2,
          valid_rows: 1,
          created_rows: dryRun ? 0 : 1,
          failed_rows: 1,
          errors: [{ row: 3, field: "model_year", code: "invalid_value", message: "Hatalı yıl." }],
        };
      }
      return undefined;
    });
    const user = userEvent.setup();
    render(<CatalogAdmin />);

    expect(await screen.findByText("Bekleyen talep yok")).toBeInTheDocument();
    const apply = screen.getByRole("button", { name: "İçe aktar" });
    await user.type(screen.getByLabelText("İçerik"), "make,model");
    expect(apply).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Doğrula (dry-run)" }));
    expect(await screen.findByText("Hatalı yıl.")).toBeInTheDocument();
    await user.click(apply);
    expect(await screen.findByText("İçe aktarma tamamlandı")).toBeInTheDocument();

    const imports = calls.filter((call) => call.path === "/admin/vehicle-catalog/import");
    expect(imports.map((call) => call.body?.dry_run)).toEqual([true, false]);
  });

  it("talebi mevcut varyantla onaylar", async () => {
    let reviewed = false;
    const calls = mockApi(({ method, path }) => {
      if (path === "/admin/variant-requests") return page(reviewed ? [] : [request]);
      if (method === "PATCH" && path === "/admin/variant-requests/r1") {
        reviewed = true;
        return { ...request, status: "approved" };
      }
      return undefined;
    });
    const user = userEvent.setup();
    render(<CatalogAdmin />);

    await user.click(await screen.findByRole("button", { name: "Onayla" }));
    await screen.findByRole("option", { name: /SNT-200/ });
    await user.selectOptions(screen.getByLabelText("Varyant"), "v3");
    await user.click(screen.getByRole("button", { name: "Kararı kaydet" }));

    expect(await screen.findByText("Talep onaylandı.")).toBeInTheDocument();
    expect(calls.find((call) => call.method === "PATCH")?.body).toEqual({
      action: "approve",
      variant_id: "v3",
    });
  });
});
