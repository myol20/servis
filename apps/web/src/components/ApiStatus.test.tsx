import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiStatus } from "./ApiStatus";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ApiStatus", () => {
  it("başarılı sağlık yanıtını gösterir", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(Response.json({ status: "ok", version: "1.2.3", db: "ok" })),
    );
    render(<ApiStatus />);
    expect(screen.getByText("Sistem durumu kontrol ediliyor…")).toBeInTheDocument();
    expect(await screen.findByText("Sistem çalışıyor.")).toBeInTheDocument();
    expect(screen.getByText("API sürümü: 1.2.3")).toBeInTheDocument();
  });

  it("veritabanı hatasını gösterir", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          Response.json(
            { status: "degraded", version: "1.2.3", db: "unavailable" },
            { status: 503 },
          ),
        ),
    );
    render(<ApiStatus />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Veritabanına şu anda ulaşılamıyor.",
    );
  });

  it("ağ hatasından sonra yeniden dener", async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new Error("network"))
      .mockResolvedValueOnce(Response.json({ status: "ok", version: "1.2.3", db: "ok" }));
    vi.stubGlobal("fetch", fetchMock);
    render(<ApiStatus />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Sunucuya şu anda ulaşılamıyor.");
    await userEvent.setup().click(screen.getByRole("button", { name: "Yeniden kontrol et" }));
    expect(await screen.findByText("Sistem çalışıyor.")).toBeInTheDocument();
  });
});
