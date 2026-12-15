'use client';

import React, { createContext, useContext, useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { FarmerUser, LanguageCode } from '../types';
import { INITIAL_USER } from './mockData';
import { apiService } from './apiService';
import { LANGUAGE_STORAGE_KEY, normalizeLanguage } from './i18n';

interface AuthContextType {
  user: FarmerUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (identifier: string, pass: string, rememberMe?: boolean) => Promise<{ success: boolean; error?: string }>;
  register: (userData: {
    fullName: string;
    email: string;
    mobile: string;
    password: string;
    state?: string;
    district?: string;
    village?: string;
    preferredLanguage?: LanguageCode;
  }) => Promise<{ success: boolean; error?: string }>;
  logout: () => void;
  updateLanguage: (lang: LanguageCode) => void;
  updateUserProfile: (data: Partial<FarmerUser>) => Promise<{ success: boolean; error?: string }>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const STORAGE_KEY = 'krishijal_auth_user';
const TOKEN_KEY = 'krishijal_auth_token';
const LEGACY_TOKEN_KEY = 'krishijal_token';

function isJwtExpired(token: string): boolean {
  if (!token || token.startsWith('demo-jwt-token-')) return true;
  try {
    const parts = token.split('.');
    if (parts.length !== 3) return true;
    const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    const json = atob(base64);
    const payload = JSON.parse(json);
    if (typeof payload.exp === 'number') {
      return payload.exp * 1000 <= Date.now();
    }
    return false;
  } catch {
    return true;
  }
}

function clearAuthStorage(): void {
  try {
    localStorage.removeItem(STORAGE_KEY);
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(LEGACY_TOKEN_KEY);
    localStorage.removeItem('krishijal_fields');
    localStorage.removeItem('krishijal_sensor_readings');
    sessionStorage.removeItem(STORAGE_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(LEGACY_TOKEN_KEY);
    sessionStorage.removeItem('krishijal_fields');
    sessionStorage.removeItem('krishijal_sensor_readings');
  } catch {}
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<FarmerUser | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const router = useRouter();

  // Check stored auth session on mount & listen for expired tokens
  useEffect(() => {
    let mounted = true;

    const handleSessionExpired = () => {
      clearAuthStorage();
      if (mounted) {
        setUser(null);
        setIsLoading(false);
      }
      if (typeof window !== 'undefined' && !window.location.pathname.startsWith('/login')) {
        router.push('/login?expired=1');
      }
    };

    window.addEventListener('krishijal_auth_expired', handleSessionExpired);

    async function loadAuth() {
      try {
        const storedUser = localStorage.getItem(STORAGE_KEY) || sessionStorage.getItem(STORAGE_KEY);
        const storedToken = localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);

        if (storedUser && storedToken) {
          if (isJwtExpired(storedToken)) {
            clearAuthStorage();
            if (mounted) {
              setUser(null);
              setIsLoading(false);
            }
            return;
          }

          const parsedUser = JSON.parse(storedUser);
          if (mounted) {
            setUser(parsedUser);
            setIsLoading(false);
          }

          // Refresh profile with backend in background without blocking dashboard render
          if (!storedToken.startsWith('demo-jwt-token-')) {
            apiService.auth
              .getMe(storedToken)
              .then((liveUser) => {
                if (liveUser && mounted) {
                  setUser(liveUser);
                  localStorage.setItem(STORAGE_KEY, JSON.stringify(liveUser));
                }
              })
              .catch((err) => {
                console.warn('Background token verification failed:', err);
              });
          }
        }
      } catch (e) {
        console.error('Failed to load stored auth:', e);
      } finally {
        if (mounted) setIsLoading(false);
      }
    }

    loadAuth();

    return () => {
      mounted = false;
      window.removeEventListener('krishijal_auth_expired', handleSessionExpired);
    };
  }, [router]);

  const login = async (identifier: string, pass: string, rememberMe = true) => {
    setIsLoading(true);
    try {
      const res = await apiService.auth.login(identifier, pass);
      let effectiveUser = res.user;
      try {
        const savedLang = localStorage.getItem(LANGUAGE_STORAGE_KEY);
        if (savedLang === 'en' || savedLang === 'hi' || savedLang === 'kn') {
          effectiveUser = { ...res.user, preferredLanguage: savedLang };
          if (res.user.preferredLanguage !== savedLang) {
            apiService.auth.updateLanguage(savedLang, res.token).catch(() => {});
          }
        } else if (res.user.preferredLanguage) {
          const norm = normalizeLanguage(res.user.preferredLanguage);
          localStorage.setItem(LANGUAGE_STORAGE_KEY, norm);
          document.documentElement.lang = norm;
          window.dispatchEvent(new CustomEvent('krishijal_language_changed', { detail: norm }));
        }
      } catch {}
      setUser(effectiveUser);
      try {
        localStorage.removeItem(LEGACY_TOKEN_KEY);
        sessionStorage.removeItem(LEGACY_TOKEN_KEY);
      } catch {}
      if (rememberMe) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(effectiveUser));
        localStorage.setItem(TOKEN_KEY, res.token);
      } else {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(effectiveUser));
        sessionStorage.setItem(TOKEN_KEY, res.token);
      }
      return { success: true };
    } catch (err: any) {
      return { success: false, error: err.message || 'Login failed. Please check your credentials.' };
    } finally {
      setIsLoading(false);
    }
  };

  const register = async (userData: {
    fullName: string;
    email: string;
    mobile: string;
    password: string;
    state?: string;
    district?: string;
    village?: string;
    preferredLanguage?: LanguageCode;
  }) => {
    setIsLoading(true);
    try {
      const res = await apiService.auth.register(userData);
      const regLang = normalizeLanguage(res.user.preferredLanguage || userData.preferredLanguage);
      setUser(res.user);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(res.user));
      localStorage.setItem(TOKEN_KEY, res.token);
      localStorage.setItem(LANGUAGE_STORAGE_KEY, regLang);
      document.documentElement.lang = regLang;
      window.dispatchEvent(new CustomEvent('krishijal_language_changed', { detail: regLang }));
      return { success: true };
    } catch (err: any) {
      return { success: false, error: err.message || 'Registration failed. Please try again.' };
    } finally {
      setIsLoading(false);
    }
  };

  const logout = () => {
    setUser(null);
    clearAuthStorage();
    apiService.auth.logout().catch(() => {});
    router.push('/login');
  };

  const updateLanguage = (lang: LanguageCode) => {
    const normalized = normalizeLanguage(lang);
    try {
      localStorage.setItem(LANGUAGE_STORAGE_KEY, normalized);
      document.documentElement.lang = normalized;
      window.dispatchEvent(new CustomEvent('krishijal_language_changed', { detail: normalized }));
    } catch {}

    if (!user) return;
    const updated = { ...user, preferredLanguage: normalized };
    setUser(updated);
    try {
      if (localStorage.getItem(STORAGE_KEY)) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
      } else if (sessionStorage.getItem(STORAGE_KEY)) {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
      } else {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
      }
    } catch {}
    apiService.auth.updateLanguage(normalized).catch(() => {});
  };

  const updateUserProfile = async (data: Partial<FarmerUser>): Promise<{ success: boolean; error?: string }> => {
    if (!user) return { success: false, error: 'No authenticated user.' };
    try {
      const remoteUser = await apiService.auth.updateProfile({
        fullName: data.fullName,
        email: data.email,
        mobile: data.mobile,
        state: data.state,
        district: data.district,
      });
      setUser(remoteUser);
      try {
        if (sessionStorage.getItem(STORAGE_KEY)) {
          sessionStorage.setItem(STORAGE_KEY, JSON.stringify(remoteUser));
        } else {
          localStorage.setItem(STORAGE_KEY, JSON.stringify(remoteUser));
        }
      } catch {}
      return { success: true };
    } catch (err: any) {
      return { success: false, error: err?.message || 'Failed to save profile to backend.' };
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        isLoading,
        login,
        register,
        logout,
        updateLanguage,
        updateUserProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
