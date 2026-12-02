import { useMemo, useState, useEffect, useCallback, memo, Dispatch, SetStateAction } from "react";
import {
  TrendingUp,
  ShoppingCart,
  Target,
  Wallet,
  PackageCheck,
  PiggyBank,
  CircleDollarSign,
  Link2,
  MousePointerClick,
  UserCheck,
  MousePointer,
  RotateCcw,
  SlidersHorizontal,
  Calendar,
  ChevronDown,
  LayoutGrid,
  LineChart as LineChartIcon,
  Trash2,
  Plus,
  LucideIcon,
  Bell,
} from "lucide-react";
import { motion, Variants, animate, useMotionValue } from "framer-motion";
import { NotificationPopover } from "../../components/ui/notification-popover";
import { UserNav } from "../../components/ui/user-nav";
import { AnimatedThemeToggler } from "../../components/ui/animated-theme-toggler";
import {
  STANDARD_METRICS,
  type StandardMetricId,
} from "../../lib/metricsFormulas";
import { fetchDashboardMetrics, type BackendMetricsResponse } from "../../services/metricsApi";
import {
  DEFAULT_CUSTOM_SECTION,
  loadCustomSectionConfig,
  type CustomSectionConfig,
} from "../../lib/metricsStorage";
import {
  CustomSectionModal,
  MetricsGrid,
  type MetricChartPoint,
  type MetricDisplayItem,
  type MetricsLayoutMode,
} from "../../components/layout/metrics/MetricsComponents";

interface MetricsProps {
  isDark: boolean;
  setIsDark: Dispatch<SetStateAction<boolean>>;
}

export type DateRangePreset = "today" | "yesterday" | "7d" | "18d" | "month";

const DATE_RANGE_OPTIONS: Array<{ value: DateRangePreset; label: string }> = [
  { value: "today", label: "Hoje" },
  { value: "yesterday", label: "Ontem" },
  { value: "7d", label: "Últimos 7 dias" },
  { value: "18d", label: "Últimos 18 dias" },
  { value: "month", label: "Este mês" },
];

const BACKEND_METRIC_KEYS: Record<StandardMetricId, string> = {
  roi: "roi",
  taxaCheckout: "checkout_rate",
  taxaConversao: "visitor_conversion_rate",
  valorInvestido: "invested",
  produtosVendidos: "products_sold",
  lucroLiquido: "net_profit_roi",
  faturamentoBruto: "gross_revenue",
  linksAtivos: "active_affiliate_links",
  cpc: "cpc",
  cpa: "cpa",
  cliquesTotais: "total_clicks",
  taxaReembolso: "refund_rate",
};

// Mesmas variantes de animação do Dashboard
const containerVars: Variants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.08, ease: "easeOut" },
  },
};

const itemVars: Variants = {
  hidden: { opacity: 0, y: 15 },
  show: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.35, ease: "easeOut" },
  },
};

interface AnimatedCounterProps {
  value: number;
  duration?: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  className?: string;
  animateOnMount?: boolean;
}

const AnimatedCounter = ({
  value,
  duration = 1.2,
  decimals = 0,
  prefix = "",
  suffix = "",
  className = "",
  animateOnMount = true,
}: AnimatedCounterProps) => {
  const formatVal = useCallback(
    (num: number) =>
      num.toLocaleString("pt-BR", {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
      }),
    [decimals]
  );

  const motionVal = useMotionValue(animateOnMount ? 0 : value);
  const [displayValue, setDisplayValue] = useState(() =>
    animateOnMount ? "0" : formatVal(value)
  );

  useEffect(() => {
    const controls = animate(motionVal, value, {
      duration,
      ease: "easeOut",
      onUpdate: (latest) => {
        setDisplayValue(formatVal(latest));
      },
    });
    return () => controls.stop();
  }, [value, duration, motionVal, formatVal]);

  return (
    <span className={`tabular-nums ${className}`}>
      {prefix}
      {displayValue}
      {suffix}
    </span>
  );
};

const STANDARD_METRIC_META: Record<
  StandardMetricId,
  { icon: LucideIcon; iconColorClass: string }
> = {
  roi: { icon: TrendingUp, iconColorClass: "text-emerald-500" },
  taxaCheckout: { icon: ShoppingCart, iconColorClass: "text-blue-500" },
  taxaConversao: { icon: Target, iconColorClass: "text-purple-500" },
  valorInvestido: { icon: Wallet, iconColorClass: "text-amber-500" },
  produtosVendidos: { icon: PackageCheck, iconColorClass: "text-cyan-500" },
  lucroLiquido: { icon: PiggyBank, iconColorClass: "text-emerald-500" },
  faturamentoBruto: { icon: CircleDollarSign, iconColorClass: "text-blue-500" },
  linksAtivos: { icon: Link2, iconColorClass: "text-indigo-500" },
  cpc: { icon: MousePointerClick, iconColorClass: "text-orange-500" },
  cpa: { icon: UserCheck, iconColorClass: "text-rose-500" },
  cliquesTotais: { icon: MousePointer, iconColorClass: "text-sky-500" },
  taxaReembolso: { icon: RotateCcw, iconColorClass: "text-red-500" },
};

export interface StoredCustomSection extends CustomSectionConfig {
  id: string;
}

const MULTI_SECTIONS_STORAGE_KEY = "scallora_metrics_custom_sections_v2";
const FIRST_ENTRANCE_KEY = "scallora_metrics_entrance_played_v1";

function loadCustomSectionsList(): StoredCustomSection[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(MULTI_SECTIONS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return parsed;
    }
    const legacy = loadCustomSectionConfig();
    if (legacy) {
      const migrated: StoredCustomSection[] = [{ ...legacy, id: "section-initial" }];
      window.localStorage.setItem(MULTI_SECTIONS_STORAGE_KEY, JSON.stringify(migrated));
      return migrated;
    }
  } catch {
    // fallback silencioso
  }
  return [];
}

function saveCustomSectionsList(sections: StoredCustomSection[]) {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(MULTI_SECTIONS_STORAGE_KEY, JSON.stringify(sections));
  } catch {
    // fallback silencioso
  }
}

const formatPartsForItem = (item: MetricDisplayItem) => {
  if (item.format === "currency") {
    return { prefix: "R$ ", suffix: "", decimals: 2 };
  }
  if (item.format === "percent") {
    return { prefix: "", suffix: "%", decimals: 1 };
  }
  return { prefix: "", suffix: "", decimals: 0 };
};

const MemoizedMetricsGrid = memo(MetricsGrid);

const AnimatedSummaryGrid = memo(
  ({ items, isFirstEntrance }: { items: MetricDisplayItem[]; isFirstEntrance: boolean }) => (
    <motion.div
      variants={containerVars}
      initial={isFirstEntrance ? "hidden" : false}
      animate="show"
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4"
    >
      {items.map((item) => {
        const Icon = item.icon;
        const { prefix, suffix, decimals } = formatPartsForItem(item);
        return (
          <motion.div
            key={item.id}
            variants={itemVars}
            whileHover={{ y: -2, transition: { duration: 0.15 } }}
            className="p-4 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-xs hover:shadow-md transition-shadow duration-200 flex flex-col justify-between"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-medium text-gray-600 dark:text-gray-300 min-w-0">
                <Icon className={`h-4 w-4 shrink-0 ${item.iconColorClass}`} />
                <span className="truncate">{item.title}</span>
              </div>
            </div>
            <div className="my-3">
              <div className="text-2xl font-bold text-gray-900 dark:text-gray-100 leading-tight">
                {item.rawValue === null ? (
                  <span>—</span>
                ) : (
                  <AnimatedCounter
                    value={item.rawValue}
                    prefix={prefix}
                    suffix={suffix}
                    decimals={decimals}
                    animateOnMount={isFirstEntrance}
                  />
                )}
              </div>
              <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-1 truncate">
                {item.shortDescription}
              </p>
            </div>
            <div className="pt-2 border-t border-gray-100 dark:border-gray-800/80 text-[11px] text-gray-400 dark:text-gray-500 truncate">
              {item.formulaLabel}
            </div>
          </motion.div>
        );
      })}
    </motion.div>
  )
);

export function Metrics({ isDark }: MetricsProps) {
  const [isFirstEntrance] = useState<boolean>(() => {
    if (typeof window === "undefined") return true;
    try {
      const alreadyPlayed = window.sessionStorage.getItem(FIRST_ENTRANCE_KEY);
      if (!alreadyPlayed) {
        window.sessionStorage.setItem(FIRST_ENTRANCE_KEY, "true");
        return true;
      }
      return false;
    } catch {
      return true;
    }
  });

  const [period, setPeriod] = useState<DateRangePreset>("month");
  const [backendData, setBackendData] = useState<BackendMetricsResponse | null>(null);
  const [layoutMode, setLayoutMode] = useState<MetricsLayoutMode>("charts-2col");

  const handlePeriodChange = useCallback((next: DateRangePreset) => {
    setPeriod(next);
  }, []);

  useEffect(() => {
    let active = true;
    fetchDashboardMetrics(period).then((res) => {
      if (active) setBackendData(res);
    });
    return () => {
      active = false;
    };
  }, [period]);

  const [customSections, setCustomSections] = useState<StoredCustomSection[]>(() =>
    loadCustomSectionsList()
  );

  const [modalOpen, setModalOpen] = useState(false);
  const [isCreatingNew, setIsCreatingNew] = useState(false);
  const [editingSectionId, setEditingSectionId] = useState<string | null>(null);

  const allDisplayItems = useMemo<MetricDisplayItem[]>(() => {
    const cpaDaily = Array.isArray(backendData?.domains?.cpa?.daily)
      ? (backendData!.domains.cpa.daily as Array<Record<string, any>>)
      : [];

    return STANDARD_METRICS.map((def) => {
      const backendKey = BACKEND_METRIC_KEYS[def.id];
      const backendItem = backendData?.metrics?.[backendKey];
      const rawValue =
        backendItem?.status === "available" && typeof backendItem.value === "number"
          ? backendItem.value
          : null;
      const meta = STANDARD_METRIC_META[def.id];

      const series: MetricChartPoint[] =
        def.id === "cliquesTotais" && cpaDaily.length > 0
          ? cpaDaily.map((d) => ({
              dateLabel: String(d.date ?? ""),
              fullDate: String(d.date ?? ""),
              value: typeof d.clicks === "number" ? d.clicks : null,
            }))
          : def.id === "valorInvestido" && cpaDaily.length > 0
          ? cpaDaily.map((d) => ({
              dateLabel: String(d.date ?? ""),
              fullDate: String(d.date ?? ""),
              value: typeof d.spend === "number" ? Number(d.spend) : null,
            }))
          : rawValue !== null
          ? [{ dateLabel: backendData?.period?.label || "Período", fullDate: backendData?.period?.label || "Período", value: rawValue }]
          : [];

      const counterProps =
        def.format === "currency"
          ? { prefix: "R$ ", suffix: "", decimals: 2 }
          : def.format === "percent"
          ? { prefix: "", suffix: "%", decimals: 1 }
          : { prefix: "", suffix: "", decimals: 0 };

      return {
        id: def.id,
        title: def.title,
        formattedValue:
          rawValue === null
            ? "—"
            : ((
                <AnimatedCounter
                  value={rawValue}
                  prefix={counterProps.prefix}
                  suffix={counterProps.suffix}
                  decimals={counterProps.decimals}
                  animateOnMount={isFirstEntrance}
                />
              ) as unknown as string),
        rawValue,
        shortDescription: backendItem?.limitation || backendItem?.explanation || def.shortDescription,
        formulaLabel: backendItem?.formula || def.formulaLabel,
        format: def.format,
        chartColor: def.chartColor,
        series,
        icon: meta.icon,
        iconColorClass: meta.iconColorClass,
        semanticColor: def.semanticColor,
      };
    });
  }, [backendData, isFirstEntrance]);

  const itemsById = useMemo(() => {
    const map = new Map<StandardMetricId, MetricDisplayItem>();
    for (const item of allDisplayItems) {
      map.set(item.id, item);
    }
    return map;
  }, [allDisplayItems]);

  const mainGridItems = useMemo<MetricDisplayItem[]>(() => {
    return STANDARD_METRICS.filter((def) => def.defaultVisible)
      .map((def) => itemsById.get(def.id))
      .filter((item): item is MetricDisplayItem => Boolean(item));
  }, [itemsById]);

  const modalInitialConfig = useMemo<CustomSectionConfig>(() => {
    if (isCreatingNew) {
      return {
        ...DEFAULT_CUSTOM_SECTION,
        sectionTitle: `Minha seção #${customSections.length + 1}`,
      };
    }
    return (
      customSections.find((s) => s.id === editingSectionId) ?? {
        ...DEFAULT_CUSTOM_SECTION,
      }
    );
  }, [isCreatingNew, customSections, editingSectionId]);

  const updateSections = useCallback(
    (updater: (prev: StoredCustomSection[]) => StoredCustomSection[]) => {
      setCustomSections((prev) => {
        const next = updater(prev);
        saveCustomSectionsList(next);
        return next;
      });
    },
    []
  );

  const handleOpenCreateModal = useCallback(() => {
    setIsCreatingNew(true);
    setEditingSectionId(null);
    setModalOpen(true);
  }, []);

  const handleOpenEditModal = useCallback((sectionId: string) => {
    setIsCreatingNew(false);
    setEditingSectionId(sectionId);
    setModalOpen(true);
  }, []);

  const handleCloseModal = useCallback(() => {
    setModalOpen(false);
    setIsCreatingNew(false);
    setEditingSectionId(null);
  }, []);

  const handleSaveConfig = useCallback(
    (nextConfig: CustomSectionConfig) => {
      if (isCreatingNew) {
        const newSection: StoredCustomSection = {
          ...nextConfig,
          id: `section-${Date.now()}`,
        };
        updateSections((prev) => [...prev, newSection]);
      } else if (editingSectionId) {
        updateSections((prev) =>
          prev.map((sec) => (sec.id === editingSectionId ? { ...nextConfig, id: sec.id } : sec))
        );
      }
      handleCloseModal();
    },
    [isCreatingNew, editingSectionId, updateSections, handleCloseModal]
  );

  const handleResetDefault = useCallback((): CustomSectionConfig => {
    const reset: CustomSectionConfig = {
      ...DEFAULT_CUSTOM_SECTION,
      sectionTitle: modalInitialConfig.sectionTitle,
    };
    if (!isCreatingNew && editingSectionId) {
      updateSections((prev) =>
        prev.map((sec) => (sec.id === editingSectionId ? { ...reset, id: sec.id } : sec))
      );
    }
    return reset;
  }, [modalInitialConfig.sectionTitle, isCreatingNew, editingSectionId, updateSections]);

  const handleDeleteSection = useCallback(
    (targetId?: string) => {
      const idToDelete = targetId ?? editingSectionId;
      if (idToDelete) {
        updateSections((prev) => prev.filter((sec) => sec.id !== idToDelete));
      }
      if (!targetId || targetId === editingSectionId) {
        handleCloseModal();
      }
    },
    [editingSectionId, updateSections, handleCloseModal]
  );

  return (
    <div className="flex-1 min-w-0 bg-gray-50 dark:bg-gray-950 p-4 sm:p-6 overflow-x-hidden overflow-y-auto">
      <style>{`
        .custom-modal-no-arrows [role="dialog"] button[aria-label*="cima"],
        .custom-modal-no-arrows [role="dialog"] button[aria-label*="baixo"],
        .custom-modal-no-arrows [role="dialog"] button[aria-label*="Subir"],
        .custom-modal-no-arrows [role="dialog"] button[aria-label*="Descer"],
        .custom-modal-no-arrows [role="dialog"] button[title*="cima"],
        .custom-modal-no-arrows [role="dialog"] button[title*="baixo"],
        .custom-modal-no-arrows [role="dialog"] button[title*="Subir"],
        .custom-modal-no-arrows [role="dialog"] button[title*="Descer"] {
          display: none !important;
        }
      `}</style>

      {/* Cabeçalho da página */}
      <motion.div
        initial={isFirstEntrance ? { opacity: 0, y: -15 } : false}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
        className="flex flex-wrap items-start justify-between gap-3 sm:gap-4 mb-6 sm:mb-8"
      >
        <div className="flex-1 min-w-0">
          <h1 className="text-xl sm:text-3xl font-bold text-gray-900 dark:text-gray-100 leading-tight">
            Métricas
          </h1>
          <p className="text-xs sm:text-sm text-gray-600 dark:text-gray-400 mt-1">
            Gráficos e indicadores financeiros da sua operação de afiliados
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0 pt-0.5">
          <div className="relative inline-flex items-center">
            <Calendar className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
            <select
              aria-label="Filtrar período dos gráficos"
              value={period}
              onChange={(e) => handlePeriodChange(e.target.value as DateRangePreset)}
              className="h-9 appearance-none pl-8 pr-7 text-xs font-medium bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-md text-gray-700 dark:text-gray-200 shadow-2xs hover:border-gray-300 dark:hover:border-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500/40 cursor-pointer"
            >
              {DATE_RANGE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-2 h-3.5 w-3.5 text-gray-400" />
          </div>

          <div
            role="group"
            aria-label="Modo de exibição das métricas"
            className="inline-flex rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-0.5 shadow-2xs"
          >
            <button
              type="button"
              onClick={() => setLayoutMode("charts-2col")}
              aria-pressed={layoutMode === "charts-2col"}
              title="Gráficos amplos (2 colunas)"
              className={`h-8 inline-flex items-center gap-1.5 px-2.5 rounded-sm text-xs font-medium ${
                layoutMode === "charts-2col"
                  ? "bg-blue-50 dark:bg-blue-950/70 text-blue-600 dark:text-blue-400"
                  : "text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-200"
              }`}
            >
              <LineChartIcon className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Gráficos</span>
            </button>
            <button
              type="button"
              onClick={() => setLayoutMode("charts-3col")}
              aria-pressed={layoutMode === "charts-3col"}
              title="Gráficos em grade (3 colunas)"
              className={`h-8 inline-flex items-center gap-1.5 px-2.5 rounded-sm text-xs font-medium ${
                layoutMode === "charts-3col"
                  ? "bg-blue-50 dark:bg-blue-950/70 text-blue-600 dark:text-blue-400"
                  : "text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-200"
              }`}
            >
              <span>3 col</span>
            </button>
            <button
              type="button"
              onClick={() => setLayoutMode("compact")}
              aria-pressed={layoutMode === "compact"}
              title="Resumo com contadores animados"
              className={`h-8 inline-flex items-center gap-1.5 px-2.5 rounded-sm text-xs font-medium ${
                layoutMode === "compact"
                  ? "bg-blue-50 dark:bg-blue-950/70 text-blue-600 dark:text-blue-400"
                  : "text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-200"
              }`}
            >
              <LayoutGrid className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Resumo</span>
            </button>
          </div>

          <button
            type="button"
            onClick={handleOpenCreateModal}
            className="h-9 inline-flex items-center justify-center gap-1.5 px-3 text-xs font-medium text-white bg-blue-600 hover:bg-blue-700 rounded-md shadow-2xs whitespace-nowrap focus:outline-none focus:ring-2 focus:ring-blue-500/40"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Nova seção</span>
          </button>

          <NotificationPopover isDark={isDark} />
          <AnimatedThemeToggler />
          <UserNav />
        </div>
      </motion.div>

      {/* Container principal com staggerChildren igual ao Dashboard */}
      <motion.div
        variants={containerVars}
        initial={isFirstEntrance ? "hidden" : false}
        animate="show"
      >
        {/* Seções personalizadas */}
        {customSections.map((section) => {
          const sectionItems = section.selectedMetricIds
            .map((id) => itemsById.get(id))
            .filter((item): item is MetricDisplayItem => Boolean(item));

          return (
            <motion.section
              key={section.id}
              variants={itemVars}
              aria-labelledby={`custom-metrics-title-${section.id}`}
              className="mb-8"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <div>
                  <h2
                    id={`custom-metrics-title-${section.id}`}
                    className="text-base sm:text-lg font-semibold text-gray-900 dark:text-gray-100"
                  >
                    {section.sectionTitle}
                  </h2>
                  <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
                    Personalize o nome e escolha quais gráficos deseja destacar aqui
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleOpenEditModal(section.id)}
                    className="h-9 inline-flex items-center justify-center gap-1.5 px-3 text-xs font-medium text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800 rounded-md shadow-2xs whitespace-nowrap focus:outline-none focus:ring-2 focus:ring-blue-500/40"
                  >
                    <SlidersHorizontal className="h-3.5 w-3.5" />
                    <span>Personalizar</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => handleDeleteSection(section.id)}
                    aria-label={`Excluir seção ${section.sectionTitle}`}
                    className="h-9 inline-flex items-center justify-center gap-1.5 px-3 text-xs font-medium text-red-600 dark:text-red-400 bg-white dark:bg-gray-900 border border-red-200 dark:border-red-900/60 hover:bg-red-50 dark:hover:bg-red-950/50 rounded-md shadow-2xs whitespace-nowrap focus:outline-none focus:ring-2 focus:ring-red-500/40"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    <span>Excluir</span>
                  </button>
                </div>
              </div>

              {sectionItems.length === 0 ? (
                <div className="rounded-md border border-dashed border-gray-300 dark:border-gray-800 bg-white dark:bg-gray-900 p-8 text-center shadow-xs">
                  <p className="text-xs sm:text-sm font-medium text-gray-700 dark:text-gray-300">
                    Nenhum gráfico selecionado nesta seção.
                  </p>
                  <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                    Clique em &ldquo;Personalizar&rdquo; para selecionar os gráficos que deseja acompanhar.
                  </p>
                </div>
              ) : layoutMode === "compact" ? (
                <AnimatedSummaryGrid items={sectionItems} isFirstEntrance={isFirstEntrance} />
              ) : (
                <MemoizedMetricsGrid items={sectionItems} layoutMode={layoutMode} />
              )}
            </motion.section>
          );
        })}

        {/* Métricas avançadas */}
        <motion.section
          initial={isFirstEntrance ? { opacity: 0, y: 20 } : false}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: isFirstEntrance ? 0.22 : 0, duration: 0.4, ease: "easeOut" }}
          aria-labelledby="advanced-metrics-section-title"
        >
          <div className="mb-4">
            <h2
              id="advanced-metrics-section-title"
              className="text-base sm:text-lg font-semibold text-gray-900 dark:text-gray-100"
            >
              Métricas avançadas
            </h2>
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
              Indicadores principais de desempenho e conversão da sua operação
            </p>
          </div>

          {layoutMode === "compact" ? (
            <AnimatedSummaryGrid items={mainGridItems} isFirstEntrance={isFirstEntrance} />
          ) : (
            <MemoizedMetricsGrid items={mainGridItems} layoutMode={layoutMode} />
          )}
        </motion.section>

        <DirectNotificationsCard />
      </motion.div>

      <div className="custom-modal-no-arrows">
        <CustomSectionModal
          key={isCreatingNew ? `new-${customSections.length}` : editingSectionId ?? "closed"}
          isOpen={modalOpen}
          config={modalInitialConfig}
          onClose={handleCloseModal}
          onSaveConfig={handleSaveConfig}
          onResetDefault={handleResetDefault}
          onDeleteSection={() => handleDeleteSection()}
        />
      </div>
    </div>
  );
}

function DirectNotificationsCard() {
  const [goalInput, setGoalInput] = useState<string>(() => {
    try {
      return localStorage.getItem("scallora_thermometer_goal") || "";
    } catch {
      return "";
    }
  });
  const [negativeLimitInput, setNegativeLimitInput] = useState<string>(() => {
    try {
      return localStorage.getItem("scallora_thermometer_negative_limit") || "";
    } catch {
      return "";
    }
  });
  const [savedFeedback, setSavedFeedback] = useState(false);

  const handleSaveAlerts = (e: React.FormEvent) => {
    e.preventDefault();
    try {
      localStorage.setItem("scallora_thermometer_goal", goalInput);
      localStorage.setItem("scallora_thermometer_negative_limit", negativeLimitInput);
      setSavedFeedback(true);
      setTimeout(() => setSavedFeedback(false), 2500);
    } catch {
      // ignore storage errors
    }
  };

  return (
    <div className="p-4 rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100 shadow-xs">
      <div className="flex items-start gap-3">
        <div className="h-8 w-8 rounded-lg bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700/80 flex items-center justify-center shrink-0">
          <Bell className="h-4 w-4 text-gray-700 dark:text-gray-200" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-gray-900 dark:text-white">Notificações Diretas</p>
          <p className="text-xs text-gray-600 dark:text-gray-400 leading-relaxed mt-1">
            Notificações diretas para o cliente ao entrar em limite negativo ou meta atingida definido pelo mesmo anteriormente.
          </p>
        </div>
      </div>

      <form onSubmit={handleSaveAlerts} className="mt-3.5 grid grid-cols-1 sm:grid-cols-3 gap-2.5 items-end">
        <div>
          <label className="block text-[11px] font-medium text-gray-600 dark:text-gray-400 mb-1">
            Meta de lucro (R$)
          </label>
          <input
            type="number"
            step="0.01"
            placeholder="Ex: 5000"
            value={goalInput}
            onChange={(e) => setGoalInput(e.target.value)}
            className="w-full h-8 px-2.5 text-xs rounded-md bg-gray-50 dark:bg-gray-800/90 border border-gray-200 dark:border-gray-700 text-gray-900 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-500 focus:outline-none focus:border-blue-500"
          />
        </div>
        <div>
          <label className="block text-[11px] font-medium text-gray-600 dark:text-gray-400 mb-1">
            Limite negativo (R$)
          </label>
          <input
            type="number"
            step="0.01"
            placeholder="Ex: -500"
            value={negativeLimitInput}
            onChange={(e) => setNegativeLimitInput(e.target.value)}
            className="w-full h-8 px-2.5 text-xs rounded-md bg-gray-50 dark:bg-gray-800/90 border border-gray-200 dark:border-gray-700 text-gray-900 dark:text-gray-100 placeholder-gray-400 dark:placeholder-gray-500 focus:outline-none focus:border-blue-500"
          />
        </div>
        <button
          type="submit"
          className="h-8 px-3 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors"
        >
          {savedFeedback ? "Salvo!" : "Salvar alerta"}
        </button>
      </form>
    </div>
  );
}

export default Metrics;