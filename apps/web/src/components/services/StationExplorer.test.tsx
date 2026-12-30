import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { mockApi } from "@/components/vehicles/testApi";
import {
  clampView,
  fitView,
  focusView,
  framePosition,
  groupPins,
  homeView,
  project,
} from "@/lib/mapView";
import { mapGeometry, provinces } from "@/lib/turkiyeMap";
import { StationExplorer } from "./StationExplorer";
import { mapFixture } from "./testServices";

afterEach(() => {
  vi.unstubAllGlobals();
  Reflect.deleteProperty(navigator, "geolocation");
});

function setup(data: unknown = mapFixture) {
  const getCurrentPosition = vi.fn();
  Object.defineProperty(navigator, "geolocation", {
    value: { getCurrentPosition },
    configurable: true,
  });
  const calls = mockApi(({ path }) => (path === "/services/map" ? data : undefined));
  const onBook = vi.fn();
  const view = render(<StationExplorer onBook={onBook} />);
  return { calls, onBook, getCurrentPosition, user: userEvent.setup(), ...view };
}

const map = () => screen.findByRole("group", { name: "Türkiye servis haritası" });
const ankara = "SENTETİK İstasyon Ankara, Çankaya, Ankara, doğrulanmış";
const izmir = "SENTETİK İstasyon İzmir, Bornova, İzmir, doğrulanmış, Sponsorlu";

describe("StationExplorer", () => {
  it("konum istemeden istasyonları gösterir ve sponsorluyu etiketler", async () => {
    const { calls, getCurrentPosition } = setup();
    const frame = await map();
    expect(within(frame).getByRole("button", { name: ankara })).toBeInTheDocument();
    expect(within(frame).getByRole("button", { name: izmir })).toBeInTheDocument();
    expect(getCurrentPosition).not.toHaveBeenCalled();
    expect(calls).toHaveLength(1);
    expect([...(calls[0]?.query.keys() ?? [])]).toEqual([]);
    expect(screen.getByText(/4 şube gösteriliyor; 1 şubenin harita konumu yok/)).toBeVisible();
  });

  it("pin seçilince ayrıntıyı açar ve randevuyu yalnızca düğmeyle başlatır", async () => {
    const { onBook, user } = setup();
    await user.click(within(await map()).getByRole("button", { name: izmir }));
    expect(within(await map()).getByRole("button", { name: izmir })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    const card = screen.getByRole("region", { name: "SENTETİK İstasyon İzmir" });
    expect(within(card).getByText("Doğrulanmış")).toBeInTheDocument();
    expect(within(card).getByText("Sponsorlu")).toBeInTheDocument();
    expect(within(card).getByText("Sentetik test verisi")).toBeInTheDocument();
    expect(onBook).not.toHaveBeenCalled();
    await user.click(within(card).getByRole("button", { name: /için randevu iste/ }));
    expect(onBook).toHaveBeenCalledWith(expect.objectContaining({ id: "izmir" }));
  });

  it("listeden seçilen satır haritada odaklanır, konumsuz şube de açılır", async () => {
    const { user } = setup();
    await map();
    expect(screen.getByRole("button", { name: "Tüm Türkiye" })).toBeDisabled();
    const table = screen.getByRole("table", { name: "İstasyon listesi" });
    await user.click(within(table).getByRole("button", { name: "SENTETİK İstasyon Ankara" }));
    expect(screen.getByRole("button", { name: "Tüm Türkiye" })).toBeEnabled();
    expect(within(await map()).getByRole("button", { name: ankara, pressed: true })).toHaveStyle({
      left: "50%",
      top: "50%",
    });
    await user.click(within(table).getByRole("button", { name: "SENTETİK İstasyon Konya" }));
    expect(screen.getByText("Bu şubenin harita konumu henüz girilmemiş.")).toBeInTheDocument();
  });

  it("il, ilçe ve uzmanlıkla süzer; süzülen seçim kapanır", async () => {
    const { user, container } = setup();
    await user.click(within(await map()).getByRole("button", { name: izmir }));
    expect(screen.getByLabelText("İlçe")).toBeDisabled();
    await user.selectOptions(screen.getByRole("combobox", { name: "İl" }), "Ankara");
    expect(screen.queryByRole("region", { name: "SENTETİK İstasyon İzmir" })).toBeNull();
    expect(screen.getByText(/^2 şube gösteriliyor/)).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("İlçe"), "Çankaya");
    expect(screen.getByText(/^1 şube gösteriliyor/)).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Uzmanlık"), "brakes");
    expect(screen.getByText("Uygun servis bulunamadı")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Filtreleri temizle" }));
    expect(screen.getByText(/^4 şube gösteriliyor/)).toBeInTheDocument();

    const province = (name: string) => container.querySelector(`[data-il="${name}"]`) as Element;
    await user.click(province("Van"));
    expect(screen.getByRole("combobox", { name: "İl" })).toHaveValue("");
    await user.click(province("İzmir"));
    expect(screen.getByRole("combobox", { name: "İl" })).toHaveValue("İzmir");
  });

  it("yakın istasyonları gruplar ve yakınlaştırınca ayırır", async () => {
    const [first] = mapFixture.items;
    const twin = {
      ...first,
      id: "ankara-2",
      name: "SENTETİK İstasyon Ankara 2",
      coordinates: { lat: 39.95, lon: 32.86 },
    };
    const { user } = setup({ items: [first, twin], total: 2 });
    await user.click(
      within(await map()).getByRole("button", { name: "2 yakın istasyon, yakınlaştır" }),
    );
    expect(within(await map()).getAllByRole("button")).toHaveLength(2);
    expect(within(await map()).getByRole("button", { name: ankara })).toBeInTheDocument();
  });

  it("boş haritayı açıklar", async () => {
    setup({ items: [], total: 0 });
    expect(await screen.findByText("Haritada gösterilecek servis yok")).toBeInTheDocument();
  });
});

describe("mapView", () => {
  it("81 ili ve bilinen noktaları doğru yerleştirir", () => {
    expect(new Set(provinces.map((province) => province.name)).size).toBe(81);
    const edirne = project({ lat: 41.68, lon: 26.56 });
    const van = project({ lat: 38.5, lon: 43.38 });
    expect(edirne.x).toBeLessThan(van.x);
    expect(edirne.y).toBeLessThan(van.y);
    expect(van.x).toBeLessThan(mapGeometry.width);
  });

  it("görünümü sınırlar içinde tutar", () => {
    expect(clampView({ scale: 0.1, x: -50, y: 99999 })).toEqual(homeView);
    expect(fitView([])).toEqual(homeView);
    const point = project({ lat: 39.9, lon: 32.86 });
    expect(framePosition(fitView([point], 5), point)).toEqual({ x: 50, y: 50 });
    expect(focusView(point, []).scale).toBe(4);
    const near = { ...point, x: point.x + 40 };
    expect(focusView(point, [near]).scale).toBeGreaterThan(20);
  });

  it("yalnızca üst üste binen pinleri gruplar", () => {
    const items = [0, 100, 5000].map((x) => ({ point: { x, y: 0 } }));
    expect(groupPins(items, 1, 800).map((group) => group.items.length)).toEqual([2, 1]);
    expect(groupPins(items, 10, 800)).toHaveLength(3);
  });
});
