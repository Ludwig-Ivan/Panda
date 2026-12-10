
const BASE = import.meta.env.VITE_API_URL;

let accessToken = null;
let refreshingPromise = null;

// Error estructurado para identificar fallos de la API.
export class ApiError extends Error {
  constructor(status, { code, message, details, requestId } = {}) {
    super(message || 'Error inesperado');
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

// Guardar el token únicamente en memoria.
export function setAccessToken(token) {
  accessToken = token;
}

// Limpiar la sesión local.
export function clearAccessToken() {
  accessToken = null;
}

// Renovar el token utilizando la cookie HttpOnly.
async function refreshToken() {
  if (!refreshingPromise) {
    refreshingPromise = fetch(`${BASE}/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new ApiError(response.status, {
            code: 'SESSION_EXPIRED',
            message: 'Tu sesión expiró.',
          });
        }

        const data = await response.json();
        accessToken = data.accessToken;

        return accessToken;
      })
      .finally(() => {
        refreshingPromise = null;
      });
  }

  return refreshingPromise;
}

// Comprobar si existe una sesión válida al abrir la aplicación.
export async function restoreSession() {
  try {
    const token = await refreshToken()

    if (!token) {
      throw new Error('No se recibió un token de acceso.')
    }

    return true
  } catch {
    clearAccessToken()
    return false
  }
}

// Función central para todas las peticiones.
export async function send(method, path, body, retry = true, extraHeaders = {}) {
  const isForm = body instanceof FormData;
  const headers = { ...extraHeaders };

  if (!isForm && body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }

  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }

  const response = await fetch(`${BASE}${path}`, {
    method,
    credentials: 'include',
    headers,
    body: body === undefined
      ? undefined
      : isForm
        ? body
        : JSON.stringify(body),
  });

  // No intentar renovar durante login, registro o refresh.
  const esAuth = path.startsWith('/auth/');

  if (response.status === 401 && retry && !esAuth) {
    try {
      await refreshToken();
      return send(method, path, body, false, extraHeaders);
    } catch {
      clearAccessToken();

      window.dispatchEvent(new Event('panda:sesion-expirada'));

      throw new ApiError(401, {
        code: 'SESSION_EXPIRED',
        message: 'Tu sesión expiró.',
      });
    }
  }

  if (response.status === 204) {
    return null;
  }

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    throw new ApiError(response.status, data?.error);
  }

  return data;
}

// Métodos de autenticación.
export const api = {
  async login(credentials) {
    const data = await send('POST', '/auth/login', credentials);
    setAccessToken(data.accessToken);
    return data;
  },

  async register(credentials) {
    const data = await send('POST', '/auth/registro', credentials);
    setAccessToken(data.accessToken);
    return data;
  },

  async getActividades() {
    const response = await send('GET', '/actividades');
    return response.data;
  },
};
