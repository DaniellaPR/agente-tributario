"use client";

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit = {},
  getToken?: () => Promise<string | undefined>,
): Promise<T> {
  const base = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");
  if (!base) {
    console.warn("[config] Falta NEXT_PUBLIC_API_URL");
    throw new Error("No se pudo conectar con el servicio. Intenta de nuevo en un momento.");
  }

  const headers = new Headers(options.headers || {});
  const isForm = options.body instanceof FormData;
  if (!isForm && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");

  if (getToken) {
    try {
      const token = await getToken();
      if (token) headers.set("Authorization", `Bearer ${token}`);
    } catch {
      // sin token: la API devolverá un mensaje claro
    }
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
