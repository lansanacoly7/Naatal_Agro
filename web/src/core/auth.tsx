import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from 'react';
import { api, errorMessage, isNotFound, setSessionExpiredHandler, tokens } from './api';
import type { Farm, User } from './types';

/**
 * Session :
 * - anonymous : pas connecté ;
 * - loading   : lecture du profil et de l'exploitation ;
 * - no_farm   : connecté, exploitation à créer (première visite) ;
 * - ready     : tout est chargé ;
 * - error     : le serveur n'a pas pu répondre (on n'invente rien : on propose de réessayer).
 */
type Status = 'anonymous' | 'loading' | 'no_farm' | 'ready' | 'error';

interface AuthState {
  status: Status;
  user: User | null;
  farm: Farm | null;
  error: string | null;
  login: (phone: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  reload: () => Promise<void>;
  setFarm: (farm: Farm) => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>(tokens.access ? 'loading' : 'anonymous');
  const [user, setUser] = useState<User | null>(null);
  const [farm, setFarmState] = useState<Farm | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reset = useCallback(() => {
    tokens.clear();
    setUser(null);
    setFarmState(null);
    setStatus('anonymous');
  }, []);

  const reload = useCallback(async () => {
    if (!tokens.access) { reset(); return; }
    setStatus('loading');
    setError(null);
    try {
      const me = await api.get<User>('/users/me/');
      setUser(me.data);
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
  }, [reset]);

  useEffect(() => {
    setSessionExpiredHandler(reset);
    if (tokens.access) reload();
  }, [reload, reset]);

  const login = useCallback(async (phone: string, password: string) => {
    const { data } = await api.post('/users/auth/login/', { phone_number: phone, password });
    tokens.set(data.access, data.refresh);
    await reload();
  }, [reload]);

  const logout = useCallback(async () => {
    const refresh = tokens.refresh;
    if (refresh) {
      // Révoque le jeton côté serveur ; la déconnexion locale a lieu quoi qu'il arrive
      await api.post('/users/auth/logout/', { refresh }).catch(() => undefined);
    }
    reset();
  }, [reset]);

  const setFarm = useCallback((f: Farm) => { setFarmState(f); setStatus('ready'); }, []);

  return (
    <AuthContext.Provider value={{ status, user, farm, error, login, logout, reload, setFarm }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth doit être utilisé dans <AuthProvider>');
  return ctx;
}
