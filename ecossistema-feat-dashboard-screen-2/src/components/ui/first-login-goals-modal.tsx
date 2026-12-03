import React, { useEffect, useState } from "react";
import { Target, CheckCircle2 } from "lucide-react";
import { fetchBackendSettings, updateBackendSettings } from "../../services/settingsApi";

const PLATFORMS_STORAGE_KEY = "scallora_plataformas_divulgacao";

export function getSavedPlatforms(): string[] {
  try {
    const raw = localStorage.getItem(PLATFORMS_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function savePlatforms(platforms: string[]) {
  try {
    localStorage.setItem(PLATFORMS_STORAGE_KEY, JSON.stringify(platforms));
  } catch {
    // ignore storage errors
  }
}

export function FirstLoginGoalsModal() {
  const [open, setOpen] = useState(false);
  const [investimento, setInvestimento] = useState("");
  const [retorno, setRetorno] = useState("");
  const [platforms, setPlatforms] = useState<string[]>(["Magalu", "Amazon"]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      const res = await fetchBackendSettings();
      if (!active || !res.ok) return;
      const prefs = res.data.preferences;
      const needsGoals =
        prefs.meta_investimento_mensal == null ||
        prefs.meta_retorno_mensal == null;
      if (needsGoals) {
        if (prefs.meta_investimento_mensal != null) {
          setInvestimento(String(prefs.meta_investimento_mensal));
        }
        if (prefs.meta_retorno_mensal != null) {
          setRetorno(String(prefs.meta_retorno_mensal));
        }
        const savedPlatforms = getSavedPlatforms();
        if (savedPlatforms.length > 0) {
          setPlatforms(savedPlatforms);
        }
        setOpen(true);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const togglePlatform = (name: string) => {
    setPlatforms((prev) =>
      prev.includes(name) ? prev.filter((p) => p !== name) : [...prev, name]
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const invNum = Number(investimento.replace(",", "."));
    const retNum = Number(retorno.replace(",", "."));

    if (!investimento || Number.isNaN(invNum) || invNum <= 0) {
      setError("Informe um investimento mensal esperado válido.");
      return;
    }
    if (!retorno || Number.isNaN(retNum) || retNum <= 0) {
      setError("Informe um retorno mensal esperado válido.");
      return;
    }
    if (platforms.length === 0) {
      setError("Selecione pelo menos uma plataforma de divulgação.");
      return;
    }

    setSaving(true);
    const res = await updateBackendSettings({
      preferences: {
        meta_investimento_mensal: invNum,
        meta_retorno_mensal: retNum,
      },
    });
    setSaving(false);

    if (!res.ok) {
      setError(res.error || "Não foi possível salvar suas metas.");
      return;
    }

    savePlatforms(platforms);
    window.dispatchEvent(new CustomEvent("scallora:goals-updated"));
    setOpen(false);
  };

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="first-login-goals-title"
    >
      <div className="w-full max-w-md rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-2xl p-6 space-y-5">
        <div className="flex items-start gap-3">
          <div className="h-10 w-10 rounded-lg bg-blue-50 dark:bg-blue-950/60 border border-blue-200 dark:border-blue-800 flex items-center justify-center text-blue-600 dark:text-blue-400 shrink-0">
            <Target className="h-5 w-5" />
          </div>
          <div>
            <h2
              id="first-login-goals-title"
              className="text-lg font-semibold text-gray-900 dark:text-gray-100"
            >
              Definição de metas e preferências
            </h2>
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
              Preencha suas metas mensais e plataformas de divulgação para calibrar o termômetro financeiro. Você poderá alterá-las depois em Configurações &gt; Personalização.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1.5">
              Investimento esperado por mês (R$)
            </label>
            <input
              type="number"
              step="0.01"
              min="0.01"
              required
              value={investimento}
              onChange={(e) => setInvestimento(e.target.value)}
              placeholder="Ex: 1500.00"
              className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1.5">
              Retorno esperado por mês (R$)
            </label>
            <input
              type="number"
              step="0.01"
              min="0.01"
              required
              value={retorno}
              onChange={(e) => setRetorno(e.target.value)}
              placeholder="Ex: 5000.00"
              className="h-9 w-full px-3 rounded-md border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-950 text-xs text-gray-900 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-500/40"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-700 dark:text-gray-300 mb-1.5">
              Plataforma de divulgação
            </label>
            <div className="grid grid-cols-2 gap-2.5">
              {["Magalu", "Amazon"].map((plat) => {
                const selected = platforms.includes(plat);
                return (
                  <button
                    key={plat}
                    type="button"
                    onClick={() => togglePlatform(plat)}
                    className={`h-9 px-3 rounded-md border text-xs font-medium inline-flex items-center justify-center gap-2 transition-colors ${
                      selected
                        ? "border-blue-500 bg-blue-50 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300"
                        : "border-gray-200 dark:border-gray-800 text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800"
                    }`}
                  >
                    <CheckCircle2
                      className={`h-3.5 w-3.5 ${
                        selected ? "opacity-100" : "opacity-30"
                      }`}
                    />
                    {plat}
                  </button>
                );
              })}
            </div>
          </div>

          {error && (
            <p className="text-xs text-red-600 dark:text-red-400 bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900/50 rounded-md px-3 py-2">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={saving}
            className="w-full h-9 rounded-md bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-xs font-medium transition-colors"
          >
            {saving ? "Salvando..." : "Salvar metas e continuar"}
          </button>
        </form>
      </div>
    </div>
  );
}
