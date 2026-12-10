/** Formats d'affichage. Une valeur absente s'affiche « non calculable », jamais 0. */
export const NOT_COMPUTABLE = 'non calculable';

const fcfaIntl = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 });
const numberIntl = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 });
// L'espace fine (U+202F) du français est presque invisible avec la police : espace insécable normale à la place
const readable = (f: Intl.NumberFormat) => ({ format: (n: number) => f.format(n).replace(/\u202f/g, '\u00a0') });
const fcfaFormatter = readable(fcfaIntl);
const numberFormatter = readable(numberIntl);

export function fcfa(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return NOT_COMPUTABLE;
  return `${fcfaFormatter.format(value)} FCFA`;
}

export function num(value: number | string | null | undefined, unit = ''): string {
  if (value === null || value === undefined || value === '') return NOT_COMPUTABLE;
  const n = typeof value === 'string' ? Number(value) : value;
  if (Number.isNaN(n)) return NOT_COMPUTABLE;
  return unit ? `${numberFormatter.format(n)} ${unit}` : numberFormatter.format(n);
}

export function pct(value: number | null | undefined): string {
  if (value === null || value === undefined) return NOT_COMPUTABLE;
  return `${numberFormatter.format(value)} %`;
}

export function date(value: string | null | undefined): string {
  if (!value) return '—';
  return new Date(`${value.slice(0, 10)}T00:00:00`).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });
}

export function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join('') || '?';
}

/** Numéro sénégalais saisi librement (77 000 00 00, 0770000000, +221…) -> format international +221XXXXXXXXX. */
export function normalisePhone(raw: string): string | null {
  let digits = raw.replace(/[^\d+]/g, '');
  if (digits.startsWith('+')) digits = digits.slice(1);
  if (digits.startsWith('00')) digits = digits.slice(2);
  if (digits.startsWith('221') && digits.length === 12) digits = digits.slice(3);
  if (digits.length === 10 && digits.startsWith('0')) digits = digits.slice(1);
  if (!/^\d{9}$/.test(digits)) return null;
  return `+221${digits}`;
}
