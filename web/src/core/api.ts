import axios, { AxiosError, AxiosRequestConfig } from 'axios';

/** Jetons JWT du backend Django (simplejwt). */
const ACCESS_KEY = 'naatal.access';
const REFRESH_KEY = 'naatal.refresh';

export const tokens = {
  get access() { return localStorage.getItem(ACCESS_KEY); },
  get refresh() { return localStorage.getItem(REFRESH_KEY); },
  set(access: string, refresh?: string) {
    localStorage.setItem(ACCESS_KEY, access);
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

export const api = axios.create({ baseURL: '/api', timeout: 60000 });

api.interceptors.request.use((config) => {
  const access = tokens.access;
  if (access) config.headers.Authorization = `Bearer ${access}`;
  return config;
});

/** Appelé quand la session ne peut plus être renouvelée (déconnexion forcée). */
let onSessionExpired: () => void = () => {};
export function setSessionExpiredHandler(handler: () => void) { onSessionExpired = handler; }

// Un seul renouvellement à la fois, partagé par les requêtes qui échouent en même temps
let refreshing: Promise<string | null> | null = null;

async function refreshAccess(): Promise<string | null> {
  const refresh = tokens.refresh;
  if (!refresh) return null;
  try {
    const { data } = await axios.post('/api/users/auth/refresh/', { refresh });
    tokens.set(data.access, data.refresh);
    return data.access;
  } catch {
    return null;
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as AxiosRequestConfig & { _retried?: boolean };
    const isAuthCall = original?.url?.includes('/users/auth/');
    if (error.response?.status === 401 && original && !original._retried && !isAuthCall) {
      original._retried = true;
      refreshing = refreshing || refreshAccess().finally(() => { refreshing = null; });
      const access = await refreshing;
      if (access) {
        original.headers = { ...(original.headers || {}), Authorization: `Bearer ${access}` };
        return api(original);
      }
      tokens.clear();
      onSessionExpired();
    }
    return Promise.reject(error);
  },
);

/** Message d'erreur lisible, en français, à partir d'une erreur d'API. */
export function errorMessage(error: unknown, fallback = "Une erreur est survenue. Réessayez."): string {
  const err = error as AxiosError<any>;
  if (!err?.isAxiosError) return fallback;
  if (!err.response) {
    return err.code === 'ECONNABORTED'
      ? "Le serveur met trop de temps à répondre. Réessayez dans un instant."
      : "Impossible de joindre le serveur. Vérifiez votre connexion internet.";
  }
  const { status, data } = err.response;
  if (status === 401) return "Votre session a expiré. Reconnectez-vous.";
  if (status === 403) return "Vous n'avez pas accès à cette page.";
  if (status === 429) return "Trop de demandes en peu de temps. Patientez une minute puis réessayez.";
  if (status >= 500 && status !== 503) return "Le serveur a rencontré un problème. Réessayez plus tard.";
  if (data && typeof data === 'object') {
    if (typeof data.detail === 'string') return data.detail;
    if (typeof data.message === 'string') return data.message;
    if (typeof data.error === 'string') return data.error;
    const first = Object.values(data)[0];
    if (Array.isArray(first) && typeof first[0] === 'string') return first[0];
    if (typeof first === 'string') return first;
  }
  return fallback;
}

export function isNotFound(error: unknown): boolean {
  return (error as AxiosError)?.response?.status === 404;
}
