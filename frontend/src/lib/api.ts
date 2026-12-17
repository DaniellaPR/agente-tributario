"use client";

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit = {},
  getToken?: () => Promise<string | undefined>,
): Promise<T> {
  const configuredBase = process.env.NEXT_PUBLIC_API_URL || "";
  // In local development, use the backend's default port when no URL is set.
  const baseUrl = configuredBase || (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");
  const base = baseUrl.replace(/\/$/, "");
  if (!base) {
    console.warn("[config] Falta NEXT_PUBLIC_API_URL");
    throw new Error("Falta configurar la dirección del servicio. Configura NEXT_PUBLIC_API_URL y vuelve a intentarlo.");
  }

  const headers = new Headers(options.headers || {});
  const isForm = options.body instanceof FormData;
  if (!isForm && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");

  if (getToken) {
    const token = await getToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${base}${path}`, { ...options, headers });
  const data: unknown = await res.json().catch(() => ({}));
  if (!res.ok) {
    const obj = (data && typeof data === "object") ? data as Record<string, unknown> : {};
    const raw = obj.message ?? obj.detail ?? "No se pudo completar la acción. Intenta de nuevo.";
    throw new Error(typeof raw === "string" ? raw : "No se pudo completar la acción.");
  }
  return data as T;
}
