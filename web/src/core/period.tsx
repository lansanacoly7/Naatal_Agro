import { createContext, ReactNode, useContext, useMemo, useState } from 'react';

/** Période d'analyse partagée par tous les écrans (indicateurs, finances, rapports, IA). */
export interface Period { start: string; end: string; preset: PresetKey }
export type PresetKey = 'year' | '12m' | 'quarter' | 'last_year' | 'custom';

/** Filtres par parcelle et par culture (identifiants, vide = tout). */
export interface Scope { plot: string; crop: string }
export type ScopeKey = keyof Scope;

export const iso = (d: Date) => {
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

interface PeriodState {
  period: Period;
  setPeriod: (p: Period) => void;
  scope: Scope;
  setScope: (s: Scope) => void;
}

const PeriodContext = createContext<PeriodState | null>(null);

export function PeriodProvider({ children, initial = 'year' }: { children: ReactNode; initial?: Exclude<PresetKey, 'custom'> }) {
  const [period, setPeriod] = useState<Period>(() => presetRange(initial));
  const [scope, setScope] = useState<Scope>({ plot: '', crop: '' });
  const value = useMemo(() => ({ period, setPeriod, scope, setScope }), [period, scope]);
  return <PeriodContext.Provider value={value}>{children}</PeriodContext.Provider>;
}

export function usePeriod() {
  const ctx = useContext(PeriodContext);
  if (!ctx) throw new Error('usePeriod doit être utilisé dans <PeriodProvider>');
  return ctx;
}

/** Paramètres d'API : la période, plus les filtres que l'écran affiche (les autres sont ignorés). */
export function useFilterQuery(scopes: ScopeKey[] = []): Record<string, string | undefined> {
  const { period, scope } = usePeriod();
  return {
    start: period.start,
    end: period.end,
    plot: scopes.includes('plot') && scope.plot ? scope.plot : undefined,
    crop: scopes.includes('crop') && scope.crop ? scope.crop : undefined,
  };
}

export function periodLabel(p: { start: string; end: string }): string {
  const f = (s: string) => new Date(`${s}T00:00:00`).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' });
  return `${f(p.start)} – ${f(p.end)}`;
}
