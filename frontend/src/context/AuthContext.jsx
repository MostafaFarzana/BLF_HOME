import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import api, { tokenStorage } from '../services/api';

const AuthContext = createContext(null);

const THEME_KEY = 'smarthome_theme';

function resolveTheme(mode) {
  if (mode === 'system') {
    if (typeof window !== 'undefined' && window.matchMedia) {
      return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }
    return 'light';
  }
  return mode === 'dark' ? 'dark' : 'light';
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [themeMode, setThemeMode] = useState(() => {
    try {
      return localStorage.getItem(THEME_KEY) || 'light';
    } catch {
      return 'light';
    }
  });

  const applyTheme = useCallback((mode) => {
    const selected = mode || 'light';
    setThemeMode(selected);
    try {
      localStorage.setItem(THEME_KEY, selected);
    } catch {
      // ignore storage errors
    }
    const effective = resolveTheme(selected);
    const html = document.documentElement;
    if (effective === 'dark') {
      html.classList.remove('light');
      html.classList.add('dark');
    } else {
      html.classList.remove('dark');
      html.classList.add('light');
    }
  }, []);

  useEffect(() => {
    applyTheme(themeMode);
  }, []); // apply initial theme on mount

  useEffect(() => {
    if (themeMode !== 'system' || !window.matchMedia) return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const handler = () => applyTheme('system');
    mq.addEventListener?.('change', handler);
    return () => mq.removeEventListener?.('change', handler);
  }, [themeMode, applyTheme]);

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
      const savedLocal = localStorage.getItem(THEME_KEY);
      applyTheme(savedLocal || settingsRes.data?.theme || 'light');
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
      const savedLocal = localStorage.getItem(THEME_KEY);
      applyTheme(savedLocal || settingsRes.data?.theme || 'light');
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
      const savedLocal = localStorage.getItem(THEME_KEY);
      applyTheme(savedLocal || settingsRes.data?.theme || 'light');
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
      const savedLocal = localStorage.getItem(THEME_KEY);
      applyTheme(savedLocal || 'light');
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
        themeMode,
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
