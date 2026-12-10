import { useState } from 'react';
import { ChevronLeft, ChevronRight, Search } from 'lucide-react';

const plain = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

export interface PagedList<T> {
  rows: T[];
  total: number;
  size: number;
  page: number;
  pages: number;
  setPage: (p: number) => void;
  query: string;
  setQuery: (q: string) => void;
}

/** Recherche (sans tenir compte des accents) et découpage en pages d'une longue liste. */
export function useList<T>(all: T[], text: (row: T) => string, size = 15): PagedList<T> {
  const [query, setQueryState] = useState('');
  const [page, setPage] = useState(0);
  const needle = plain(query.trim());
  const found = needle ? all.filter((r) => plain(text(r)).includes(needle)) : all;
  const pages = Math.max(1, Math.ceil(found.length / size));
  const current = Math.min(page, pages - 1);
  return {
    rows: found.slice(current * size, (current + 1) * size),
    total: found.length, size, page: current, pages, setPage,
    query, setQuery: (q: string) => { setQueryState(q); setPage(0); },
  };
}

export function SearchBox<T>({ list, label }: { list: PagedList<T>; label: string }) {
  return (
    <label className="search">
      <Search size={17} aria-hidden />
      <input type="search" value={list.query} onChange={(e) => list.setQuery(e.target.value)} placeholder={label} aria-label={label} />
    </label>
  );
}

export function Pager<T>({ list }: { list: PagedList<T> }) {
  if (!list.total) return list.query ? <p className="muted small pager">Aucun résultat pour « {list.query} ».</p> : null;
  if (list.pages === 1) return null;
  const from = list.page * list.size + 1;
  return (
    <nav className="pager" aria-label="Pages">
      <span className="muted small">{from}–{Math.min(from + list.size - 1, list.total)} sur {list.total}</span>
      <button type="button" className="btn btn-secondary btn-sm" disabled={list.page === 0} onClick={() => list.setPage(list.page - 1)}>
        <ChevronLeft size={15} /> Précédent
      </button>
      <span className="small">Page {list.page + 1} / {list.pages}</span>
      <button type="button" className="btn btn-secondary btn-sm" disabled={list.page >= list.pages - 1} onClick={() => list.setPage(list.page + 1)}>
        Suivant <ChevronRight size={15} />
      </button>
    </nav>
  );
}
