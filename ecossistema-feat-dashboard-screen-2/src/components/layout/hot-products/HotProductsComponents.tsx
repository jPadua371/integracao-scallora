import { useState, useEffect } from "react";


import {
  AlertTriangle,
  TrendingUp,
  HelpCircle,
  ExternalLink,
  Copy,
  Check,
  Image as ImageIcon,
  X,
  ChevronDown,
  ChevronUp,
  RotateCcw,
  ShieldAlert,
} from "lucide-react";
import { motion } from "framer-motion";
import type {
  AdvancedFilters,
  Flag,
  Marketplace,
  ProductWithMetrics,
  Tier,
} from "../../../types/hotProductsTypes";
import { FLAG_LABELS, TIER_LABELS } from "../../../lib/profitability";

const getHighResImageUrl = (url?: string | null): string | undefined => {
  if (!url) return undefined;
  let upgraded = url.trim();
  if (!upgraded) return undefined;

  if (upgraded.startsWith("//")) {
    upgraded = "https:" + upgraded;
  } else if (upgraded.startsWith("http://")) {
    upgraded = "https://" + upgraded.slice("http://".length);
  }

  if (upgraded.includes("images.unsplash.com")) {
    upgraded = upgraded.replace(/([?&])w=\d+/g, "$1w=800").replace(/([?&])q=\d+/g, "$1q=85");
  }
  if (upgraded.includes("susercontent.com") || upgraded.includes("shopee")) {
    upgraded = upgraded.replace(/_tn(\.[a-zA-Z0-9]+)?(\?.*)?$/, "$1$2");
  }
  if (upgraded.includes("mlstatic.com")) {
    upgraded = upgraded.replace(/-[IVSTN]\.(jpg|jpeg|png|webp)(\?.*)?$/i, "-O.$1$2");
  }
  if (upgraded.includes("media-amazon.com") || upgraded.includes("ssl-images-amazon.com")) {
    upgraded = upgraded.replace(/\._[A-Z0-9_,]+_\.(jpg|jpeg|png|webp)$/i, "._SL800_.$1");
  }
  if (upgraded.includes("mlcdn.com.br")) {
    upgraded = upgraded.replace(/\/\d{2,3}x\d{2,3}\//, "/800x800/");
  }

  return upgraded;
};

function HotProductImage({
  src,
  alt,
  className,
  iconClassName,
  lazy = true,
}: {
  src?: string | null;
  alt: string;
  className: string;
  iconClassName: string;
  lazy?: boolean;
}) {
  const [imgSrc, setImgSrc] = useState<string | undefined>(() => getHighResImageUrl(src));
  const [hasError, setHasError] = useState(false);

  useEffect(() => {
    setImgSrc(getHighResImageUrl(src));
    setHasError(false);
  }, [src]);

  if (!imgSrc || hasError) {
    return (
      <div className="h-full w-full flex items-center justify-center">
        <ImageIcon className={iconClassName} />
      </div>
    );
  }

  const handleError = () => {
    if (src && imgSrc !== src) {
      setImgSrc(src);
    } else {
      setHasError(true);
    }
  };

  return (
    <img
      src={imgSrc}
      alt={alt}
      className={className}
      loading={lazy ? "lazy" : undefined}
      decoding="async"
      referrerPolicy="no-referrer"
      onError={handleError}
    />
  );
}

export const formatBRL = (val: number) =>
  val.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

export const formatInt = (val: number) => val.toLocaleString("pt-BR");

export const formatPercent = (val: number) =>
  `${val.toLocaleString("pt-BR", {
    minimumFractionDigits: val % 1 === 0 ? 0 : 1,
    maximumFractionDigits: 1,
  })}%`;

const hasDiscount = (p: { previousPrice: number; currentPrice: number; discountPercent: number }) =>
  p.discountPercent > 0 && p.previousPrice > p.currentPrice;

export const formatRelative = (iso: string) => {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "agora";
  if (mins < 60) return `${mins}min atrás`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h atrás`;
  return `${Math.floor(hrs / 24)}d atrás`;
};

const TIER_STYLES: Record<
  Tier,
  {
    bar: string;
    badge: string;
    text: string;
    dot: string;
    hex: string;
  }
> = {
  excellent: {
    bar: "bg-emerald-500 dark:bg-emerald-400",
    badge:
      "bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800",
    text: "text-emerald-700 dark:text-emerald-300",
    dot: "bg-emerald-500",
    hex: "#10b981",
  },
  good: {
    bar: "bg-blue-500 dark:bg-blue-400",
    badge:
      "bg-blue-50 dark:bg-blue-950/50 text-blue-700 dark:text-blue-300 border-blue-200 dark:border-blue-800",
    text: "text-blue-700 dark:text-blue-300",
    dot: "bg-blue-500",
    hex: "#3b82f6",
  },
  regular: {
    bar: "bg-amber-500 dark:bg-amber-400",
    badge:
      "bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800",
    text: "text-amber-700 dark:text-amber-300",
    dot: "bg-amber-500",
    hex: "#f59e0b",
  },
  weak: {
    bar: "bg-red-500 dark:bg-red-400",
    badge:
      "bg-red-50 dark:bg-red-950/50 text-red-700 dark:text-red-300 border-red-200 dark:border-red-800",
    text: "text-red-700 dark:text-red-300",
    dot: "bg-red-500",
    hex: "#ef4444",
  },
  unknown: {
    bar: "bg-gray-300 dark:bg-gray-700",
    badge:
      "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400 border-gray-200 dark:border-gray-700",
    text: "text-gray-600 dark:text-gray-400",
    dot: "bg-gray-400",
    hex: "#9ca3af",
  },
};

/* =========================================================
   2. FlagBadge — Alertas de Perfil do Produto
========================================================= */
export function FlagBadge({ flag }: { flag: Flag }) {
  if (flag === "high_commission_low_sales") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md border border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 text-[10px] font-medium">
        <AlertTriangle className="h-3 w-3 shrink-0" />
        <span>{FLAG_LABELS[flag]}</span>
      </span>
    );
  }

  if (flag === "high_sales_low_commission") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md border border-sky-200 dark:border-sky-800 bg-sky-50 dark:bg-sky-950/40 text-sky-700 dark:text-sky-300 text-[10px] font-medium">
        <TrendingUp className="h-3 w-3 shrink-0" />
        <span>{FLAG_LABELS[flag]}</span>
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md border border-gray-200 dark:border-gray-700 bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-300 text-[10px] font-medium">
      <HelpCircle className="h-3 w-3 shrink-0" />
      <span>{FLAG_LABELS[flag]}</span>
    </span>
  );
}

/* =========================================================
   3. MarketplaceChips — Seleção Múltipla com Contagem
========================================================= */
export function MarketplaceChips({
  marketplaces,
  countsByMarketplace,
  totalCount,
  selectedMarketplaces,
  onToggleMarketplace,
  onSelectAll,
}: {
  marketplaces: Marketplace[];
  countsByMarketplace: Map<Marketplace, number>;
  totalCount: number;
  selectedMarketplaces: Marketplace[];
  onToggleMarketplace: (mp: Marketplace) => void;
  onSelectAll: () => void;
}) {
  const isAllSelected = selectedMarketplaces.length === 0;

  return (
    <div
      role="group"
      aria-label="Filtrar por marketplace"
      className="flex items-center gap-1.5 overflow-x-auto pb-1 mb-4 no-scrollbar"
    >
      <button
        type="button"
        aria-pressed={isAllSelected}
        onClick={onSelectAll}
        className={`h-9 shrink-0 inline-flex items-center gap-1.5 px-3 rounded-md border text-xs font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/40 ${
          isAllSelected
            ? "bg-blue-600 border-blue-600 text-white shadow-2xs"
            : "bg-white dark:bg-gray-900 border-gray-200 dark:border-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800"
        }`}
      >
        <span>Todos</span>
        <span
          className={`px-1.5 py-0.2 rounded text-[10px] font-semibold ${
            isAllSelected
              ? "bg-blue-500 text-white"
              : "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400"
          }`}
        >
          {totalCount}
        </span>
      </button>

      {marketplaces.map((mp) => {
        const active = selectedMarketplaces.includes(mp);
        const count = countsByMarketplace.get(mp) ?? 0;

        return (
          <button
            key={mp}
            type="button"
            aria-pressed={active}
            onClick={() => onToggleMarketplace(mp)}
            className={`h-9 shrink-0 inline-flex items-center gap-1.5 px-3 rounded-md border text-xs font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/40 ${
              active
                ? "bg-blue-600 border-blue-600 text-white shadow-2xs"
                : "bg-white dark:bg-gray-900 border-gray-200 dark:border-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800"
            }`}
          >
            <span>{mp}</span>
            <span
              className={`px-1.5 py-0.2 rounded text-[10px] font-semibold ${
                active
                  ? "bg-blue-500 text-white"
                  : "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400"
              }`}
            >
              {count}
            </span>
          </button>
        );
      })}
    </div>
  );
}

/* =========================================================
   4. FiltersPanel — Painel de Filtros Numéricos Avançados
========================================================= */
export function FiltersPanel({
  filters,
  onChange,
  onClear,
  onClose,
}: {
  filters: AdvancedFilters;
  onChange: (next: AdvancedFilters) => void;
  onClear: () => void;
  onClose: () => void;
}) {
  const updateField = (key: keyof AdvancedFilters, value: string) => {
    onChange({ ...filters, [key]: value });
  };

  return (
    <div
      role="region"
      aria-label="Filtros avançados de rentabilidade"
      className="mb-5 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-4 shadow-xs"
    >
      <div className="flex items-center justify-between gap-2 mb-3">
        <span className="text-xs font-semibold text-gray-900 dark:text-gray-100">
          Filtros de Rentabilidade e Preço
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onClear}
            className="h-9 inline-flex items-center gap-1 px-2.5 rounded-md text-xs font-medium text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-100 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/40"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Limpar</span>
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar painel de filtros"
            className="h-9 w-9 inline-flex items-center justify-center rounded-md text-gray-500 hover:text-gray-800 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/40"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <label className="flex flex-col gap-1">
          <span className="text-[11px] font-medium text-gray-600 dark:text-gray-400">
            Comissão mínima (%)
          </span>
          <input
            type="number"
            inputMode="decimal"
            min={0}
            max={100}
            step="0.5"
            placeholder="Ex: 5"
            value={filters.minCommissionRate}
            onChange={(e) => updateField("minCommissionRate", e.target.value)}
            className="h-9 px-3 text-xs rounded-md border border-gray-200 dark:border-gray-800 bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500"
          />
        </label>

        <label className="flex flex-col gap-1">
          <span className="text-[11px] font-medium text-gray-600 dark:text-gray-400">
            Preço mínimo (R$)
          </span>
          <input
            type="number"
            inputMode="decimal"
            min={0}
            step="10"
            placeholder="Ex: 100"
            value={filters.minPrice}
            onChange={(e) => updateField("minPrice", e.target.value)}
            className="h-9 px-3 text-xs rounded-md border border-gray-200 dark:border-gray-800 bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500"
          />
        </label>

        <label className="flex flex-col gap-1">
          <span className="text-[11px] font-medium text-gray-600 dark:text-gray-400">
            Preço máximo (R$)
          </span>
          <input
            type="number"
            inputMode="decimal"
            min={0}
            step="10"
            placeholder="Ex: 2000"
            value={filters.maxPrice}
            onChange={(e) => updateField("maxPrice", e.target.value)}
            className="h-9 px-3 text-xs rounded-md border border-gray-200 dark:border-gray-800 bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500"
          />
        </label>
      </div>
    </div>
  );
}

/* =========================================================
   5. TopPicks — destaques do momento
========================================================= */
export function TopPicks({
  products,
  copiedId,
  onCopy,
  onPreview,
}: {
  products: ProductWithMetrics[];
  copiedId: string | null;
  onCopy: (product: ProductWithMetrics) => void;
  onPreview: (product: ProductWithMetrics) => void;
}) {
  const topThree = products
    .filter((p) => p.valueScore !== null)
    .sort((a, b) => (b.valueScore ?? -1) - (a.valueScore ?? -1))
    .slice(0, 3);

  if (topThree.length === 0) return null;

  return (
    <section aria-labelledby="top-picks-heading" className="mb-6">
      <div className="mb-3 flex items-end justify-between gap-2">
        <div>
          <h2 id="top-picks-heading" className="text-sm font-semibold text-gray-900 dark:text-gray-100">
            Destaques do momento
          </h2>
          <p className="text-xs text-gray-500 dark:text-gray-400">
            As oportunidades mais relevantes para o seu perfil agora
          </p>
        </div>
      </div>

      <ol className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {topThree.map((product, index) => {
          const isCopied = copiedId === product.id;
          return (
            <li
              key={product.id}
              className="group flex gap-3.5 rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-3 transition-shadow hover:shadow-md"
            >
              <button
                type="button"
                onClick={() => onPreview(product)}
                className="relative h-24 w-24 shrink-0 overflow-hidden rounded-lg bg-white ring-1 ring-gray-200 dark:ring-gray-800 focus:outline-none focus:ring-2 focus:ring-blue-500/50"
                aria-label={`Ver detalhes de ${product.name}`}
              >
                <HotProductImage
                  src={product.imageUrl}
                  alt={product.name}
                  className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                  iconClassName="h-6 w-6 text-gray-400"
                />
                <span className="absolute left-1.5 top-1.5 inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-blue-600 px-1 text-[10px] font-semibold text-white shadow-sm">
                  {index + 1}
                </span>
              </button>

              <div className="flex min-w-0 flex-1 flex-col">
                <button
                  type="button"
                  onClick={() => onPreview(product)}
                  className="text-left text-[13px] font-medium leading-snug text-gray-900 dark:text-gray-100 line-clamp-2 hover:text-blue-600 dark:hover:text-blue-400 focus:outline-none focus:underline"
                >
                  {product.name}
                </button>
                <p className="mt-1 text-xs text-gray-500 dark:text-gray-400 tabular-nums">
                  {formatBRL(product.currentPrice)}
                </p>
                <p className="mt-0.5 text-xs text-gray-600 dark:text-gray-300">
                  Comissão{" "}
                  <span className="font-semibold text-emerald-600 dark:text-emerald-400 tabular-nums">
                    {formatBRL(product.commissionPerSale)}
                  </span>
                </p>
                <div className="mt-auto flex items-center gap-1.5 pt-2">
                  <a
                    href={product.affiliateUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="h-8 flex-1 inline-flex items-center justify-center gap-1.5 rounded-md bg-blue-600 px-2 text-xs font-medium text-white transition-colors hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500/40"
                  >
                    <ExternalLink className="h-3.5 w-3.5" /> Abrir link
                  </a>
                  <CopyIconButton isCopied={isCopied} onCopy={() => onCopy(product)} name={product.name} size="sm" />
                </div>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

/** Botão quadrado de copiar o link de afiliado. */
function CopyIconButton({
  isCopied,
  onCopy,
  name,
  size = "md",
}: {
  isCopied: boolean;
  onCopy: () => void;
  name: string;
  size?: "sm" | "md";
}) {
  const box = size === "sm" ? "h-8 w-8" : "h-9 w-9";
  return (
    <button
      type="button"
      onClick={onCopy}
      aria-label={isCopied ? "Link copiado" : `Copiar link de ${name}`}
      title={isCopied ? "Link copiado" : "Copiar link de divulgação"}
      className={`${box} shrink-0 inline-flex items-center justify-center rounded-md border transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/40 ${
        isCopied
          ? "border-emerald-200 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400"
          : "border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800"
      }`}
    >
      {isCopied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
    </button>
  );
}

/* =========================================================
   6. ProfitMatrix — Matriz Comissão × Vendas (SVG Inline + Tabela sr-only)
========================================================= */
export function ProfitMatrix({
  products,
  onSelectProduct,
}: {
  products: ProductWithMetrics[];
  onSelectProduct: (product: ProductWithMetrics) => void;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [hoveredProduct, setHoveredProduct] =
    useState<ProductWithMetrics | null>(null);

  const validProducts = products.filter(
    (p): p is ProductWithMetrics & { salesCount30d: number } =>
      p.salesCount30d !== null && p.salesCount30d > 0
  );

  const W = 680;
  const H = 310;
  const PAD_L = 48;
  const PAD_R = 24;
  const PAD_T = 24;
  const PAD_B = 40;
  const plotW = W - PAD_L - PAD_R;
  const plotH = H - PAD_T - PAD_B;

  const minSales = Math.min(10, ...validProducts.map((p) => p.salesCount30d));
  const maxSales = Math.max(3000, ...validProducts.map((p) => p.salesCount30d));
  const minLog = Math.log10(Math.max(1, minSales));
  const maxLog = Math.log10(Math.max(10, maxSales));

  const maxComm = Math.max(16, ...validProducts.map((p) => p.commissionRate + 1));

  const getX = (sales: number) => {
    const ratio =
      maxLog === minLog
        ? 0.5
        : (Math.log10(Math.max(1, sales)) - minLog) / (maxLog - minLog);
    return PAD_L + ratio * plotW;
  };

  const getY = (comm: number) => {
    const ratio = Math.max(0, Math.min(1, comm / maxComm));
    return PAD_T + plotH - ratio * plotH;
  };

  const midX = getX(250);
  const midY = getY(7.5);
  const xTicks = [15, 50, 200, 800, 3000].filter(
    (v) => v >= minSales && v <= maxSales * 1.1
  );
  const yTicks = [0, 4, 8, 12, 16].filter((v) => v <= maxComm);

  // Sem dados de vendas (ex.: coleta da Magalu) a matriz não tem o que mostrar.
  if (validProducts.length === 0) return null;

  return (
    <div className="mb-5 rounded-lg border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-xs">
      <button
        type="button"
        onClick={() => setIsOpen((v) => !v)}
        aria-expanded={isOpen}
        className="w-full flex items-center justify-between gap-2 px-4 py-3 text-left focus:outline-none focus:ring-2 focus:ring-inset focus:ring-blue-500/40 rounded-lg"
      >
        <span className="flex items-center gap-2 text-sm font-semibold text-gray-900 dark:text-gray-100">
          <TrendingUp className="h-4 w-4 text-blue-500" /> Matriz comissão × vendas
          <span className="text-[11px] font-normal text-gray-500 dark:text-gray-400">
            {validProducts.length} produto{validProducts.length === 1 ? "" : "s"} com dados de vendas
          </span>
        </span>
        {isOpen ? <ChevronUp className="h-4 w-4 text-gray-400" /> : <ChevronDown className="h-4 w-4 text-gray-400" />}
      </button>
      {isOpen && (
        <div className="border-t border-gray-200 dark:border-gray-800 p-4">
          {validProducts.length === 0 ? (
            <p className="text-xs text-gray-500 dark:text-gray-400 text-center py-6">
              Nenhum produto com dados de vendas nos filtros atuais para exibir na matriz.
            </p>
          ) : (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-gray-500 dark:text-gray-400">
                <span>
                  Eixo X: Vendas em 30 dias (escala logarítmica) · Eixo Y: Comissão (%)
                </span>
                <div className="flex flex-wrap items-center gap-3">
                  {(["excellent", "good", "regular", "weak"] as const).map((t) => (
                    <span key={t} className="inline-flex items-center gap-1">
                      <span className={`h-2 w-2 rounded-full ${TIER_STYLES[t].dot}`} />
                      <span>{TIER_LABELS[t]}</span>
                    </span>
                  ))}
                </div>
              </div>

              <div className="relative w-full overflow-x-auto">
                <svg
                  viewBox={`0 0 ${W} ${H}`}
                  className="w-full min-w-[520px] h-auto select-none"
                  role="img"
                  aria-label="Gráfico de dispersão comparando comissão percentual e volume de vendas em 30 dias"
                >
                  <rect
                    x={midX}
                    y={PAD_T}
                    width={PAD_L + plotW - midX}
                    height={midY - PAD_T}
                    className="fill-emerald-500/5"
                  />
                  <rect
                    x={PAD_L}
                    y={PAD_T}
                    width={midX - PAD_L}
                    height={midY - PAD_T}
                    className="fill-amber-500/5"
                  />
                  <rect
                    x={midX}
                    y={midY}
                    width={PAD_L + plotW - midX}
                    height={PAD_T + plotH - midY}
                    className="fill-blue-500/5"
                  />
                  <rect
                    x={PAD_L}
                    y={midY}
                    width={midX - PAD_L}
                    height={PAD_T + plotH - midY}
                    className="fill-red-500/5"
                  />

                  {yTicks.map((tick) => {
                    const y = getY(tick);
                    return (
                      <g key={tick}>
                        <line
                          x1={PAD_L}
                          y1={y}
                          x2={PAD_L + plotW}
                          y2={y}
                          className="stroke-gray-200 dark:stroke-gray-800"
                          strokeWidth="1"
                        />
                        <text
                          x={PAD_L - 8}
                          y={y + 3.5}
                          textAnchor="end"
                          className="fill-gray-500 dark:fill-gray-400 text-[10px]"
                        >
                          {tick}%
                        </text>
                      </g>
                    );
                  })}

                  {xTicks.map((tick) => {
                    const x = getX(tick);
                    return (
                      <g key={tick}>
                        <line
                          x1={x}
                          y1={PAD_T}
                          x2={x}
                          y2={PAD_T + plotH}
                          className="stroke-gray-200 dark:stroke-gray-800"
                          strokeWidth="1"
                        />
                        <text
                          x={x}
                          y={PAD_T + plotH + 16}
                          textAnchor="middle"
                          className="fill-gray-500 dark:fill-gray-400 text-[10px]"
                        >
                          {formatInt(tick)}
                        </text>
                      </g>
                    );
                  })}

                  <line
                    x1={midX}
                    y1={PAD_T}
                    x2={midX}
                    y2={PAD_T + plotH}
                    className="stroke-gray-400/50 dark:stroke-gray-600"
                    strokeDasharray="4 4"
                  />
                  <line
                    x1={PAD_L}
                    y1={midY}
                    x2={PAD_L + plotW}
                    y2={midY}
                    className="stroke-gray-400/50 dark:stroke-gray-600"
                    strokeDasharray="4 4"
                  />

                  <text
                    x={PAD_L + 8}
                    y={PAD_T + 14}
                    className="fill-amber-600/80 dark:fill-amber-400/80 text-[10px] font-semibold"
                  >
                    Armadilha
                  </text>
                  <text
                    x={PAD_L + plotW - 8}
                    y={PAD_T + 14}
                    textAnchor="end"
                    className="fill-emerald-600/80 dark:fill-emerald-400/80 text-[10px] font-semibold"
                  >
                    Estrelas
                  </text>
                  <text
                    x={PAD_L + 8}
                    y={PAD_T + plotH - 8}
                    className="fill-red-600/80 dark:fill-red-400/80 text-[10px] font-semibold"
                  >
                    Evitar
                  </text>
                  <text
                    x={PAD_L + plotW - 8}
                    y={PAD_T + plotH - 8}
                    textAnchor="end"
                    className="fill-blue-600/80 dark:fill-blue-400/80 text-[10px] font-semibold"
                  >
                    Volume
                  </text>

                  <text
                    x={PAD_L + plotW / 2}
                    y={H - 6}
                    textAnchor="middle"
                    className="fill-gray-500 dark:fill-gray-400 text-[10px] font-medium"
                  >
                    Vendas nos últimos 30 dias (escala log)
                  </text>

                  {validProducts.map((p) => {
                    const cx = getX(p.salesCount30d);
                    const cy = getY(p.commissionRate);
                    const isHovered = hoveredProduct?.id === p.id;
                    const fillHex = TIER_STYLES[p.tier].hex;

                    return (
                      <g
                        key={p.id}
                        className="cursor-pointer"
                        onMouseEnter={() => setHoveredProduct(p)}
                        onMouseLeave={() => setHoveredProduct(null)}
                        onClick={() => onSelectProduct(p)}
                      >
                        <circle
                          cx={cx}
                          cy={cy}
                          r={isHovered ? 8 : 6}
                          fill={fillHex}
                          fillOpacity={0.9}
                          stroke="#ffffff"
                          strokeWidth={isHovered ? 2 : 1.5}
                        />
                      </g>
                    );
                  })}
                </svg>

                {hoveredProduct && (
                  <div className="mt-2 rounded-md border border-gray-200 dark:border-gray-800 bg-gray-50 dark:bg-gray-950 px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="font-semibold text-gray-900 dark:text-gray-100">
                      {hoveredProduct.name} ({hoveredProduct.marketplaceName})
                    </span>
                    <div className="flex flex-wrap items-center gap-3 text-[11px] text-gray-600 dark:text-gray-300">
                      <span>
                        Comissão:{" "}
                        <strong>{formatPercent(hoveredProduct.commissionRate)}</strong>
                      </span>
                      <span>
                        Vendas (30d):{" "}
                        <strong>
                          {hoveredProduct.salesCount30d !== null
                            ? formatInt(hoveredProduct.salesCount30d)
                            : "Sem dados"}
                        </strong>
                      </span>
                      <span>
                        Índice: <strong>{hoveredProduct.valueScore ?? "—"}</strong>
                      </span>
                    </div>
                  </div>
                )}
              </div>

              <table className="sr-only">
                <caption>
                  Relação entre comissão, vendas em 30 dias e índice de rentabilidade dos produtos
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Produto</th>
                    <th scope="col">Marketplace</th>
                    <th scope="col">Comissão</th>
                    <th scope="col">Vendas (30d)</th>
                    <th scope="col">Índice</th>
                  </tr>
                </thead>
                <tbody>
                  {validProducts.map((p) => (
                    <tr key={p.id}>
                      <td>{p.name}</td>
                      <td>{p.marketplaceName}</td>
                      <td>{formatPercent(p.commissionRate)}</td>
                      <td>{formatInt(p.salesCount30d)}</td>
                      <td>{p.valueScore ?? "Sem dados"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/* =========================================================
   7. ProductCard
========================================================= */
export function ProductCard({
  product,
  isCopied,
  onCopy,
  onPreview,
}: {
  product: ProductWithMetrics;
  isCopied: boolean;
  onCopy: () => void;
  onPreview: () => void;
}) {
  const discount = hasDiscount(product);

  return (
    <article className="group h-full flex flex-col overflow-hidden rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-lg hover:border-gray-300 dark:hover:border-gray-700">
      <button
        type="button"
        onClick={onPreview}
        className="relative aspect-square w-full overflow-hidden bg-white focus:outline-none focus:ring-2 focus:ring-inset focus:ring-blue-500/50"
        aria-label={`Ver detalhes de ${product.name}`}
      >
        <HotProductImage
          src={product.imageUrl}
          alt={product.name}
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
          iconClassName="h-10 w-10 text-gray-300"
        />
        {discount && (
          <span className="absolute left-3 top-3 inline-flex items-center rounded-md bg-red-600 px-2 py-0.5 text-[11px] font-semibold text-white shadow-sm">
            -{Math.round(product.discountPercent)}%
          </span>
        )}
      </button>

      <div className="flex flex-1 flex-col border-t border-gray-100 dark:border-gray-800 p-4">
        <p className="truncate text-[11px] font-medium uppercase tracking-wide text-gray-500 dark:text-gray-400">
          {product.marketplaceName}
          {product.category ? ` · ${product.category}` : ""}
        </p>
        <h3
          className="mt-1 text-sm font-medium leading-5 text-gray-900 dark:text-gray-100 line-clamp-2 min-h-10"
          title={product.name}
        >
          {product.name}
        </h3>

        <div className="mt-3 flex items-baseline gap-2">
          <span className="text-xl font-semibold tracking-tight text-gray-900 dark:text-gray-100 tabular-nums">
            {formatBRL(product.currentPrice)}
          </span>
          {discount && (
            <span className="text-xs text-gray-400 dark:text-gray-500 line-through tabular-nums">
              {formatBRL(product.previousPrice)}
            </span>
          )}
        </div>

        <div className="mt-3 flex items-center justify-between gap-2 rounded-lg bg-emerald-50 dark:bg-emerald-950/30 px-3 py-2">
          <span className="text-xs font-medium text-emerald-800 dark:text-emerald-300">Sua comissão</span>
          <span className="text-right tabular-nums">
            <span className="text-sm font-semibold text-emerald-700 dark:text-emerald-400">
              {formatBRL(product.commissionPerSale)}
            </span>
            <span className="ml-1 text-[11px] text-emerald-700/70 dark:text-emerald-400/70">
              {formatPercent(product.commissionRate)}
            </span>
          </span>
        </div>

        {product.salesCount30d !== null && (
          <p className="mt-2 text-xs text-gray-500 dark:text-gray-400">
            {formatInt(product.salesCount30d)} vendas em 30 dias
          </p>
        )}

        {product.flags.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1">
            {product.flags.map((flag) => (
              <FlagBadge key={flag} flag={flag} />
            ))}
          </div>
        )}

        <div className="mt-auto flex items-center gap-2 pt-4">
          <a
            href={product.affiliateUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="h-9 flex-1 inline-flex items-center justify-center gap-1.5 rounded-md bg-blue-600 px-3 text-xs font-medium text-white transition-colors hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500/40"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            <span>Abrir link</span>
          </a>
          <CopyIconButton isCopied={isCopied} onCopy={onCopy} name={product.name} />
        </div>
      </div>
    </article>
  );
}

/* =========================================================
   8. ProductPreviewModal — detalhes do produto
========================================================= */
export function ProductPreviewModal({
  product,
  onClose,
  isCopied,
  onCopy,
}: {
  product: ProductWithMetrics;
  onClose: () => void;
  isCopied: boolean;
  onCopy: () => void;
}) {
  const reasons = (product.backendReason ?? "")
    .split(";")
    .map((r) => r.trim())
    .filter(Boolean)
    .map((r) => r.charAt(0).toUpperCase() + r.slice(1));
  const discount = hasDiscount(product);

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="preview-modal-title"
    >
      <motion.div
        initial={{ scale: 0.97, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.97, opacity: 0 }}
        onClick={(e) => e.stopPropagation()}
        className="relative w-full max-w-3xl max-h-[92vh] overflow-y-auto rounded-xl bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 shadow-2xl"
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute right-3 top-3 z-10 h-9 w-9 inline-flex items-center justify-center rounded-md bg-white/90 dark:bg-gray-900/90 text-gray-500 hover:text-gray-800 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/40"
          aria-label="Fechar"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="grid grid-cols-1 sm:grid-cols-2">
          <div className="relative flex items-center bg-white sm:rounded-l-xl overflow-hidden">
            <HotProductImage
              src={product.imageUrl}
              alt={product.name}
              className="aspect-square w-full object-cover"
              iconClassName="h-12 w-12 text-gray-300"
              lazy={false}
            />
            {discount && (
              <span className="absolute left-4 top-4 inline-flex items-center rounded-md bg-red-600 px-2 py-0.5 text-xs font-semibold text-white shadow-sm">
                -{Math.round(product.discountPercent)}%
              </span>
            )}
          </div>

          <div className="flex flex-col gap-4 p-5 sm:p-6">
            <div className="pr-8">
              <p className="text-[11px] font-medium uppercase tracking-wide text-gray-500 dark:text-gray-400">
                {product.marketplaceName}
                {product.category ? ` · ${product.category}` : ""}
              </p>
              <h2
                id="preview-modal-title"
                className="mt-1 text-base font-semibold leading-snug text-gray-900 dark:text-gray-100"
              >
                {product.name}
              </h2>
            </div>

            <div>
              <div className="flex items-baseline gap-2">
                <span className="text-2xl font-semibold tracking-tight text-gray-900 dark:text-gray-100 tabular-nums">
                  {formatBRL(product.currentPrice)}
                </span>
                {discount && (
                  <span className="text-sm text-gray-400 line-through tabular-nums">
                    {formatBRL(product.previousPrice)}
                  </span>
                )}
              </div>
              <div className="mt-3 flex items-center justify-between rounded-lg bg-emerald-50 dark:bg-emerald-950/30 px-4 py-3">
                <div>
                  <p className="text-xs font-medium text-emerald-800 dark:text-emerald-300">Sua comissão por venda</p>
                  <p className="text-[11px] text-emerald-700/70 dark:text-emerald-400/70">
                    {formatPercent(product.commissionRate)} do valor do produto
                  </p>
                </div>
                <span className="text-xl font-semibold text-emerald-700 dark:text-emerald-400 tabular-nums">
                  {formatBRL(product.commissionPerSale)}
                </span>
              </div>
              {product.salesCount30d !== null && (
                <p className="mt-2 text-xs text-gray-600 dark:text-gray-300">
                  {formatInt(product.salesCount30d)} vendas nos últimos 30 dias
                  {product.estimatedEarnings30d !== null &&
                    ` · potencial de ${formatBRL(product.estimatedEarnings30d)}/mês`}
                </p>
              )}
              {product.flags.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {product.flags.map((flag) => (
                    <FlagBadge key={flag} flag={flag} />
                  ))}
                </div>
              )}
            </div>

            {reasons.length > 0 && (
              <div className="border-t border-gray-100 dark:border-gray-800 pt-4">
                <p className="text-xs font-semibold text-gray-900 dark:text-gray-100">Por que recomendamos</p>
                <ul className="mt-2 space-y-1.5">
                  {reasons.map((r) => (
                    <li key={r} className="flex items-start gap-2 text-xs leading-relaxed text-gray-600 dark:text-gray-300">
                      <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600 dark:text-blue-400" />
                      <span>{r}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="mt-auto space-y-2 pt-1">
              <div className="flex gap-2">
                <a
                  href={product.affiliateUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="h-10 flex-1 inline-flex items-center justify-center gap-1.5 rounded-md bg-blue-600 px-3 text-sm font-medium text-white transition-colors hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500/40"
                >
                  <ExternalLink className="h-4 w-4" />
                  <span>Abrir link</span>
                </a>
                <button
                  type="button"
                  onClick={onCopy}
                  className={`h-10 inline-flex items-center justify-center gap-1.5 rounded-md border px-4 text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500/40 ${
                    isCopied
                      ? "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-600 dark:text-emerald-400"
                      : "bg-white dark:bg-gray-900 border-gray-200 dark:border-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800"
                  }`}
                >
                  {isCopied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
                  <span>{isCopied ? "Copiado" : "Copiar link"}</span>
                </button>
              </div>
              {product.hasAffiliateLink === false && (
                <p className="flex items-start gap-1.5 text-[11px] text-amber-700 dark:text-amber-400">
                  <ShieldAlert className="h-3.5 w-3.5 shrink-0 mt-px" />
                  Este produto ainda não tem link de divulgação gerado; o botão abre a página do produto.
                </p>
              )}
              <p className="text-[11px] text-gray-400 dark:text-gray-500">
                Atualizado {formatRelative(product.updatedAt)}
              </p>
            </div>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}

/* =========================================================
   Skeleton de carregamento com a altura aproximada dos cards
========================================================= */
export function ProductCardSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 flex flex-col overflow-hidden animate-pulse"
    >
      <div className="aspect-square w-full bg-gray-200 dark:bg-gray-800" />
      <div className="p-4 flex flex-col gap-2.5">
        <div className="h-3 w-24 rounded bg-gray-200 dark:bg-gray-800" />
        <div className="h-4 w-full rounded bg-gray-200 dark:bg-gray-800" />
        <div className="h-4 w-3/4 rounded bg-gray-200 dark:bg-gray-800" />
        <div className="h-6 w-28 rounded bg-gray-200 dark:bg-gray-800" />
        <div className="h-10 w-full rounded-lg bg-gray-100 dark:bg-gray-800/80" />
        <div className="flex gap-2 pt-2">
          <div className="h-9 flex-1 rounded-md bg-gray-200 dark:bg-gray-800" />
          <div className="h-9 w-9 rounded-md bg-gray-200 dark:bg-gray-800" />
        </div>
      </div>
    </div>
  );
}
