import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { mockApi, page, vehicleFixture } from "./testApi";
import { VehicleWizard } from "./VehicleWizard";

afterEach(() => {
  vi.unstubAllGlobals();
});

async function options(step: string) {
  const list = await screen.findByRole("list", { name: `${step} seçenekleri` });
  return within(list)
    .getAllByRole("button")
    .map((button) => button.textContent);
}

describe("VehicleWizard", () => {
  it("her adımda yalnızca önceki seçime uyan seçenekleri gösterir ve varyantı kaydeder", async () => {
    const calls = mockApi(({ method, path }) =>
      method === "POST" && path === "/vehicles" ? vehicleFixture() : undefined,
    );
    const user = userEvent.setup();
    render(<VehicleWizard />);

    expect(screen.getByText("Marka seçenekleri yükleniyor…")).toBeInTheDocument();
    expect(await options("Marka")).toEqual(["Sentetik Marka A", "Sentetik Marka B"]);
    await user.click(screen.getByRole("button", { name: "Sentetik Marka A" }));

    expect(await options("Model")).toEqual(["Model 1"]);
    await user.click(screen.getByRole("button", { name: "Model 1" }));

    expect(await options("Model yılı")).toEqual(["2021", "2020"]);
    await user.click(screen.getByRole("button", { name: "2020" }));

    expect(await options("Kasa")).toEqual(["Sentetik Nesil 1 · Sentetik Kasa X"]);
    await user.click(screen.getByRole("button", { name: "Sentetik Nesil 1 · Sentetik Kasa X" }));

    expect(await options("Motor")).toEqual(["SNT-100 · 1400 cm³", "SNT-200 · 1400 cm³"]);
    await user.click(screen.getByRole("button", { name: "SNT-100 · 1400 cm³" }));

    expect(await options("Yakıt")).toEqual(["Benzin"]);
    expect(screen.getByRole("button", { name: "Bilmiyorum" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Benzin" }));

    expect(await options("Şanzıman")).toEqual(["Manuel", "Otomatik"]);
    await user.click(screen.getByRole("button", { name: "Otomatik" }));

    await user.type(screen.getByLabelText("Kilometre (isteğe bağlı)"), "42000");
    await user.click(screen.getByRole("button", { name: "Aracı kaydet" }));

    expect(await screen.findByText("Aracınız kaydedildi.")).toBeInTheDocument();
    const created = calls.find((call) => call.method === "POST" && call.path === "/vehicles");
    expect(created?.body).toMatchObject({
      make_id: "a",
      model_id: "m1",
      model_year: 2020,
      engine_code: "SNT-100",
      transmission: "automatic",
      variant_id: "v2",
      mileage_km: 42000,
    });
    expect(created?.body).not.toHaveProperty("verification_reason");
  });

  it("Bilmiyorum seçildiğinde aracı doğrulama talebiyle gönderir", async () => {
    const calls = mockApi(({ method, path }) =>
      method === "POST" && path === "/vehicles"
        ? vehicleFixture({ variant_id: null, variant: null, variant_status: "pending" })
        : undefined,
    );
    const user = userEvent.setup();
    render(<VehicleWizard />);

    await user.click(await screen.findByRole("button", { name: "Sentetik Marka A" }));
    await options("Model");
    await user.click(screen.getByRole("button", { name: "Bilmiyorum" }));

    expect(screen.getByText("Doğrulama gerekiyor")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Aracı kaydet" }));

    expect(await screen.findByText("Doğrulanmadı")).toBeInTheDocument();
    const created = calls.find((call) => call.method === "POST" && call.path === "/vehicles");
    expect(created?.body).toEqual({ make_id: "a", verification_reason: "unknown" });
  });

  it("gerçek markaları sentetik test markalarından önce listeler", async () => {
    mockApi(({ path }) =>
      path === "/vehicle-catalog/makes"
        ? page([
            { id: "s", name: "Sentetik Marka A", country: null },
            { id: "t", name: "Toyota", country: "Japonya" },
          ])
        : undefined,
    );
    render(<VehicleWizard />);
    expect(await options("Marka")).toEqual(["Toyota", "Sentetik Marka A"]);
  });

  it("katalogda olmayan yılı varyant tahmin etmeden doğrulamaya gönderir", async () => {
    const calls = mockApi(({ method, path }) =>
      method === "POST" && path === "/vehicles"
        ? vehicleFixture({ variant_id: null, variant: null, variant_status: "pending" })
        : undefined,
    );
    const user = userEvent.setup();
    render(<VehicleWizard />);
    await user.click(await screen.findByRole("button", { name: "Sentetik Marka A" }));
    await options("Model");
    await user.click(screen.getByRole("button", { name: "Model 1" }));
    await options("Model yılı");

    const year = screen.getByLabelText("Yılı kendim yazacağım");
    await user.type(year, "1800");
    await user.click(screen.getByRole("button", { name: "Bu yılı kullan" }));
    expect(screen.getByText(/arasında bir yıl girin/)).toBeInTheDocument();

    await user.clear(year);
    await user.type(year, "2004");
    await user.click(screen.getByRole("button", { name: "Bu yılı kullan" }));
    expect(screen.getByText("Doğrulama gerekiyor")).toBeInTheDocument();
    expect(screen.getByLabelText("Model yılı (isteğe bağlı)")).toHaveValue("2004");
    await user.click(screen.getByRole("button", { name: "Aracı kaydet" }));

    expect(await screen.findByText("Doğrulanmadı")).toBeInTheDocument();
    const created = calls.find((call) => call.method === "POST" && call.path === "/vehicles");
    expect(created?.body).toEqual({
      make_id: "a",
      model_id: "m1",
      model_year: 2004,
      verification_reason: "not_listed",
    });
  });

  it("elle yazılan yıl katalogdaysa sonraki adıma geçer", async () => {
    mockApi();
    const user = userEvent.setup();
    render(<VehicleWizard />);
    await user.click(await screen.findByRole("button", { name: "Sentetik Marka A" }));
    await options("Model");
    await user.click(screen.getByRole("button", { name: "Model 1" }));
    await options("Model yılı");
    await user.type(screen.getByLabelText("Yılı kendim yazacağım"), "2020{Enter}");
    expect(await options("Kasa")).toEqual(["Sentetik Nesil 1 · Sentetik Kasa X"]);
  });

  it("araç yaşına göre düşük kilometrede kaydetmeden önce onay ister", async () => {
    const calls = mockApi(({ method, path }) =>
      method === "POST" && path === "/vehicles" ? vehicleFixture() : undefined,
    );
    const posts = () => calls.filter((call) => call.method === "POST");
    const user = userEvent.setup();
    render(<VehicleWizard />);
    await user.click(await screen.findByRole("button", { name: "Bilmiyorum" }));
    await user.type(screen.getByLabelText("Model yılı (isteğe bağlı)"), "2010");
    await user.type(screen.getByLabelText("Kilometre (isteğe bağlı)"), "500");
    await user.click(screen.getByRole("button", { name: "Aracı kaydet" }));

    expect(await screen.findByRole("dialog", { name: "Kilometre düşük görünüyor" })).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Düzelt" }));
    expect(posts()).toHaveLength(0);

    await user.click(screen.getByRole("button", { name: "Aracı kaydet" }));
    await user.click(await screen.findByRole("button", { name: "Onayla ve kaydet" }));
    expect(await screen.findByText("Aracınız kaydedildi.")).toBeInTheDocument();
    expect(posts()).toHaveLength(1);
    expect(posts()[0]?.body).toMatchObject({ model_year: 2010, mileage_km: 500 });
  });

  it("hızlı kilometre seçeneğini forma yazar ve sayı olarak gönderir", async () => {
    const calls = mockApi(({ method, path }) =>
      method === "POST" && path === "/vehicles" ? vehicleFixture() : undefined,
    );
    const user = userEvent.setup();
    render(<VehicleWizard />);
    await user.click(await screen.findByRole("button", { name: "Bilmiyorum" }));
    await user.click(screen.getByRole("button", { name: "150.000 km seç" }));
    expect(screen.getByLabelText("Kilometre (isteğe bağlı)")).toHaveValue("150.000");
    await user.click(screen.getByRole("button", { name: "Aracı kaydet" }));
    expect(await screen.findByText("Aracınız kaydedildi.")).toBeInTheDocument();
    expect(calls.find((call) => call.method === "POST")?.body).toMatchObject({
      mileage_km: 150000,
    });
  });

  it("boş katalogda boş durumu ve Bilmiyorum seçeneğini gösterir", async () => {
    mockApi(({ path }) => (path === "/vehicle-catalog/makes" ? page([]) : undefined));
    render(<VehicleWizard />);
    expect(await screen.findByText("Seçenek bulunamadı")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Bilmiyorum" })).toBeInTheDocument();
  });

  it("yükleme hatasından sonra yeniden dener", async () => {
    let fail = true;
    mockApi(({ path }) =>
      path === "/vehicle-catalog/makes" && fail
        ? Response.json({ code: "x", message: "Katalog hatası." }, { status: 500 })
        : undefined,
    );
    const user = userEvent.setup();
    render(<VehicleWizard />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Katalog hatası.");
    fail = false;
    await user.click(screen.getByRole("button", { name: "Tekrar dene" }));
    expect(await options("Marka")).toHaveLength(2);
  });

  it("kayıt hatasını gösterir ve formu korur", async () => {
    mockApi(({ method }) =>
      method === "POST"
        ? Response.json({ code: "x", message: "Kayıt hatası." }, { status: 503 })
        : undefined,
    );
    const user = userEvent.setup();
    render(<VehicleWizard />);
    await user.click(await screen.findByRole("button", { name: "Bilmiyorum" }));
    await user.click(screen.getByRole("button", { name: "Aracı kaydet" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Kayıt hatası.");
    expect(screen.getByRole("button", { name: "Aracı kaydet" })).toBeInTheDocument();
  });

  it("VIN önerisini kullanıcı seçmeden uygulamaz", async () => {
    const candidate = vehicleFixture().variant;
    mockApi(({ method, path }) => {
      if (path !== "/vehicles/vin-decode") return undefined;
      if (method === "GET") return { enabled: true };
      return { enabled: true, suggestion: { make: "Sentetik Marka A" }, candidates: [candidate] };
    });
    const user = userEvent.setup();
    render(<VehicleWizard />);

    await user.type(await screen.findByLabelText("VIN"), "SNTETKTEST0001234");
    await user.click(screen.getByRole("button", { name: "Öneri getir" }));
    const apply = await screen.findByRole("button", { name: "Bu öneriyi kullan" });
    expect(screen.getByRole("heading", { name: "Marka seçin" })).toBeInTheDocument();

    await user.click(apply);
    expect(await screen.findByText("Seçilen varyant")).toBeInTheDocument();
    expect(screen.getByLabelText("VIN (isteğe bağlı)")).toHaveValue("SNTETKTEST0001234");
  });
});
