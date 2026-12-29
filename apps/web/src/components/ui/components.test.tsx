import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState, type ReactElement } from "react";
import { describe, expect, it, vi } from "vitest";
import {
  Alert,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  Spinner,
  Textarea,
  type UiState,
} from ".";

const options = [
  { value: "a", label: "Birinci" },
  { value: "b", label: "İkinci" },
];

const factories: Record<string, (state: UiState) => ReactElement> = {
  Button: (state) => <Button state={state}>Kaydet</Button>,
  Input: (state) => <Input label="Alan" state={state} />,
  Select: (state) => <Select label="Seçim" options={options} state={state} />,
  Textarea: (state) => <Textarea label="Not" state={state} />,
  Card: (state) => (
    <Card title="Kart" state={state}>
      İçerik
    </Card>
  ),
  Modal: (state) => (
    <Modal open onClose={() => {}} title="Pencere" state={state}>
      İçerik
    </Modal>
  ),
  Alert: (state) => <Alert title="Bildirim" state={state} />,
  Spinner: (state) => <Spinner state={state} />,
  EmptyState: (state) => <EmptyState state={state} />,
};

describe.each(Object.entries(factories))("%s durumları", (_name, factory) => {
  it("hata durumunu uyarı olarak duyurur", () => {
    const { container } = render(factory("error"));
    expect(container.querySelector('[data-state="error"]')).not.toBeNull();
    expect(screen.getByRole("alert")).toHaveTextContent("Bir hata oluştu.");
  });

  it.each<UiState>(["loading", "empty", "success"])("%s durumunu gösterir", (state) => {
    const { container } = render(factory(state));
    expect(container.querySelector(`[data-state="${state}"]`)).not.toBeNull();
    expect(screen.getAllByRole("status").length).toBeGreaterThan(0);
  });
});

describe("Button", () => {
  it("Enter ve Boşluk tuşlarıyla çalışır", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Kaydet</Button>);
    await user.tab();
    expect(screen.getByRole("button", { name: "Kaydet" })).toHaveFocus();
    await user.keyboard("{Enter}");
    await user.keyboard(" ");
    expect(onClick).toHaveBeenCalledTimes(2);
  });

  it("yüklenirken tıklamayı engeller", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(
      <Button state="loading" onClick={onClick}>
        Kaydet
      </Button>,
    );
    const button = screen.getByRole("button", { name: "Kaydet" });
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(button).toHaveAttribute("aria-disabled", "true");
    await user.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });
});

describe("Form alanları", () => {
  it("Input etiketle ilişkilidir ve klavyeyle doldurulur", async () => {
    const user = userEvent.setup();
    render(<Input label="Kilometre" hint="Yalnızca rakam" />);
    const input = screen.getByLabelText("Kilometre");
    expect(input).toHaveAccessibleDescription("Yalnızca rakam");
    await user.tab();
    await user.keyboard("1200");
    expect(input).toHaveValue("1200");
  });

  it("Input hata durumunu erişilebilir biçimde bağlar", () => {
    render(<Input label="Kilometre" state="error" stateMessage="Geçersiz değer." />);
    const input = screen.getByLabelText("Kilometre");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAccessibleDescription("Geçersiz değer.");
  });

  it("Textarea klavyeyle doldurulur", async () => {
    const user = userEvent.setup();
    render(<Textarea label="Açıklama" />);
    await user.tab();
    await user.keyboard("Merhaba");
    expect(screen.getByLabelText("Açıklama")).toHaveValue("Merhaba");
  });

  it("Select odaklanır ve seçim yapılır", async () => {
    const user = userEvent.setup();
    render(<Select label="Seçim" options={options} />);
    const select = screen.getByLabelText("Seçim");
    await user.tab();
    expect(select).toHaveFocus();
    await user.selectOptions(select, "b");
    expect(select).toHaveValue("b");
  });

  it("Select seçenek yoksa boş durumu gösterir", () => {
    render(<Select label="Seçim" options={[]} />);
    expect(screen.getByRole("status")).toHaveTextContent("Seçilebilecek seçenek yok.");
  });
});

describe("Card", () => {
  it("başlığıyla adlandırılır ve yüklenirken içeriği gizler", () => {
    render(
      <Card title="Özet" state="loading">
        Gizli içerik
      </Card>,
    );
    expect(screen.getByRole("region", { name: "Özet" })).toHaveAttribute("aria-busy", "true");
    expect(screen.queryByText("Gizli içerik")).toBeNull();
  });
});

describe("Alert", () => {
  it("klavyeyle kapatılır", async () => {
    const user = userEvent.setup();
    const onDismiss = vi.fn();
    render(<Alert title="Bilgi" onDismiss={onDismiss} />);
    await user.tab();
    expect(screen.getByRole("button", { name: "Bilgi bildirimini kapat" })).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(onDismiss).toHaveBeenCalledOnce();
  });
});

describe("EmptyState", () => {
  it("eylem düğmesine klavyeyle ulaşılır", async () => {
    const user = userEvent.setup();
    render(<EmptyState title="Araç yok" action={<Button>Araç ekle</Button>} />);
    expect(screen.getByRole("region", { name: "Araç yok" })).toBeInTheDocument();
    await user.tab();
    expect(screen.getByRole("button", { name: "Araç ekle" })).toHaveFocus();
  });
});

function ModalHarness() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button onClick={() => setOpen(true)}>Aç</Button>
      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title="Onay"
        description="Devam edilsin mi?"
        footer={<Button>Onayla</Button>}
      />
    </>
  );
}

describe("Modal", () => {
  it("odağı içeride tutar, Esc ile kapanır ve odağı geri verir", async () => {
    const user = userEvent.setup();
    render(<ModalHarness />);
    const trigger = screen.getByRole("button", { name: "Aç" });
    trigger.focus();
    await user.keyboard("{Enter}");

    const dialog = screen.getByRole("dialog", { name: "Onay" });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAccessibleDescription("Devam edilsin mi?");

    const close = screen.getByRole("button", { name: "Pencereyi kapat" });
    const confirm = screen.getByRole("button", { name: "Onayla" });
    expect(close).toHaveFocus();
    await user.tab({ shift: true });
    expect(confirm).toHaveFocus();
    await user.tab();
    expect(close).toHaveFocus();

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(trigger).toHaveFocus();
  });
});
