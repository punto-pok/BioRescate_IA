import { createContext, useContext, useMemo, useState } from 'react';
import { api, getToken, setToken } from './api.js';

const AuthContext = createContext(null);
const USER_KEY = 'biorescate_user';
const IDLE_KEY = 'biorescate_idle';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const raw = sessionStorage.getItem(USER_KEY);
    return raw && getToken() ? JSON.parse(raw) : null;
  });

  const value = useMemo(
    () => ({
      user,
      idleMinutes: Number(sessionStorage.getItem(IDLE_KEY)) || 30,
      async login(email, password) {
        const data = await api('/auth/login', { method: 'POST', body: { email, password } });
        setToken(data.token);
        sessionStorage.setItem(USER_KEY, JSON.stringify(data.user));
        sessionStorage.setItem(IDLE_KEY, String(data.sessionIdleMinutes));
        setUser(data.user);
        return data.user;
      },
      async logout() {
        try {
          await api('/auth/logout', { method: 'POST' });
        } finally {
          setToken(null);
          sessionStorage.removeItem(USER_KEY);
          sessionStorage.removeItem(IDLE_KEY);
          setUser(null);
        }
      },
      can: (...roles) => Boolean(user && roles.includes(user.role)),
    }),
    [user]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);

