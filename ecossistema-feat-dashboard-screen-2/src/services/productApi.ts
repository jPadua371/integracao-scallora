export type PlatformType = "shopee" | "mercadolivre" | "amazon" | "magalu" | "outros";
export type ProductStatus = "active" | "inactive" | "out_of_stock" | "pending_link";

export interface Product {
  id: string;
  name: string;
  sku_or_external_id?: string;
  platform: PlatformType;
  platform_display_name: string;
  category?: string;
  price?: number;
  commission_percentage?: number;
  commission_fixed_value?: number;
  affiliate_link?: string;
  original_url?: string;
  image_url?: string;
  status: ProductStatus;
  last_synced_at?: string;
  created_at: string;
}

export interface ProductStats {
  total_products: number;
  active_products: number;
  total_platforms: number;
  missing_affiliate_links: number;
}

export interface ProductFilters {
  search?: string;
  platform?: string;
  category?: string;
  status?: string;
  ordering?: "name" | "-name" | "price" | "-price" | "created_at" | "-created_at";
  page?: number;
  page_size?: number;
}

export interface PaginatedProductsResponse {
  count: number;
  next: string | null;
  previous: string | null;
  results: Product[];
}

export interface CreateProductInput {
  name: string;
  platform: PlatformType;
  affiliate_link?: string;
  original_url?: string;
  price?: number;
  category?: string;
  image_url?: string;
}

import { djangoRequest } from "./djangoClient";

const BASE = "/api/desktop/catalog";

function unwrap<T>(res: Awaited<ReturnType<typeof djangoRequest<T>>>, fallback: string): T {
  if (!res.ok) throw new Error(res.status === 401 ? "Sessão expirada. Entre novamente." : res.error || fallback);
  return res.data as T;
}

export const productsApi = {
  /** Lista paginada e filtrada de produtos do usuário autenticado. */
  async getProducts(filters: ProductFilters = {}): Promise<PaginatedProductsResponse> {
    const params = new URLSearchParams();
    if (filters.search) params.append("search", filters.search);
    if (filters.platform && filters.platform !== "all") params.append("platform", filters.platform);
    if (filters.category && filters.category !== "all") params.append("category", filters.category);
    if (filters.status && filters.status !== "all") params.append("status", filters.status);
    if (filters.ordering) params.append("ordering", filters.ordering);
    if (filters.page) params.append("page", String(filters.page));
    if (filters.page_size) params.append("page_size", String(filters.page_size));
    return unwrap(await djangoRequest<PaginatedProductsResponse>(`${BASE}/?${params.toString()}`), "Erro ao carregar produtos.");
  },

  async getStats(): Promise<ProductStats> {
    return unwrap(await djangoRequest<ProductStats>(`${BASE}/stats/`), "Erro ao obter estatísticas.");
  },

  async createProduct(data: CreateProductInput): Promise<Product> {
    return unwrap(await djangoRequest<Product>(`${BASE}/`, { method: "POST", body: data }), "Erro ao cadastrar produto.");
  },

  async updateProduct(id: string, data: Partial<CreateProductInput>): Promise<Product> {
    return unwrap(await djangoRequest<Product>(`${BASE}/${id}/`, { method: "PATCH", body: data }), "Falha ao atualizar o produto.");
  },

  async deleteProduct(id: string): Promise<void> {
    unwrap(await djangoRequest<unknown>(`${BASE}/${id}/`, { method: "DELETE" }), "Erro ao remover o produto.");
  },

  /** Reavalia o catálogo; novos produtos chegam pela Coleta Geral. */
  async syncProducts(): Promise<{ message: string; synced_count: number }> {
    return unwrap(await djangoRequest<{ message: string; synced_count: number }>(`${BASE}/sync/`, { method: "POST" }), "Falha ao reavaliar o catálogo.");
  },
};
