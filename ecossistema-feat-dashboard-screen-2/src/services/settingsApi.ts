import { djangoRequest } from "./djangoClient";

export interface BackendPreferencesSettings {
  theme_preference: "light" | "dark";
  timezone: string;
  meta_investimento_mensal: number | null;
  meta_retorno_mensal: number | null;
  campanha_sazonal: string;
  turno_padrao: string;
  cache_retencao_hours: number;
}

export interface BackendChannelConfig {
  ativo: boolean;
  destino: string;
  token_salvo: boolean;
  endpoint?: string;
}

export interface BackendSystemAlert {
  id: number;
  codigo: string;
  canal: string;
  nivel: string;
  titulo: string;
  mensagem: string;
  atualizado_em: string | null;
}

export interface BackendNotificationsSettings {
  auto_publicar_ofertas: boolean;
  canais_automaticos: string[];
  telegram: BackendChannelConfig;
  whatsapp: BackendChannelConfig & { endpoint: string };
  unread_notifications: number;
  recent_alerts: BackendSystemAlert[];
}

export interface BackendTrustedDevice {
  id: number;
  label: string;
  device_type: string;
  created_at: string | null;
  last_used_at: string | null;
  expires_at: string | null;
}

export interface BackendSecurityEvent {
  id: number;
  event_type: string;
  label: string;
  created_at: string | null;
}

export interface BackendSecuritySettings {
  totp_enabled: boolean;
  security_version: number;
  trusted_devices: BackendTrustedDevice[];
  recent_events: BackendSecurityEvent[];
}

export interface BackendSettingsResponse {
  sucesso: boolean;
  preferences: BackendPreferencesSettings;
  notifications: BackendNotificationsSettings;
  security: BackendSecuritySettings;
}

export async function fetchBackendSettings(): Promise<{ ok: true; data: BackendSettingsResponse } | { ok: false; error: string }> {
  const res = await djangoRequest<BackendSettingsResponse>("/api/desktop/settings/");
  if (!res.ok) return { ok: false, error: res.error };
  return { ok: true, data: res.data };
}

export async function updateBackendSettings(payload: {
  preferences?: Partial<BackendPreferencesSettings>;
  notifications?: {
    auto_publicar_ofertas?: boolean;
    canais_automaticos?: string[];
    telegram?: { ativo?: boolean; destino?: string; token?: string };
    whatsapp?: { ativo?: boolean; destino?: string; endpoint?: string; token?: string };
  };
}): Promise<{ ok: true; data: BackendSettingsResponse } | { ok: false; error: string }> {
  const res = await djangoRequest<BackendSettingsResponse>("/api/desktop/settings/", {
    method: "PATCH",
    body: payload,
  });
  if (!res.ok) return { ok: false, error: res.error };
  return { ok: true, data: res.data };
}

export async function revokeTrustedDevice(deviceId: number): Promise<{ ok: true; data: BackendSettingsResponse } | { ok: false; error: string }> {
  const res = await djangoRequest<BackendSettingsResponse>(`/api/desktop/settings/devices/${deviceId}/revoke/`, {
    method: "POST",
  });
  if (!res.ok) return { ok: false, error: res.error };
  return { ok: true, data: res.data };
}

export async function saveMarketplaceIntegration(payload: {
  provider: string;
  account_label: string;
  client_id?: string;
  client_secret?: string;
  partner_tag?: string;
  affiliate_id?: string;
}): Promise<{ ok: true; connection: any } | { ok: false; error: string }> {
  const res = await djangoRequest<{ sucesso: boolean; connection: any }>("/api/desktop/integrations/", {
    method: "POST",
    body: payload,
  });
  if (!res.ok) return { ok: false, error: res.error };
  return { ok: true, connection: res.data.connection };
}

export async function deleteMarketplaceIntegration(id: number): Promise<{ ok: true } | { ok: false; error: string }> {
  const res = await djangoRequest<{ sucesso: boolean }>(`/api/desktop/integrations/${id}/`, {
    method: "DELETE",
  });
  if (!res.ok) return { ok: false, error: res.error };
  return { ok: true };
}

export async function syncMarketplaceCatalog(): Promise<{ ok: true; synced_count: number; message: string } | { ok: false; error: string }> {
  const res = await djangoRequest<{ message: string; synced_count: number }>("/api/desktop/catalog/sync/", {
    method: "POST",
  });
  if (!res.ok) return { ok: false, error: res.error };
  return { ok: true, synced_count: res.data.synced_count, message: res.data.message };
}
