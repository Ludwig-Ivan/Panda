// src/api/cliente.js
const BASE = import.meta.env.VITE_API_URL;

let accessToken = null;          // solo en memoria, NO en localStorage
let refrescando = null;          // evita varios /refresh simultáneos

export class ApiError extends Error {
  constructor(status, { code, message, details, requestId } = {}) {
    super(message || "Error inesperado");
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

export const setToken = (t) => { accessToken = t; };

async function renovar() {
  if (!refrescando) {
    refrescando = fetch(`${BASE}/auth/refresh`, {
      method: "POST",
      credentials: "include",
    })
      .then(async (r) => {
        if (!r.ok) throw new ApiError(r.status);
        const data = await r.json();
        accessToken = data.accessToken;
        return accessToken;
      })
      .finally(() => { refrescando = null; });
  }
  return refrescando;
}

export async function api(ruta, { method = "GET", body, reintento = true } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;

  const res = await fetch(`${BASE}${ruta}`, {
    method,
    headers,
    credentials: "include",
    body: body ? JSON.stringify(body) : undefined,
  });

  // Token vencido (dura 15 min): renovar y reintentar una sola vez
  if (res.status === 401 && reintento && !ruta.startsWith("/auth/")) {
    try {
      await renovar();
      return api(ruta, { method, body, reintento: false });
    } catch {
      accessToken = null;
      window.dispatchEvent(new Event("panda:sesion-expirada"));
      throw new ApiError(401, { code: "SESSION_EXPIRED", message: "Tu sesión expiró." });
    }
  }

  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, data?.error);
  return data;
}