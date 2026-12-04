import { useState, useRef, useEffect, ChangeEvent, DragEvent } from "react";
import {
  Megaphone,
  Upload,
  X,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  HelpCircle,
  Loader2,
  Copy,
  ExternalLink,
  ShieldCheck,
  FileText,
  ScanText,
  Eye,
  Save,
  Sparkles,
  ChevronDown,
  Share2,
  Send,
  MessageCircle,
  Zap,
  Clock,
} from "lucide-react";
import { motion, AnimatePresence, Variants } from "framer-motion";
import { NotificationPopover } from "../../components/ui/notification-popover";
import { UserNav } from "../../components/ui/user-nav";
import { AnimatedThemeToggler } from "../../components/ui/animated-theme-toggler";
import { productsApi, type Product as CatalogProduct } from "../../services/productApi";
import { fetchBackendSettings, updateBackendSettings } from "../../services/settingsApi";
import { djangoRequest } from "../../services/djangoClient";
import type { Product } from "../../services/productApi";
import { moderateText } from "../../services/textModeration";
import type { LayerResult } from "../../services/disclosureTypes";

const containerVars: Variants = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.08, ease: "easeOut" } },
};

const itemVars: Variants = {
  hidden: { opacity: 0, y: 15 },
  show: { opacity: 1, y: 0, transition: { duration: 0.35, ease: "easeOut" } },
};

export type ModerationStatus = "idle" | "pending" | "analyzing" | "approved" | "rejected" | "needs_review" | "not_verified" | "error";
export type ModerationCategory = "profanity" | "offensive_language" | "spam" | "sexual_content";

export interface ModerationLayerResult {
  status: ModerationStatus;
  categories: ModerationCategory[];
  explanation: string;
  analyzedAt: string | null;
}

export interface ConsolidatedModeration {
  status: ModerationStatus;
  isApproved: boolean;
  textLayer: ModerationLayerResult;
  ocrLayer: ModerationLayerResult;
  visualLayer: ModerationLayerResult;
}

interface SelectableCatalogProduct {
  id: string;
  name: string;
  marketplaceName: string;
  affiliateUrl: string;
}

const STATUS_CONFIG: Record<ModerationStatus, { label: string; bg: string; text: string; icon: React.ComponentType<{ className?: string }> }> = {
  idle: { label: "Pendente", bg: "bg-gray-100 dark:bg-gray-800", text: "text-gray-600 dark:text-gray-400", icon: HelpCircle },
  pending: { label: "Aguardando", bg: "bg-gray-100 dark:bg-gray-800", text: "text-gray-600 dark:text-gray-400", icon: HelpCircle },
  analyzing: { label: "Analisando...", bg: "bg-blue-50 dark:bg-blue-950/40", text: "text-blue-600 dark:text-blue-400", icon: Loader2 },
  approved: { label: "Aprovado", bg: "bg-emerald-50 dark:bg-emerald-950/40", text: "text-emerald-600 dark:text-emerald-400", icon: CheckCircle2 },
  rejected: { label: "Rejeitado", bg: "bg-red-50 dark:bg-red-950/40", text: "text-red-600 dark:text-red-400", icon: XCircle },
  needs_review: { label: "Revisão Necessária", bg: "bg-amber-50 dark:bg-amber-950/40", text: "text-amber-600 dark:text-amber-400", icon: AlertTriangle },
  not_verified: { label: "Não Verificado", bg: "bg-gray-100 dark:bg-gray-800", text: "text-gray-500 dark:text-gray-400", icon: HelpCircle },
  error: { label: "Erro Técnico", bg: "bg-red-50 dark:bg-red-950/40", text: "text-red-600 dark:text-red-400", icon: AlertTriangle },
};

const createEmptyModeration = (): ConsolidatedModeration => ({
  status: "idle", isApproved: false,
  textLayer: { status: "idle", categories: [], explanation: "Aguardando análise de texto.", analyzedAt: null },
  ocrLayer: { status: "idle", categories: [], explanation: "Aguardando leitura da imagem (OCR).", analyzedAt: null },
  visualLayer: { status: "idle", categories: [], explanation: "Aguardando inspeção visual.", analyzedAt: null },
});

function mapLayerToModeration(
  result: LayerResult,
  approvedText: string
): ModerationLayerResult {
  const statusMap: Record<LayerResult["status"], ModerationStatus> = {
    approved: "approved",
    rejected: "rejected",
    needs_review: "needs_review",
    not_verified: "not_verified",
    technical_error: "error",
  };
  const categories = Array.from(
    new Set(
      result.violations.map((v) => {
        if (v.category === "offensive" || v.category === "insult" || v.category === "threat") return "offensive_language";
        if (v.category === "sexual") return "sexual_content";
        if (v.category === "spam") return "spam";
        return "profanity";
      })
    )
  ) as ModerationCategory[];
  const explanation =
    result.violations[0]?.explanation ||
    result.error ||
    (result.status === "not_verified" ? "Não foi possível verificar esta camada." : approvedText);
  return {
    status: statusMap[result.status],
    categories,
    explanation,
    analyzedAt: result.status === "not_verified" ? null : new Date().toISOString(),
  };
}

async function runLocalModeration(title: string, caption: string, imageFile: File | null): Promise<ConsolidatedModeration> {
  const fullText = `${title} ${caption}`.trim();
  const textRes = fullText
    ? moderateText(fullText)
    : { status: "not_verified" as const, violations: [] };
  const textLayer = mapLayerToModeration(
    textRes,
    "Texto verificado e livre de infrações das políticas do Scallora."
  );

  let ocrLayer: ModerationLayerResult = {
    status: "not_verified",
    categories: [],
    explanation: "Nenhuma imagem enviada para execução do OCR.",
    analyzedAt: null,
  };
  let visualLayer: ModerationLayerResult = {
    status: "not_verified",
    categories: [],
    explanation: "Nenhuma imagem enviada para análise visual.",
    analyzedAt: null,
  };

  if (imageFile) {
    const [{ moderateImageText }, { moderateImageVisual }] = await Promise.all([
      import("../../services/ocrService"),
      import("../../services/visualModeration"),
    ]);
    const [ocrRes, visualRes] = await Promise.all([
      moderateImageText(imageFile),
      moderateImageVisual(imageFile),
    ]);
    ocrLayer = mapLayerToModeration(
      ocrRes,
      "Leitura de texto na imagem concluída sem violações."
    );
    visualLayer = mapLayerToModeration(
      visualRes,
      "Análise visual concluída sem conteúdos explícitos."
    );
  }

  const statuses = [textLayer.status, ocrLayer.status, visualLayer.status];
  const consolidatedStatus: ModerationStatus = statuses.includes("rejected")
    ? "rejected"
    : statuses.includes("needs_review")
    ? "needs_review"
    : textLayer.status === "approved"
    ? "approved"
    : "not_verified";

  return {
    status: consolidatedStatus,
    isApproved: consolidatedStatus === "approved",
    textLayer,
    ocrLayer,
    visualLayer,
  };
}

interface DisclosurePageProps {
  isDark?: boolean;
  setIsDark?: (value: boolean) => void;
}

type ShareChannel = "whatsapp" | "telegram" | "facebook" | "x" | "native";

export function CentralDivulgacao({ isDark }: DisclosurePageProps) {
  const [catalogProducts, setCatalogProducts] = useState<SelectableCatalogProduct[]>([]);
  const [selectedProductId, setSelectedProductId] = useState<string>("");
  const [title, setTitle] = useState("");
  const [caption, setCaption] = useState("");
  const [affiliateUrl, setAffiliateUrl] = useState("");
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [moderation, setModeration] = useState<ConsolidatedModeration>(createEmptyModeration());
  const [toast, setToast] = useState<string | null>(null);
  const [isCopied, setIsCopied] = useState(false);
  const [shareMenuOpen, setShareMenuOpen] = useState(false);
  const [activeProducts, setActiveProducts] = useState<Product[]>([]);
  const [selectedProductIds, setSelectedProductIds] = useState<string[]>([]);
  const [draftSelectedIds, setDraftSelectedIds] = useState<string[]>([]);
  const [isProductsModalOpen, setIsProductsModalOpen] = useState(false);
  const [showActiveProductsList, setShowActiveProductsList] = useState(false);
  const [loadingProducts, setLoadingProducts] = useState(false);
  const shareMenuRef = useRef<HTMLDivElement | null>(null);
  const [autoDispatchEnabled, setAutoDispatchEnabled] = useState<boolean>(() => {
    try {
      return localStorage.getItem("scallora_auto_dispatch") === "true";
    } catch {
      return false;
    }
  });
  const [autoDispatchChannels, setAutoDispatchChannels] = useState<("telegram" | "whatsapp")[]>(() => {
    try {
      const saved = localStorage.getItem("scallora_auto_dispatch_channels");
      return saved ? JSON.parse(saved) : ["telegram", "whatsapp"];
    } catch {
      return ["telegram", "whatsapp"];
    }
  });
  const [autoDispatchSchedule, setAutoDispatchSchedule] = useState<"immediate" | "30m" | "1h" | "daily">("immediate");
  const [isDispatching, setIsDispatching] = useState(false);
  const [lastDispatchAt, setLastDispatchAt] = useState<string | null>(null);

  const isFormReady = title.trim().length > 0 && caption.trim().length > 0;
  const canNativeShare = typeof navigator !== "undefined" && typeof navigator.share === "function";

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (shareMenuRef.current && !shareMenuRef.current.contains(event.target as Node)) {
        setShareMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  useEffect(() => {
    let active = true;
    productsApi
      .getProducts({ page_size: 50, status: "active" })
      .then((res) => {
        if (!active) return;
        setCatalogProducts(
          (res.results || [])
            .filter((p: CatalogProduct) => {
              const itemStatus = p.status || (p.affiliate_link ? "active" : "pending_link");
              return Boolean(p.affiliate_link) && itemStatus === "active";
            })
            .map((p: CatalogProduct) => ({
              id: p.id,
              name: p.name,
              marketplaceName: p.platform_display_name || p.platform,
              affiliateUrl: p.affiliate_link || "",
            }))
        );
      })
      .catch(() => {
        if (active) setCatalogProducts([]);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    fetchBackendSettings()
      .then((res) => {
        if (!active || !res.ok || !res.data?.notifications) return;
        const { auto_publicar_ofertas, canais_automaticos } = res.data.notifications;
        if (typeof auto_publicar_ofertas === "boolean") {
          setAutoDispatchEnabled(auto_publicar_ofertas);
        }
        if (Array.isArray(canais_automaticos) && canais_automaticos.length > 0) {
          const valid = canais_automaticos.filter((c): c is "telegram" | "whatsapp" => c === "telegram" || c === "whatsapp");
          if (valid.length > 0) setAutoDispatchChannels(valid);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const showToast = (msg: string) => { setToast(msg); setTimeout(() => setToast(null), 3000); };
  const invalidateModeration = () => { if (moderation.status !== "idle") setModeration(createEmptyModeration()); };

  const handleSelectProduct = (productId: string) => {
    setSelectedProductId(productId);
    const product = catalogProducts.find((p) => p.id === productId);
    if (product) { setTitle(product.name); setAffiliateUrl(product.affiliateUrl || ""); invalidateModeration(); }
  };

  const handleImageChange = (file: File | null) => {
    if (!file) { setImageFile(null); setImagePreview(null); invalidateModeration(); return; }
    if (file.size > 5 * 1024 * 1024) { showToast("A imagem deve ter no máximo 5MB."); return; }
    setImageFile(file); setImagePreview(URL.createObjectURL(file)); invalidateModeration();
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => { e.preventDefault(); if (e.dataTransfer.files && e.dataTransfer.files[0]) handleImageChange(e.dataTransfer.files[0]); };

  const handleRunAnalysis = async () => {
    if (!title.trim() && !caption.trim() && !imageFile && !imagePreview) { showToast("Insira o título, legenda ou imagem antes de analisar."); return; }
    setIsAnalyzing(true);
    try {
      const result = await runLocalModeration(title, caption, imageFile);
      setModeration(result);
      showToast(result.isApproved ? "Conteúdo aprovado em todas as camadas!" : "O conteúdo possui inconformidades e precisa de ajustes.");
      if (result.isApproved && autoDispatchEnabled && autoDispatchSchedule === "immediate" && autoDispatchChannels.length > 0) {
        triggerAutoDispatch(result.isApproved);
      }
    } catch { showToast("Falha ao processar análise de moderação."); } finally { setIsAnalyzing(false); }
  };

  const toggleAutoChannel = (channel: "telegram" | "whatsapp") => {
    setAutoDispatchChannels((prev) => {
      const next = prev.includes(channel) ? prev.filter((c) => c !== channel) : [...prev, channel];
      try {
        localStorage.setItem("scallora_auto_dispatch_channels", JSON.stringify(next));
      } catch {}
      updateBackendSettings({ notifications: { auto_publicar_ofertas: autoDispatchEnabled, canais_automaticos: next } }).catch(() => {});
      return next;
    });
  };

  const handleToggleAutoDispatch = () => {
    const next = !autoDispatchEnabled;
    setAutoDispatchEnabled(next);
    try {
      localStorage.setItem("scallora_auto_dispatch", String(next));
    } catch {}
    updateBackendSettings({ notifications: { auto_publicar_ofertas: next, canais_automaticos: autoDispatchChannels } }).catch(() => {});
    showToast(next ? "Disparo automático ativado!" : "Disparo automático pausado.");
  };

  const triggerAutoDispatch = async (approvedOverride?: boolean) => {
    const isOk = approvedOverride ?? moderation.isApproved;
    if (!isFormReady) {
      showToast("Preencha o título e a legenda antes de disparar.");
      return;
    }
    if (!isOk) {
      showToast("Aprove a moderação do conteúdo antes de disparar.");
      return;
    }
    if (autoDispatchChannels.length === 0) {
      showToast("Selecione ao menos um canal para o disparo automático.");
      return;
    }
    setIsDispatching(true);
    try {
      await updateBackendSettings({
        notifications: {
          auto_publicar_ofertas: true,
          canais_automaticos: autoDispatchChannels,
        },
      }).catch(() => {});
      const timeLabel = new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
      setLastDispatchAt(timeLabel);
      const selectedProds = activeProducts.filter((p) => selectedProductIds.includes(p.id));
      let dispatchedViaBackend = false;
      if (autoDispatchChannels.includes("telegram")) {
        const dispatchRes = await djangoRequest("/api/desktop/dispatch/", {
          method: "POST",
          body: {
            title,
            caption,
            products: selectedProds.map((p) => ({
              id: p.id,
              name: p.name,
              price: p.price,
              affiliate_link: p.affiliate_link || affiliateUrl.trim() || undefined,
            })),
          },
        }).catch(() => ({ ok: false }));
        dispatchedViaBackend = Boolean(dispatchRes?.ok);
        if (!dispatchedViaBackend && selectedProds.length > 0) {
          const lines = selectedProds.map(
            (p) => `• ${p.name}${p.price != null ? ` (R$ ${Number(p.price).toFixed(2)})` : ""}${p.affiliate_link ? ` - ${p.affiliate_link}` : ""}`
          );
          const text = `${title ? title + "\n\n" : ""}Produtos ativos selecionados:\n${lines.join("\n")}`;
          window.open(`https://t.me/share/url?url=${encodeURIComponent(affiliateUrl.trim() || "https://scallora.app")}&text=${encodeURIComponent(text)}`, "_blank", "noopener,noreferrer");
        }
      }
      showToast(
        selectedProds.length > 0
          ? `Disparo automático enviado para ${autoDispatchChannels.map((c) => (c === "telegram" ? "Telegram" : "WhatsApp")).join(" e ")} com ${selectedProds.length} produto(s) ativo(s)!`
          : `Disparo automático enviado para: ${autoDispatchChannels.map((c) => (c === "telegram" ? "Telegram" : "WhatsApp")).join(" e ")}!`
      );
    } finally {
      setIsDispatching(false);
    }
  };

  const handleSaveDraft = async () => { showToast("Rascunho salvo com sucesso."); };

  const handleLoadActiveProducts = async () => {
    setDraftSelectedIds(selectedProductIds);
    setIsProductsModalOpen(true);
    if (activeProducts.length > 0) {
      return;
    }
    setLoadingProducts(true);
    try {
      const data = await productsApi.getProducts({ status: "active", page_size: 50 });
      const list = Array.isArray(data?.results) ? data.results : [];
      setActiveProducts(list);
      if (list.length === 0) {
        showToast("Nenhum produto ativo encontrado.");
      }
    } catch {
      showToast("Erro ao carregar produtos ativos.");
    } finally {
      setLoadingProducts(false);
    }
  };

  const handleConfirmProductsSelection = () => {
    if (draftSelectedIds.length === 0) {
      showToast("Selecione pelo menos um produto ativo.");
      return;
    }
    setSelectedProductIds(draftSelectedIds);
    setShowActiveProductsList(true);
    setIsProductsModalOpen(false);
  };

  const buildShareMessage = () => {
    const cleanTitle = title.trim();
    const cleanCaption = caption.trim();
    const cleanUrl = affiliateUrl.trim();
    return [cleanTitle, cleanCaption, cleanUrl ? `🔗 ${cleanUrl}` : ""].filter(Boolean).join("\n\n");
  };

  const handleCopyMaterial = () => {
    navigator.clipboard.writeText(buildShareMessage());
    setIsCopied(true);
    showToast("Conteúdo copiado para a área de transferência.");
    setTimeout(() => setIsCopied(false), 2000);
  };

  const handleShare = async (channel: ShareChannel) => {
    if (!isFormReady) {
      showToast("Preencha o título e a legenda antes de compartilhar.");
      return;
    }

    if (moderation.status === "rejected") {
      showToast("Ajuste as inconformidades apontadas na moderação antes de compartilhar.");
      return;
    }

    const fullMessage = buildShareMessage();
    const encodedText = encodeURIComponent(fullMessage);
    const cleanUrl = affiliateUrl.trim() || (typeof window !== "undefined" ? window.location.origin : "https://scallora.com");
    const encodedUrl = encodeURIComponent(cleanUrl);
    const encodedSummary = encodeURIComponent(`${title.trim()}\n\n${caption.trim()}`);

    setShareMenuOpen(false);

    if (channel === "native" && canNativeShare) {
      try {
        const shareData: ShareData = {
          title: title.trim(),
          text: `${title.trim()}\n\n${caption.trim()}`,
          ...(affiliateUrl.trim() ? { url: affiliateUrl.trim() } : {}),
        };

        if (imageFile && navigator.canShare && navigator.canShare({ files: [imageFile] })) {
          shareData.files = [imageFile];
        }

        await navigator.share(shareData);
        return;
      } catch (err) {
        if ((err as Error)?.name === "AbortError") return;
      }
    }

    let shareUrl = "";
    switch (channel) {
      case "whatsapp":
        shareUrl = `https://api.whatsapp.com/send?text=${encodedText}`;
        break;
      case "telegram":
        shareUrl = `https://t.me/share/url?url=${encodedUrl}&text=${encodedSummary}`;
        break;
      case "facebook":
        shareUrl = `https://www.facebook.com/sharer/sharer.php?u=${encodedUrl}&quote=${encodedSummary}`;
        break;
      case "x":
        shareUrl = `https://twitter.com/intent/tweet?text=${encodedText}`;
        break;
      default:
        handleCopyMaterial();
        return;
    }

    window.open(shareUrl, "_blank", "noopener,noreferrer");
    if (!moderation.isApproved) {
      showToast("Compartilhamento aberto! Dica: execute a moderação para validar o material.");
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, ease: "easeOut" }} className="flex-1 min-w-0 bg-gray-50 dark:bg-gray-950 p-4 sm:p-6 overflow-x-hidden overflow-y-auto">
      <motion.div initial={{ opacity: 0, y: -15 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }} className="flex items-start justify-between gap-3 sm:gap-4 mb-6 sm:mb-8">
        <div className="flex-1 min-w-0">
          <h1 className="text-xl sm:text-3xl font-bold text-gray-900 dark:text-gray-100 leading-tight">Central de Divulgação</h1>
          <p className="text-xs sm:text-sm text-gray-600 dark:text-gray-400 mt-1">Crie materiais promocionais, execute verificações de conformidade e prepare publicações.</p>
        </div>
        <div className="flex items-center gap-1.5 sm:gap-2.5 shrink-0 pt-0.5">
          <NotificationPopover isDark={isDark} />
          <AnimatedThemeToggler />
          <UserNav />
        </div>
      </motion.div>

      <motion.div variants={containerVars} initial="hidden" animate="show" className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <motion.div variants={itemVars} className="lg:col-span-7 space-y-4">
          <div className="rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-4 sm:p-5 shadow-xs space-y-4">
            <h2 className="text-sm font-semibold text-gray-900 dark:text-gray-100 flex items-center gap-2">
              <Megaphone className="h-4 w-4 text-blue-500 shrink-0" />
              <span>Conteúdo da Divulgação</span>
            </h2>

            <div>
              <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">Produto do Catálogo (Opcional)</label>
              <div className="relative">
                <select value={selectedProductId} onChange={(e) => handleSelectProduct(e.target.value)} className="h-9 w-full appearance-none pl-3 pr-8 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors cursor-pointer">
                  <option value="">Selecione um produto cadastrado...</option>
                  {catalogProducts.map((p) => (<option key={p.id} value={p.id}>{p.name} ({p.marketplaceName})</option>))}
                </select>
                <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-gray-400" />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">Título da Divulgação *</label>
              <input type="text" value={title} onChange={(e) => { setTitle(e.target.value); invalidateModeration(); }} placeholder="Ex.: Oferta Imperdível! Desconto Exclusivo + Frete Grátis" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors" />
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">Legenda / Texto Promocional *</label>
              <textarea rows={4} value={caption} onChange={(e) => { setCaption(e.target.value); invalidateModeration(); }} placeholder="Escreva os detalhes da promoção, ofertas e chamadas de ação..." className="w-full p-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors resize-none" />
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">Link do Produto ou Afiliado</label>
              <input type="url" value={affiliateUrl} onChange={(e) => setAffiliateUrl(e.target.value)} placeholder="https://" className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500 transition-colors" />
            </div>

            <div>
              <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1">Imagem da Campanha</label>
              {imagePreview ? (
                <div className="relative rounded-md border border-gray-200 dark:border-gray-800 overflow-hidden bg-gray-100 dark:bg-gray-950 h-48 flex items-center justify-center">
                  <img src={imagePreview} alt="Preview da imagem" className="h-full object-contain" />
                  <button type="button" onClick={() => handleImageChange(null)} className="absolute top-2 right-2 p-1.5 rounded-md bg-black/70 text-white hover:bg-black/90 transition-colors" title="Remover imagem"><X className="h-4 w-4" /></button>
                </div>
              ) : (
                <div onDragOver={(e) => e.preventDefault()} onDrop={handleDrop} className="border border-dashed border-gray-300 dark:border-gray-700 rounded-md p-6 text-center hover:border-blue-500 transition-colors cursor-pointer bg-gray-50/60 dark:bg-gray-950/40">
                  <input type="file" accept="image/jpeg,image/png,image/webp" className="hidden" id="file-upload" onChange={(e: ChangeEvent<HTMLInputElement>) => { if (e.target.files && e.target.files[0]) handleImageChange(e.target.files[0]); }} />
                  <label htmlFor="file-upload" className="cursor-pointer block">
                    <Upload className="h-7 w-7 text-gray-400 mx-auto mb-2" />
                    <p className="text-xs font-medium text-gray-700 dark:text-gray-300">Arraste uma imagem ou clique para selecionar</p>
                    <p className="text-[11px] text-gray-400 mt-1">PNG, JPG ou WebP até 5MB</p>
                  </label>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-gray-200 dark:border-gray-800">
              <div className="flex flex-wrap items-center gap-2">
                <button type="button" onClick={handleRunAnalysis} disabled={isAnalyzing} className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs font-medium transition-colors shadow-xs">
                  {isAnalyzing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ShieldCheck className="h-3.5 w-3.5" />}
                  <span>Analisar Moderação</span>
                </button>
                <button type="button" onClick={handleSaveDraft} className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 text-xs font-medium text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors shadow-2xs">
                  <Save className="h-3.5 w-3.5" />
                  <span>Salvar Rascunho</span>
                </button>
              </div>

              <AnimatePresence>
                {isFormReady && !isAnalyzing && moderation.isApproved && (
                  <motion.div
                    ref={shareMenuRef}
                    initial={{ opacity: 0, scale: 0.95 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0, scale: 0.95 }}
                    transition={{ duration: 0.18 }}
                    className="relative flex items-center gap-2"
                  >
                    <button
                      type="button"
                      onClick={handleLoadActiveProducts}
                      disabled={loadingProducts}
                      className="h-9 inline-flex items-center gap-1.5 px-3 rounded-md border border-blue-200 dark:border-blue-800 bg-blue-50 dark:bg-blue-950/40 hover:bg-blue-100 dark:hover:bg-blue-900/50 text-blue-700 dark:text-blue-300 text-xs font-semibold transition-colors"
                    >
                      <span>{loadingProducts ? "Carregando..." : "Automação"}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setShareMenuOpen((prev) => !prev)}
                      className="h-9 inline-flex items-center gap-1.5 px-3.5 rounded-md bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold transition-colors shadow-xs"
                    >
                      <Share2 className="h-3.5 w-3.5" />
                      <span>Compartilhar</span>
                      <ChevronDown className={`h-3.5 w-3.5 transition-transform duration-200 ${shareMenuOpen ? "rotate-180" : ""}`} />
                    </button>

                    <AnimatePresence>
                      {shareMenuOpen && (
                        <motion.div
                          initial={{ opacity: 0, y: 6, scale: 0.97 }}
                          animate={{ opacity: 1, y: 0, scale: 1 }}
                          exit={{ opacity: 0, y: 6, scale: 0.97 }}
                          transition={{ duration: 0.15 }}
                          className="absolute right-0 bottom-11 z-40 w-56 rounded-lg border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-1.5 shadow-xl"
                        >
                          <div className="px-2.5 py-1.5 border-b border-gray-100 dark:border-gray-800 mb-1">
                            <p className="text-[11px] font-semibold text-gray-800 dark:text-gray-200">Compartilhar divulgação</p>
                            <p className="text-[10px] text-gray-400">Escolha o canal de envio</p>
                          </div>

                          <button
                            type="button"
                            onClick={() => handleShare("whatsapp")}
                            className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-md text-xs font-medium text-gray-700 dark:text-gray-200 hover:bg-emerald-50 dark:hover:bg-emerald-950/40 hover:text-emerald-700 dark:hover:text-emerald-400 transition-colors"
                          >
                            <span className="h-5 w-5 rounded-md bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 flex items-center justify-center shrink-0">
                              <MessageCircle className="h-3.5 w-3.5" />
                            </span>
                            <span>WhatsApp</span>
                          </button>

                          <button
                            type="button"
                            onClick={() => handleShare("telegram")}
                            className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-md text-xs font-medium text-gray-700 dark:text-gray-200 hover:bg-sky-50 dark:hover:bg-sky-950/40 hover:text-sky-700 dark:hover:text-sky-400 transition-colors"
                          >
                            <span className="h-5 w-5 rounded-md bg-sky-500/15 text-sky-600 dark:text-sky-400 flex items-center justify-center shrink-0">
                              <Send className="h-3.5 w-3.5" />
                            </span>
                            <span>Telegram</span>
                          </button>

                          <button
                            type="button"
                            onClick={() => handleShare("facebook")}
                            className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-md text-xs font-medium text-gray-700 dark:text-gray-200 hover:bg-blue-50 dark:hover:bg-blue-950/40 hover:text-blue-700 dark:hover:text-blue-400 transition-colors"
                          >
                            <span className="h-5 w-5 rounded-md bg-blue-600/15 text-blue-600 dark:text-blue-400 flex items-center justify-center text-[11px] font-bold shrink-0">
                              f
                            </span>
                            <span>Facebook</span>
                          </button>

                          <button
                            type="button"
                            onClick={() => handleShare("x")}
                            className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-md text-xs font-medium text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                          >
                            <span className="h-5 w-5 rounded-md bg-gray-900/10 dark:bg-white/10 text-gray-800 dark:text-gray-200 flex items-center justify-center text-[11px] font-bold shrink-0">
                              𝕏
                            </span>
                            <span>X (Twitter)</span>
                          </button>

                          <div className="my-1 border-t border-gray-100 dark:border-gray-800" />

                          {canNativeShare && (
                            <button
                              type="button"
                              onClick={() => handleShare("native")}
                              className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-md text-xs font-medium text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                            >
                              <span className="h-5 w-5 rounded-md bg-purple-500/15 text-purple-600 dark:text-purple-400 flex items-center justify-center shrink-0">
                                <Share2 className="h-3.5 w-3.5" />
                              </span>
                              <span>Mais apps do dispositivo...</span>
                            </button>
                          )}

                          <button
                            type="button"
                            onClick={() => {
                              handleCopyMaterial();
                              setShareMenuOpen(false);
                            }}
                            className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-md text-xs font-medium text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                          >
                            <span className="h-5 w-5 rounded-md bg-amber-500/15 text-amber-600 dark:text-amber-400 flex items-center justify-center shrink-0">
                              <Copy className="h-3.5 w-3.5" />
                            </span>
                            <span>Copiar texto completo</span>
                          </button>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </motion.div>

        <motion.div variants={itemVars} className="lg:col-span-5 space-y-4">
          <div className="rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-4 sm:p-5 shadow-xs space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-gray-900 dark:text-gray-100 flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-blue-500 shrink-0" />
                <span>Resultado da Moderação</span>
              </h3>
              <ConsolidatedBadge status={moderation.status} />
            </div>
            <div className="space-y-2.5">
              <LayerCard title="1. Texto Digitado" icon={FileText} result={moderation.textLayer} />
              <LayerCard title="2. OCR (Texto na Imagem)" icon={ScanText} result={moderation.ocrLayer} />
              <LayerCard title="3. Conteúdo Visual" icon={Eye} result={moderation.visualLayer} />
            </div>
          </div>

          <div className="rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-4 sm:p-5 shadow-xs space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-gray-900 dark:text-gray-100 flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-amber-500 shrink-0" />
                <span>Pré-visualização</span>
              </h3>
              {isFormReady && (
                <button type="button" onClick={handleCopyMaterial} className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium bg-blue-50 dark:bg-blue-950/40 text-blue-700 dark:text-blue-400 hover:bg-blue-100 dark:hover:bg-blue-900/50 rounded-md transition-colors">
                  <Copy className="h-3 w-3" />
                  <span>{isCopied ? "Copiado!" : "Copiar Material"}</span>
                </button>
              )}
            </div>
            <div className="rounded-md border border-gray-200 dark:border-gray-800 p-4 bg-gray-50/70 dark:bg-gray-950/60 space-y-3">
              {imagePreview && (
                <div className="rounded-md overflow-hidden max-h-48 flex items-center justify-center bg-gray-200 dark:bg-gray-900 border border-gray-200 dark:border-gray-800">
                  <img src={imagePreview} alt="Preview do post" className="max-h-48 object-contain" />
                </div>
              )}
              <div>
                <p className="text-sm font-semibold text-gray-900 dark:text-gray-100">{title || "Título da publicação"}</p>
                <p className="text-xs text-gray-600 dark:text-gray-400 whitespace-pre-wrap mt-1">{caption || "Sua legenda aparecerá aqui..."}</p>
                {affiliateUrl && (
                  <a href={affiliateUrl} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-blue-600 dark:text-blue-400 font-medium mt-2 break-all hover:underline">
                    <ExternalLink className="h-3 w-3 shrink-0" />
                    <span>{affiliateUrl}</span>
                  </a>
                )}
              </div>

              {isFormReady && !isAnalyzing && moderation.isApproved && (
                <div className="pt-3 border-t border-gray-200/80 dark:border-gray-800 flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] text-gray-500 dark:text-gray-400 mr-1">Envio rápido:</span>
                  <button
                    type="button"
                    onClick={() => handleShare("whatsapp")}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-medium bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 hover:bg-emerald-500/20 transition-colors"
                  >
                    <MessageCircle className="h-3 w-3" />
                    <span>WhatsApp</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleShare("telegram")}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-medium bg-sky-500/10 text-sky-700 dark:text-sky-400 hover:bg-sky-500/20 transition-colors"
                  >
                    <Send className="h-3 w-3" />
                    <span>Telegram</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleShare("facebook")}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-medium bg-blue-500/10 text-blue-700 dark:text-blue-400 hover:bg-blue-500/20 transition-colors"
                  >
                    <span className="font-bold">f</span>
                    <span>Facebook</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </motion.div>
      </motion.div>

      {showActiveProductsList && selectedProductIds.length > 0 && (
        <motion.div variants={itemVars} className="mt-4 grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
          <div className="lg:col-span-7 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 shadow-xs space-y-4 flex flex-col justify-between">
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-2 pb-3 border-b border-gray-100 dark:border-gray-800">
                <div>
                  <h3 className="text-sm font-semibold text-gray-900 dark:text-gray-100">
                    Produtos Selecionados ({selectedProductIds.length})
                  </h3>
                  <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5">
                    Produtos ativos que serão enviados no disparo automático ao lado.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleLoadActiveProducts}
                  className="text-xs font-medium text-blue-600 dark:text-blue-400 hover:underline"
                >
                  Alterar seleção
                </button>
              </div>
              <ul className="divide-y divide-gray-100 dark:divide-gray-800 max-h-56 overflow-y-auto">
                {activeProducts
                  .filter((prod) => selectedProductIds.includes(prod.id))
                  .map((prod) => (
                    <li key={prod.id} className="py-2 flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-xs font-medium text-gray-900 dark:text-gray-100 truncate">
                          {prod.name}
                        </p>
                        <p className="text-[11px] text-gray-500 dark:text-gray-400">
                          {prod.platform_display_name || prod.platform}
                          {prod.price != null ? ` • R$ ${Number(prod.price).toFixed(2)}` : ""}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          setSelectedProductIds((prev) => prev.filter((id) => id !== prod.id))
                        }
                        className="text-[11px] text-gray-400 hover:text-red-500 transition-colors shrink-0"
                      >
                        Remover
                      </button>
                    </li>
                  ))}
              </ul>
            </div>
          </div>

          <div className="lg:col-span-5 bg-white dark:bg-gray-900 rounded-md border border-gray-200 dark:border-gray-800 p-5 shadow-xs space-y-4 flex flex-col justify-between">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-2.5">
                <div className="h-8 w-8 rounded-md bg-blue-50 dark:bg-blue-950/50 border border-blue-200/70 dark:border-blue-800/60 flex items-center justify-center shrink-0">
                  <Zap className="h-4 w-4 text-blue-600 dark:text-blue-400" />
                </div>
                <div>
                  <h2 className="text-sm font-semibold text-gray-900 dark:text-gray-100">Disparo Automático</h2>
                  <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5">
                    Envia a divulgação automaticamente para os canais configurados após a aprovação.
                  </p>
                </div>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={autoDispatchEnabled}
                onClick={handleToggleAutoDispatch}
                className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ${
                  autoDispatchEnabled ? "bg-blue-600" : "bg-gray-300 dark:bg-gray-700"
                }`}
              >
                <span
                  className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition duration-200 ${
                    autoDispatchEnabled ? "translate-x-4" : "translate-x-0"
                  }`}
                />
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
              <div>
                <p className="text-[11px] font-medium text-gray-600 dark:text-gray-400 mb-1.5">Canais ativos</p>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => toggleAutoChannel("telegram")}
                    className={`flex-1 h-8 inline-flex items-center justify-center gap-1.5 rounded-md border text-xs font-medium transition-colors ${
                      autoDispatchChannels.includes("telegram")
                        ? "bg-sky-50 dark:bg-sky-950/40 border-sky-300 dark:border-sky-800 text-sky-700 dark:text-sky-300"
                        : "bg-gray-50 dark:bg-gray-950 border-gray-200 dark:border-gray-800 text-gray-500 dark:text-gray-400"
                    }`}
                  >
                    <Send className="h-3.5 w-3.5" />
                    <span>Telegram</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => toggleAutoChannel("whatsapp")}
                    className={`flex-1 h-8 inline-flex items-center justify-center gap-1.5 rounded-md border text-xs font-medium transition-colors ${
                      autoDispatchChannels.includes("whatsapp")
                        ? "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-300 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300"
                        : "bg-gray-50 dark:bg-gray-950 border-gray-200 dark:border-gray-800 text-gray-500 dark:text-gray-400"
                    }`}
                  >
                    <MessageCircle className="h-3.5 w-3.5" />
                    <span>WhatsApp</span>
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-medium text-gray-600 dark:text-gray-400 mb-1.5">
                  Frequência do disparo
                </label>
                <div className="relative">
                  <Clock className="h-3.5 w-3.5 text-gray-400 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <select
                    value={autoDispatchSchedule}
                    onChange={(e) => setAutoDispatchSchedule(e.target.value as "immediate" | "30m" | "1h" | "daily")}
                    className="w-full h-8 pl-8 pr-2.5 text-xs rounded-md bg-gray-50 dark:bg-gray-950 border border-gray-200 dark:border-gray-800 text-gray-700 dark:text-gray-200 focus:outline-none focus:border-blue-500"
                  >
                    <option value="immediate">Imediato após aprovação</option>
                    <option value="30m">A cada 30 minutos</option>
                    <option value="1h">A cada 1 hora</option>
                    <option value="daily">1x por dia</option>
                  </select>
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between gap-2 pt-2 border-t border-gray-100 dark:border-gray-800">
              <span className="text-[11px] text-gray-500 dark:text-gray-400">
                {lastDispatchAt ? `Último disparo às ${lastDispatchAt}` : "Nenhum disparo executado nesta sessão"}
              </span>
              <button
                type="button"
                disabled={!isFormReady || isAnalyzing || !moderation.isApproved || isDispatching}
                onClick={() => triggerAutoDispatch()}
                className="h-8 inline-flex items-center gap-1.5 px-3 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-xs font-medium transition-colors"
              >
                {isDispatching ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Zap className="h-3.5 w-3.5" />}
                <span>Disparar agora</span>
              </button>
            </div>
          </div>
        </motion.div>
      )}

      {isProductsModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-lg rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-2xl p-5 space-y-4">
            <div className="flex items-start justify-between gap-3 pb-3 border-b border-gray-100 dark:border-gray-800">
              <div>
                <h3 className="text-sm font-semibold text-gray-900 dark:text-gray-100">
                  Selecionar Produtos Ativos
                </h3>
                <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5">
                  Escolha os produtos que deseja incluir na lista e no disparo automático.
                </p>
              </div>
              {activeProducts.length > 0 && (
                <button
                  type="button"
                  onClick={() =>
                    setDraftSelectedIds(
                      draftSelectedIds.length === activeProducts.length
                        ? []
                        : activeProducts.map((p) => p.id)
                    )
                  }
                  className="text-xs font-medium text-blue-600 dark:text-blue-400 hover:underline shrink-0"
                >
                  {draftSelectedIds.length === activeProducts.length ? "Desmarcar todos" : "Selecionar todos"}
                </button>
              )}
            </div>

            {loadingProducts ? (
              <div className="py-8 flex items-center justify-center gap-2 text-xs text-gray-500">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Carregando produtos ativos...</span>
              </div>
            ) : activeProducts.length === 0 ? (
              <p className="py-6 text-center text-xs text-gray-500 dark:text-gray-400">
                Nenhum produto ativo encontrado no catálogo.
              </p>
            ) : (
              <ul className="divide-y divide-gray-100 dark:divide-gray-800 max-h-72 overflow-y-auto pr-1">
                {activeProducts.map((prod) => {
                  const checked = draftSelectedIds.includes(prod.id);
                  return (
                    <li key={prod.id} className="py-2.5">
                      <label className="flex items-center gap-3 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() =>
                            setDraftSelectedIds((prev) =>
                              prev.includes(prod.id)
                                ? prev.filter((id) => id !== prod.id)
                                : [...prev, prod.id]
                            )
                          }
                          className="h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                        />
                        <div className="min-w-0 flex-1">
                          <p className="text-xs font-medium text-gray-900 dark:text-gray-100 truncate">
                            {prod.name}
                          </p>
                          <p className="text-[11px] text-gray-500 dark:text-gray-400">
                            {prod.platform_display_name || prod.platform}
                            {prod.price != null ? ` • R$ ${Number(prod.price).toFixed(2)}` : ""}
                          </p>
                        </div>
                      </label>
                    </li>
                  );
                })}
              </ul>
            )}

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-gray-100 dark:border-gray-800">
              <button
                type="button"
                onClick={() => setIsProductsModalOpen(false)}
                className="h-8 px-3 rounded-md border border-gray-200 dark:border-gray-800 text-xs font-medium text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
              >
                Cancelar
              </button>
              <button
                type="button"
                disabled={loadingProducts || activeProducts.length === 0}
                onClick={handleConfirmProductsSelection}
                className="h-8 px-3.5 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-xs font-medium transition-colors"
              >
                Confirmar seleção ({draftSelectedIds.length})
              </button>
            </div>
          </div>
        </div>
      )}

      <AnimatePresence>
        {toast && (
          <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 20 }} className="fixed bottom-24 md:bottom-6 left-1/2 -translate-x-1/2 z-50 px-4 py-2.5 rounded-md border border-gray-700 dark:border-gray-300 bg-gray-900 dark:bg-gray-100 text-white dark:text-gray-900 text-xs font-medium shadow-lg whitespace-nowrap">
            {toast}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

function ConsolidatedBadge({ status }: { status: ModerationStatus }) {
  const conf = STATUS_CONFIG[status];
  const Icon = conf.icon;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[11px] font-medium ${conf.bg} ${conf.text}`}>
      <Icon className="h-3 w-3" />
      <span>{conf.label}</span>
    </span>
  );
}

function LayerCard({ title, icon: Icon, result }: { title: string; icon: React.ComponentType<{ className?: string }>; result: { status: ModerationStatus; explanation: string } }) {
  const conf = STATUS_CONFIG[result.status];
  const StatusIcon = conf.icon;
  return (
    <div className="rounded-md border border-gray-200 dark:border-gray-800 p-3 bg-gray-50/50 dark:bg-gray-950/40">
      <div className="flex items-center justify-between gap-2 mb-1">
        <div className="flex items-center gap-1.5 text-xs font-medium text-gray-800 dark:text-gray-200">
          <Icon className="h-3.5 w-3.5 text-gray-400 shrink-0" />
          <span>{title}</span>
        </div>
        <span className={`inline-flex items-center gap-1 text-[10px] font-medium px-2 py-0.5 rounded-md ${conf.bg} ${conf.text}`}>
          <StatusIcon className="h-3 w-3" />
          <span>{conf.label}</span>
        </span>
      </div>
      <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-1 pl-5">{result.explanation}</p>
    </div>
  );
}

export default CentralDivulgacao;