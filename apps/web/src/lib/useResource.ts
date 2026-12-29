"use client";

import { useCallback, useEffect, useState } from "react";
import { errorMessage } from "./api";

export interface Resource<T> {
  status: "loading" | "error" | "ready";
  data: T | null;
  error: string | null;
  reload: () => void;
}

interface Loaded<T> {
  key: string;
  data: T | null;
  error: string | null;
}

/** Loads data whenever ``key`` changes; a null key disables loading. */
export function useResource<T>(
  key: string | null,
  load: (signal: AbortSignal) => Promise<T>,
): Resource<T> {
  const [attempt, setAttempt] = useState(0);
  const [loaded, setLoaded] = useState<Loaded<T> | null>(null);
  const requestKey = key === null ? null : `${key}#${attempt}`;

  useEffect(() => {
    if (requestKey === null) return;
    const controller = new AbortController();
    load(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setLoaded({ key: requestKey, data, error: null });
      },
      (error: unknown) => {
        if (!controller.signal.aborted) {
          setLoaded({ key: requestKey, data: null, error: errorMessage(error) });
        }
      },
    );
    return () => controller.abort();
    // ``load`` is intentionally keyed by ``requestKey``.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestKey]);

  const reload = useCallback(() => setAttempt((value) => value + 1), []);

  if (!loaded || loaded.key !== requestKey) {
    return { status: "loading", data: null, error: null, reload };
  }
  return {
    status: loaded.error ? "error" : "ready",
    data: loaded.data,
    error: loaded.error,
    reload,
  };
}
