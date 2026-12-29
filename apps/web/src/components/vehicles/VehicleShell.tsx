"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { MfaGate } from "@/components/account/MfaGate";
import { Alert, Button, Card, Input } from "@/components/ui";
import { ApiError, errorMessage } from "@/lib/api";
import { vehicleApi, type User } from "@/lib/vehicles";

function LoginForm({ onLogin }: { onLogin: (user: User) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onLogin(await vehicleApi.login(email.trim(), password));
    } catch (caught) {
      setError(errorMessage(caught));
      setBusy(false);
    }
  }

  return (
    <Card title="Giriş yapın" className="mx-auto w-full max-w-md">
      <form className="flex flex-col gap-space-md" onSubmit={submit}>
        <Input
          label="E-posta"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <Input
          label="Parola"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        {error && (
          <Alert title="Giriş yapılamadı" tone="error">
            {error}
          </Alert>
        )}
        <Button type="submit" state={busy ? "loading" : "idle"} stateMessage="Giriş yapılıyor…">
          Giriş yap
        </Button>
      </form>
    </Card>
  );
}

type SessionState =
  | { status: "loading" }
  | { status: "anonymous" }
  | { status: "error"; message: string }
  | { status: "ready"; user: User };

export function VehicleShell({
  title,
  requireAdmin = false,
  children,
}: {
  title: string;
  requireAdmin?: boolean;
  children: (user: User) => ReactNode;
}) {
  const [session, setSession] = useState<SessionState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    vehicleApi.me(controller.signal).then(
      (user) => setSession({ status: "ready", user }),
      (error: unknown) => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) {
          setSession({ status: "anonymous" });
        } else {
          setSession({ status: "error", message: errorMessage(error) });
        }
      },
    );
    return () => controller.abort();
  }, [attempt]);

  const user = session.status === "ready" ? session.user : null;
  const isAdmin = user?.roles.includes("platform_admin") ?? false;

  async function logout() {
    await vehicleApi.logout().catch(() => undefined);
    setSession({ status: "anonymous" });
  }

  return (
    <>
      <header className="border-b border-surface-border bg-surface">
        <nav
          aria-label="Ana menü"
          className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-space-sm px-space-md py-space-sm"
        >
          <Link href="/" className="text-title text-brand-800">
            Akıllı Oto Servis
          </Link>
          <div className="flex flex-wrap items-center gap-space-md text-ink-muted">
            <Link href="/araclar" className="hover:text-brand-700">
              Araçlarım
            </Link>
            <Link href="/vakalar" className="hover:text-brand-700">
              Vakalarım
            </Link>
            <Link href="/servisler" className="hover:text-brand-700">
              Servisler
            </Link>
            {user?.roles.includes("mechanic") && (
              <Link href="/usta" className="hover:text-brand-700">
                Usta paneli
              </Link>
            )}
            {user?.roles.includes("service_manager") && (
              <Link href="/servis-yonetimi" className="hover:text-brand-700">
                Servis yönetimi
              </Link>
            )}
            {isAdmin && (
              <Link href="/yonetim/katalog" className="hover:text-brand-700">
                Katalog yönetimi
              </Link>
            )}
            {isAdmin && (
              <Link href="/yonetim/ustalar" className="hover:text-brand-700">
                Usta doğrulama
              </Link>
            )}
            {isAdmin && (
              <Link href="/yonetim/pilot" className="hover:text-brand-700">
                Pilot panosu
              </Link>
            )}
            {user && (
              <Link href="/hesap" className="hover:text-brand-700">
                Hesabım
              </Link>
            )}
            {user && (
              <Button variant="ghost" onClick={logout}>
                Çıkış
              </Button>
            )}
          </div>
        </nav>
      </header>
      <main
        id="icerik"
        className="mx-auto flex max-w-4xl flex-col gap-space-lg px-space-md py-space-lg"
      >
        <h1 className="text-heading">{title}</h1>
        {session.status === "loading" && (
          <Card state="loading" stateMessage="Oturum kontrol ediliyor…" />
        )}
        {session.status === "error" && (
          <Card
            state="error"
            stateMessage={session.message}
            footer={
              <Button
                variant="secondary"
                onClick={() => {
                  setSession({ status: "loading" });
                  setAttempt((value) => value + 1);
                }}
              >
                Tekrar dene
              </Button>
            }
          />
        )}
        {session.status === "anonymous" && (
          <LoginForm onLogin={(loggedIn) => setSession({ status: "ready", user: loggedIn })} />
        )}
        {user?.mfa_pending && (
          <MfaGate
            onVerified={() =>
              setSession({ status: "ready", user: { ...user, mfa_pending: false } })
            }
          />
        )}
        {user && !user.mfa_pending && requireAdmin && !isAdmin && (
          <Alert title="Yetkiniz yok" tone="error">
            Bu sayfa yalnızca platform yöneticileri içindir.
          </Alert>
        )}
        {user && !user.mfa_pending && (!requireAdmin || isAdmin) && children(user)}
      </main>
    </>
  );
}
