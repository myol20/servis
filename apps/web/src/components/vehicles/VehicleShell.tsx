"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { MfaGate } from "@/components/account/MfaGate";
import { HealthBadge } from "@/components/ApiStatus";
import { BottomNav, Brand, Sidebar, StaffStrip } from "@/components/shell/Navigation";
import { TopBar } from "@/components/shell/TopBar";
import { Alert, Button, Card, cn, Input } from "@/components/ui";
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
      <p className="text-ink-muted">Bu sayfayı görmek için hesabınızla giriş yapın.</p>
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
  description,
  narrow = false,
  requireAdmin = false,
  children,
}: {
  title: string;
  description?: string;
  /** Single column width for forms and text-heavy pages. */
  narrow?: boolean;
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

  if (session.status === "anonymous" || user?.mfa_pending) {
    return (
      <>
        <header className="flex items-center justify-between gap-space-sm border-b border-surface-border bg-surface-muted px-space-md py-space-xs">
          <Brand />
          <div className="flex items-center gap-space-xs">
            <HealthBadge />
            {user && (
              <Button variant="ghost" onClick={logout}>
                Çıkış
              </Button>
            )}
          </div>
        </header>
        <main
          id="icerik"
          className="mx-auto flex w-full max-w-md flex-col gap-space-lg px-space-md py-space-2xl"
        >
          <h1 className="text-heading">{title}</h1>
          {user ? (
            <MfaGate
              onVerified={() =>
                setSession({ status: "ready", user: { ...user, mfa_pending: false } })
              }
            />
          ) : (
            <LoginForm onLogin={(loggedIn) => setSession({ status: "ready", user: loggedIn })} />
          )}
        </main>
      </>
    );
  }

  return (
    <div className="pb-20 lg:pb-0 lg:pl-60">
      <Sidebar user={user} onLogout={logout} />
      <TopBar user={user} onLogout={logout} />
      <StaffStrip user={user} />
      {/* No transform or filter here: full-screen warnings are fixed to the viewport. */}
      <main
        id="icerik"
        className={cn(
          "mx-auto flex w-full flex-col gap-space-lg px-space-md py-space-lg lg:px-space-xl",
          narrow ? "max-w-3xl" : "max-w-6xl",
        )}
      >
        <div className="flex flex-col gap-space-2xs">
          <h1 className="text-heading">{title}</h1>
          {description && <p className="text-ink-muted">{description}</p>}
        </div>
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
        {user && requireAdmin && !isAdmin && (
          <Alert title="Yetkiniz yok" tone="error">
            Bu sayfa yalnızca platform yöneticileri içindir.
          </Alert>
        )}
        {user && (!requireAdmin || isAdmin) && children(user)}
      </main>
      <BottomNav />
    </div>
  );
}
