import { useCallback, useEffect, useRef, useState } from 'react';
import { api, errorMessage } from './api';

// Deux composants qui demandent la même chose au même moment partagent une seule requête
const inFlight = new Map<string, Promise<unknown>>();

function getOnce<T>(url: string, key: string): Promise<T> {
  const id = `${url}?${key}`;
  let pending = inFlight.get(id) as Promise<T> | undefined;
  if (!pending) {
    pending = api.get<T>(url, { params: JSON.parse(key) }).then((res) => res.data).finally(() => inFlight.delete(id));
    inFlight.set(id, pending);
  }
  return pending;
}

export interface ApiState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
  reload: () => void;
}

/** Charge une ressource GET ; recharge quand l'URL ou les paramètres changent. */
export function useApi<T>(url: string | null, params?: Record<string, string | undefined>): ApiState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(Boolean(url));
  const [tick, setTick] = useState(0);
  const key = JSON.stringify(params || {});
  const requestId = useRef(0);

  useEffect(() => {
    if (!url) return;
    const id = ++requestId.current;
    setLoading(true);
    setError(null);
    // Après une saisie (reload), on redemande toujours des données fraîches
    const request = tick ? api.get<T>(url, { params: JSON.parse(key) }).then((res) => res.data) : getOnce<T>(url, key);
    request
      .then((value) => { if (id === requestId.current) setData(value); })
      .catch((e) => { if (id === requestId.current) setError(errorMessage(e)); })
      .finally(() => { if (id === requestId.current) setLoading(false); });
  }, [url, key, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { data, error, loading, reload };
}
