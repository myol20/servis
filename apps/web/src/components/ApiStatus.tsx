"use client";

import { useCallback, useEffect, useState } from "react";
import { Badge, Button, Card, type UiState } from "@/components/ui";
import { useResource } from "@/lib/useResource";

interface Health {
  status: string;
  version: string;
  db: string;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const response = await fetch(`${API_URL}/api/v1/health`, { signal, cache: "no-store" });
  const body = (await response.json()) as Health;
  if (response.status !== 200 && response.status !== 503) {
    throw new Error(`Unexpected status ${response.status}`);
  }
  return body;
}

/** Compact status for the top bar; stays empty until the first answer arrives. */
export function HealthBadge() {
  const health = useResource("health", fetchHealth);
  if (health.status === "loading") return null;
  if (health.data?.status === "ok") {
    return (
      <Badge dot tone="success">
        Çevrimiçi
      </Badge>
    );
  }
  return (
    <Badge dot tone={health.data ? "warning" : "danger"}>
      {health.data ? "Kısıtlı" : "Bağlantı yok"}
    </Badge>
  );
}

export function ApiStatus() {
  const [state, setState] = useState<UiState>("loading");
  const [health, setHealth] = useState<Health | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then((result) => {
        setHealth(result);
        setState(result.status === "ok" ? "success" : "error");
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        setHealth(null);
        setState("error");
      });
    return () => controller.abort();
  }, [attempt]);

  const retry = useCallback(() => {
    setState("loading");
    setAttempt((value) => value + 1);
  }, []);

  const message =
    state === "loading"
      ? "Sistem durumu kontrol ediliyor…"
      : state === "success"
        ? "Sistem çalışıyor."
        : health
          ? "Veritabanına şu anda ulaşılamıyor."
          : "Sunucuya şu anda ulaşılamıyor.";

  return (
    <Card
      title="Sistem durumu"
      state={state}
      stateMessage={message}
      footer={
        <Button variant="secondary" onClick={retry} disabled={state === "loading"}>
          Yeniden kontrol et
        </Button>
      }
    >
      {health && <p className="text-caption text-ink-muted">API sürümü: {health.version}</p>}
    </Card>
  );
}
