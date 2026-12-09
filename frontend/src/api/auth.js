// src/api/auth.js
import { api, setToken } from "./cliente";

export async function login(email, password) {
  const s = await api("/auth/login", { method: "POST", body: { email, password } });
  setToken(s.accessToken);
  return s.usuario;
}

export async function registro(email, password, mayorEdad, consentimientos) {
  const s = await api("/auth/registro", {
    method: "POST",
    body: { email, password, mayorEdad, consentimientos },
  });
  setToken(s.accessToken);
  return s.usuario;
}

export const logout = async () => { await api("/auth/logout", { method: "POST" }); setToken(null); };