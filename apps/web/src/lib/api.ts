const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  raw?: { body: Blob; headers: Record<string, string> };
  signal?: AbortSignal;
}

async function send(path: string, options: RequestOptions): Promise<Response> {
  const { method = "GET", body, raw, signal } = options;
  try {
    return await fetch(`${API_URL}/api/v1${path}`, {
      method,
      signal,
      credentials: "include",
      cache: "no-store",
      headers: raw
        ? raw.headers
        : body === undefined
          ? undefined
          : { "Content-Type": "application/json" },
      body: raw ? raw.body : body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(0, "network_error", "Sunucuya şu anda ulaşılamıyor.");
  }
}

function failure(response: Response, payload: unknown): ApiError {
  const error = (payload ?? {}) as { code?: string; message?: string };
  return new ApiError(
    response.status,
    error.code ?? "http_error",
    error.message ?? "Bir hata oluştu. Lütfen tekrar deneyin.",
  );
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await send(path, options);
  if (response.status === 204) return undefined as T;
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) throw failure(response, payload);
  return payload as T;
}

export async function apiBlob(path: string): Promise<Blob> {
  const response = await send(path, {});
  if (!response.ok) throw failure(response, await response.json().catch(() => null));
  return response.blob();
}

export async function fetchAll<T>(path: string, signal?: AbortSignal): Promise<T[]> {
  const separator = path.includes("?") ? "&" : "?";
  const items: T[] = [];
  for (;;) {
    const page = await apiRequest<Page<T>>(`${path}${separator}limit=500&offset=${items.length}`, {
      signal,
    });
    items.push(...page.items);
    if (page.items.length === 0 || items.length >= page.total) return items;
  }
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Bir hata oluştu. Lütfen tekrar deneyin.";
}
