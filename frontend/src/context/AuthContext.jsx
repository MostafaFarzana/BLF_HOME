import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import api, { tokenStorage } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);

  const applyTheme = useCallback((theme) => {
    const html = document.documentElement;
    if (theme === 'light') {
      html.classList.remove('dark');
      html.classList.add('light');
    } else {
      html.classList.remove('light');
      html.classList.add('dark');
    }
  }, []);

  const loadSession = useCallback(async () => {
    const access = tokenStorage.getAccess();
    if (!access) {
      setUser(null);
      setSettings(null);
      setLoading(false);
      return;
    }
    try {
      const [profileRes, settingsRes] = await Promise.all([
        api.get('/auth/profile/'),
        api.get('/settings/'),
      ]);
      setUser(profileRes.data);
      setSettings(settingsRes.data);
      applyTheme(settingsRes.data?.theme || 'dark');
    } catch {
      tokenStorage.clear();
      setUser(null);
      setSettings(null);
    } finally {
      setLoading(false);
    }
  }, [applyTheme]);

  useEffect(() => {
    loadSession();
    const handleExpired = () => {
      setUser(null);
      setSettings(null);
    };
    window.addEventListener('smarthome:session-expired', handleExpired);
    return () => window.removeEventListener('smarthome:session-expired', handleExpired);
  }, [loadSession]);

  const login = async (username, password) => {
    const res = await api.post('/auth/login/', { username, password });
    tokenStorage.setTokens(res.data.access, res.data.refresh);
    setUser(res.data.user);
    try {
      const settingsRes = await api.get('/settings/');
      setSettings(settingsRes.data);
      applyTheme(settingsRes.data?.theme || 'dark');
    } catch {
      // ignore
    }
    return res.data.user;
  };

  const register = async (payload) => {
    const res = await api.post('/auth/register/', payload);
    tokenStorage.setTokens(res.data.access, res.data.refresh);
    setUser(res.data.user);
    try {
      const settingsRes = await api.get('/settings/');
      setSettings(settingsRes.data);
      applyTheme(settingsRes.data?.theme || 'dark');
    } catch {
      // ignore
    }
    return res.data.user;
  };

  const logout = async () => {
    const refresh = tokenStorage.getRefresh();
    try {
      if (refresh) {
        await api.post('/auth/logout/', { refresh });
      }
    } catch {
      // ignore logout network errors
    } finally {
      tokenStorage.clear();
      setUser(null);
      setSettings(null);
      applyTheme('dark');
    }
  };

  const updateSettingsState = (nextSettings) => {
    setSettings(nextSettings);
    if (nextSettings?.theme) applyTheme(nextSettings.theme);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        setUser,
        settings,
        setSettings: updateSettingsState,
        loading,
        isAuthenticated: !!user,
        isAdmin: user?.role === 'ADMIN',
        login,
        register,
        logout,
        refreshSession: loadSession,
        applyTheme,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
