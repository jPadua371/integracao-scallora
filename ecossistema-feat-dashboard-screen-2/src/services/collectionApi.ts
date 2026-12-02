/**
 * CAMADA DE SERVIÇO — COLETA GERAL
 *
 * Conversa com a API autenticada do Django (/api/desktop/*), que controla os
 * coletores (Magazine Luiza e Mercado Livre):
 *
 *  - GET  /api/desktop/magalu/status/   → estado do coletor + progresso
 *  - GET  /api/desktop/executions/      → execuções (data da última)
 *  - GET  /api/desktop/logs/            → logs de uma execução
 *  - POST /api/desktop/magalu/start/    → inicia (marketplace, categorias, keywords, loops)
 *  - POST /api/desktop/magalu/pause/    → pausa (no próximo ponto seguro)
 *  - POST /api/desktop/magalu/resume/   → retoma
 *  - POST /api/desktop/magalu/stop/     → parada segura
 */

import type {
  Category,
  CollectionActionResult,
  CollectionLog,
  CollectionState,
  CollectionStatus,
  LogLevel,
  Marketplace,
  NewCategoryInput,
} from "../types/collectionTypes";
import { djangoRequest, type ApiResult } from "./djangoClient";

/* ============================================================
   MAPEAMENTOS BACKEND → FRONT
   ============================================================ */

function mapStatus(raw: unknown): CollectionStatus {
  switch (String(raw ?? "parado").toLowerCase()) {
    case "iniciando":
    case "verificando_login":
    case "aguardando_login":
    case "logado":
      return "starting";
    case "executando":
      return "running";
    case "pausado":
      return "paused";
    case "parando":
      return "stopping";
    case "erro":
    case "ocupado":
      return "error";
    default:
      return "idle";
  }
}

function mapLevel(raw: unknown): LogLevel {
  switch (String(raw ?? "").toUpperCase()) {
    case "OK":
    case "SUCCESS":
    case "SUCESSO":
      return "success";
    case "WARNING":
    case "WARN":
    case "AVISO":
      return "warning";
    case "ERROR":
    case "ERRO":
      return "error";
    default:
      return "info";
  }
}

function toCategoryName(value: string): string {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

/* ============================================================
   CATÁLOGOS (nativas fixas; personalizadas vêm da API)
   ============================================================ */

const NATIVE_CATEGORIES = ["cozinha", "quarto", "sala", "banheiro", "acessórios"];

export const MAGALU_ID = "magalu";
export const MERCADOLIVRE_ID = "mercadolivre";
const SUPPORTED_MARKETPLACES = new Set([MAGALU_ID]);

export async function fetchMarketplaces(): Promise<Marketplace[]> {
  return [
    { id: "magalu", name: "Magazine Luiza", description: "Coleta automática de ofertas e links de afiliado.", color: "#0086ff", status: "available" },
    { id: "mercadolivre", name: "Mercado Livre", description: "Integração indisponível no momento.", color: "#ffe600", status: "unavailable" },
    { id: "amazon", name: "Amazon", description: "Integração indisponível no momento.", color: "#ff9900", status: "unavailable" },
    { id: "shopee", name: "Shopee", description: "Integração indisponível no momento.", color: "#ee4d2d", status: "unavailable" },
    { id: "tiktokshop", name: "TikTok Shop", description: "Integração indisponível no momento.", color: "#000000", status: "unavailable" },
  ];
}

export async function fetchCategories(): Promise<Category[]> {
  const natives: Category[] = NATIVE_CATEGORIES.map((value) => ({
    id: value,
    name: toCategoryName(value),
    isNative: true,
    loop: false,
  }));
  const res = await djangoRequest<any>("/api/desktop/categories/");
  const customs: Category[] =
    res.ok && Array.isArray(res.data?.personalizadas)
      ? res.data.personalizadas.map((c: any) => ({
          id: String(c.id),
          name: String(c.name ?? c.id),
          isNative: false,
          loop: false,
          keywords: Array.isArray(c.chamadas) ? c.chamadas : [],
        }))
      : [];
  return [...natives, ...customs];
}

export async function createCategory(input: NewCategoryInput): Promise<Category | null> {
  const res = await djangoRequest<any>("/api/desktop/categories/", {
    method: "POST",
    body: {
      chave: input.name,
      chamadas: Array.isArray(input.keywords) ? input.keywords : [],
      divulgar_sem_template: true,
    },
  });
  if (!res.ok) return null;
  return { id: String(res.data.id), name: String(res.data.name ?? input.name), isNative: false, loop: false, keywords: input.keywords };
}

export async function deleteCategory(id: string): Promise<boolean> {
  const res = await djangoRequest<any>(`/api/desktop/categories/?id=${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  return res.ok;
}

/* ============================================================
   LEITURA
   ============================================================ */

export async function fetchCollectionState(): Promise<CollectionState | null> {
  const [statusRes, execRes] = await Promise.all([
    djangoRequest<any>("/api/desktop/magalu/status/"),
    djangoRequest<any>("/api/desktop/executions/?limit=1"),
  ]);
  if (!statusRes.ok) return null;

  const s = statusRes.data ?? {};
  const lastExecution = execRes.ok ? execRes.data?.execucoes?.[0] : null;
  const status = mapStatus(s.status ?? s.estado);
  const busyByOther = String(s.status ?? "").toLowerCase() === "ocupado";

  const keywords: string[] = Array.isArray(s.keywords) ? s.keywords : [];
  const categories: string[] = Array.isArray(s.categorias) ? s.categorias : [];
  const activeMarketplace =
    s.marketplace === MERCADOLIVRE_ID || String(s.marketplace ?? "").toUpperCase() === "MERCADO_LIVRE"
      ? MERCADOLIVRE_ID
      : MAGALU_ID;

  return {
    status,
    marketplaceId: status === "idle" || status === "error" ? null : activeMarketplace,
    categoryIds: [...categories, ...keywords],
    lastRunAt: s.inicio ?? lastExecution?.inicio ?? null,
    processedProducts: typeof s.progresso?.processados === "number" ? s.progresso.processados : null,
    error: busyByOther
      ? "O coletor está em uso por outro usuário. Aguarde a finalização."
      : s.erro || null,
    executionId: s.execucao_id ?? lastExecution?.id ?? null,
    magaluConnected: Boolean(s.magalu_connected),
  };
}

/** Logs da execução informada (mais recentes primeiro). */
export async function fetchCollectionLogs(executionId?: number | null): Promise<CollectionLog[]> {
  if (!executionId) return [];
  const res = await djangoRequest<any>(`/api/desktop/logs/?execution_id=${executionId}&limit=500`);
  if (!res.ok || !Array.isArray(res.data?.logs)) return [];
  return res.data.logs
    .slice(-50)
    .reverse()
    .map((l: any) => ({
      id: String(l.id),
      at: l.criado_em,
      level: mapLevel(l.nivel),
      message: String(l.mensagem ?? ""),
    }));
}

/* ============================================================
   ESCRITA
   ============================================================ */

async function afterAction(res: ApiResult<any>): Promise<CollectionActionResult> {
  if (!res.ok) {
    const missing: string[] | undefined = res.data?.keywords_sem_template;
    const error = missing?.length
      ? `Configure um template de divulgação para: ${missing.join(", ")}.`
      : res.error;
    return { state: null, error, warnings: [] };
  }
  const warnings: string[] = Array.isArray(res.data?.avisos)
    ? res.data.avisos.map((a: any) => String(a.mensagem ?? a)).filter(Boolean)
    : [];
  return { state: await fetchCollectionState(), error: null, warnings };
}

export async function startCollection(args: {
  marketplaceId: string;
  categories: Category[];
}): Promise<CollectionActionResult> {
  if (!SUPPORTED_MARKETPLACES.has(args.marketplaceId)) {
    return { state: null, error: "Este marketplace ainda não está disponível para coleta na web.", warnings: [] };
  }
  const natives = args.categories.filter((c) => c.isNative);
  const customs = args.categories.filter((c) => !c.isNative);
  const res = await djangoRequest<any>("/api/desktop/magalu/start/", {
    method: "POST",
    body: {
      marketplace: args.marketplaceId,
      categorias: natives.map((c) => c.id),
      keywords: customs.map((c) => c.id),
      categorias_loop: natives.filter((c) => c.loop).map((c) => c.id),
      keywords_loop: customs.filter((c) => c.loop).map((c) => c.id),
    },
  });
  return afterAction(res);
}

export async function pauseCollection(): Promise<CollectionActionResult> {
  return afterAction(await djangoRequest<any>("/api/desktop/magalu/pause/", { method: "POST" }));
}

export async function resumeCollection(): Promise<CollectionActionResult> {
  return afterAction(await djangoRequest<any>("/api/desktop/magalu/resume/", { method: "POST" }));
}

export async function stopCollection(): Promise<CollectionActionResult> {
  return afterAction(await djangoRequest<any>("/api/desktop/magalu/stop/", { method: "POST" }));
}