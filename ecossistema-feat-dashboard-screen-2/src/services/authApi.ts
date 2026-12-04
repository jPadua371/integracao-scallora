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

/** Erro de API com as mensagens por campo devolvidas pelo Django (`campos`). */
export type AuthFailure = { ok: false; error: string; fields?: Record<string, string[]>; code?: string };

function failure(res: { error: string; data: any }): AuthFailure {
  return {
    ok: false,
    error: res.error,
    fields: res.data?.campos ?? undefined,
    code: res.data?.codigo ?? undefined,
  };
}

export async function login(
  username: string,
  password: string,
  remember = true,
): Promise<{ ok: true } | AuthFailure> {
  // O Django guarda o username em minúsculas (e-mail), como na tela de login web.
  const res = await djangoRequest<LoginResponse>("/api/desktop/login/", {
    method: "POST",
    body: { username: username.trim().toLowerCase(), password },
    anonymous: true,
  });
  if (!res.ok) return failure(res);
  setToken(res.data.token, remember);
  setCachedUser(res.data.usuario);
  return { ok: true };
}

export async function register(
  name: string,
  email: string,
  password: string,
  extra?: { telefone?: string; nicho?: string },
): Promise<{ ok: true } | AuthFailure> {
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
  if (!res.ok) return failure(res);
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

// ------------------------------------------------------ recuperação de senha

export async function requestPasswordReset(
  email: string,
): Promise<{ ok: true; message: string; devLink?: string } | AuthFailure> {
  const res = await djangoRequest<{ sucesso: boolean; mensagem: string; dev_link?: string }>(
    "/api/desktop/password-reset/",
    {
      method: "POST",
      body: { email: email.trim().toLowerCase() },
      anonymous: true,
    },
  );
  if (!res.ok) return failure(res);
  return { ok: true, message: res.data.mensagem, devLink: res.data.dev_link };
}

export type EmailCheckResult =
  | { status: "ok" }
  | { status: "invalid"; error: string; code?: string }
  | { status: "unknown" };

/** Confere no servidor se o domínio do e-mail existe e se já há conta com ele. */
export async function checkEmailAvailability(email: string): Promise<EmailCheckResult> {
  const res = await djangoRequest<{ valido: boolean; erro?: string; codigo?: string }>("/api/desktop/email-check/", {
    method: "POST",
    body: { email: email.trim().toLowerCase() },
    anonymous: true,
  });
  // Falha de rede/limite: não bloqueia o usuário, o cadastro valida de novo no servidor.
  if (!res.ok) return { status: "unknown" };
  if (res.data.valido) return { status: "ok" };
  return { status: "invalid", error: res.data.erro ?? "E-mail inválido.", code: res.data.codigo };
}

export async function validatePasswordResetLink(uid: string, token: string): Promise<{ ok: true } | AuthFailure> {
  const res = await djangoRequest("/api/desktop/password-reset/validate/", {
    method: "POST",
    body: { uid, token },
    anonymous: true,
  });
  return res.ok ? { ok: true } : failure(res);
}

export async function confirmPasswordReset(
  uid: string,
  token: string,
  password: string,
  passwordConfirm: string,
): Promise<{ ok: true; message: string } | AuthFailure> {
  const res = await djangoRequest<{ sucesso: boolean; mensagem: string }>("/api/desktop/password-reset/confirm/", {
    method: "POST",
    body: { uid, token, password, password_confirm: passwordConfirm },
    anonymous: true,
  });
  if (!res.ok) return failure(res);
  return { ok: true, message: res.data.mensagem };
}

export function logout(): void {
  clearToken();
  setCachedUser(null);
}
