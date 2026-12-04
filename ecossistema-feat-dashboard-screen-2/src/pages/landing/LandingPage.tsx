import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Bell,
  ChartLine,
  Check,
  Flame,
  Gem,
  HandCoins,
  Megaphone,
  Menu,
  Send,
  Sparkles,
  Sprout,
  TrendingUp,
  Truck,
  X,
  Zap,
} from "lucide-react";
import scalloraLogo from "../../assets/imagens/LogoScallora.png";
import dashboardLightPreview from "../../assets/imagens/Scallora_landingpage2.0.png";
import dashboardDarkPreview from "../../assets/imagens/Scallora_LandingPage.png";
import shopeeLogo from "../../assets/marketplace/shopeelogo.png";
import mlLogo from "../../assets/marketplace/mercadolivrelogo.png";
import amazonLogo from "../../assets/marketplace/amazonlogo.svg";
import magaluLogo from "../../assets/marketplace/magalulogo.svg";
import tiktokLogo from "../../assets/marketplace/tiktoklogo.svg";
import { AnimatedThemeToggler } from "../../components/ui/animated-theme-toggler";
import "./landing.css";

const NAV_LINKS = [
  { href: "#afiliado", label: "Ser afiliado" },
  { href: "#recursos", label: "Recursos" },
  { href: "#novo-padrao", label: "Nosso padrão" },
  { href: "#como-funciona", label: "Como funciona" },
];

const MARKETPLACES = [
  { name: "Shopee", logo: shopeeLogo, darkBg: false },
  { name: "Mercado Livre", logo: mlLogo, darkBg: false },
  { name: "Amazon", logo: amazonLogo, darkBg: false },
  { name: "Magalu", logo: magaluLogo, darkBg: true },
  { name: "TikTok Shop", logo: tiktokLogo, darkBg: false },
];

const HERO_BULLETS = [
  "Multi-marketplaces",
  "Melhores produtos",
  "Métricas simplificadas",
  "Vendas seguras",
];

const AFILIADO_PILARES = [
  {
    icon: Megaphone,
    title: "Divulgação",
    description:
      "Você escolhe produtos físicos já validados no mercado e recebe um link exclusivo para recomendar em suas redes ou canais de contato.",
  },
  {
    icon: Truck,
    title: "Zero Custo com Estoque",
    description:
      "Toda a logística, entrega, processamento de pagamento e atendimento ao cliente final ficam por conta do produtor ou da plataforma.",
  },
  {
    icon: HandCoins,
    title: "Comissão por Resultado",
    description:
      "A cada venda concluída através da sua indicação, o sistema envia uma porcentagem diretamente para a sua conta.",
  },
];

const FEATURES = [
  {
    icon: Flame,
    title: "Produtos Quentes",
    description:
      "Encontre ofertas com alta conversão e comissão atrativa nos maiores marketplaces em segundos.",
  },
  {
    icon: Send,
    title: "Disparo Automático",
    description:
      "Envie promoções formatadas com seu link de afiliado direto para seus grupos e canais no Telegram.",
  },
  {
    icon: ChartLine,
    title: "Métricas e ROI Real",
    description:
      "Acompanhe cliques, conversões, faturamento e lucro líquido em um painel claro e sem planilhas.",
  },
  {
    icon: TrendingUp,
    title: "Remarketing Inteligente",
    description:
      "Reative produtos que mais geram receita e otimize seus horários de envio automaticamente.",
  },
];

const NOVO_PADRAO = [
  {
    icon: Gem,
    title: "Produtos com Valor Agregado",
    description:
      "Escolha focada em ofertas úteis e bem estruturadas. A venda não precisa ser forçada; basta conectar o público certo ao produto certo — você apenas recomenda algo que resolve um problema real.",
  },
  {
    icon: Sprout,
    title: "Renda Extra Sustentável",
    description:
      "Não vendemos a ideia de “ficar rico dormindo”. Oferecemos o ambiente, os dados, o suporte, a automação e os produtos certos para você construir um complemento financeiro sólido, no seu ritmo.",
  },
  {
    icon: ChartLine,
    title: "Transparência e Métricas Claras",
    description:
      "Acompanhe seus cliques, conversões e comissões em tempo real, com mais previsibilidade e controle sobre o seu desempenho como afiliado.",
  },
];

const STEPS = [
  {
    step: "01",
    title: "Conecte seus marketplaces",
    description:
      "Configure suas credenciais de afiliado da Shopee, Mercado Livre, Amazon, Magalu e TikTok Shop.",
  },
  {
    step: "02",
    title: "Selecione ou colete ofertas",
    description:
      "Use a coleta geral ou a curadoria de produtos quentes para montar sua fila de divulgação.",
  },
  {
    step: "03",
    title: "Dispare e acompanhe o lucro",
    description:
      "Automatize os envios nos seus canais e monitore cada comissão e ROI em tempo real.",
  },
];

const PARTICLES = [
  { left: "10%", top: "78%", size: 6, dur: "6.4s", delay: "0s", dx: "16px", op: 0.75 },
  { left: "18%", top: "62%", size: 9, dur: "7.8s", delay: "1.1s", dx: "-14px", op: 0.6 },
  { left: "24%", top: "84%", size: 5, dur: "5.8s", delay: "0.5s", dx: "12px", op: 0.8 },
  { left: "31%", top: "30%", size: 7, dur: "7.2s", delay: "2.2s", dx: "18px", op: 0.55 },
  { left: "38%", top: "72%", size: 10, dur: "8.5s", delay: "0.8s", dx: "-18px", op: 0.65 },
  { left: "44%", top: "20%", size: 5, dur: "6.1s", delay: "1.7s", dx: "10px", op: 0.7 },
  { left: "52%", top: "82%", size: 8, dur: "7.5s", delay: "0.3s", dx: "-12px", op: 0.75 },
  { left: "58%", top: "24%", size: 6, dur: "6.9s", delay: "2.6s", dx: "15px", op: 0.6 },
  { left: "65%", top: "74%", size: 11, dur: "8.2s", delay: "1.4s", dx: "20px", op: 0.55 },
  { left: "72%", top: "36%", size: 6, dur: "6.0s", delay: "0.9s", dx: "-16px", op: 0.8 },
  { left: "79%", top: "68%", size: 8, dur: "7.7s", delay: "2.0s", dx: "14px", op: 0.65 },
  { left: "86%", top: "80%", size: 5, dur: "5.9s", delay: "1.3s", dx: "-10px", op: 0.75 },
  { left: "14%", top: "42%", size: 7, dur: "7.1s", delay: "2.9s", dx: "14px", op: 0.6 },
  { left: "88%", top: "45%", size: 7, dur: "6.7s", delay: "0.6s", dx: "-15px", op: 0.7 },
  { left: "48%", top: "50%", size: 9, dur: "8.8s", delay: "1.9s", dx: "12px", op: 0.45 },
  { left: "26%", top: "18%", size: 6, dur: "6.5s", delay: "3.1s", dx: "-12px", op: 0.65 },
];

/** Atraso escalonado para elementos com data-reveal */
const revealDelay = (ms: number) =>
  ({ "--reveal-delay": `${ms}ms` }) as React.CSSProperties;

function SectionHeader({
  eyebrow,
  title,
  subtitle,
}: {
  eyebrow: string;
  title: string;
  subtitle?: string;
}) {
  return (
    <div className="mx-auto max-w-2xl text-center" data-reveal>
      <span className="sc-eyebrow">{eyebrow}</span>
      <h2 className="mt-3 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-4xl">
        {title}
      </h2>
      {subtitle && (
        <p className="mt-4 text-base leading-relaxed text-slate-600 dark:text-gray-400 sm:text-lg">
          {subtitle}
        </p>
      )}
    </div>
  );
}

export default function LandingPage() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);

  // Revela seções ao rolar a página
  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const els = root.querySelectorAll<HTMLElement>("[data-reveal]");
    if (!("IntersectionObserver" in window)) return;

    root.classList.add("sc-reveal-ready");
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -40px 0px" },
    );
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);

  const handleScenePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const stage = stageRef.current;
    if (!stage || e.pointerType !== "mouse") return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width - 0.5;
    const y = (e.clientY - rect.top) / rect.height - 0.5;
    stage.style.setProperty("--ry", `${(x * 12).toFixed(2)}deg`);
    stage.style.setProperty("--rx", `${(-y * 10).toFixed(2)}deg`);
  };

  const handleScenePointerLeave = () => {
    const stage = stageRef.current;
    if (!stage) return;
    stage.style.setProperty("--ry", "0deg");
    stage.style.setProperty("--rx", "0deg");
  };

  return (
    <div
      id="top"
      ref={rootRef}
      className="sc-landing min-h-screen flex flex-col bg-white dark:bg-gray-950 transition-colors"
    >
      {/* Navbar */}
      <header className="sticky top-0 z-50 border-b border-blue-100/80 dark:border-gray-800/80 bg-white/80 dark:bg-gray-950/80 backdrop-blur-xl">
        <nav className="mx-auto flex w-full max-w-[1440px] items-center justify-between px-6 sm:px-10 lg:px-16 py-4">
          <a href="#top" className="flex items-center gap-2.5">
            <img
              src={scalloraLogo}
              alt="Scallora"
              className="h-9 w-auto object-contain"
            />
            <span className="font-['Outfit','Plus_Jakarta_Sans',sans-serif] text-xl font-extrabold tracking-[0.06em] text-[#0047AB] dark:text-blue-400">
              SCALLORA
            </span>
          </a>

          <div className="hidden lg:flex items-center gap-9 text-sm font-semibold text-slate-600 dark:text-gray-300">
            {NAV_LINKS.map((link) => (
              <a key={link.href} href={link.href} className="sc-navlink">
                {link.label}
              </a>
            ))}
          </div>

          <div className="hidden lg:flex items-center gap-3">
            <AnimatedThemeToggler />
            <Link
              to="/login"
              className="rounded-md border border-blue-200 dark:border-gray-700 bg-white dark:bg-gray-900 px-5 py-2.5 text-sm font-semibold text-blue-700 dark:text-gray-200 hover:bg-blue-50 dark:hover:bg-gray-800 transition-colors"
            >
              Entrar
            </Link>
            <Link
              to="/sign-up"
              className="sc-btn-primary rounded-md px-5 py-2.5 text-sm font-semibold text-white"
            >
              Criar conta
            </Link>
          </div>

          <div className="flex lg:hidden items-center gap-2">
            <AnimatedThemeToggler />
            <button
              type="button"
              className="rounded-md p-2 text-slate-600 dark:text-gray-300 hover:bg-blue-50 dark:hover:bg-gray-800"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              aria-label={mobileMenuOpen ? "Fechar menu" : "Abrir menu"}
              aria-expanded={mobileMenuOpen}
            >
              {mobileMenuOpen ? <X size={24} /> : <Menu size={24} />}
            </button>
          </div>
        </nav>

        {mobileMenuOpen && (
          <div className="lg:hidden border-t border-blue-100 dark:border-gray-800 bg-white dark:bg-gray-950 px-6 py-4 flex flex-col gap-3">
            {NAV_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={() => setMobileMenuOpen(false)}
                className="py-1.5 text-sm font-semibold text-slate-700 dark:text-gray-200"
              >
                {link.label}
              </a>
            ))}
            <div className="pt-2 flex flex-col gap-2 border-t border-blue-100 dark:border-gray-800">
              <Link
                to="/login"
                className="w-full rounded-md border border-blue-200 dark:border-gray-700 py-2.5 text-center text-sm font-semibold text-blue-700 dark:text-gray-200"
              >
                Entrar
              </Link>
              <Link
                to="/sign-up"
                className="w-full rounded-md bg-blue-600 py-2.5 text-center text-sm font-semibold text-white"
              >
                Criar conta
              </Link>
            </div>
          </div>
        )}
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-b from-blue-50/70 via-white to-white dark:from-blue-950/20 dark:via-gray-950 dark:to-gray-950 pt-12 pb-20 sm:pt-16 sm:pb-28">
        <div className="sc-blob sc-blob--1" aria-hidden="true" />
        <div className="sc-blob sc-blob--2" aria-hidden="true" />

        <div className="relative mx-auto grid w-full max-w-[1440px] grid-cols-1 items-center gap-12 px-6 sm:px-10 lg:grid-cols-12 lg:gap-12 lg:px-16">
          {/* Hero Copy */}
          <div className="lg:col-span-5 flex flex-col items-start">
            <span
              className="sc-entra inline-flex items-center gap-2 rounded-full border border-blue-200 dark:border-blue-500/30 bg-white/80 dark:bg-blue-950/60 px-4 py-1.5 text-xs font-bold text-blue-700 dark:text-blue-300 shadow-sm shadow-blue-600/5"
              style={{ animationDelay: "0ms" }}
            >
              <Sparkles className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
              Plataforma completa para afiliados
            </span>

            <h1
              className="sc-entra mt-6 text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-5xl lg:text-[3.65rem] lg:leading-[1.07]"
              style={{ animationDelay: "80ms" }}
            >
              Tudo que um afiliado precisa{" "}
              <span className="sc-gradient-text">no mesmo ambiente</span>
            </h1>

            <p
              className="sc-entra mt-6 max-w-xl text-base leading-relaxed text-slate-600 dark:text-gray-400 sm:text-lg"
              style={{ animationDelay: "160ms" }}
            >
              Coleta de produtos, divulgação automática e análise de métricas
              em um só lugar — integrado aos maiores marketplaces do Brasil.
            </p>

            <div
              className="sc-entra mt-8 flex flex-wrap items-center gap-4"
              style={{ animationDelay: "240ms" }}
            >
              <Link
                to="/sign-up"
                className="sc-btn-primary group inline-flex items-center gap-2 rounded-md px-7 py-4 text-base font-semibold text-white"
              >
                Começar agora
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
              </Link>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 rounded-md border border-blue-200 dark:border-gray-700 bg-white dark:bg-gray-900 px-7 py-4 text-base font-semibold text-blue-700 dark:text-gray-200 hover:bg-blue-50 dark:hover:bg-gray-800 transition-all"
              >
                Já tenho conta
              </Link>
            </div>

            <ul
              className="sc-entra mt-8 grid grid-cols-2 gap-x-6 gap-y-3 text-xs font-semibold text-slate-600 dark:text-gray-400 sm:flex sm:flex-wrap sm:text-sm"
              style={{ animationDelay: "320ms" }}
            >
              {HERO_BULLETS.map((item) => (
                <li key={item} className="inline-flex items-center gap-1.5">
                  <span className="grid h-5 w-5 place-items-center rounded-full bg-blue-100 dark:bg-blue-500/15">
                    <Check className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
                  </span>
                  {item}
                </li>
              ))}
            </ul>
          </div>

          {/* Hero 3D Laptop Scene + Particles */}
          <div className="lg:col-span-7">
            <div
              className="lpc-scene"
              onPointerMove={handleScenePointerMove}
              onPointerLeave={handleScenePointerLeave}
              aria-hidden="true"
            >
              {/* Tech Grid, Glow, Orbital Rings, Streaks & Particles */}
              <div className="lpc-tec">
                <div className="lpc-grade" />
                <div className="lpc-glow" />
                <div className="lpc-anel lpc-anel--1">
                  <i />
                  <i />
                </div>
                <div className="lpc-anel lpc-anel--2">
                  <i />
                </div>
                <div className="lpc-anel lpc-anel--3">
                  <i />
                  <i />
                  <i />
                </div>
                <span className="lpc-traco lpc-traco--1" />
                <span className="lpc-traco lpc-traco--2" />
                <span className="lpc-traco lpc-traco--3" />
                <span className="lpc-traco lpc-traco--4" />

                {/* Partículas animadas atrás do notebook */}
                <div className="lpc-particles">
                  {PARTICLES.map((p, idx) => (
                    <span
                      key={idx}
                      className="lpc-particle"
                      style={
                        {
                          left: p.left,
                          top: p.top,
                          width: `${p.size}px`,
                          height: `${p.size}px`,
                          "--dur": p.dur,
                          "--delay": p.delay,
                          "--dx": p.dx,
                          "--op": p.op,
                        } as React.CSSProperties
                      }
                    />
                  ))}
                </div>
              </div>

              {/* 3D Tilt Stage */}
              <div ref={stageRef} className="lpc-stage">
                <div className="lpc-float">
                  {/* Notebook / Laptop Mockup */}
                  <div className="lpc-laptop">
                    <div className="lpc-laptop-lid">
                      <div className="lpc-laptop-cam" />
                      <div className="lpc-laptop-screen">
                        <img
                          src={dashboardLightPreview}
                          alt="Painel Scallora (Modo Claro)"
                          className="block dark:hidden h-full w-full object-contain object-center"
                        />
                        <img
                          src={dashboardDarkPreview}
                          alt="Painel Scallora (Modo Escuro)"
                          className="hidden dark:block h-full w-full object-contain object-center"
                        />
                        <span className="lpc-screen-shine" />
                      </div>
                    </div>
                    <div className="lpc-laptop-base">
                      <div className="lpc-laptop-notch" />
                    </div>
                  </div>

                  {/* Floating 3D Chips */}
                  <div className="lpc-chip lpc-chip--sync">
                    <span className="lpc-pulso" />
                    <div className="lpc-chip-txt">
                      <small>Status do bot</small>
                      <b>Disparo ativo</b>
                    </div>
                  </div>

                  <div className="lpc-chip lpc-chip--pedido">
                    <span className="lpc-chip-ico">
                      <Bell className="h-4 w-4" />
                    </span>
                    <div className="lpc-chip-txt">
                      <small>Oferta enviada no canal</small>
                      <b>Shopee · 42% OFF</b>
                    </div>
                    <span className="lpc-chip-hora">Agora</span>
                  </div>

                  <div className="lpc-chip lpc-chip--pago">
                    <span className="lpc-chip-ico lpc-chip-ico--ok">
                      <Zap className="h-4 w-4" />
                    </span>
                    <div className="lpc-chip-txt">
                      <small>Comissão confirmada</small>
                      <b>+ R$ 148,90</b>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Marketplaces Strip (carrossel infinito) */}
      <section
        id="marketplaces"
        className="border-y border-blue-100 dark:border-gray-800 bg-blue-50/50 dark:bg-gray-900/50 py-10"
      >
        <p className="px-6 text-center text-xs font-bold uppercase tracking-widest text-blue-600/80 dark:text-blue-400">
          Integrado aos principais marketplaces
        </p>
        <div className="sc-marquee mt-7">
          <div className="sc-marquee-track">
            {[...MARKETPLACES, ...MARKETPLACES].map((item, idx) => (
              <div
                key={`${item.name}-${idx}`}
                className="flex shrink-0 items-center gap-3 px-8 sm:px-12"
                aria-hidden={idx >= MARKETPLACES.length}
              >
                <span
                  className={
                    item.darkBg
                      ? "inline-flex items-center justify-center rounded-lg bg-blue-600 px-2 py-1"
                      : "inline-flex items-center justify-center"
                  }
                >
                  <img
                    src={item.logo}
                    alt={item.name}
                    className="h-7 w-auto object-contain"
                  />
                </span>
                <span className="whitespace-nowrap text-sm font-bold text-slate-700 dark:text-gray-200">
                  {item.name}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* O que é ser um afiliado na prática? */}
      <section id="afiliado" className="py-24 sm:py-28 bg-white dark:bg-gray-950">
        <div className="mx-auto w-full max-w-[1440px] px-6 sm:px-10 lg:px-16">
          <SectionHeader
            eyebrow="Ser afiliado"
            title="O que é ser um afiliado na prática?"
            subtitle="Esqueça fórmulas mágicas. Ser afiliado é atuar como um vendedor digital, conectando boas soluções às pessoas certas."
          />

          <div className="relative mt-16 grid grid-cols-1 gap-7 md:grid-cols-3">
            <div className="sc-connector hidden md:block" aria-hidden="true" />
            {AFILIADO_PILARES.map((item, idx) => {
              const Icon = item.icon;
              return (
                <div key={item.title} data-reveal style={revealDelay(idx * 120)}>
                  <div className="sc-card group relative h-full overflow-hidden p-8">
                    <span className="sc-card-number">0{idx + 1}</span>
                    <div className="sc-icon-badge">
                      <Icon className="h-6 w-6" />
                    </div>
                    <h3 className="mt-6 text-xl font-bold text-slate-900 dark:text-white">
                      {item.title}
                    </h3>
                    <p className="mt-3 text-[15px] leading-relaxed text-slate-600 dark:text-gray-400">
                      {item.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section
        id="recursos"
        className="border-t border-blue-100 dark:border-gray-800 bg-blue-50/40 dark:bg-gray-900/40 py-24 sm:py-28"
      >
        <div className="mx-auto w-full max-w-[1440px] px-6 sm:px-10 lg:px-16">
          <SectionHeader
            eyebrow="Recursos"
            title="Ferramentas para cada etapa da sua operação"
            subtitle="Ferramentas pensadas para economizar seu tempo operacional e aumentar sua margem de lucro."
          />

          <div className="mt-16 grid grid-cols-1 gap-7 sm:grid-cols-2 lg:grid-cols-4">
            {FEATURES.map((feat, idx) => {
              const Icon = feat.icon;
              return (
                <div key={feat.title} data-reveal style={revealDelay(idx * 100)}>
                  <div className="sc-card group h-full p-8">
                    <div className="sc-icon-badge">
                      <Icon className="h-6 w-6" />
                    </div>
                    <h3 className="mt-5 text-lg font-bold text-slate-900 dark:text-white">
                      {feat.title}
                    </h3>
                    <p className="mt-2.5 text-sm leading-relaxed text-slate-600 dark:text-gray-400">
                      {feat.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Um novo padrão do mercado */}
      <section id="novo-padrao" className="sc-dark-band relative overflow-hidden py-24 sm:py-28">
        <div className="sc-dark-band-grid" aria-hidden="true" />
        <div className="sc-dark-band-glow" aria-hidden="true" />

        <div className="relative mx-auto grid w-full max-w-[1440px] grid-cols-1 gap-14 px-6 sm:px-10 lg:grid-cols-12 lg:gap-16 lg:px-16">
          <div className="lg:col-span-5 lg:sticky lg:top-32 lg:self-start" data-reveal>
            <span className="sc-eyebrow sc-eyebrow--light">Nosso padrão</span>
            <h2 className="mt-3 text-3xl font-extrabold tracking-tight text-white sm:text-4xl lg:text-5xl lg:leading-[1.1]">
              Um novo padrão do mercado
            </h2>
            <p className="mt-5 text-lg font-semibold leading-relaxed text-blue-200">
              O Scallora chegou para mudar o jogo: sem promessas irreais, com
              resultados consistentes.
            </p>
            <p className="mt-5 text-base leading-relaxed text-slate-300">
              O mercado de afiliados foi desgastado por ilusões de ganhos
              astronômicos da noite para o dia. O Scallora nasce na contramão
              disso. Nossa plataforma foi construída para quem busca comissões
              consistentes, trabalhando de forma transparente com produtos que
              entregam valor de verdade para quem compra.
            </p>
            <Link
              to="/sign-up"
              className="group mt-8 inline-flex items-center gap-2 rounded-md bg-white px-6 py-3.5 text-sm font-bold text-blue-700 shadow-lg shadow-blue-950/30 transition-colors hover:bg-blue-50"
            >
              Quero fazer parte
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
            </Link>
          </div>

          <div className="flex flex-col gap-5 lg:col-span-7">
            {NOVO_PADRAO.map((item, idx) => {
              const Icon = item.icon;
              return (
                <div key={item.title} data-reveal style={revealDelay(idx * 120)}>
                  <div className="sc-glass-card flex flex-col gap-5 p-7 sm:flex-row sm:p-8">
                    <div className="sc-icon-badge sc-icon-badge--glass shrink-0">
                      <Icon className="h-6 w-6" />
                    </div>
                    <div>
                      <h3 className="text-lg font-bold text-white sm:text-xl">
                        {item.title}
                      </h3>
                      <p className="mt-2.5 text-[15px] leading-relaxed text-slate-300">
                        {item.description}
                      </p>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="como-funciona" className="py-24 sm:py-28 bg-white dark:bg-gray-950">
        <div className="mx-auto w-full max-w-[1440px] px-6 sm:px-10 lg:px-16">
          <SectionHeader
            eyebrow="Como funciona"
            title="Da configuração ao primeiro disparo em 3 passos"
          />

          <div className="relative mt-16 grid grid-cols-1 gap-7 md:grid-cols-3">
            <div className="sc-connector hidden md:block" aria-hidden="true" />
            {STEPS.map((item, idx) => (
              <div key={item.step} data-reveal style={revealDelay(idx * 120)}>
                <div className="sc-card h-full p-8">
                  <span className="sc-step-badge">{item.step}</span>
                  <h3 className="mt-5 text-lg font-bold text-slate-900 dark:text-white">
                    {item.title}
                  </h3>
                  <p className="mt-2.5 text-sm leading-relaxed text-slate-600 dark:text-gray-400">
                    {item.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="pb-24 bg-white dark:bg-gray-950">
        <div className="mx-auto w-full max-w-[1440px] px-6 sm:px-10 lg:px-16">
          <div
            className="sc-cta relative overflow-hidden rounded-lg px-8 py-16 text-center sm:px-16 sm:py-20"
            data-reveal
          >
            <div className="sc-cta-grid" aria-hidden="true" />
            <div className="relative">
              <h2 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
                Pronto para automatizar sua operação?
              </h2>
              <p className="mx-auto mt-4 max-w-xl text-base text-blue-100 sm:text-lg">
                Crie sua conta gratuitamente e centralize seus disparos,
                produtos e métricas financeiras na Scallora.
              </p>
              <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
                <Link
                  to="/sign-up"
                  className="group inline-flex items-center gap-2 rounded-md bg-white px-7 py-4 text-base font-bold text-blue-700 shadow-md transition-colors hover:bg-blue-50"
                >
                  Criar conta grátis
                  <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
                </Link>
                <Link
                  to="/login"
                  className="inline-flex items-center gap-2 rounded-md border border-white/30 bg-white/10 px-7 py-4 text-base font-semibold text-white backdrop-blur transition-colors hover:bg-white/20"
                >
                  Acessar painel
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="mt-auto border-t border-blue-100 dark:border-gray-800 bg-white dark:bg-gray-950 py-9">
        <div className="mx-auto flex w-full max-w-[1440px] flex-col items-center justify-between gap-4 px-6 sm:px-10 lg:px-16 sm:flex-row">
          <div className="flex items-center gap-2.5">
            <img
              src={scalloraLogo}
              alt="Scallora"
              className="h-7 w-auto object-contain"
            />
            <span className="font-['Outfit','Plus_Jakarta_Sans',sans-serif] text-sm font-extrabold tracking-[0.06em] text-[#0047AB] dark:text-blue-400">
              SCALLORA
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-gray-400">
            © {new Date().getFullYear()} Scallora. Todos os direitos reservados.
          </p>
        </div>
      </footer>
    </div>
  );
}
