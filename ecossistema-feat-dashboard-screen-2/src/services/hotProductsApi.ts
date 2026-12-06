import type { Product } from "../types/hotProductsTypes";
import { djangoRequest } from "./djangoClient";

interface RawHotProduct extends Omit<Product, "imageUrl"> {
  imageUrl?: string | null;
  image_url?: string | null;
  imagem_url?: string | null;
}

function toProducts(list: unknown): Product[] {
  if (!Array.isArray(list)) return [];
  return (list as RawHotProduct[]).map((p) => {
    const rawImage = (p.imageUrl ?? p.image_url ?? p.imagem_url ?? "").trim();
    return {
      ...p,
      imageUrl: rawImage || undefined,
      updatedAt: p.updatedAt ?? new Date().toISOString(),
    };
  });
}

export async function getHotProducts(): Promise<Product[]> {
  const res = await djangoRequest<{ produtos: unknown }>("/api/desktop/hot-products/");
  if (!res.ok) {
    throw new Error(
      res.status === 401
        ? "Sessão expirada. Entre novamente."
        : "Não foi possível carregar os produtos em alta no momento. Tente novamente.",
    );
  }
  return toProducts(res.data?.produtos);
}

export async function refreshHotProducts(): Promise<Product[]> {
  const res = await djangoRequest<{ produtos: unknown }>("/api/desktop/hot-products/refresh/", { method: "POST" });
  if (!res.ok) {
    throw new Error("Falha ao recalcular as métricas de rentabilidade. Verifique sua conexão.");
  }
  return toProducts(res.data?.produtos);
}
