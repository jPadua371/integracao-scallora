import { clearToken, djangoRequest, setToken } from "./djangoClient";

export interface UserProfile {
  id: number;
  username: string;
  nome: string;
  email: string;
  telefone?: string;
  nicho?: string;
  cidade?: string;
  estado?: string;
  pais?: string;
  timezone?: string;
}

interface LoginResponse {
  sucesso: boolean;
  token: string;
  usuario: UserProfile;
}

interface MeResponse {
  sucesso: boolean;
  usuario: UserProfile;
}

const USER_STORAGE_KEY = "skallora_user";
export const USER_UPDATED_EVENT = "skallora:user-updated";

export function getCachedUser(): UserProfile | null {
  try {
    const raw = localStorage.getItem(USER_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as UserProfile) : null;
  } catch {
    return null;
  }
}

export function setCachedUser(user: UserProfile | null): void {
  try {
    if (user) {
      localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
    } else {
      localStorage.removeItem(USER_STORAGE_KEY);
    }
    window.dispatchEvent(new Event(USER_UPDATED_EVENT));
  } catch {
    // ignore storage errors
  }
}

export async function login(username: string, password: string): Promise<{ ok: true } | { ok: false; error: string }> {
  // O Django guarda o username em minúsculas (e-mail), como na tela de login web.
  const res = await djangoRequest<LoginResponse>("/api/desktop/login/", {
    method: "POST",
    body: { username: username.trim().toLowerCase(), password },
    anonymous: true,
  });
  if (!res.ok) return { ok: false, error: res.error };
  setToken(res.data.token);
  setCachedUser(res.data.usuario);
  return { ok: true };
}

export async function register(
  name: string,
  email: string,
  password: string,
  extra?: { telefone?: string; nicho?: string },
): Promise<{ ok: true } | { ok: false; error: string }> {
  let timezone = "America/Sao_Paulo";
  try {
    timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || timezone;
  } catch {
    /* mantém o padrão */
  }
  // Cria a conta no banco e exige login explícito na tela de login.
  const res = await djangoRequest<LoginResponse>("/api/desktop/register/", {
    method: "POST",
    body: {
      nome: name.trim(),
      email: email.trim().toLowerCase(),
      password,
      telefone: extra?.telefone?.trim() ?? "",
      nicho: extra?.nicho?.trim() ?? "",
      timezone,
    },
    anonymous: true,
  });
  if (!res.ok) return { ok: false, error: res.error };
  clearToken();
  setCachedUser(null);
  return { ok: true };
}

export async function fetchCurrentUser(): Promise<UserProfile | null> {
  const res = await djangoRequest<MeResponse>("/api/desktop/me/");
  if (!res.ok || !res.data?.usuario) return null;
  setCachedUser(res.data.usuario);
  return res.data.usuario;
}

export async function updateCurrentUser(
  payload: Partial<Pick<UserProfile, "nome" | "telefone" | "nicho" | "cidade" | "estado" | "pais">>,
): Promise<{ ok: true; user: UserProfile } | { ok: false; error: string }> {
  const res = await djangoRequest<MeResponse>("/api/desktop/me/", {
    method: "PATCH",
    body: payload,
  });
  if (!res.ok) return { ok: false, error: res.error };
  setCachedUser(res.data.usuario);
  return { ok: true, user: res.data.usuario };
}

export function logout(): void {
  clearToken();
  setCachedUser(null);
}
