const KEY_STORAGE = "catalog.key";

export class ApiError extends Error {
  status: number;
  body: unknown;

  constructor(status: number, body: unknown) {
    super(`request failed with ${status}`);
    this.status = status;
    this.body = body;
  }
}

export function getKey(): string {
  if (typeof localStorage === "undefined") return "";
  return localStorage.getItem(KEY_STORAGE) ?? "";
}

export function setKey(value: string): void {
  localStorage.setItem(KEY_STORAGE, value.trim());
}

export function clearKey(): void {
  localStorage.removeItem(KEY_STORAGE);
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const key = getKey();
  if (key) headers.set("authorization", `Bearer ${key}`);
  if (init.body && !headers.has("content-type")) {
    headers.set("content-type", "application/json");
  }

  const response = await fetch(path, { ...init, headers });
  const text = await response.text();
  const body = text ? JSON.parse(text) : null;

  if (!response.ok) throw new ApiError(response.status, body);
  return body as T;
}

export type TemplateSummary = {
  namespace: string;
  slug: string;
  title: string;
  description: string;
  tags: string[];
  license: string;
  latest: string | null;
  stable: string | null;
  updated_at: string;
};

export type RenderSummary = {
  id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "canceled";
  format: string;
  cache_hit: boolean;
  page_count: number | null;
  created_at: string;
};

export type Meta = {
  version: string;
  engines: string[];
  image_digest: string;
  storage: string;
  queue: string;
  limits: Record<string, number>;
};
