import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { DataTable, type TableColumn, type TableFilter } from "./DataTable";

interface Row {
  id: string;
  name: string;
  km: number | null;
  status: "verified" | "pending";
}

const rows: Row[] = [
  { id: "1", name: "Şahin", km: 9000, status: "verified" },
  { id: "2", name: "İnci", km: null, status: "pending" },
  { id: "3", name: "Çelik", km: 120000, status: "verified" },
];

const columns: TableColumn<Row>[] = [
  { key: "name", header: "Ad", primary: true, sortValue: (r) => r.name, cell: (r) => r.name },
  { key: "km", header: "Kilometre", sortValue: (r) => r.km, cell: (r) => r.km ?? "Girilmedi" },
];

const filters: TableFilter<Row>[] = [
  {
    label: "Doğrulama",
    options: [
      { value: "verified", label: "Doğrulandı" },
      { value: "pending", label: "Bekliyor" },
    ],
    matches: (row, value) => row.status === value,
  },
];

const table = (items = rows) => (
  <DataTable
    caption="Araçlar"
    rows={items}
    columns={columns}
    rowKey={(row) => row.id}
    searchText={(row) => row.name}
    filters={filters}
  />
);

const names = () =>
  screen
    .getAllByRole("row")
    .slice(1)
    .map((row) => within(row).getAllByRole("cell")[0]?.textContent);

describe("DataTable", () => {
  it("Türkçe sıralar, yönü değiştirir ve boş değerleri sonda tutar", async () => {
    const user = userEvent.setup();
    render(table());
    expect(names()).toEqual(["Şahin", "İnci", "Çelik"]);

    await user.click(screen.getByRole("button", { name: "Ad" }));
    expect(names()).toEqual(["Çelik", "İnci", "Şahin"]);
    expect(screen.getByRole("columnheader", { name: "Ad" })).toHaveAttribute(
      "aria-sort",
      "ascending",
    );

    await user.click(screen.getByRole("button", { name: "Kilometre" }));
    expect(names()).toEqual(["Şahin", "Çelik", "İnci"]);
    await user.click(screen.getByRole("button", { name: "Kilometre" }));
    expect(names()).toEqual(["Çelik", "Şahin", "İnci"]);
  });

  it("arar, filtreler ve eşleşme yoksa bildirir", async () => {
    const user = userEvent.setup();
    render(table());
    await user.type(screen.getByLabelText("Listede ara"), "inci");
    expect(names()).toEqual(["İnci"]);
    expect(screen.getByText("1 / 3 kayıt")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Doğrulama"), "verified");
    expect(screen.getByText(/Ölçütlere uyan kayıt yok/)).toBeInTheDocument();
    await user.clear(screen.getByLabelText("Listede ara"));
    expect(names()).toEqual(["Şahin", "Çelik"]);
  });

  it("tek kayıtta arama ve sıralama göstermez", () => {
    render(table(rows.slice(0, 1)));
    expect(screen.queryByLabelText("Listede ara")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
    expect(names()).toEqual(["Şahin"]);
  });
});
