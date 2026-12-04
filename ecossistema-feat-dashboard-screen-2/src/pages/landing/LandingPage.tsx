import React, { useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BarChart3,
  Bell,
  Check,
  Flame,
  Menu,
  Send,
  Sparkles,
  TrendingUp,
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

const MARKETPLACES = [
  { name: "Shopee", logo: shopeeLogo, darkBg: false },
  { name: "Mercado Livre", logo: mlLogo, darkBg: false },
  { name: "Amazon", logo: amazonLogo, darkBg: false },
  { name: "Magalu", logo: magaluLogo, darkBg: true },
  { name: "TikTok Shop", logo: tiktokLogo, darkBg: false },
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
    icon: BarChart3,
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

export default function LandingPage() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const stageRef = useRef<HTMLDivElement>(null);

  const handleScenePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const stage = stageRef.current;
    if (!stage) return;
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
      className="sc-landing min-h-screen flex flex-col bg-white dark:bg-gray-950 transition-colors"
    >
      {/* Navbar */}
      <header className="sticky top-0 z-50 border-b border-blue-100 dark:border-gray-800 bg-white/90 dark:bg-gray-950/90 backdrop-blur-md">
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

          <div className="hidden md:flex items-center gap-10 text-sm font-semibold text-slate-600 dark:text-gray-300">
            <a
              href="#recursos"
              className="hover:text-blue-600 dark:hover:text-blue-400 transition-colors"
            >
              Recursos
            </a>
            <a
              href="#marketplaces"
              className="hover:text-blue-600 dark:hover:text-blue-400 transition-colors"
            >
              Marketplaces
            </a>
            <a
              href="#como-funciona"
              className="hover:text-blue-600 dark:hover:text-blue-400 transition-colors"
            >
              Como funciona
            </a>
          </div>

          <div className="hidden md:flex items-center gap-3">
            <AnimatedThemeToggler />
            <Link
              to="/login"
              className="rounded-xl border border-blue-200 dark:border-gray-700 bg-white dark:bg-gray-900 px-5 py-2.5 text-sm font-semibold text-blue-700 dark:text-gray-200 hover:bg-blue-50 dark:hover:bg-gray-800 transition-colors"
            >
              Entrar
            </Link>
            <Link
              to="/sign-up"
              className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm shadow-blue-600/25 hover:bg-blue-700 transition-colors"
            >
              Criar conta
            </Link>
          </div>

          <div className="flex md:hidden items-center gap-2">
            <AnimatedThemeToggler />
            <button
              type="button"
              className="rounded-lg p-2 text-slate-600 dark:text-gray-300 hover:bg-blue-50 dark:hover:bg-gray-800"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              aria-label="Abrir menu"
            >
              {mobileMenuOpen ? <X size={24} /> : <Menu size={24} />}
            </button>
          </div>
        </nav>

        {mobileMenuOpen && (
          <div className="md:hidden border-t border-blue-100 dark:border-gray-800 bg-white dark:bg-gray-950 px-6 py-4 flex flex-col gap-3">
            <a
              href="#recursos"
              onClick={() => setMobileMenuOpen(false)}
              className="py-1.5 text-sm font-semibold text-slate-700 dark:text-gray-200"
            >
              Recursos
            </a>
            <a
              href="#marketplaces"
              onClick={() => setMobileMenuOpen(false)}
              className="py-1.5 text-sm font-semibold text-slate-700 dark:text-gray-200"
            >
              Marketplaces
            </a>
            <a
              href="#como-funciona"
              onClick={() => setMobileMenuOpen(false)}
              className="py-1.5 text-sm font-semibold text-slate-700 dark:text-gray-200"
            >
              Como funciona
            </a>
            <div className="pt-2 flex flex-col gap-2 border-t border-blue-100 dark:border-gray-800">
              <Link
                to="/login"
                className="w-full rounded-xl border border-blue-200 dark:border-gray-700 py-2.5 text-center text-sm font-semibold text-blue-700 dark:text-gray-200"
              >
                Entrar
              </Link>
              <Link
                to="/sign-up"
                className="w-full rounded-xl bg-blue-600 py-2.5 text-center text-sm font-semibold text-white"
              >
                Criar conta
              </Link>
            </div>
          </div>
        )}
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-b from-blue-50/70 via-white to-white dark:from-blue-950/20 dark:via-gray-950 dark:to-gray-950 pt-12 pb-20 sm:pt-16 sm:pb-28">
        <div className="mx-auto grid w-full max-w-[1440px] grid-cols-1 items-center gap-12 px-6 sm:px-10 lg:grid-cols-12 lg:gap-12 lg:px-16">
          {/* Hero Copy */}
          <div className="lg:col-span-5 flex flex-col items-start">
            <span
              className="sc-entra inline-flex items-center gap-2 rounded-full border border-blue-200 dark:border-blue-500/30 bg-blue-50 dark:bg-blue-950/60 px-4 py-1.5 text-xs font-bold text-blue-700 dark:text-blue-300"
              style={{ animationDelay: "0ms" }}
            >
              <Sparkles className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
              Plataforma completa para afiliados
            </span>

            <h1
              className="sc-entra mt-6 text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-5xl lg:text-[3.65rem] lg:leading-[1.07]"
              style={{ animationDelay: "80ms" }}
            >
              Sua operação roda no automático.{" "}
              <span className="text-blue-600 dark:text-blue-400">
                Você só escala.
              </span>
            </h1>

            <p
              className="sc-entra mt-6 max-w-xl text-base leading-relaxed text-slate-600 dark:text-gray-400 sm:text-lg"
              style={{ animationDelay: "160ms" }}
            >
              Coleta de ofertas quentes, disparos automáticos no Telegram e
              métricas financeiras em um só lugar — integrado aos maiores
              marketplaces do Brasil.
            </p>

            <div
              className="sc-entra mt-8 flex flex-wrap items-center gap-4"
              style={{ animationDelay: "240ms" }}
            >
              <Link
                to="/sign-up"
                className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-7 py-4 text-base font-semibold text-white shadow-lg shadow-blue-600/25 hover:bg-blue-700 transition-all"
              >
                Começar agora
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 rounded-xl border border-blue-200 dark:border-gray-700 bg-white dark:bg-gray-900 px-7 py-4 text-base font-semibold text-blue-700 dark:text-gray-200 hover:bg-blue-50 dark:hover:bg-gray-800 transition-all"
              >
                Já tenho conta
              </Link>
            </div>

            <ul
              className="sc-entra mt-8 flex flex-wrap items-center gap-x-6 gap-y-2.5 text-xs font-semibold text-slate-600 dark:text-gray-400 sm:text-sm"
              style={{ animationDelay: "320ms" }}
            >
              <li className="inline-flex items-center gap-1.5">
                <Check className="h-4 w-4 text-blue-600 dark:text-blue-400" />
                Setup em minutos
              </li>
              <li className="inline-flex items-center gap-1.5">
                <Check className="h-4 w-4 text-blue-600 dark:text-blue-400" />
                Multi-marketplaces
              </li>
              <li className="inline-flex items-center gap-1.5">
                <Check className="h-4 w-4 text-blue-600 dark:text-blue-400" />
                Métricas em tempo real
              </li>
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

      {/* Marketplaces Strip */}
      <section
        id="marketplaces"
        className="border-y border-blue-100 dark:border-gray-800 bg-blue-50/50 dark:bg-gray-900/50 py-12"
      >
        <div className="mx-auto w-full max-w-[1440px] px-6 sm:px-10 lg:px-16">
          <p className="text-center text-xs font-bold uppercase tracking-widest text-blue-600/80 dark:text-blue-400">
            Integrado aos principais marketplaces
          </p>
          <div className="mt-7 flex flex-wrap items-center justify-center gap-10 sm:gap-16">
            {MARKETPLACES.map((item) => (
              <div
                key={item.name}
                className="flex items-center gap-3 opacity-90 hover:opacity-100 transition-opacity"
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
                <span className="text-sm font-bold text-slate-700 dark:text-gray-200">
                  {item.name}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section
        id="recursos"
        className="py-24 sm:py-28 bg-white dark:bg-gray-950"
      >
        <div className="mx-auto w-full max-w-[1440px] px-6 sm:px-10 lg:px-16">
          <div className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-widest text-blue-600 dark:text-blue-400">
              Recursos
            </span>
            <h2 className="mt-2.5 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-4xl">
              Tudo o que você precisa para vender mais como afiliado
            </h2>
            <p className="mt-4 text-base text-slate-600 dark:text-gray-400 sm:text-lg">
              Ferramentas pensadas para economizar seu tempo operacional e
              aumentar sua margem de lucro.
            </p>
          </div>

          <div className="mt-16 grid grid-cols-1 gap-7 sm:grid-cols-2 lg:grid-cols-4">
            {FEATURES.map((feat) => {
              const Icon = feat.icon;
              return (
                <div
                  key={feat.title}
                  className="group rounded-2xl border border-blue-100 dark:border-gray-800 bg-white dark:bg-gray-900 p-8 transition-all hover:-translate-y-1 hover:border-blue-300 dark:hover:border-blue-500/40 hover:shadow-xl hover:shadow-blue-600/10"
                >
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 dark:bg-blue-950/70 text-blue-600 dark:text-blue-400 group-hover:bg-blue-600 group-hover:text-white transition-colors">
                    <Icon className="h-6 w-6" />
                  </div>
                  <h3 className="mt-5 text-lg font-bold text-slate-900 dark:text-white">
                    {feat.title}
                  </h3>
                  <p className="mt-2.5 text-sm leading-relaxed text-slate-600 dark:text-gray-400">
                    {feat.description}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section
        id="como-funciona"
        className="border-t border-blue-100 dark:border-gray-800 bg-blue-50/40 dark:bg-gray-900/40 py-24 sm:py-28"
      >
        <div className="mx-auto w-full max-w-[1440px] px-6 sm:px-10 lg:px-16">
          <div className="mx-auto max-w-2xl text-center">
            <span className="text-xs font-bold uppercase tracking-widest text-blue-600 dark:text-blue-400">
              Como funciona
            </span>
            <h2 className="mt-2.5 text-3xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-4xl">
              Da configuração ao primeiro disparo em 3 passos
            </h2>
          </div>

          <div className="mt-16 grid grid-cols-1 gap-7 md:grid-cols-3">
            {STEPS.map((item) => (
              <div
                key={item.step}
                className="rounded-2xl border border-blue-100 dark:border-gray-800 bg-white dark:bg-gray-900 p-8 shadow-sm shadow-blue-950/5"
              >
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 text-xs font-extrabold text-white">
                  {item.step}
                </span>
                <h3 className="mt-5 text-lg font-bold text-slate-900 dark:text-white">
                  {item.title}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-slate-600 dark:text-gray-400">
                  {item.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="py-24 bg-white dark:bg-gray-950">
        <div className="mx-auto w-full max-w-[1440px] px-6 sm:px-10 lg:px-16">
          <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-blue-600 to-blue-700 dark:from-blue-700 dark:to-blue-900 px-8 py-16 text-center shadow-xl shadow-blue-600/20 sm:px-16">
            <h2 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
              Pronto para automatizar sua operação?
            </h2>
            <p className="mx-auto mt-4 max-w-xl text-base text-blue-100 sm:text-lg">
              Crie sua conta gratuitamente e centralize seus disparos, produtos
              e métricas financeiras na Scallora.
            </p>
            <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
              <Link
                to="/sign-up"
                className="inline-flex items-center gap-2 rounded-xl bg-white px-7 py-4 text-base font-bold text-blue-700 shadow-md hover:bg-blue-50 transition-colors"
              >
                Criar conta grátis
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 rounded-xl border border-blue-400/60 bg-blue-500/30 px-7 py-4 text-base font-semibold text-white hover:bg-blue-500/50 transition-colors"
              >
                Acessar painel
              </Link>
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
