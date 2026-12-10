import { createContext, ReactNode, useContext, useMemo, useState } from 'react';

/** Période d'analyse partagée par tous les écrans (indicateurs, finances, rapports, IA). */
export interface Period { start: string; end: string; preset: PresetKey }
export type PresetKey = 'year' | '12m' | 'quarter' | 'last_year' | 'custom';

const iso = (d: Date) => {
  const local = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
};

export const PRESETS: { key: Exclude<PresetKey, 'custom'>; label: string }[] = [
  { key: 'year', label: 'Cette année' },
  { key: '12m', label: '12 derniers mois' },
  { key: 'quarter', label: 'Ce trimestre' },
  { key: 'last_year', label: 'Année dernière' },
];

export function presetRange(key: Exclude<PresetKey, 'custom'>, today = new Date()): Period {
  const y = today.getFullYear();
  switch (key) {
    case '12m': {
      const start = new Date(today); start.setFullYear(y - 1); start.setDate(start.getDate() + 1);
      return { start: iso(start), end: iso(today), preset: key };
    }
    case 'quarter': {
      const q = Math.floor(today.getMonth() / 3) * 3;
      return { start: iso(new Date(y, q, 1)), end: iso(today), preset: key };
    }
    case 'last_year':
      return { start: `${y - 1}-01-01`, end: `${y - 1}-12-31`, preset: key };
    default:
      return { start: `${y}-01-01`, end: iso(today), preset: 'year' };
  }
}

const PeriodContext = createContext<{ period: Period; setPeriod: (p: Period) => void } | null>(null);

export function PeriodProvider({ children }: { children: ReactNode }) {
  const [period, setPeriod] = useState<Period>(() => presetRange('year'));
  const value = useMemo(() => ({ period, setPeriod }), [period]);
  return <PeriodContext.Provider value={value}>{children}</PeriodContext.Provider>;
}

export function usePeriod() {
  const ctx = useContext(PeriodContext);
  if (!ctx) throw new Error('usePeriod doit être utilisé dans <PeriodProvider>');
  return ctx;
}

export function periodLabel(p: { start: string; end: string }): string {
  const f = (s: string) => new Date(`${s}T00:00:00`).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' });
  return `${f(p.start)} – ${f(p.end)}`;
}
