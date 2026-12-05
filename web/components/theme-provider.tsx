"use client";

import * as React from "react";

type Theme = "light" | "dark" | "system";

type ThemeContextValue = {
  theme: Theme;
  resolved: "light" | "dark";
  setTheme: (theme: Theme) => void;
};

const ThemeContext = React.createContext<ThemeContextValue | null>(null);

function resolveTheme(theme: Theme): "light" | "dark" {
  if (theme === "system") {
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  return theme;
}

function applyTheme(resolved: "light" | "dark") {
  document.documentElement.classList.toggle("dark", resolved === "dark");
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = React.useState<Theme>("system");
  const [resolved, setResolved] = React.useState<"light" | "dark">("light");

  React.useEffect(() => {
    const stored = localStorage.getItem("learnhub-theme") as Theme | null;
    const next = stored === "light" || stored === "dark" || stored === "system" ? stored : "system";
    // Synchronisation unique avec un système externe (localStorage + matchMedia).
    // Un `useSyncExternalStore` réutiliserait le snapshot serveur pendant
    // l'hydratation et retirerait brièvement la classe posée par le script
    // anti-flash de `layout.tsx`. D'où la dérogation locale à cette règle.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setThemeState(next);
    const value = resolveTheme(next);
    setResolved(value);
    applyTheme(value);
  }, []);

  React.useEffect(() => {
    if (theme !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => {
      const value = media.matches ? "dark" : "light";
      setResolved(value);
      applyTheme(value);
    };
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, [theme]);

  const setTheme = React.useCallback((next: Theme) => {
    setThemeState(next);
    localStorage.setItem("learnhub-theme", next);
    const value = resolveTheme(next);
    setResolved(value);
    applyTheme(value);
  }, []);

  return (
    <ThemeContext.Provider value={{ theme, resolved, setTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme(): ThemeContextValue {
  const value = React.useContext(ThemeContext);
  if (!value) throw new Error("useTheme doit être utilisé dans ThemeProvider");
  return value;
}
