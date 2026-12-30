"use client";

import { useState, type FormEvent } from "react";
import { Alert, Button, Card, Input } from "@/components/ui";
import { accountApi, type MfaEnrollment } from "@/lib/account";
import { errorMessage } from "@/lib/api";
import { useResource } from "@/lib/useResource";

function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run };
}

function CodeForm({
  submitLabel,
  onSubmit,
  allowRecovery = false,
}: {
  submitLabel: string;
  onSubmit: (code: string) => Promise<void>;
  allowRecovery?: boolean;
}) {
  const [code, setCode] = useState("");
  const { busy, error, run } = useAction();

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(() => onSubmit(code.trim()));
  }

  return (
    <form className="flex flex-col gap-space-md" onSubmit={submit}>
      <Input
        label="Doğrulama kodu"
        hint={
          allowRecovery
            ? "Kimlik doğrulayıcı uygulamanızdaki 6 haneli kodu veya bir kurtarma kodunu girin."
            : "Kimlik doğrulayıcı uygulamanızdaki 6 haneli kodu girin."
        }
        autoComplete="one-time-code"
        inputMode={allowRecovery ? "text" : "numeric"}
        required
        minLength={6}
        maxLength={32}
        value={code}
        onChange={(event) => setCode(event.target.value)}
      />
      {error && (
        <Alert title="Doğrulanamadı" tone="error">
          {error}
        </Alert>
      )}
      <Button type="submit" state={busy ? "loading" : "idle"} stateMessage="Doğrulanıyor…">
        {submitLabel}
      </Button>
    </form>
  );
}

function Enrollment({ onDone }: { onDone: () => void }) {
  const [password, setPassword] = useState("");
  const [enrollment, setEnrollment] = useState<MfaEnrollment | null>(null);
  const [recovery, setRecovery] = useState<string[] | null>(null);
  const { busy, error, run } = useAction();

  if (recovery) {
    return (
      <div className="flex flex-col gap-space-md">
        <Alert title="İki adımlı doğrulama etkinleştirildi" tone="success">
          Kurtarma kodlarını güvenli bir yerde saklayın. Her kod yalnızca bir kez kullanılabilir ve
          bu liste tekrar gösterilmez.
        </Alert>
        <ul aria-label="Kurtarma kodları" className="grid gap-space-xs font-mono sm:grid-cols-2">
          {recovery.map((code) => (
            <li key={code} className="break-all">
              {code}
            </li>
          ))}
        </ul>
        <Button onClick={onDone}>Kodları kaydettim, devam et</Button>
      </div>
    );
  }

  if (enrollment) {
    return (
      <div className="flex flex-col gap-space-md">
        <p className="text-ink-muted">
          Kimlik doğrulayıcı uygulamanıza aşağıdaki anahtarı ekleyin ve üretilen kodu girin.
        </p>
        <div role="group" aria-label="Kurulum anahtarı">
          <code className="block rounded-control bg-surface-muted p-space-sm font-mono break-all">
            {enrollment.secret}
          </code>
        </div>
        <a href={enrollment.otpauth_uri} className="text-brand-300 underline">
          Kimlik doğrulayıcı uygulamasında aç
        </a>
        <CodeForm
          submitLabel="Etkinleştir"
          onSubmit={async (code) => setRecovery((await accountApi.confirmMfa(code)).recovery_codes)}
        />
      </div>
    );
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      setEnrollment(await accountApi.enrollMfa(password));
      setPassword("");
    });
  }

  return (
    <form className="flex flex-col gap-space-md" onSubmit={submit}>
      <p className="text-ink-muted">
        Rolünüz için iki adımlı doğrulama zorunludur. Kurulumu başlatmak için parolanızı girin.
      </p>
      <Input
        label="Parola"
        type="password"
        autoComplete="current-password"
        required
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />
      {error && (
        <Alert title="Kurulum başlatılamadı" tone="error">
          {error}
        </Alert>
      )}
      <Button type="submit" state={busy ? "loading" : "idle"} stateMessage="Hazırlanıyor…">
        Kurulumu başlat
      </Button>
    </form>
  );
}

export function MfaGate({ onVerified }: { onVerified: () => void }) {
  const status = useResource("mfa-status", accountApi.mfaStatus);
  const shell = "mx-auto w-full max-w-md";

  if (status.status === "loading") {
    return <Card className={shell} state="loading" stateMessage="Doğrulama durumu yükleniyor…" />;
  }
  if (status.status === "error" || !status.data) {
    return (
      <Card
        className={shell}
        state="error"
        stateMessage={status.error ?? undefined}
        footer={
          <Button variant="secondary" onClick={status.reload}>
            Tekrar dene
          </Button>
        }
      />
    );
  }

  return (
    <Card title="İki adımlı doğrulama" className={shell}>
      {status.data.enabled ? (
        <CodeForm
          submitLabel="Doğrula"
          allowRecovery
          onSubmit={async (code) => {
            await accountApi.verifyMfa(code);
            onVerified();
          }}
        />
      ) : (
        <Enrollment onDone={onVerified} />
      )}
    </Card>
  );
}
