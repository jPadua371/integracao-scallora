import { useEffect, useMemo, useState } from "react";
import {
  motion,
  animate,
  useMotionValue,
  useTransform,
  useReducedMotion,
} from "framer-motion";
import {
  Thermometer,
  Flame,
  CheckCircle2,
  AlertTriangle,
  Info,
  MousePointerClick,
  Percent,
  CalendarCheck2,
  Lightbulb,
  Bell,
} from "lucide-react";
import type { BackendThermometer } from "../../services/metricsApi";

export type HealthLevel = "critical" | "warning" | "healthy" | "excellent";

export interface FinancialFactorInput {
  id: "clicks" | "conversion" | "consistency";
  label: string;
  value: number;
  delta?: string | null;
  hint: string;
}

interface FinancialThermometerProps {
  score?: number;
  factors?: FinancialFactorInput[];
  backendThermometer?: BackendThermometer | null;
  isDark?: boolean;
  setIsDark?: (value: boolean) => void;
}

const DEFAULT_FACTORS: FinancialFactorInput[] = [
  {
    id: "clicks",
    label: "Cliques nos Links",
    value: 82,
    delta: "+14%",
    hint: "Volume de acessos gerados pelas suas divulgações.",
  },
  {
    id: "conversion",
    label: "Taxa de Conversão",
    value: 64,
    delta: "+6%",
    hint: "Percentual de cliques que resultaram em vendas confirmadas.",
  },
  {
    id: "consistency",
    label: "Consistência",
    value: 78,
    delta: "+9%",
    hint: "Regularidade na publicação de novos links de afiliado.",
  },
];

const FACTOR_ICONS: Record<FinancialFactorInput["id"], typeof MousePointerClick> = {
  clicks: MousePointerClick,
  conversion: Percent,
  consistency: CalendarCheck2,
};

const LEVEL_CONFIG: Record<
  HealthLevel,
  {
    label: string;
    badgeBg: string;
    badgeText: string;
    badgeBorder: string;
    summary: string;
    icon: typeof Flame;
  }
> = {
  critical: {
    label: "Crítico",
    badgeBg: "bg-red-500/8 dark:bg-red-500/12",
    badgeText: "text-red-700 dark:text-red-400",
    badgeBorder: "border-red-500/20",
    summary: "Volume de cliques e conversões abaixo do esperado para o período.",
    icon: AlertTriangle,
  },
  warning: {
    label: "Atenção",
    badgeBg: "bg-amber-500/8 dark:bg-amber-500/12",
    badgeText: "text-amber-700 dark:text-amber-400",
    badgeBorder: "border-amber-500/20",
    summary: "Há fluxo de tráfego, mas a conversão em vendas ainda apresenta margem de ajuste.",
    icon: AlertTriangle,
  },
  healthy: {
    label: "Saudável",
    badgeBg: "bg-emerald-500/8 dark:bg-emerald-500/12",
    badgeText: "text-emerald-700 dark:text-emerald-400",
    badgeBorder: "border-emerald-500/20",
    summary: "Operação equilibrada, com ritmo constante de tráfego e comissões recorrentes.",
    icon: CheckCircle2,
  },
  excellent: {
    label: "Excelente",
    badgeBg: "bg-emerald-500/8 dark:bg-emerald-500/12",
    badgeText: "text-emerald-700 dark:text-emerald-400",
    badgeBorder: "border-emerald-500/20",
    summary: "Desempenho elevado em tráfego, consistência e conversão de ofertas.",
    icon: Flame,
  },
};

function computeHealthLevel(score: number): HealthLevel {
  if (score >= 85) return "excellent";
  if (score >= 70) return "healthy";
  if (score >= 40) return "warning";
  return "critical";
}

function generateOperationalInsight(factors: FinancialFactorInput[]): string {
  const clicks = factors.find((f) => f.id === "clicks")?.value ?? 0;
  const conversion = factors.find((f) => f.id === "conversion")?.value ?? 0;
  const consistency = factors.find((f) => f.id === "consistency")?.value ?? 0;

  if (clicks >= 70 && conversion < 55) {
    return "O volume de cliques está alto, mas a conversão indica atrito na oferta. Revise os produtos divulgados e a aderência das páginas de destino.";
  }

  if (conversion < 55) {
    return "A taxa de conversão é o principal ponto de alavancagem agora. Avalie a competitividade de preço e a qualidade das páginas de destino.";
  }

  if (consistency < 60) {
    return "A oscilação na frequência de divulgação reduz o alcance orgânico. Estabeleça uma cadência regular de novos links para estabilizar o retorno.";
  }

  if (clicks < 55) {
    return "A conversão está saudável, mas o volume de tráfego limita o faturamento. Amplie a distribuição dos links nos canais de maior resposta.";
  }

  if (clicks >= 75 && conversion >= 75 && consistency >= 75) {
    return "Tráfego, conversão e cadência operam em equilíbrio. Escale os produtos de maior margem mantendo a frequência atual.";
  }

  return "Bom ritmo de cliques e consistência. Priorizar ofertas com comissão acima de 20% pode elevar a eficiência do retorno sem aumentar o esforço.";
}

const AnimatedNumber = ({
  target,
  duration = 0.95,
}: {
  target: number;
  duration?: number;
}) => {
  const prefersReducedMotion = useReducedMotion();
  const count = useMotionValue(prefersReducedMotion ? target : 0);
  const [display, setDisplay] = useState(prefersReducedMotion ? Math.round(target) : 0);

  useEffect(() => {
    if (prefersReducedMotion) {
      count.set(target);
      setDisplay(Math.round(target));
      return;
    }

    const controls = animate(count, target, {
      duration,
      ease: [0.22, 1, 0.36, 1],
      onUpdate: (latest) => setDisplay(Math.round(latest)),
    });
    return () => controls.stop();
  }, [target, duration, count, prefersReducedMotion]);

  return <span className="tabular-nums">{display}</span>;
};

const GaugeArc = ({
  score,
  level,
}: {
  score: number;
  level: HealthLevel;
}) => {
  const prefersReducedMotion = useReducedMotion();
  const clampedScore = Math.max(0, Math.min(100, score));

  const cx = 120;
  const cy = 130;
  const radius = 94;
  const stroke = 16;

  const polarToCartesian = (pct: number, r = radius) => {
    const angleRad = Math.PI * (1 - pct / 100);
    return {
      x: cx + r * Math.cos(angleRad),
      y: cy - r * Math.sin(angleRad),
    };
  };

  const describeSegment = (startPct: number, endPct: number) => {
    const start = polarToCartesian(startPct);
    const end = polarToCartesian(endPct);
    return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${radius} ${radius} 0 0 1 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
  };

  const gapPct = 0.83;
  const zones = [
    {
      id: "red" as const,
      start: 0,
      end: 40 - gapPct / 2,
      color: "#ef4444",
      active: clampedScore < 40,
    },
    {
      id: "yellow" as const,
      start: 40 + gapPct / 2,
      end: 70 - gapPct / 2,
      color: "#f59e0b",
      active: clampedScore >= 40 && clampedScore < 70,
    },
    {
      id: "green" as const,
      start: 70 + gapPct / 2,
      end: 100,
      color: "#10b981",
      active: clampedScore >= 70,
    },
  ];

  const boundaryMarkers = [
    { value: 0, pct: 0, anchor: "end" as const, dx: -4, dy: 3 },
    { value: 40, pct: 40, anchor: "end" as const, dx: -2, dy: -2 },
    { value: 70, pct: 70, anchor: "start" as const, dx: 2, dy: -2 },
    { value: 100, pct: 100, anchor: "start" as const, dx: 4, dy: 3 },
  ];

  const targetAngle = -90 + clampedScore * 1.8;
  const needleAngle = useMotionValue(prefersReducedMotion ? targetAngle : -90);

  useEffect(() => {
    if (prefersReducedMotion) {
      needleAngle.set(targetAngle);
      return;
    }

    const controls = animate(needleAngle, targetAngle, {
      duration: 0.95,
      ease: [0.22, 1, 0.36, 1],
    });
    return () => controls.stop();
  }, [targetAngle, needleAngle, prefersReducedMotion]);

  const needlePoints = useTransform(needleAngle, (deg) => {
    const rad = ((deg - 90) * Math.PI) / 180;
    const cos = Math.cos(rad);
    const sin = Math.sin(rad);
    const perpX = -sin;
    const perpY = cos;

    const tipLength = radius - stroke / 2 - 2;
    const tailLength = 10;
    const halfBaseWidth = 4;

    const tipX = cx + tipLength * cos;
    const tipY = cy + tipLength * sin;

    const leftX = cx + halfBaseWidth * perpX;
    const leftY = cy + halfBaseWidth * perpY;

    const tailX = cx - tailLength * cos;
    const tailY = cy - tailLength * sin;

    const rightX = cx - halfBaseWidth * perpX;
    const rightY = cy - halfBaseWidth * perpY;

    return `${tipX.toFixed(2)},${tipY.toFixed(2)} ${leftX.toFixed(2)},${leftY.toFixed(2)} ${tailX.toFixed(2)},${tailY.toFixed(2)} ${rightX.toFixed(2)},${rightY.toFixed(2)}`;
  });

  const levelLabel = LEVEL_CONFIG[level].label;

  return (
    <div
      role="meter"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={clampedScore}
      aria-label="Score geral da operação"
      className="relative w-full max-w-[260px] mx-auto select-none flex flex-col items-center"
    >
      <span className="sr-only">
        {clampedScore} de 100, nível {levelLabel}
      </span>

      <svg
        viewBox="0 0 240 145"
        width="100%"
        className="block overflow-visible"
        aria-hidden="true"
      >
        {/* 1. Arco dividido em 3 faixas de cor com pontas retas */}
        {zones.map((zone) => (
          <path
            key={zone.id}
            d={describeSegment(zone.start, zone.end)}
            fill="none"
            stroke={zone.color}
            strokeWidth={stroke}
            strokeLinecap="butt"
            style={{
              opacity: zone.active ? 1 : 0.3,
              transition: "opacity 300ms ease",
            }}
          />
        ))}

        {/* 2. Rótulos externos nos limites (0, 40, 70, 100) */}
        {boundaryMarkers.map((marker) => {
          const pos = polarToCartesian(marker.pct, radius + stroke / 2 + 8);
          return (
            <text
              key={marker.value}
              x={pos.x + marker.dx}
              y={pos.y + marker.dy}
              textAnchor={marker.anchor}
              className="fill-gray-400 dark:fill-gray-500 text-[10px] font-medium tabular-nums"
            >
              {marker.value}
            </text>
          );
        })}

        {/* 3. Agulha afilada no pivô (120, 130) */}
        <motion.polygon
          points={needlePoints}
          fill="currentColor"
          strokeWidth={1.5}
          strokeLinejoin="round"
          className="text-gray-900 dark:text-gray-100 stroke-white dark:stroke-gray-900"
        />

        {/* 4. Pequeno pino central do ponteiro (sem círculo externo ao redor do número) */}
        <circle
          cx={cx}
          cy={cy}
          r={4.5}
          className="fill-gray-900 dark:fill-gray-100"
        />
      </svg>

      {/* Número limpo abaixo do ponteiro, sem círculo ao redor */}
      <div
        aria-hidden="true"
        className="-mt-1 flex items-baseline justify-center gap-0.5"
      >
        <span className="text-2xl font-bold tracking-tight text-gray-900 dark:text-gray-50 leading-none">
          <AnimatedNumber target={clampedScore} duration={0.95} />
        </span>
        <span className="text-xs font-medium text-gray-400 dark:text-gray-500 leading-none">
          /100
        </span>
      </div>
    </div>
  );
};

const FactorRow = ({ factor }: { factor: FinancialFactorInput }) => {
  const Icon = FACTOR_ICONS[factor.id];
  const clampedValue = Math.max(0, Math.min(100, factor.value));
  const hasRealDelta = Boolean(factor.delta && factor.delta.trim().length > 0);

  const barTone =
    clampedValue >= 70
      ? "bg-emerald-500/85 dark:bg-emerald-400/80"
      : clampedValue >= 40
      ? "bg-amber-500/85 dark:bg-amber-400/80"
      : "bg-red-500/85 dark:bg-red-400/80";

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-2 min-w-0">
          <Icon className="h-3.5 w-3.5 text-gray-400 dark:text-gray-500 shrink-0" />
          <span className="font-medium text-gray-600 dark:text-gray-300 truncate">
            {factor.label}
          </span>
          <span
            className="text-gray-400/80 hover:text-gray-600 dark:hover:text-gray-300 cursor-help shrink-0 transition-colors"
            title={factor.hint}
          >
            <Info className="h-3 w-3" />
          </span>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {hasRealDelta && (
            <span className="text-[11px] font-medium tabular-nums text-emerald-600 dark:text-emerald-400">
              {factor.delta}
            </span>
          )}
          <span className="text-xs font-semibold tabular-nums text-gray-900 dark:text-gray-100 w-9 text-right">
            <AnimatedNumber target={clampedValue} duration={0.8} />%
          </span>
        </div>
      </div>

      <div className="w-full bg-gray-100 dark:bg-gray-800/80 rounded-full h-1 overflow-hidden">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${clampedValue}%` }}
          transition={{ duration: 0.85, ease: [0.22, 1, 0.36, 1] }}
          className={`h-full rounded-full ${barTone}`}
        />
      </div>
    </div>
  );
};

const formatBRL = (val?: number | null) =>
  typeof val === "number" && Number.isFinite(val)
    ? `R$ ${val.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
    : "—";

export default function FinancialThermometer({
  score,
  factors,
  backendThermometer,
}: FinancialThermometerProps) {
  const hasBackend = backendThermometer !== undefined && backendThermometer !== null;
  const backendAvailable = hasBackend && backendThermometer.status === "available";

  const derivedScore = useMemo(() => {
    if (typeof score === "number") return score;
    if (!hasBackend) return 0;
    if (!backendAvailable) return 0;
    if (backendThermometer.tone === "green") return 88;
    if (backendThermometer.tone === "yellow") return 55;
    return 22;
  }, [score, hasBackend, backendAvailable, backendThermometer]);

  const clampedScore = Math.max(0, Math.min(100, derivedScore));
  const level = computeHealthLevel(clampedScore);
  const config = LEVEL_CONFIG[level];
  const LevelIcon = config.icon;

  const badgeText = hasBackend
    ? backendAvailable
      ? backendThermometer.label || config.label
      : "Sem dados"
    : config.label;

  const summaryText = hasBackend
    ? backendThermometer.reason || config.summary
    : config.summary;

  const activeFactors: FinancialFactorInput[] = useMemo(() => {
    if (factors) return factors;
    if (hasBackend && !backendAvailable) return [];
    if (backendAvailable) {
      const pctReturn = Math.round(backendThermometer.value_percent ?? 0);
      const pctCost = Math.round(backendThermometer.cost_percent ?? 0);
      const pctGoal = backendThermometer.goal_configured
        ? Math.round(backendThermometer.goal_percent ?? 0)
        : 0;
      return [
        {
          id: "clicks",
          label: `Retorno (${formatBRL(backendThermometer.returned)})`,
          value: pctReturn,
          hint: "Comissões aprovadas no ROI Manager no mês.",
        },
        {
          id: "conversion",
          label: `Custo (${formatBRL(backendThermometer.cost)})`,
          value: pctCost,
          hint: "Despesas registradas no ROI Manager no mês.",
        },
        {
          id: "consistency",
          label: backendThermometer.goal_configured
            ? `Meta (${formatBRL(backendThermometer.goal)})`
            : "Meta mensal (não configurada)",
          value: pctGoal,
          hint: "Meta mensal de retorno configurada no perfil.",
        },
      ];
    }
    return DEFAULT_FACTORS;
  }, [factors, hasBackend, backendAvailable, backendThermometer]);

  const operationalInsight = useMemo(() => {
    if (hasBackend && !backendAvailable) {
      return backendThermometer.reason || "Registre comissões aprovadas e despesas no ROI Manager para ativar o termômetro.";
    }
    if (backendAvailable) {
      const profit = backendThermometer.profit ?? 0;
      return `Resultado operacional no período: ${formatBRL(profit)}. ${backendThermometer.reason ?? ""}`.trim();
    }
    return generateOperationalInsight(activeFactors);
  }, [hasBackend, backendAvailable, backendThermometer, activeFactors]);

  return (
    <div className="rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 p-5 sm:p-6 shadow-xs h-full flex flex-col justify-between">
      {/* Cabeçalho */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <Thermometer className="h-4 w-4 text-gray-400 dark:text-gray-500 shrink-0" />
            <h3 className="text-base font-semibold tracking-tight text-gray-900 dark:text-gray-100 truncate">
              Termômetro Financeiro
            </h3>
          </div>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
            ROI Manager · saúde da operação
          </p>
        </div>

        <span
          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[11px] font-medium shrink-0 ${
            hasBackend && !backendAvailable
              ? "bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-300 border-gray-200 dark:border-gray-700"
              : `${config.badgeBg} ${config.badgeText} ${config.badgeBorder}`
          }`}
        >
          <LevelIcon className="h-3 w-3 shrink-0" />
          <span>{badgeText}</span>
        </span>
      </div>

      {/* Velocímetro com Agulha Central sem círculo externo ao redor do número */}
      <div className="my-3 flex flex-col items-center">
        <GaugeArc score={clampedScore} level={level} />

        {/* Legenda das 3 faixas com intervalos */}
        <div className="flex items-center justify-center gap-3.5 mt-2 text-[10px] text-gray-500 dark:text-gray-400">
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-red-500" />
            <span>0–39</span>
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-amber-500" />
            <span>40–69</span>
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            <span>70–100</span>
          </span>
        </div>

        <p className="text-xs text-gray-500 dark:text-gray-400 text-center mt-2.5 leading-relaxed max-w-[320px]">
          {summaryText}
        </p>
      </div>

      {/* Indicadores Financeiros */}
      {activeFactors.length > 0 && (
        <div className="space-y-3.5 pt-4 border-t border-gray-100 dark:border-gray-800/90">
          {activeFactors.map((factor) => (
            <FactorRow key={factor.id} factor={factor} />
          ))}
        </div>
      )}

      {/* Insight da Operação */}
      <div className="mt-5 p-3.5 rounded-md border border-gray-200/80 dark:border-gray-800 bg-gray-50/70 dark:bg-gray-950/60 flex items-start gap-2.5">
        <Lightbulb className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400 shrink-0 mt-0.5" />
        <div className="min-w-0">
          <p className="text-xs font-semibold text-gray-800 dark:text-gray-200">
            Insight da operação
          </p>
          <p className="text-[11px] text-gray-600 dark:text-gray-400 leading-relaxed mt-0.5">
            {operationalInsight}
          </p>
        </div>
      </div>

      {/* Notificações Diretas (Meta e Limite Negativo) */}
      <DirectNotificationsCard backendThermometer={backendThermometer} />
    </div>
  );
}

function DirectNotificationsCard({
  backendThermometer,
}: {
  backendThermometer?: BackendThermometer | null;
}) {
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

  const netResult =
    backendThermometer && backendThermometer.status === "available"
      ? (backendThermometer.approved_commission_month ?? 0) -
        (backendThermometer.expenses_month ?? 0)
      : null;

  const parsedGoal = parseFloat(goalInput.replace(",", "."));
  const parsedNegLimit = parseFloat(negativeLimitInput.replace(",", "."));

  const hitGoal =
    netResult !== null && !Number.isNaN(parsedGoal) && parsedGoal > 0 && netResult >= parsedGoal;
  const hitNegativeLimit =
    netResult !== null &&
    !Number.isNaN(parsedNegLimit) &&
    netResult <= (parsedNegLimit > 0 ? -parsedNegLimit : parsedNegLimit);

  return (
    <div className="mt-4 p-4 rounded-xl border border-gray-200/80 dark:border-gray-800 bg-gray-900/95 dark:bg-gray-950 text-gray-100">
      <div className="flex items-start gap-3">
        <div className="h-8 w-8 rounded-lg bg-gray-800 border border-gray-700/80 flex items-center justify-center shrink-0">
          <Bell className="h-4 w-4 text-gray-200" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-white">Notificações Diretas</p>
          <p className="text-xs text-gray-400 leading-relaxed mt-1">
            Notificações diretas para o cliente ao entrar em limite negativo ou meta atingida definido pelo mesmo anteriormente.
          </p>
        </div>
      </div>

      <form onSubmit={handleSaveAlerts} className="mt-3.5 grid grid-cols-1 sm:grid-cols-3 gap-2 items-end">
        <div>
          <label className="block text-[11px] text-gray-400 mb-1">Meta de lucro (R$)</label>
          <input
            type="number"
            step="0.01"
            placeholder="Ex: 5000"
            value={goalInput}
            onChange={(e) => setGoalInput(e.target.value)}
            className="w-full h-8 px-2.5 text-xs rounded-md bg-gray-800/90 border border-gray-700 text-gray-100 placeholder-gray-500 focus:outline-none focus:border-blue-500"
          />
        </div>
        <div>
          <label className="block text-[11px] text-gray-400 mb-1">Limite negativo (R$)</label>
          <input
            type="number"
            step="0.01"
            placeholder="Ex: -500"
            value={negativeLimitInput}
            onChange={(e) => setNegativeLimitInput(e.target.value)}
            className="w-full h-8 px-2.5 text-xs rounded-md bg-gray-800/90 border border-gray-700 text-gray-100 placeholder-gray-500 focus:outline-none focus:border-blue-500"
          />
        </div>
        <button
          type="submit"
          className="h-8 px-3 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors"
        >
          {savedFeedback ? "Salvo!" : "Salvar alerta"}
        </button>
      </form>

      {hitGoal && (
        <div className="mt-3 p-2.5 rounded-md bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs">
          Alerta: sua meta de lucro foi atingida!
        </div>
      )}
      {hitNegativeLimit && (
        <div className="mt-3 p-2.5 rounded-md bg-red-500/15 border border-red-500/30 text-red-300 text-xs">
          Alerta: sua operação entrou no limite negativo definido.
        </div>
      )}
    </div>
  );
}