"use client";

const RETRYABLE_STATUS = new Set([502, 503, 504]);

function isConnectionError(error: unknown): boolean {
  if (!(error instanceof Error)) return false;
  return /failed to fetch|networkerror|load failed|aborted|timeout|terminated/i.test(error.message);
}

function friendlyConnectionError(): Error {
  return new Error("No pude conectar con el servicio en este momento. Vuelve a intentarlo en unos segundos.");
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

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
    try {
      const token = await getToken();
      if (token) headers.set("Authorization", `Bearer ${token}`);
    } catch (error) {
      // Detalle técnico solo en consola; al usuario se le muestra un mensaje claro.
      console.warn("[auth] No se pudo obtener el token de sesión", error);
      throw new Error("No se pudo verificar tu sesión. Vuelve a iniciar sesión e intenta otra vez.");
    }
  }

  let lastError: unknown;
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      const res = await fetch(`${base}${path}`, { ...options, headers });
      const data: unknown = await res.json().catch(() => ({}));
      if (!res.ok) {
        const obj = (data && typeof data === "object") ? data as Record<string, unknown> : {};
        const raw = obj.message ?? obj.detail ?? "No se pudo completar la acción. Intenta de nuevo.";
        const message = typeof raw === "string" ? raw : "No se pudo completar la acción.";
        if (RETRYABLE_STATUS.has(res.status) && attempt === 0) {
          lastError = new Error(message);
          await wait(700);
          continue;
        }
        throw new Error(message);
      }
      return data as T;
    } catch (error) {
      // Los errores con mensaje del servicio ya fueron interpretados arriba.
      if (error instanceof Error && !isConnectionError(error)) {
        throw error;
      }
      lastError = error;
      if (attempt === 0 && isConnectionError(error)) {
        console.warn(`[api] Reintentando ${path} después de un problema de conexión`, error);
        await wait(700);
        continue;
      }
      break;
    }
  }

  throw isConnectionError(lastError) ? friendlyConnectionError() : (lastError instanceof Error ? lastError : friendlyConnectionError());
}
