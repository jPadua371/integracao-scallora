import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { animate, motion, useReducedMotion } from "framer-motion";
import {
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  Gauge,
  Target,
  Thermometer,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import type { BackendThermometer } from "../../services/metricsApi";

interface FinancialThermometerProps {
  backendThermometer?: BackendThermometer | null;
  isDark?: boolean;
  setIsDark?: (value: boolean) => void;
}

type Tone = "red" | "yellow" | "green";

const EASE = [0.22, 1, 0.36, 1] as const;
const GOAL_SETTINGS_URL = "/settings?tab=preferences";

const TONE: Record<
  Tone,
  { label: string; pill: string; fill: string; dot: string; icon: typeof TrendingUp }
> = {
  red: {
    label: "Abaixo do investido",
    pill: "bg-red-50 text-red-700 ring-red-600/15 dark:bg-red-500/10 dark:text-red-300 dark:ring-red-400/20",
    fill: "from-red-500 to-red-400",
    dot: "bg-red-500",
    icon: TrendingDown,
  },
  yellow: {
    label: "No positivo",
    pill: "bg-amber-50 text-amber-700 ring-amber-600/15 dark:bg-amber-500/10 dark:text-amber-300 dark:ring-amber-400/20",
    fill: "from-amber-500 to-amber-400",
    dot: "bg-amber-500",
    icon: TrendingUp,
  },
  green: {
    label: "Meta batida",
    pill: "bg-emerald-50 text-emerald-700 ring-emerald-600/15 dark:bg-emerald-500/10 dark:text-emerald-300 dark:ring-emerald-400/20",
    fill: "from-emerald-500 to-emerald-400",
    dot: "bg-emerald-500",
    icon: CheckCircle2,
  },
};

const brl = (value: number, compact = false) =>
  value.toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
    ...(compact && Math.abs(value) >= 10_000
      ? { notation: "compact", maximumFractionDigits: 1 }
      : { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
  });

const pct = (value: number) =>
  `${value.toLocaleString("pt-BR", { maximumFractionDigits: value >= 100 || value <= -100 ? 0 : 1 })}%`;

const num = (value: unknown) => {
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : 0;
};

/** Valor em reais que conta do zero até o alvo (respeita "reduzir movimento"). */
function AnimatedCurrency({ value, className }: { value: number; className?: string }) {
  const reduce = useReducedMotion();
  const [display, setDisplay] = useState(reduce ? value : 0);

  useEffect(() => {
    if (reduce) {
      setDisplay(value);
      return;
    }
    const controls = animate(0, value, { duration: 0.9, ease: EASE, onUpdate: setDisplay });
    return () => controls.stop();
  }, [value, reduce]);

  return <span className={`tabular-nums ${className ?? ""}`}>{brl(display)}</span>;
}

/* =========================================================
   Régua do termômetro: retorno subindo contra investimento e meta
========================================================= */
function ThermometerScale({
  returned,
  cost,
  goal,
  tone,
}: {
  returned: number;
  cost: number;
  goal: number | null;
  tone: Tone;
}) {
  const reduce = useReducedMotion();
  // Folga de 15% para o fim da régua não colar no maior valor.
  const max = Math.max(returned, cost, goal ?? 0, 1) * 1.15;
  const at = (v: number) => Math.max(0, Math.min(100, (v / max) * 100));

  const costAt = at(cost);
  const goalAt = goal ? at(goal) : null;
  const returnedAt = at(returned);

  return (
    <div className="relative pt-7 pb-10">
      {/* Meta: rótulo acima da régua */}
      {goalAt !== null && (
        <Marker at={goalAt} position="top" label="Meta" value={brl(goal!, true)} />
      )}

      <div
        className="relative h-3 w-full overflow-hidden rounded-full bg-gray-100 dark:bg-gray-800"
        role="meter"
        aria-label="Retorno do mês em relação ao investimento e à meta"
        aria-valuemin={0}
        aria-valuemax={Math.round(max)}
        aria-valuenow={Math.round(returned)}
        aria-valuetext={`Retorno de ${brl(returned)}; investimento de ${brl(cost)}${goal ? `; meta de ${brl(goal)}` : ""}`}
      >
        {/* Zonas: abaixo do investido / entre investido e meta / acima da meta */}
        <div className="absolute inset-y-0 left-0 bg-red-500/10" style={{ width: `${costAt}%` }} />
        <div
          className="absolute inset-y-0 bg-amber-500/10"
          style={{ left: `${costAt}%`, width: `${(goalAt ?? 100) - costAt}%` }}
        />
        {goalAt !== null && (
          <div className="absolute inset-y-0 right-0 bg-emerald-500/10" style={{ left: `${goalAt}%` }} />
        )}

        <motion.div
          className={`absolute inset-y-0 left-0 rounded-full bg-gradient-to-r ${TONE[tone].fill}`}
          initial={{ width: reduce ? `${returnedAt}%` : 0 }}
          animate={{ width: `${returnedAt}%` }}
          transition={{ duration: reduce ? 0 : 0.9, ease: EASE }}
        />
      </div>

      {/* Investimento: rótulo abaixo da régua */}
      <Marker at={costAt} position="bottom" label="Investimento" value={brl(cost, true)} />
    </div>
  );
}

function Marker({
  at,
  position,
  label,
  value,
}: {
  at: number;
  position: "top" | "bottom";
  label: string;
  value: string;
}) {
  // Rótulo alinhado pela borda quando o marcador está perto das pontas.
  const align = at < 15 ? "left-0" : at > 85 ? "right-0" : "left-1/2 -translate-x-1/2";
  return (
    <div
      className={`pointer-events-none absolute ${position === "top" ? "top-0" : "bottom-0"}`}
      style={{ left: `${at}%` }}
      aria-hidden="true"
    >
      <span
        className={`absolute ${position === "top" ? "top-[22px] h-[22px]" : "bottom-[30px] h-[22px]"} -translate-x-1/2 w-0.5 rounded-full bg-gray-900/70 dark:bg-gray-100/70`}
      />
      <span
        className={`absolute ${align} ${position === "top" ? "top-0" : "bottom-0"} whitespace-nowrap text-[11px] leading-4`}
      >
        <span className="text-gray-500 dark:text-gray-400">{label} </span>
        <span className="font-medium text-gray-900 dark:text-gray-100 tabular-nums">{value}</span>
      </span>
    </div>
  );
}

/* =========================================================
   Próximo passo, em reais, conforme a faixa atual
========================================================= */
function nextStep(tone: Tone, returned: number, cost: number, goal: number | null) {
  if (tone === "red") {
    return {
      title: `Faltam ${brl(cost - returned)} para cobrir o investimento`,
      text: "Priorize os produtos com maior comissão por venda até o retorno passar das despesas do mês.",
    };
  }
  if (tone === "green" && goal) {
    return {
      title: `Meta superada em ${brl(returned - goal)}`,
      text: "Bom momento para subir a meta ou reforçar a divulgação dos produtos que mais converteram.",
    };
  }
  if (goal) {
    return {
      title: `Faltam ${brl(goal - returned)} para a meta`,
      text: `Você já cumpriu ${pct((returned / goal) * 100)} da meta mensal de retorno.`,
    };
  }
  return {
    title: "Operação no positivo",
    text: "Defina uma meta mensal de retorno para acompanhar quanto falta para chegar lá.",
    cta: true,
  };
}

/* =========================================================
   Componente principal
========================================================= */
export default function FinancialThermometer({ backendThermometer }: FinancialThermometerProps) {
  const data = backendThermometer ?? null;
  const available = data?.status === "available";

  const returned = num(data?.returned);
  const cost = num(data?.cost);
  const profit = data?.profit !== undefined ? num(data.profit) : returned - cost;
  const goal = data?.goal_configured && data.goal ? num(data.goal) : null;
  const tone: Tone = data?.tone ?? "yellow";
  const roi = cost > 0 ? (profit / cost) * 100 : null;
  const goalProgress = goal ? (returned / goal) * 100 : null;

  // Notificações de zona vermelha e meta atingida (uma vez por sessão).
  useEffect(() => {
    if (!available || !data) return;
    const notify = (key: string, title: string, description: string) => {
      if (sessionStorage.getItem(key)) return;
      sessionStorage.setItem(key, "1");
      window.dispatchEvent(
        new CustomEvent("scallora:direct-notification", {
          detail: { id: `${key}-${Date.now()}`, title, description },
        }),
      );
    };
    if (data.tone === "red") {
      notify(
        "scallora_notif_red",
        "Alerta: Termômetro Financeiro no Vermelho",
        "O retorno do mês está abaixo do que foi investido. Revise seus investimentos e links de divulgação.",
      );
    }
    if (data.goal_configured && num(data.goal_percent) >= 100 && returned >= num(data.goal)) {
      notify(
        "scallora_notif_goal",
        "Meta Mensal Atingida!",
        "Parabéns! Você atingiu 100% da sua meta mensal de retorno cadastrada.",
      );
    }
  }, [available, data, returned]);

  const ToneIcon = TONE[tone].icon;
  const step = available ? nextStep(tone, returned, cost, goal) : null;

  return (
    <section
      aria-labelledby="thermometer-title"
      className="h-full flex flex-col rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-sm p-5 sm:p-6"
    >
      {/* Cabeçalho */}
      <header className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
        <div className="flex min-w-0 items-center gap-3">
          <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-600 dark:bg-blue-500/10 dark:text-blue-400">
            <Thermometer className="h-4 w-4" />
          </span>
          <div className="min-w-0">
            <h3 id="thermometer-title" className="text-sm font-semibold text-gray-900 dark:text-gray-100">
              Termômetro financeiro
            </h3>
            <p className="text-xs text-gray-500 dark:text-gray-400">Retorno × investimento no mês</p>
          </div>
        </div>
        {available && (
          <span
            className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium ring-1 ring-inset ${TONE[tone].pill}`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${TONE[tone].dot}`} />
            {TONE[tone].label}
          </span>
        )}
      </header>

      {available ? (
        <>
          {/* Resultado */}
          <div className="mt-6">
            <p className="text-xs font-medium text-gray-500 dark:text-gray-400">Resultado do mês</p>
            <div className="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <AnimatedCurrency
                value={profit}
                className={`text-3xl font-semibold tracking-tight ${
                  profit < 0 ? "text-red-600 dark:text-red-400" : "text-gray-900 dark:text-gray-50"
                }`}
              />
              {roi !== null && (
                <span
                  className={`inline-flex items-center gap-0.5 text-xs font-medium tabular-nums ${
                    roi >= 0 ? "text-emerald-600 dark:text-emerald-400" : "text-red-600 dark:text-red-400"
                  }`}
                  title="Retorno sobre o investimento: resultado ÷ investimento"
                >
                  {roi >= 0 ? <ArrowUpRight className="h-3.5 w-3.5" /> : <ArrowDownRight className="h-3.5 w-3.5" />}
                  ROI {pct(roi)}
                </span>
              )}
            </div>
          </div>

          <div className="mt-4 mb-2">
            <ThermometerScale returned={returned} cost={cost} goal={goal} tone={tone} />
          </div>

          {/* Números que compõem o resultado */}
          <dl className="grid grid-cols-3 divide-x divide-gray-100 dark:divide-gray-800 rounded-lg border border-gray-100 dark:border-gray-800">
            <div className="px-3 py-2.5">
              <dt className="flex items-center gap-1.5 text-[11px] text-gray-500 dark:text-gray-400">
                <span className={`h-1.5 w-1.5 rounded-full ${TONE[tone].dot}`} /> Retorno
              </dt>
              <dd className="mt-0.5 truncate text-sm font-semibold text-gray-900 dark:text-gray-100 tabular-nums">
                {brl(returned, true)}
              </dd>
            </div>
            <div className="px-3 py-2.5">
              <dt className="text-[11px] text-gray-500 dark:text-gray-400">Investimento</dt>
              <dd className="mt-0.5 truncate text-sm font-semibold text-gray-900 dark:text-gray-100 tabular-nums">
                {brl(cost, true)}
              </dd>
            </div>
            <div className="px-3 py-2.5">
              <dt className="text-[11px] text-gray-500 dark:text-gray-400">Meta</dt>
              <dd className="mt-0.5 truncate text-sm font-semibold text-gray-900 dark:text-gray-100 tabular-nums">
                {goalProgress !== null ? (
                  pct(Math.min(goalProgress, 999))
                ) : (
                  <Link
                    to={GOAL_SETTINGS_URL}
                    className="text-xs font-medium text-blue-600 hover:underline dark:text-blue-400"
                  >
                    Definir
                  </Link>
                )}
              </dd>
            </div>
          </dl>

          {/* Próximo passo */}
          {step && (
            <div className="mt-auto pt-5">
              <div className="flex items-start gap-3 rounded-lg bg-gray-50 p-3.5 dark:bg-gray-800/50">
                <span className="mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-white text-gray-700 ring-1 ring-gray-200 dark:bg-gray-900 dark:text-gray-200 dark:ring-gray-700">
                  {goal && tone !== "red" ? <Target className="h-3.5 w-3.5" /> : <ToneIcon className="h-3.5 w-3.5" />}
                </span>
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-gray-900 dark:text-gray-100">{step.title}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-gray-600 dark:text-gray-400">
                    {step.text}{" "}
                    {"cta" in step && step.cta && (
                      <Link to={GOAL_SETTINGS_URL} className="font-medium text-blue-600 hover:underline dark:text-blue-400">
                        Definir meta
                      </Link>
                    )}
                  </p>
                </div>
              </div>
            </div>
          )}
        </>
      ) : (
        /* Sem dados suficientes: explica o que falta, sem números inventados */
        <div className="flex flex-1 flex-col items-center justify-center py-8 text-center">
          <span className="inline-flex h-12 w-12 items-center justify-center rounded-full bg-gray-100 text-gray-400 dark:bg-gray-800 dark:text-gray-500">
            <Gauge className="h-6 w-6" />
          </span>
          <p className="mt-4 text-sm font-semibold text-gray-900 dark:text-gray-100">
            {data?.status === "insufficient_data" ? "Dados insuficientes no período" : "Sem movimentação no período"}
          </p>
          <p className="mt-1 max-w-[280px] text-xs leading-relaxed text-gray-500 dark:text-gray-400">
            {data?.reason ||
              "O termômetro compara as comissões aprovadas do mês com as despesas registradas."}
          </p>
          <Link
            to={GOAL_SETTINGS_URL}
            className="mt-4 inline-flex h-8 items-center gap-1.5 rounded-md border border-gray-200 px-3 text-xs font-medium text-gray-700 transition-colors hover:bg-gray-50 dark:border-gray-700 dark:text-gray-300 dark:hover:bg-gray-800"
          >
            <Target className="h-3.5 w-3.5" /> Configurar meta mensal
          </Link>
        </div>
      )}

      <p className="mt-4 text-[10px] leading-relaxed text-gray-400 dark:text-gray-500">
        Retorno = comissões aprovadas · Investimento = despesas registradas no mesmo período
      </p>
    </section>
  );
}
