import { createContext, useContext, useEffect, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";

// Tema claro/escuro compartilhado por landing, login e dashboard.
// Fica num arquivo próprio para a landing e o login não baixarem o dashboard inteiro.
interface DarkModeContextValue { isDark: boolean; setIsDark: Dispatch<SetStateAction<boolean>>; }
const DarkModeContext = createContext<DarkModeContextValue | null>(null);
const THEME_STORAGE_KEY = "skallora_theme";
export const DarkModeProvider = ({ children }: { children: ReactNode }) => {
  // Tema salvo entre visitas e compartilhado por landing, login e dashboard.
  const [isDark, setIsDark] = useState<boolean>(() => {
    try {
      return localStorage.getItem(THEME_STORAGE_KEY) === "dark";
    } catch {
      return false;
    }
  });
  useEffect(() => {
    document.documentElement.classList.toggle("dark", isDark);
    try { localStorage.setItem(THEME_STORAGE_KEY, isDark ? "dark" : "light"); } catch { /* armazenamento indisponível */ }
  }, [isDark]);
  return <DarkModeContext.Provider value={{ isDark, setIsDark }}>{children}</DarkModeContext.Provider>;
};
export const useDarkMode = (): DarkModeContextValue => { const ctx = useContext(DarkModeContext); if (!ctx) throw new Error("useDarkMode precisa estar dentro de <DarkModeProvider>"); return ctx; };
