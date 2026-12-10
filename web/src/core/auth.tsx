import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from 'react';
import { api, errorMessage, isNotFound, setSessionExpiredHandler, tokens } from './api';
import { useTheme } from './theme';
import { DEFAULT_PREFERENCES, Farm, Identifier, Preferences, User } from './types';

/**
 * Session :
 * - anonymous : pas connecté ;
 * - loading   : lecture du profil et de l'exploitation ;
 * - no_farm   : connecté, exploitation à créer (première visite) ;
 * - ready     : tout est chargé ;
 * - error     : le serveur n'a pas pu répondre (on n'invente rien : on propose de réessayer).
 */
type Status = 'anonymous' | 'loading' | 'no_farm' | 'ready' | 'error';

export interface Registration { full_name: string; password: string; privacy_accepted: boolean }

interface AuthState {
  status: Status;
  user: User | null;
  farm: Farm | null;
  preferences: Preferences;
  error: string | null;
  login: (identifier: Identifier, password: string) => Promise<void>;
  register: (identifier: Identifier, registration: Registration) => Promise<void>;
  logout: () => Promise<void>;
  reload: () => Promise<void>;
  setFarm: (farm: Farm) => void;
  setUser: (user: User) => void;
  savePreferences: (changes: Partial<Preferences>) => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>(tokens.access ? 'loading' : 'anonymous');
  const [user, setUser] = useState<User | null>(null);
  const [farm, setFarmState] = useState<Farm | null>(null);
  const [preferences, setPreferences] = useState<Preferences>(DEFAULT_PREFERENCES);
  const [error, setError] = useState<string | null>(null);
  const { setMode } = useTheme();

  const reset = useCallback(() => {
    tokens.clear();
    setUser(null);
    setFarmState(null);
    setPreferences(DEFAULT_PREFERENCES);
    setStatus('anonymous');
  }, []);

  const reload = useCallback(async () => {
    if (!tokens.access) { reset(); return; }
    setStatus('loading');
    setError(null);
    try {
      const me = await api.get<User>('/users/me/');
      setUser(me.data);
      // Les préférences ne doivent jamais empêcher d'entrer dans l'application
      const prefs = await api.get<Preferences>('/enterprise/preferences/').then((r) => r.data).catch(() => null);
      if (prefs) {
        setPreferences(prefs);
        if (prefs.theme !== 'system') setMode(prefs.theme);
      }
      try {
        const f = await api.get<Farm>('/enterprise/farm/');
        setFarmState(f.data);
        setStatus('ready');
      } catch (e) {
        if (isNotFound(e)) { setFarmState(null); setStatus('no_farm'); return; }
        throw e;
      }
    } catch (e) {
      if (!tokens.access) return; // session expirée : déjà renvoyé à la connexion
      setError(errorMessage(e));
      setStatus('error');
    }
  }, [reset, setMode]);

  useEffect(() => {
    setSessionExpiredHandler(reset);
    if (tokens.access) reload();
  }, [reload, reset]);

  useEffect(() => { document.documentElement.dataset.textSize = preferences.text_size; }, [preferences.text_size]);

  const login = useCallback(async (identifier: Identifier, password: string) => {
    const { data } = await api.post('/users/auth/login/', { ...identifier, password });
    tokens.set(data.access, data.refresh);
    await reload();
  }, [reload]);

  const register = useCallback(async (identifier: Identifier, registration: Registration) => {
    await api.post('/users/auth/register/', { ...identifier, ...registration });
    await login(identifier, registration.password);
  }, [login]);

  const logout = useCallback(async () => {
    const refresh = tokens.refresh;
    if (refresh) {
      // Révoque le jeton côté serveur ; la déconnexion locale a lieu quoi qu'il arrive
      await api.post('/users/auth/logout/', { refresh }).catch(() => undefined);
    }
    reset();
  }, [reset]);

  const savePreferences = useCallback(async (changes: Partial<Preferences>) => {
    const { data } = await api.patch<Preferences>('/enterprise/preferences/', changes);
    setPreferences(data);
  }, []);

  const setFarm = useCallback((f: Farm) => { setFarmState(f); setStatus('ready'); }, []);

  return (
    <AuthContext.Provider value={{ status, user, farm, preferences, error, login, register, logout, reload, setFarm, setUser, savePreferences }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth doit être utilisé dans <AuthProvider>');
  return ctx;
}
