"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AnalyticsConsentCard } from "@/components/pilot/AnalyticsConsentCard";
import { Alert, Button, Card, Input, Modal } from "@/components/ui";
import { VehicleShell } from "@/components/vehicles/VehicleShell";
import { accountApi, DELETION_CONFIRMATION } from "@/lib/account";
import { errorMessage } from "@/lib/api";
import type { User } from "@/lib/vehicles";

function ExportCard() {
  const [state, setState] = useState<"idle" | "busy" | "done">("idle");
  const [error, setError] = useState<string | null>(null);

  async function download() {
    setState("busy");
    setError(null);
    try {
      const url = URL.createObjectURL(await accountApi.exportData());
      const link = document.createElement("a");
      link.href = url;
      link.download = "verilerim.json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      setState("done");
    } catch (caught) {
      setError(errorMessage(caught));
      setState("idle");
    }
  }

  return (
    <Card title="Verilerimi indir">
      <p className="text-ink-muted">
        Hesap bilgileriniz, araçlarınız, vakalarınız, randevularınız ve izin kayıtlarınız JSON
        dosyası olarak indirilir. VIN ve plaka maskeli gösterilir.
      </p>
      {error && (
        <Alert title="Veriler indirilemedi" tone="error">
          {error}
        </Alert>
      )}
      {state === "done" && (
        <Alert title="Verileriniz hazırlandı" tone="success">
          verilerim.json dosyası indirildi.
        </Alert>
      )}
      <Button
        variant="secondary"
        onClick={download}
        state={state === "busy" ? "loading" : "idle"}
        stateMessage="Verileriniz hazırlanıyor…"
      >
        Verilerimi indir
      </Button>
    </Card>
  );
}

function DeleteCard({ onDeleted }: { onDeleted: () => void }) {
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function close() {
    setOpen(false);
    setPassword("");
    setConfirmation("");
    setError(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await accountApi.deleteAccount(password);
      onDeleted();
    } catch (caught) {
      setError(errorMessage(caught));
      setBusy(false);
    }
  }

  return (
    <Card title="Hesabı sil">
      <p className="text-ink-muted">
        Hesabınız kapatılır; kişisel bilgileriniz, araçlarınız, vakalarınız ve yüklediğiniz dosyalar
        silinir. Güvenlik kayıtları kimliğinizle ilişkilendirilemeyecek biçimde saklanır. Bu işlem
        geri alınamaz.
      </p>
      <Button variant="danger" onClick={() => setOpen(true)}>
        Hesabı sil
      </Button>
      <Modal
        open={open}
        onClose={close}
        title="Hesabınızı silmek istiyor musunuz?"
        description="Onaylamak için parolanızı ve onay metnini girin."
      >
        <form className="flex flex-col gap-space-md" onSubmit={submit}>
          <Input
            label="Parola"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <Input
            label="Onay metni"
            hint={`${DELETION_CONFIRMATION} yazın.`}
            autoComplete="off"
            required
            value={confirmation}
            onChange={(event) => setConfirmation(event.target.value)}
          />
          {error && (
            <Alert title="Hesap silinemedi" tone="error">
              {error}
            </Alert>
          )}
          <div className="flex flex-wrap justify-end gap-space-sm">
            <Button variant="secondary" onClick={close}>
              Vazgeç
            </Button>
            <Button
              type="submit"
              variant="danger"
              disabled={confirmation !== DELETION_CONFIRMATION || !password}
              state={busy ? "loading" : "idle"}
              stateMessage="Hesabınız siliniyor…"
            >
              Kalıcı olarak sil
            </Button>
          </div>
        </form>
      </Modal>
    </Card>
  );
}

export function AccountSettings({ user, onDeleted }: { user: User; onDeleted: () => void }) {
  return (
    <>
      <Card title="Hesap bilgileri">
        <dl className="grid gap-space-xs sm:grid-cols-[8rem_1fr]">
          <dt className="text-ink-muted">Ad</dt>
          <dd className="break-words">{user.name}</dd>
          <dt className="text-ink-muted">E-posta</dt>
          <dd className="break-all">{user.email}</dd>
        </dl>
      </Card>
      {user.roles.includes("vehicle_owner") && <AnalyticsConsentCard />}
      <ExportCard />
      <DeleteCard onDeleted={onDeleted} />
    </>
  );
}

export function AccountPage() {
  const [deleted, setDeleted] = useState(false);
  if (deleted) {
    return (
      <main id="icerik" className="mx-auto flex max-w-4xl flex-col gap-space-md p-space-lg">
        <h1 className="text-heading">Hesabınız silindi</h1>
        <Alert title="İşlem tamamlandı" tone="success">
          Hesabınız kapatıldı ve kişisel verileriniz silindi.
        </Alert>
        <Link href="/" className="text-brand-300 underline">
          Ana sayfaya dön
        </Link>
      </main>
    );
  }
  return (
    <VehicleShell title="Hesabım" narrow>
      {(user) => <AccountSettings user={user} onDeleted={() => setDeleted(true)} />}
    </VehicleShell>
  );
}
