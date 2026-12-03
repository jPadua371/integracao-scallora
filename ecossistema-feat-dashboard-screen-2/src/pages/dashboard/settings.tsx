import { useMemo, useState, useEffect, useRef, useCallback } from "react";
import { useSearchParams } from "react-router-dom";
import { Settings as SettingsIcon, Search, Filter, X, Moon, Sun, Link2, CheckCircle2, Clock, AlertTriangle, Plug, ExternalLink, Info, Shield, Palette, UserCog, BellRing, Lock, RefreshCw, ChevronDown, SlidersHorizontal, Trash2, KeyRound, Smartphone, Loader2 } from "lucide-react";
import { motion, AnimatePresence, Variants } from "framer-motion";
import { MOCK_PLATFORMS, emptyPlatformFilters, filterPlatforms, computeIntegrationKpis, formatDateTime, formatRelative } from "../../mocks/mockIntegrations";
import { CATEGORY_LABELS, STATUS_LABELS, STATUS_STYLES, CAPABILITY_LABELS, CAPABILITY_LEVEL_LABELS, CAPABILITY_LEVEL_STYLES, type Platform, type PlatformFilters, type IntegrationStatus, type PlatformCategory, type AccountPreferences, type SettingsTab } from "../../types/settingsTypes";
import { NotificationPopover } from "../../components/ui/notification-popover";
import { UserNav } from "../../components/ui/user-nav";
import { AnimatedThemeToggler } from "../../components/ui/animated-theme-toggler";
import { fetchIntegrations } from "../../services/metricsApi";
import { fetchCurrentUser, getCachedUser, updateCurrentUser } from "../../services/authApi";
import {
  deleteMarketplaceIntegration,
  fetchBackendSettings,
  revokeTrustedDevice,
  saveMarketplaceIntegration,
  syncMarketplaceCatalog,
  updateBackendSettings,
  type BackendSettingsResponse,
} from "../../services/settingsApi";

import magaluLogo from "../../assets/marketplace/magalulogo.svg";
import mercadoLivreLogo from "../../assets/marketplace/mercadolivrelogo.png";
import amazonLogo from "../../assets/marketplace/amazonlogo.svg";
import shopeeLogo from "../../assets/marketplace/shopeelogo.png";
import tiktokLogo from "../../assets/marketplace/tiktoklogo.svg";

const PLATFORM_LOGOS: Record<string, { src: string; key: string }> = {
  magalu: { src: magaluLogo, key: "magalu" },
  magazineluiza: { src: magaluLogo, key: "magalu" },
  mercadolivre: { src: mercadoLivreLogo, key: "mercadolivre" },
  amazon: { src: amazonLogo, key: "amazon" },
  shopee: { src: shopeeLogo, key: "shopee" },
  tiktok: { src: tiktokLogo, key: "tiktokshop" },
  tiktokshop: { src: tiktokLogo, key: "tiktokshop" },
};

function getPlatformLogo(platform: Platform) {
  const byId = PLATFORM_LOGOS[platform.id.toLowerCase().replace(/[^a-z0-9]/g, "")];
  if (byId) return byId;
  const byName = PLATFORM_LOGOS[platform.name.toLowerCase().replace(/[^a-z0-9]/g, "")];
  return byName ?? null;
}

const ALLOWED_SETTINGS_PLATFORMS = new Set(["magalu", "mercadolivre", "shopee"]);

const INITIAL_PLATFORMS: Platform[] = MOCK_PLATFORMS
  .filter((p) => ALLOWED_SETTINGS_PLATFORMS.has(p.id))
  .map((p) => {
    if (p.id === "magalu") {
      return { ...p, status: "disconnected", connectedAt: undefined, lastSyncAt: undefined };
    }
    return { ...p, status: "developing", connectedAt: undefined, lastSyncAt: undefined };
  });

const PROVIDER_TO_PLATFORM_ID: Record<string, string> = {
  magalu: "magalu",
};

const PLATFORM_ID_TO_PROVIDER: Record<string, string> = {
  magalu: "magalu",
};

const containerVars: Variants = { hidden: { opacity: 0 }, show: { opacity: 1, transition: { staggerChildren: 0.08, ease: "easeOut" } } };
const itemVars: Variants = { hidden: { opacity: 0, y: 15 }, show: { opacity: 1, y: 0, transition: { duration: 0.35, ease: "easeOut" } } };

interface SettingsPageProps { isDark?: boolean; setIsDark?: (value: boolean) => void; }

const VALID_TABS: SettingsTab[] = ["integrations", "account", "preferences", "notifications", "security"];

export function SettingsPage({ isDark, setIsDark }: SettingsPageProps) {
  const [searchParams, setSearchParams] = useSearchParams();
  const tabParam = searchParams.get("tab") as SettingsTab | null;
  const initialTab = tabParam && VALID_TABS.includes(tabParam) ? tabParam : "integrations";
  const [tab, setTab] = useState<SettingsTab>(initialTab);
  const [backendSettings, setBackendSettings] = useState<BackendSettingsResponse | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [loadingSettings, setLoadingSettings] = useState(true);

  const loadSettings = useCallback(async () => {
    setLoadingSettings(true);
    const res = await fetchBackendSettings();
    if (res.ok) {
      setBackendSettings(res.data);
      setSettingsError(null);
    } else {
      setSettingsError(res.error);
    }
    setLoadingSettings(false);
  }, []);

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  useEffect(() => {
    if (tabParam && VALID_TABS.includes(tabParam) && tabParam !== tab) {
      setTab(tabParam);
    }
  }, [tabParam, tab]);

  const handleTabChange = (next: SettingsTab) => {
    setTab(next);
    setSearchParams(next === "integrations" ? {} : { tab: next }, { replace: true });
  };

  return (
    <motion.div initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, ease: "easeOut" }} className="flex-1 min-w-0 bg-gray-50 dark:bg-gray-950 p-4 sm:p-6 overflow-x-hidden overflow-y-auto">
      <motion.div initial={{ opacity: 0, y: -15 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }} className="flex items-start justify-between gap-3 sm:gap-4 mb-6 sm:mb-8">
        <div className="flex-1 min-w-0">
          <h1 className="text-xl sm:text-3xl font-bold text-gray-900 dark:text-gray-100 leading-tight">Configurações</h1>
          <p className="text-xs sm:text-sm text-gray-600 dark:text-gray-400 mt-1">Gerencie suas integrações, perfil, preferências, canais e segurança no Scallora.</p>
        </div>
        <div className="flex items-center gap-1.5 sm:gap-2.5 shrink-0 pt-0.5">
          <NotificationPopover isDark={isDark} />
          <AnimatedThemeToggler />
          <UserNav />
        </div>
      </motion.div>

      {settingsError && (
        <div className="mb-4 flex items-center justify-between gap-3 rounded-md border border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-950/40 px-4 py-2.5 text-xs text-red-700 dark:text-red-300">
          <span className="flex items-center gap-2"><AlertTriangle className="h-4 w-4 shrink-0" />{settingsError}</span>
          <button type="button" onClick={loadSettings} className="font-semibold underline">Tentar novamente</button>
        </div>
      )}

      <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, delay: 0.05 }} className="flex gap-1 mb-6 overflow-x-auto border-b border-gray-200 dark:border-gray-800 [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden">
        <TabButton active={tab === "integrations"} onClick={() => handleTabChange("integrations")} icon={Plug} label="Integrações" />
        <TabButton active={tab === "account"} onClick={() => handleTabChange("account")} icon={UserCog} label="Conta e perfil" />
        <TabButton active={tab === "preferences"} onClick={() => handleTabChange("preferences")} icon={Palette} label="Preferências" />
        <TabButton active={tab === "notifications"} onClick={() => handleTabChange("notifications")} icon={BellRing} label="Notificações" />
        <TabButton active={tab === "security"} onClick={() => handleTabChange("security")} icon={Lock} label="Segurança" />
      </motion.div>

      <AnimatePresence mode="wait">
        <motion.div key={tab} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} transition={{ duration: 0.25, ease: "easeOut" }}>
          {tab === "integrations" && <IntegrationsTab />}
          {tab === "account" && <AccountTab />}
          {tab === "preferences" && (
            <PreferencesTab
              isDark={!!isDark}
              setIsDark={setIsDark || (() => {})}
              loading={loadingSettings}
              serverPrefs={backendSettings?.preferences ?? null}
              onSaved={setBackendSettings}
            />
          )}
          {tab === "notifications" && (
            <NotificationsTab
              loading={loadingSettings}
              serverNotifs={backendSettings?.notifications ?? null}
              onSaved={setBackendSettings}
            />
          )}
          {tab === "security" && (
            <SecurityTab
              loading={loadingSettings}
              security={backendSettings?.security ?? null}
              onUpdated={setBackendSettings}
            />
          )}
        </motion.div>
      </AnimatePresence>
    </motion.div>
  );
}

function TabButton({ active, onClick, icon: Icon, label }: { active: boolean; onClick: () => void; icon: React.ComponentType<{ className?: string }>; label: string }) {
  return (
    <button onClick={onClick} className={`relative inline-flex items-center gap-2 px-4 py-3 text-sm font-medium whitespace-nowrap transition-colors ${active ? "text-blue-600 dark:text-blue-400" : "text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-100"}`}>
      <Icon className="h-4 w-4" />{label}
      {active && <motion.span layoutId="settings-tab-underline" className="absolute -bottom-px left-0 right-0 h-0.5 bg-blue-600 dark:bg-blue-400 rounded-full" transition={{ type: "spring", stiffness: 400, damping: 32 }} />}
    </button>
  );
}

function IntegrationsTab() {
  const [platforms, setPlatforms] = useState<Platform[]>(INITIAL_PLATFORMS);
  const [filters, setFilters] = useState<PlatformFilters>(emptyPlatformFilters);
  const [modalPlatform, setModalPlatform] = useState<Platform | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [advancedFiltersOpen, setAdvancedFiltersOpen] = useState(false);
  const popoverRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (popoverRef.current && !popoverRef.current.contains(event.target as Node)) {
        setAdvancedFiltersOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const reloadIntegrations = useCallback(async () => {
    const data = await fetchIntegrations();
    if (!data) return;
    const byPlatform = new Map<string, (typeof data.connections)[number]>();
    for (const conn of data.connections) {
      const pid = PROVIDER_TO_PLATFORM_ID[conn.provider] || conn.provider;
      if (!byPlatform.has(pid) || conn.status === "connected") {
        byPlatform.set(pid, conn);
      }
    }
    setPlatforms((prev) =>
      prev.map((p) => {
        const base = INITIAL_PLATFORMS.find((item) => item.id === p.id) ?? p;
        if (p.id !== "magalu") {
          return { ...base, status: "developing", connectionId: undefined, accountLabel: undefined, connectedAt: undefined, lastSyncAt: undefined };
        }
        const conn = byPlatform.get(p.id);
        if (!conn) {
          return { ...base, status: "disconnected", connectionId: undefined, accountLabel: undefined, connectedAt: undefined, lastSyncAt: undefined };
        }
        const mappedStatus: IntegrationStatus =
          conn.status === "connected"
            ? "connected"
            : conn.status === "pending"
            ? "pending"
            : conn.status === "error" || conn.status === "reauth_required"
            ? "error"
            : "disconnected";
        return {
          ...base,
          status: mappedStatus,
          connectionId: conn.id,
          accountLabel: conn.account_label || undefined,
          connectedAt: conn.last_validated_at || conn.created_at || undefined,
          lastSyncAt: conn.last_synced_at || undefined,
        };
      })
    );
  }, []);

  useEffect(() => {
    reloadIntegrations();
  }, [reloadIntegrations]);

  const filtered = useMemo(() => filterPlatforms(platforms, filters), [platforms, filters]);
  const kpis = useMemo(() => computeIntegrationKpis(platforms), [platforms]);

  const activeAdvancedCount = filters.status !== "all" ? 1 : 0;
  const hasActiveFilters = filters.search !== "" || filters.category !== "all" || activeAdvancedCount > 0;

  const clearFilters = () => setFilters(emptyPlatformFilters);
  const showToast = (msg: string) => { setToast(msg); window.setTimeout(() => setToast(null), 2800); };

  const connectPlatform = async (
    platform: Platform,
    form: { account_label: string; partner_tag?: string; client_id?: string; client_secret?: string }
  ) => {
    const provider = PLATFORM_ID_TO_PROVIDER[platform.id];
    if (!provider) {
      showToast("Provedor ainda não suportado para conexão direta.");
      return false;
    }
    const res = await saveMarketplaceIntegration({ provider, ...form });
    if (!res.ok) {
      showToast(res.error);
      return false;
    }
    await reloadIntegrations();
    setModalPlatform(null);
    showToast(`${platform.name} salva com sucesso!`);
    return true;
  };
  const disconnectPlatform = async (platform: Platform) => {
    if (!platform.connectionId) {
      setModalPlatform(null);
      return;
    }
    const res = await deleteMarketplaceIntegration(platform.connectionId);
    if (!res.ok) {
      showToast(res.error);
      return;
    }
    await reloadIntegrations();
    setModalPlatform(null);
    showToast(`${platform.name} desconectada.`);
  };
  const syncPlatform = async (_platform: Platform) => {
    const res = await syncMarketplaceCatalog();
    if (!res.ok) {
      showToast(res.error);
      return;
    }
    await reloadIntegrations();
    showToast(`${res.message} (${res.synced_count} produtos avaliados)`);
  };

  return (
    <>
      <motion.div variants={containerVars} initial="hidden" animate="show" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
        <KpiCard icon={Plug} tone="blue" label="Plataformas no catálogo" value={kpis.total.toString()} hint="Total de plataformas disponíveis" />
        <KpiCard icon={CheckCircle2} tone="green" label="Integrações conectadas" value={kpis.connected.toString()} hint="Conexões ativas na conta" />
        <KpiCard icon={Clock} tone="amber" label="Aguardando configuração" value={kpis.pending.toString()} hint="Pendentes ou em desenvolvimento" />
        <KpiCard icon={RefreshCw} tone="slate" label="Última sincronização" value={kpis.lastSync ? formatRelative(kpis.lastSync) : "—"} hint={kpis.lastSync ? formatDateTime(kpis.lastSync) : "Sem dados"} />
      </motion.div>

      <div className="rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-4 mb-4 shadow-xs flex items-start gap-3">
        <Info className="h-4 w-4 text-blue-500 mt-0.5 shrink-0" />
        <p className="text-xs text-gray-600 dark:text-gray-400">Conecte suas plataformas para organizar seus links, acompanhar o desempenho e centralizar os dados no Scallora.</p>
      </div>

      <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35, delay: 0.1 }} className="flex flex-col lg:flex-row lg:items-center justify-between gap-2.5 mb-6">
        <div className="flex flex-wrap sm:flex-nowrap items-center gap-2 flex-1 min-w-0">
          <div className="relative flex-1 min-w-[160px] max-w-xs">
            <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
            <input type="text" value={filters.search} onChange={(e) => setFilters({ ...filters, search: e.target.value })} placeholder="Buscar plataforma..." className="h-9 w-full pl-9 pr-3 text-xs bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-md text-gray-900 dark:text-gray-100 placeholder:text-gray-400 shadow-2xs focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors" />
          </div>

          <div className="relative shrink-0">
            <select value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value as PlatformCategory | "all" })} className="h-9 appearance-none pl-3 pr-8 text-xs font-medium bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 rounded-md text-gray-700 dark:text-gray-300 shadow-2xs hover:border-gray-300 dark:hover:border-gray-700 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors cursor-pointer">
              <option value="all">Todas as categorias</option>
              <option value="marketplace">{CATEGORY_LABELS.marketplace}</option>
              <option value="afiliados">{CATEGORY_LABELS.afiliados}</option>
              <option value="rede">{CATEGORY_LABELS.rede}</option>
              <option value="ecommerce">{CATEGORY_LABELS.ecommerce}</option>
            </select>
            <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-gray-400" />
          </div>

          <div className="relative shrink-0" ref={popoverRef}>
            <button
              type="button"
              onClick={() => setAdvancedFiltersOpen((prev) => !prev)}
              className={`h-9 inline-flex items-center gap-1.5 px-3 text-xs font-medium rounded-md border shadow-2xs transition-colors focus:outline-none ${
                advancedFiltersOpen || activeAdvancedCount > 0
                  ? "bg-blue-50 dark:bg-blue-900/30 border-blue-400 dark:border-blue-700 text-blue-700 dark:text-blue-300"
                  : "bg-white dark:bg-gray-900 border-gray-200 dark:border-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800"
              }`}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              <span>Filtros</span>
              {activeAdvancedCount > 0 && (
                <span className="inline-flex items-center justify-center h-4 min-w-4 px-1 text-[10px] font-semibold bg-blue-600 text-white rounded-md">
                  {activeAdvancedCount}
                </span>
              )}
            </button>

            {advancedFiltersOpen && (
              <div className="absolute left-0 mt-1.5 w-64 p-4 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-lg z-30 space-y-3">
                <div>
                  <label className="block text-[11px] font-medium text-gray-600 dark:text-gray-400 mb-1">
                    Status da Conexão
                  </label>
                  <select
                    value={filters.status}
                    onChange={(e) => setFilters({ ...filters, status: e.target.value as IntegrationStatus | "all" })}
                    className="w-full h-8 px-2 text-xs bg-gray-50 dark:bg-gray-950 border border-gray-200 dark:border-gray-800 rounded-md text-gray-700 dark:text-gray-300 focus:outline-none focus:border-blue-500"
                  >
                    <option value="all">Todos os status</option>
                    <option value="connected">Conectadas</option>
                    <option value="disconnected">Desconectadas</option>
                    <option value="pending">Aguardando</option>
                    <option value="developing">Em desenvolvimento</option>
                    <option value="error">Com erro</option>
                  </select>
                </div>

                {hasActiveFilters && (
                  <button
                    type="button"
                    onClick={() => {
                      clearFilters();
                      setAdvancedFiltersOpen(false);
                    }}
                    className="w-full py-1.5 text-xs font-medium text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/30 rounded-md transition-colors"
                  >
                    Limpar todos os filtros
                  </button>
                )}
              </div>
            )}
          </div>

          {hasActiveFilters && (
            <button type="button" onClick={clearFilters} title="Limpar filtros" className="h-9 inline-flex items-center gap-1 px-2 text-xs font-medium text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/30 rounded-md transition-colors shrink-0">
              <X className="h-3.5 w-3.5" /><span className="hidden xl:inline">Limpar</span>
            </button>
          )}
        </div>
      </motion.div>

      {filtered.length === 0 ? (<EmptyState onClear={clearFilters} hasRecords={platforms.length > 0} />) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {filtered.map((p) => (<IntegrationCard key={p.id} platform={p} onOpen={() => setModalPlatform(p)} />))}
        </div>
      )}

      <AnimatePresence>{modalPlatform && (<IntegrationModal platform={modalPlatform} onClose={() => setModalPlatform(null)} onConnect={(form) => connectPlatform(modalPlatform, form)} onDisconnect={() => disconnectPlatform(modalPlatform)} onSync={() => syncPlatform(modalPlatform)} />)}</AnimatePresence>

      <AnimatePresence>
        {toast && (<motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 20 }} className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 px-4 py-2.5 rounded-md bg-gray-900 dark:bg-gray-100 text-white dark:text-gray-900 text-sm font-medium shadow-lg">{toast}</motion.div>)}
      </AnimatePresence>
    </>
  );
}

function PlatformAvatar({ platform }: { platform: Platform }) {
  const Icon = platform.icon;
  const logo = getPlatformLogo(platform);

  if (logo) {
    const isFullBleed = logo.key === "shopee" || logo.key === "tiktokshop";
    return (
      <div
        className={`h-10 w-10 rounded-md flex items-center justify-center shrink-0 overflow-hidden ${isFullBleed ? "p-0" : "p-1.5 border border-gray-200 dark:border-gray-700"}`}
        style={{ backgroundColor: logo.key === "magalu" ? "#0086ff" : isFullBleed ? "transparent" : "#ffffff" }}
      >
        <img
          src={logo.src}
          alt={`Logo ${platform.name}`}
          className={`h-full w-full ${isFullBleed ? "object-cover scale-110" : "object-contain"}`}
        />
      </div>
    );
  }

  return (
    <div className="h-10 w-10 rounded-md flex items-center justify-center shrink-0 text-white" style={{ backgroundColor: platform.color }}>
      <Icon className="h-5 w-5" />
    </div>
  );
}

function IntegrationCard({ platform, onOpen }: { platform: Platform; onOpen: () => void }) {
  const action = getActionLabel(platform.status);
  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }} className="rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 shadow-xs hover:shadow-md transition-all flex flex-col">
      <div className="flex items-start gap-3 mb-3">
        <PlatformAvatar platform={platform} />
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold text-gray-900 dark:text-gray-100 truncate">{platform.name}</h3>
          <p className="text-[11px] text-gray-500 dark:text-gray-400">{CATEGORY_LABELS[platform.category]}</p>
        </div>
        <StatusBadge status={platform.status} />
      </div>
      <p className="text-xs text-gray-600 dark:text-gray-400 mb-4 line-clamp-2">{platform.description}</p>
      <div className="flex flex-wrap gap-1 mb-4">
        {platform.capabilities.filter((c) => c.level === "available").slice(0, 3).map((c) => (<span key={c.key} className="inline-flex items-center text-[10px] font-medium text-emerald-700 dark:text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded-md">{CAPABILITY_LABELS[c.key]}</span>))}
      </div>
      <button
        onClick={onOpen}
        disabled={platform.status === "developing"}
        className={`mt-auto w-full inline-flex items-center justify-center gap-2 px-3 py-2 rounded-md border text-xs font-semibold transition-colors ${
          platform.status === "developing"
            ? "border-gray-200 dark:border-gray-800 bg-gray-100/70 dark:bg-gray-800/40 text-gray-400 dark:text-gray-500 cursor-not-allowed"
            : "border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800"
        }`}
      >
        {action.icon}{action.label}
      </button>
    </motion.div>
  );
}

function getActionLabel(status: IntegrationStatus) {
  switch (status) {
    case "connected": return { label: "Gerenciar conexão", icon: <SettingsIcon className="h-3.5 w-3.5" /> };
    case "disconnected": case "pending": case "error": return { label: "Conectar", icon: <Plug className="h-3.5 w-3.5" /> };
    case "developing": return { label: "Indisponível", icon: <Lock className="h-3.5 w-3.5" /> };
  }
}

function StatusBadge({ status }: { status: IntegrationStatus }) {
  return <span className={`inline-flex items-center px-2 py-0.5 rounded-md border text-[10px] font-medium whitespace-nowrap ${STATUS_STYLES[status]}`}>{STATUS_LABELS[status]}</span>;
}

const MAGALU_LOGIN_URL = "https://www.magazinevoce.com.br/login";

function IntegrationModal({
  platform,
  onClose,
  onConnect,
  onDisconnect,
  onSync,
}: {
  platform: Platform;
  onClose: () => void;
  onConnect: (form: { account_label: string }) => Promise<boolean>;
  onDisconnect: () => Promise<void>;
  onSync: () => Promise<void>;
}) {
  const [confirmDisconnect, setConfirmDisconnect] = useState(false);
  const [saving, setSaving] = useState(false);
  const isConnected = platform.status === "connected";
  const isDeveloping = platform.status === "developing";
  const supportsDirect = Boolean(PLATFORM_ID_TO_PROVIDER[platform.id]);

  const handleMagaluLogin = async () => {
    window.open(MAGALU_LOGIN_URL, "_blank", "noopener,noreferrer");
    setSaving(true);
    await onConnect({ account_label: platform.accountLabel || "Conta Magalu" });
    setSaving(false);
  };

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-40 bg-black/40 backdrop-blur-sm flex items-end sm:items-center justify-center p-0 sm:p-4" onClick={onClose}>
      <motion.div initial={{ y: 30, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: 30, opacity: 0 }} onClick={(e) => e.stopPropagation()} className="w-full sm:max-w-lg max-h-[90vh] overflow-y-auto rounded-t-2xl sm:rounded-md bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 shadow-xl">
        <div className="sticky top-0 bg-white dark:bg-gray-900 border-b border-gray-200 dark:border-gray-800 px-6 py-4 flex items-start gap-3">
          <PlatformAvatar platform={platform} />
          <div className="min-w-0 flex-1"><h2 className="text-base font-semibold text-gray-900 dark:text-gray-100 truncate">{platform.name}</h2><p className="text-xs text-gray-500 dark:text-gray-400">{CATEGORY_LABELS[platform.category]}</p></div>
          <button onClick={onClose} className="p-2 rounded-md text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"><X className="h-4 w-4" /></button>
        </div>
        <div className="p-6 space-y-5">
          <div className="flex items-center justify-between"><span className="text-xs font-medium text-gray-600 dark:text-gray-400">Status da conexão</span><StatusBadge status={platform.status} /></div>
          {(isConnected || platform.status === "pending") && (
            <div className="grid grid-cols-2 gap-3">
              {platform.accountLabel && (<div className="rounded-md bg-gray-50 dark:bg-gray-800/50 px-3 py-2 col-span-2"><p className="text-[10px] uppercase tracking-wide text-gray-500 dark:text-gray-400">Conta vinculada</p><p className="text-xs font-medium text-gray-900 dark:text-gray-100 mt-0.5">{platform.accountLabel}</p></div>)}
              {platform.connectedAt && (<div className="rounded-md bg-gray-50 dark:bg-gray-800/50 px-3 py-2"><p className="text-[10px] uppercase tracking-wide text-gray-500 dark:text-gray-400">Conectada em</p><p className="text-xs font-medium text-gray-900 dark:text-gray-100 mt-0.5">{formatDateTime(platform.connectedAt)}</p></div>)}
              {platform.lastSyncAt && (<div className="rounded-md bg-gray-50 dark:bg-gray-800/50 px-3 py-2"><p className="text-[10px] uppercase tracking-wide text-gray-500 dark:text-gray-400">Última sincronização</p><p className="text-xs font-medium text-gray-900 dark:text-gray-100 mt-0.5">{formatRelative(platform.lastSyncAt)}</p></div>)}
            </div>
          )}
          <div>
            <h3 className="text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide mb-3">Recursos</h3>
            <ul className="space-y-2">
              {platform.capabilities.map((c) => (<li key={c.key} className="flex items-center justify-between text-xs"><span className="text-gray-700 dark:text-gray-300">{CAPABILITY_LABELS[c.key]}</span><span className={`font-medium ${CAPABILITY_LEVEL_STYLES[c.level]}`}>{CAPABILITY_LEVEL_LABELS[c.level]}</span></li>))}
            </ul>
          </div>
          {isDeveloping || !supportsDirect ? (
            <div className="w-full text-xs text-gray-500 dark:text-gray-400 bg-gray-50 dark:bg-gray-800/50 rounded-md px-3 py-3 text-center">Esta integração está indisponível no momento. Apenas Magazine Luiza está ativa.</div>
          ) : (
            <div className="space-y-3 pt-2 border-t border-gray-100 dark:border-gray-800">
              <p className="text-xs text-gray-600 dark:text-gray-400">
                {isConnected
                  ? "Sua conta Magalu está vinculada. Caso precise autenticar novamente, abra a página oficial de login da Magalu."
                  : "Clique abaixo para abrir a tela oficial da Magalu e fazer login na sua conta."}
              </p>
              <div className="flex flex-col sm:flex-row gap-2 pt-1">
                <button
                  type="button"
                  onClick={handleMagaluLogin}
                  disabled={saving}
                  className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs font-semibold transition-colors"
                >
                  {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ExternalLink className="h-3.5 w-3.5" />}
                  {isConnected ? "Abrir login da Magalu" : "Entrar na Magalu"}
                </button>
                {isConnected && (
                  <>
                    <button type="button" onClick={onSync} className="inline-flex items-center justify-center gap-1.5 px-3 py-2.5 rounded-md border border-gray-200 dark:border-gray-700 text-xs font-semibold text-gray-700 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-800"><RefreshCw className="h-3.5 w-3.5" /> Sincronizar</button>
                    <button type="button" onClick={() => setConfirmDisconnect(true)} className="inline-flex items-center justify-center gap-1.5 px-3 py-2.5 rounded-md border border-red-500/30 text-red-600 dark:text-red-400 hover:bg-red-500/10 text-xs font-semibold">Desconectar</button>
                  </>
                )}
              </div>
            </div>
          )}
        </div>
        <AnimatePresence>
          {confirmDisconnect && (
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4" onClick={() => setConfirmDisconnect(false)}>
              <motion.div initial={{ scale: 0.95, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.95, opacity: 0 }} onClick={(e) => e.stopPropagation()} className="w-full max-w-sm rounded-md bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 p-6 shadow-xl">
                <h3 className="text-base font-semibold text-gray-900 dark:text-gray-100">Desconectar {platform.name}?</h3>
                <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">A conexão será removida da sua conta.</p>
                <div className="flex justify-end gap-2 mt-5">
                  <button onClick={() => setConfirmDisconnect(false)} className="px-3 py-1.5 rounded-md border border-gray-200 dark:border-gray-800 text-xs font-medium text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800">Cancelar</button>
                  <button onClick={() => { setConfirmDisconnect(false); onDisconnect(); }} className="px-3 py-1.5 rounded-md bg-red-600 hover:bg-red-700 text-white text-xs font-medium transition-colors">Desconectar</button>
                </div>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>
    </motion.div>
  );
}

function EmptyState({ hasRecords, onClear }: { hasRecords: boolean; onClear: () => void }) {
  return (
    <div className="rounded-md border border-dashed border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 py-16 px-6 text-center">
      <div className="mx-auto p-3 rounded-full bg-gray-100 dark:bg-gray-800 w-fit mb-4"><Link2 className="h-6 w-6 text-gray-400" /></div>
      <h3 className="text-base font-semibold text-gray-900 dark:text-gray-100">{hasRecords ? "Nenhum resultado" : "Sem plataformas"}</h3>
      {hasRecords && (<button onClick={onClear} className="mt-4 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-gray-200 dark:border-gray-800 text-xs font-medium text-gray-700 dark:text-gray-300"><X className="h-3.5 w-3.5" /> Limpar filtros</button>)}
    </div>
  );
}

function KpiCard({ icon: Icon, tone, label, value, hint }: { icon: React.ComponentType<{ className?: string }>; tone: "blue" | "green" | "amber" | "slate"; label: string; value: string; hint?: string }) {
  const styles = { blue: "bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400", green: "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400", amber: "bg-amber-50 dark:bg-amber-950/40 text-amber-600 dark:text-amber-400", slate: "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-400" };
  return (
    <motion.div variants={itemVars} className="p-4 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-xs flex flex-col justify-between">
      <div className="flex items-center gap-2 text-gray-500 dark:text-gray-400 text-xs font-medium">
        <div className={`p-1.5 rounded-md ${styles[tone]}`}><Icon className="h-3.5 w-3.5" /></div>
        <span className="truncate">{label}</span>
      </div>
      <div className="mt-3">
        <p className="text-2xl font-bold text-gray-900 dark:text-gray-100">{value}</p>
        {hint && <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1 truncate">{hint}</p>}
      </div>
    </motion.div>
  );
}

function AccountTab() {
  const cached = getCachedUser();
  const [prefs, setPrefs] = useState<AccountPreferences>({
    displayName: cached?.nome || cached?.username || "",
    email: cached?.email || cached?.username || "",
    telefone: cached?.telefone || "",
    nicho: cached?.nicho || "",
    cidade: cached?.cidade || "",
    estado: cached?.estado || "",
    pais: cached?.pais || "Brasil",
  });
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    fetchCurrentUser().then((usuario) => {
      if (!active || !usuario) return;
      setPrefs({
        displayName: usuario.nome || usuario.username || "",
        email: usuario.email || usuario.username || "",
        telefone: usuario.telefone || "",
        nicho: usuario.nicho || "",
        cidade: usuario.cidade || "",
        estado: usuario.estado || "",
        pais: usuario.pais || "Brasil",
      });
    });
    return () => {
      active = false;
    };
  }, []);
  const save = async () => {
    setSaving(true);
    const res = await updateCurrentUser({
      nome: prefs.displayName,
      telefone: prefs.telefone,
      nicho: prefs.nicho,
      cidade: prefs.cidade,
      estado: prefs.estado,
      pais: prefs.pais,
    });
    setSaving(false);
    setToast(res.ok ? "Perfil atualizado no banco de dados!" : res.error);
    window.setTimeout(() => setToast(null), 2600);
  };
  return (
    <div className="max-w-2xl">
      <div className="rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-6 shadow-xs space-y-5">
        <div><h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">Conta e perfil</h2><p className="text-xs text-gray-500 dark:text-gray-400 mt-1">Seus dados cadastrais e nicho de atuação.</p></div>
        <Field label="Nome de exibição"><input type="text" value={prefs.displayName} onChange={(e) => setPrefs({ ...prefs, displayName: e.target.value })} className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors" /></Field>
        <Field label="E-mail"><input type="email" value={prefs.email} disabled className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-gray-50 dark:bg-gray-950/50 text-xs text-gray-500 cursor-not-allowed" /></Field>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Field label="Nicho de atuação"><input type="text" value={prefs.nicho} onChange={(e) => setPrefs({ ...prefs, nicho: e.target.value })} placeholder="Ex: Casa e Cozinha, Tech, Moda" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors" /></Field>
          <Field label="Telefone / WhatsApp"><input type="text" value={prefs.telefone} onChange={(e) => setPrefs({ ...prefs, telefone: e.target.value })} placeholder="(11) 99999-9999" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors" /></Field>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <Field label="Cidade"><input type="text" value={prefs.cidade ?? ""} onChange={(e) => setPrefs({ ...prefs, cidade: e.target.value })} placeholder="São Paulo" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors" /></Field>
          <Field label="Estado"><input type="text" value={prefs.estado ?? ""} onChange={(e) => setPrefs({ ...prefs, estado: e.target.value })} placeholder="SP" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors" /></Field>
          <Field label="País"><input type="text" value={prefs.pais ?? "Brasil"} onChange={(e) => setPrefs({ ...prefs, pais: e.target.value })} placeholder="Brasil" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors" /></Field>
        </div>
        <div className="flex justify-end pt-2"><button onClick={save} disabled={saving} className="h-9 px-3.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs font-medium transition-colors shadow-xs">{saving ? "Salvando..." : "Salvar alterações"}</button></div>
      </div>
      <AnimatePresence>{toast && (<motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 20 }} className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 px-4 py-2.5 rounded-md bg-gray-900 dark:bg-gray-100 text-white dark:text-gray-900 text-xs font-medium shadow-lg">{toast}</motion.div>)}</AnimatePresence>
    </div>
  );
}

function PreferencesTab({
  isDark,
  setIsDark,
  loading,
  serverPrefs,
  onSaved,
}: {
  isDark: boolean;
  setIsDark: (v: boolean) => void;
  loading: boolean;
  serverPrefs: BackendSettingsResponse["preferences"] | null;
  onSaved: (next: BackendSettingsResponse) => void;
}) {
  const [timezone, setTimezone] = useState(serverPrefs?.timezone || "America/Sao_Paulo");
  const [metaInv, setMetaInv] = useState(serverPrefs?.meta_investimento_mensal != null ? String(serverPrefs.meta_investimento_mensal) : "");
  const [metaRet, setMetaRet] = useState(serverPrefs?.meta_retorno_mensal != null ? String(serverPrefs.meta_retorno_mensal) : "");
  const [plataformas, setPlataformas] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem("scallora_plataformas_divulgacao");
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length > 0) return parsed;
      }
    } catch {
      // ignore
    }
    return ["Magalu", "Amazon"];
  });
  const [campanha, setCampanha] = useState(serverPrefs?.campanha_sazonal || "NENHUM");
  const [turno, setTurno] = useState(serverPrefs?.turno_padrao || "");
  const [cacheHours, setCacheHours] = useState(String(serverPrefs?.cache_retencao_hours ?? 120));
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    if (!serverPrefs) return;
    setTimezone(serverPrefs.timezone || "America/Sao_Paulo");
    setMetaInv(serverPrefs.meta_investimento_mensal != null ? String(serverPrefs.meta_investimento_mensal) : "");
    setMetaRet(serverPrefs.meta_retorno_mensal != null ? String(serverPrefs.meta_retorno_mensal) : "");
    setCampanha(serverPrefs.campanha_sazonal || "NENHUM");
    setTurno(serverPrefs.turno_padrao || "");
    setCacheHours(String(serverPrefs.cache_retencao_hours ?? 120));
  }, [serverPrefs]);

  const save = async () => {
    setSaving(true);
    const res = await updateBackendSettings({
      preferences: {
        theme_preference: isDark ? "dark" : "light",
        timezone,
        meta_investimento_mensal: metaInv ? Number(metaInv.replace(",", ".")) : null,
        meta_retorno_mensal: metaRet ? Number(metaRet.replace(",", ".")) : null,
        campanha_sazonal: campanha,
        turno_padrao: turno,
        cache_retencao_hours: Math.max(1, Number(cacheHours) || 120),
      },
    });
    setSaving(false);
    if (res.ok) {
      try {
        localStorage.setItem("scallora_plataformas_divulgacao", JSON.stringify(plataformas));
      } catch {
        // ignore
      }
      window.dispatchEvent(new CustomEvent("scallora:goals-updated"));
      onSaved(res.data);
      setToast("Preferências e metas salvas com sucesso!");
    } else {
      setToast(res.error);
    }
    window.setTimeout(() => setToast(null), 2600);
  };

  return (
    <div className="max-w-2xl">
      <div className="rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-6 shadow-xs space-y-5">
        <div>
          <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">Preferências e Metas</h2>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">Configurações de tema, fuso horário e metas mensais usadas no termômetro financeiro.</p>
        </div>
        {loading && !serverPrefs ? (
          <div className="space-y-3">{[...Array(4)].map((_, i) => <div key={i} className="h-9 rounded-md bg-gray-100 dark:bg-gray-800 animate-pulse" />)}</div>
        ) : (
          <>
            <Field label="Tema">
              <div className="flex items-center gap-2">
                <button type="button" onClick={() => setIsDark(false)} className={`h-9 flex-1 inline-flex items-center justify-center gap-2 px-3 rounded-md border text-xs font-medium transition-colors ${!isDark ? "border-blue-500/40 bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400" : "border-gray-200 dark:border-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800"}`}><Sun className="h-3.5 w-3.5" /> Claro</button>
                <button type="button" onClick={() => setIsDark(true)} className={`h-9 flex-1 inline-flex items-center justify-center gap-2 px-3 rounded-md border text-xs font-medium transition-colors ${isDark ? "border-blue-500/40 bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400" : "border-gray-200 dark:border-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800"}`}><Moon className="h-3.5 w-3.5" /> Escuro</button>
              </div>
            </Field>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Field label="Meta de investimento mensal (R$)"><input type="number" step="0.01" min="0" value={metaInv} onChange={(e) => setMetaInv(e.target.value)} placeholder="Ex: 1500.00" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40" /></Field>
              <Field label="Meta de retorno mensal (R$)"><input type="number" step="0.01" min="0" value={metaRet} onChange={(e) => setMetaRet(e.target.value)} placeholder="Ex: 5000.00" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40" /></Field>
            </div>
            <Field label="Plataforma de divulgação">
              <div className="grid grid-cols-2 gap-2.5">
                {["Magalu", "Amazon"].map((plat) => {
                  const selected = plataformas.includes(plat);
                  return (
                    <button
                      key={plat}
                      type="button"
                      onClick={() =>
                        setPlataformas((prev) =>
                          prev.includes(plat) ? prev.filter((p) => p !== plat) : [...prev, plat]
                        )
                      }
                      className={`h-9 px-3 rounded-md border text-xs font-medium inline-flex items-center justify-center gap-2 transition-colors ${
                        selected
                          ? "border-blue-500/40 bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400"
                          : "border-gray-200 dark:border-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800"
                      }`}
                    >
                      {plat}
                    </button>
                  );
                })}
              </div>
            </Field>
            <Field label="Turno padrão">
              <select value={turno} onChange={(e) => setTurno(e.target.value)} className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-700 dark:text-gray-300 focus:outline-none focus:ring-2 focus:ring-blue-500/40">
                <option value="">Automático</option>
                <option value="MANHA">Manhã</option>
                <option value="ALMOCO">Almoço</option>
                <option value="TARDE">Tarde</option>
                <option value="NOITE">Noite</option>
                <option value="RELAMPAGO">Relâmpago</option>
              </select>
            </Field>
            <div className="flex justify-end pt-2"><button onClick={save} disabled={saving} className="h-9 px-3.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs font-medium transition-colors shadow-xs">{saving ? "Salvando..." : "Salvar preferências"}</button></div>
          </>
        )}
      </div>
      <AnimatePresence>{toast && (<motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 20 }} className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 px-4 py-2.5 rounded-md bg-gray-900 dark:bg-gray-100 text-white dark:text-gray-900 text-xs font-medium shadow-lg">{toast}</motion.div>)}</AnimatePresence>
    </div>
  );
}

function NotificationsTab({
  loading,
  serverNotifs,
  onSaved,
}: {
  loading: boolean;
  serverNotifs: BackendSettingsResponse["notifications"] | null;
  onSaved: (next: BackendSettingsResponse) => void;
}) {
  const [tgAtivo, setTgAtivo] = useState(false);
  const [tgDestino, setTgDestino] = useState("");
  const [tgToken, setTgToken] = useState("");
  const [waAtivo, setWaAtivo] = useState(false);
  const [waDestino, setWaDestino] = useState("");
  const [waEndpoint, setWaEndpoint] = useState("");
  const [waToken, setWaToken] = useState("");
  const [autoPublicar, setAutoPublicar] = useState(false);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    if (!serverNotifs) return;
    setTgAtivo(serverNotifs.telegram.ativo);
    setTgDestino(serverNotifs.telegram.destino);
    setWaAtivo(serverNotifs.whatsapp.ativo);
    setWaDestino(serverNotifs.whatsapp.destino);
    setWaEndpoint(serverNotifs.whatsapp.endpoint || "");
    setAutoPublicar(serverNotifs.auto_publicar_ofertas);
  }, [serverNotifs]);

  const save = async () => {
    setSaving(true);
    const canais: string[] = [];
    if (tgAtivo) canais.push("TELEGRAM");
    if (waAtivo) canais.push("WHATSAPP");
    const res = await updateBackendSettings({
      notifications: {
        auto_publicar_ofertas: autoPublicar,
        canais_automaticos: canais,
        telegram: { ativo: tgAtivo, destino: tgDestino, ...(tgToken.trim() ? { token: tgToken.trim() } : {}) },
        whatsapp: { ativo: waAtivo, destino: waDestino, endpoint: waEndpoint, ...(waToken.trim() ? { token: waToken.trim() } : {}) },
      },
    });
    setSaving(false);
    if (res.ok) {
      setTgToken("");
      setWaToken("");
      onSaved(res.data);
      setToast("Canais e notificações salvos com sucesso!");
    } else {
      setToast(res.error);
    }
    window.setTimeout(() => setToast(null), 2600);
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div className="rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-6 shadow-xs space-y-5">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">Canais de Divulgação e Alertas</h2>
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">Configure Telegram, WhatsApp e publicação automática.</p>
          </div>
          {serverNotifs && serverNotifs.unread_notifications > 0 && (
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-md bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400 text-[11px] font-semibold">
              {serverNotifs.unread_notifications} não lidas
            </span>
          )}
        </div>

        {loading && !serverNotifs ? (
          <div className="space-y-3">{[...Array(4)].map((_, i) => <div key={i} className="h-9 rounded-md bg-gray-100 dark:bg-gray-800 animate-pulse" />)}</div>
        ) : (
          <>
            <div className="py-2 flex items-start justify-between gap-4 border-b border-gray-100 dark:border-gray-800">
              <div>
                <p className="text-sm font-medium text-gray-900 dark:text-gray-100">Alertas de Renda e Termômetro</p>
                <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">Notifica quando você entrar na zona vermelha ou atingir a meta mensal.</p>
              </div>
              <Switch
                checked={(() => {
                  try {
                    const p = JSON.parse(localStorage.getItem("scallora_notif_prefs") || "{}");
                    return p.renda !== false;
                  } catch { return true; }
                })()}
                onChange={(val) => {
                  try {
                    const p = JSON.parse(localStorage.getItem("scallora_notif_prefs") || "{}");
                    localStorage.setItem("scallora_notif_prefs", JSON.stringify({ ...p, renda: val }));
                    setToast("Preferência de notificação atualizada!");
                    window.setTimeout(() => setToast(null), 2000);
                  } catch {}
                }}
              />
            </div>

            <div className="py-2 flex items-start justify-between gap-4 border-b border-gray-100 dark:border-gray-800">
              <div>
                <p className="text-sm font-medium text-gray-900 dark:text-gray-100">Notificações de Vendas e Comissões</p>
                <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">Notifica sobre novas vendas e comissões registradas no sistema.</p>
              </div>
              <Switch
                checked={(() => {
                  try {
                    const p = JSON.parse(localStorage.getItem("scallora_notif_prefs") || "{}");
                    return p.vendas !== false;
                  } catch { return true; }
                })()}
                onChange={(val) => {
                  try {
                    const p = JSON.parse(localStorage.getItem("scallora_notif_prefs") || "{}");
                    localStorage.setItem("scallora_notif_prefs", JSON.stringify({ ...p, vendas: val }));
                    setToast("Preferência de notificação atualizada!");
                    window.setTimeout(() => setToast(null), 2000);
                  } catch {}
                }}
              />
            </div>

            <div className="py-2 flex items-start justify-between gap-4 border-b border-gray-100 dark:divide-gray-800 dark:border-gray-800">
              <div>
                <p className="text-sm font-medium text-gray-900 dark:text-gray-100">Publicar ofertas automaticamente</p>
                <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">Dispara ofertas coletadas automaticamente para os canais ativos abaixo.</p>
              </div>
              <Switch checked={autoPublicar} onChange={setAutoPublicar} />
            </div>

            <div className="space-y-3 rounded-md border border-gray-200 dark:border-gray-800 p-4">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-gray-900 dark:text-gray-100">Telegram</span>
                <Switch checked={tgAtivo} onChange={setTgAtivo} />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Field label="Chat ID / Canal"><input type="text" value={tgDestino} onChange={(e) => setTgDestino(e.target.value)} placeholder="-1001234567890" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40" /></Field>
                <Field label={serverNotifs?.telegram.token_salvo ? "Token do Bot (salvo — digite para trocar)" : "Token do Bot"}><input type="password" value={tgToken} onChange={(e) => setTgToken(e.target.value)} placeholder="123456:ABC-DEF..." className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40" /></Field>
              </div>
            </div>

            <div className="space-y-3 rounded-md border border-gray-200 dark:border-gray-800 p-4">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-gray-900 dark:text-gray-100">WhatsApp</span>
                <Switch checked={waAtivo} onChange={setWaAtivo} />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Field label="Destino (Grupo/Número)"><input type="text" value={waDestino} onChange={(e) => setWaDestino(e.target.value)} placeholder="5511999999999" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40" /></Field>
                <Field label={serverNotifs?.whatsapp.token_salvo ? "Token da API (salvo — digite para trocar)" : "Token da API"}><input type="password" value={waToken} onChange={(e) => setWaToken(e.target.value)} placeholder="••••••" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40" /></Field>
              </div>
              <Field label="Endpoint da API"><input type="url" value={waEndpoint} onChange={(e) => setWaEndpoint(e.target.value)} placeholder="https://api.seuservico.com/send" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40" /></Field>
            </div>

            {serverNotifs && serverNotifs.recent_alerts.length > 0 && (
              <div className="space-y-2 pt-2">
                <p className="text-xs font-semibold text-gray-600 dark:text-gray-400">Alertas ativos do sistema</p>
                {serverNotifs.recent_alerts.map((a) => (
                  <div key={a.id} className="rounded-md border border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-950/30 px-3 py-2 text-xs text-amber-800 dark:text-amber-300">
                    <span className="font-semibold">{a.titulo}:</span> {a.mensagem}
                  </div>
                ))}
              </div>
            )}

            <div className="flex justify-end pt-2"><button onClick={save} disabled={saving} className="h-9 px-3.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs font-medium transition-colors shadow-xs">{saving ? "Salvando..." : "Salvar canais"}</button></div>
          </>
        )}
      </div>
      <AnimatePresence>{toast && (<motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 20 }} className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 px-4 py-2.5 rounded-md bg-gray-900 dark:bg-gray-100 text-white dark:text-gray-900 text-xs font-medium shadow-lg">{toast}</motion.div>)}</AnimatePresence>
    </div>
  );
}

function Switch({ checked, onChange }: { checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <button type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)} className={`relative inline-flex h-5 w-9 shrink-0 rounded-full transition-colors ${checked ? "bg-blue-600" : "bg-gray-200 dark:bg-gray-700"}`}>
      <span className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow-sm transition-transform ${checked ? "translate-x-[18px]" : "translate-x-0.5"}`} />
    </button>
  );
}

function SecurityTab({
  loading,
  security,
  onUpdated,
}: {
  loading: boolean;
  security: BackendSettingsResponse["security"] | null;
  onUpdated: (next: BackendSettingsResponse) => void;
}) {
  const [revokingId, setRevokingId] = useState<number | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const djangoSecurityUrl = `${((import.meta as any).env?.VITE_DJANGO_URL as string | undefined) ?? ""}/perfil/seguranca/`;

  const handleRevoke = async (deviceId: number) => {
    setRevokingId(deviceId);
    const res = await revokeTrustedDevice(deviceId);
    setRevokingId(null);
    if (res.ok) {
      onUpdated(res.data);
      setToast("Dispositivo revogado com sucesso.");
    } else {
      setToast(res.error);
    }
    window.setTimeout(() => setToast(null), 2600);
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div className="rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-6 shadow-xs space-y-4">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Shield className="h-5 w-5 text-blue-500" />
            <div>
              <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">Segurança e Sessões</h2>
              <p className="text-xs text-gray-500 dark:text-gray-400">Status em tempo real da proteção da sua conta.</p>
            </div>
          </div>
          {security && (
            <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold ${security.totp_enabled ? "bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-400" : "bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-400"}`}>
              <KeyRound className="h-3.5 w-3.5" />
              {security.totp_enabled ? "2FA (TOTP) ativo" : "2FA não configurado"}
            </span>
          )}
        </div>

        {loading && !security ? (
          <div className="space-y-3">{[...Array(3)].map((_, i) => <div key={i} className="h-10 rounded-md bg-gray-100 dark:bg-gray-800 animate-pulse" />)}</div>
        ) : (
          <>
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-gray-200 dark:border-gray-800 bg-gray-50 dark:bg-gray-950/50 px-4 py-3 text-xs">
              <span className="text-gray-600 dark:text-gray-400">Versão de segurança de tokens: <strong className="text-gray-900 dark:text-gray-100">v{security?.security_version ?? 0}</strong></span>
              <button type="button" onClick={() => window.open(djangoSecurityUrl, "_blank", "noopener,noreferrer")} className="inline-flex items-center gap-1.5 text-blue-600 dark:text-blue-400 font-semibold hover:underline">
                <ExternalLink className="h-3.5 w-3.5" /> Configurar 2FA
              </button>
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400 mb-2">Dispositivos confiáveis ({security?.trusted_devices.length ?? 0})</h3>
              {!security || security.trusted_devices.length === 0 ? (
                <p className="text-xs text-gray-500 dark:text-gray-400 py-2">Nenhum dispositivo confiável ativo registrado.</p>
              ) : (
                <ul className="divide-y divide-gray-100 dark:divide-gray-800 rounded-md border border-gray-200 dark:border-gray-800">
                  {security.trusted_devices.map((d) => (
                    <li key={d.id} className="flex items-center justify-between gap-3 px-4 py-3 text-xs">
                      <div className="flex items-center gap-3 min-w-0">
                        <Smartphone className="h-4 w-4 text-gray-400 shrink-0" />
                        <div className="min-w-0">
                          <p className="font-semibold text-gray-900 dark:text-gray-100 truncate">{d.label} ({d.device_type})</p>
                          <p className="text-[11px] text-gray-500 dark:text-gray-400">Último uso: {d.last_used_at ? formatDateTime(d.last_used_at) : "—"}</p>
                        </div>
                      </div>
                      <button type="button" disabled={revokingId === d.id} onClick={() => handleRevoke(d.id)} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-red-300 dark:border-red-800 text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/30 font-medium">
                        <Trash2 className="h-3 w-3" /> {revokingId === d.id ? "Revogando..." : "Revogar"}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400 mb-2">Eventos recentes de segurança</h3>
              {!security || security.recent_events.length === 0 ? (
                <p className="text-xs text-gray-500 dark:text-gray-400 py-2">Nenhum evento de segurança registrado ainda.</p>
              ) : (
                <ul className="divide-y divide-gray-100 dark:divide-gray-800 rounded-md border border-gray-200 dark:border-gray-800">
                  {security.recent_events.slice(0, 8).map((ev) => (
                    <li key={ev.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-xs">
                      <span className="font-medium text-gray-800 dark:text-gray-200">{ev.label}</span>
                      <span className="text-[11px] text-gray-500 dark:text-gray-400">{ev.created_at ? formatDateTime(ev.created_at) : "—"}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </>
        )}
      </div>
      <AnimatePresence>{toast && (<motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 20 }} className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 px-4 py-2.5 rounded-md bg-gray-900 dark:bg-gray-100 text-white dark:text-gray-900 text-xs font-medium shadow-lg">{toast}</motion.div>)}</AnimatePresence>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (<div><label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">{label}</label>{children}</div>);
}

export default SettingsPage;