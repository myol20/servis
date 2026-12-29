"use client";

import { useState, type FormEvent } from "react";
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
} from "@/components/ui";

const states: Array<{ value: UiState; label: string }> = [
  { value: "idle", label: "Normal" },
  { value: "loading", label: "Yükleniyor" },
  { value: "error", label: "Hata" },
  { value: "empty", label: "Boş" },
  { value: "success", label: "Başarılı" },
];

export function ComponentShowcase() {
  const [state, setState] = useState<UiState>("idle");
  const [modalOpen, setModalOpen] = useState(false);
  const [mileage, setMileage] = useState("");
  const [submitted, setSubmitted] = useState(false);

  const mileageInvalid = submitted && !/^\d+$/.test(mileage);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitted(true);
  }

  return (
    <section aria-labelledby="showcase-title" className="flex flex-col gap-space-lg">
      <div>
        <h2 id="showcase-title" className="text-heading">
          Bileşen önizlemesi
        </h2>
        <p className="text-ink-muted">
          Tasarım sisteminin örnek görünümüdür. Girilen bilgiler hiçbir yere gönderilmez.
        </p>
      </div>

      <div className="max-w-xs">
        <Select
          label="Bileşen durumu"
          options={states}
          value={state}
          onChange={(event) => {
            setState((event.target.value || "idle") as UiState);
            setSubmitted(false);
          }}
        />
      </div>

      <div className="grid gap-space-lg md:grid-cols-2">
        <Card title="Örnek form">
          <form noValidate onSubmit={handleSubmit} className="flex flex-col gap-space-md">
            <Input
              label="Kilometre"
              inputMode="numeric"
              hint="Yalnızca rakam girin."
              value={mileage}
              onChange={(event) => {
                setMileage(event.target.value);
                setSubmitted(false);
              }}
              state={mileageInvalid ? "error" : submitted ? "success" : state}
              stateMessage={
                mileageInvalid
                  ? "Kilometre yalnızca rakamlardan oluşmalıdır."
                  : submitted
                    ? "Kilometre bilgisi geçerli."
                    : undefined
              }
            />
            <Select
              label="Yakıt tipi"
              state={state}
              options={[
                { value: "benzin", label: "Benzin" },
                { value: "dizel", label: "Dizel" },
                { value: "lpg", label: "LPG" },
              ]}
            />
            <Textarea label="Açıklama" state={state} />
            <Button type="submit" state={state}>
              Kontrol et
            </Button>
          </form>
        </Card>

        <div className="flex flex-col gap-space-lg">
          <Alert title="Bilgilendirme" state={state}>
            Bu bir örnek bildirimdir.
          </Alert>
          <Card title="Örnek kart" state={state}>
            <p>Kart içeriği burada gösterilir.</p>
          </Card>
          <EmptyState state={state === "idle" ? "empty" : state} />
          <div className="flex flex-wrap items-center gap-space-md">
            <Spinner state={state === "idle" ? "loading" : state} showLabel />
            <Button variant="secondary" onClick={() => setModalOpen(true)}>
              Örnek pencereyi aç
            </Button>
          </div>
        </div>
      </div>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Örnek pencere"
        description="Esc tuşuyla kapatabilirsiniz."
        state={state}
        footer={<Button onClick={() => setModalOpen(false)}>Tamam</Button>}
      >
        <p>Pencere içeriği burada gösterilir.</p>
      </Modal>
    </section>
  );
}
