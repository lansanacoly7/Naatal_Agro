import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from 'react';

export type Theme = 'light' | 'dark';
export type ThemeMode = Theme | 'system';
const KEY = 'naatal.theme';

const systemTheme = (): Theme => (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');

interface ThemeState { theme: Theme; setMode: (mode: ThemeMode) => void }

const ThemeContext = createContext<ThemeState>({ theme: 'light', setMode: () => {} });

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(
    () => (document.documentElement.dataset.theme as Theme) || 'light',
  );

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'dark' ? '#0A100C' : '#0E4D25');
  }, [theme]);

  const setMode = useCallback((mode: ThemeMode) => {
    if (mode === 'system') localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, mode);
    setTheme(mode === 'system' ? systemTheme() : mode);
  }, []);

  return <ThemeContext.Provider value={{ theme, setMode }}>{children}</ThemeContext.Provider>;
}

export const useTheme = () => useContext(ThemeContext);
