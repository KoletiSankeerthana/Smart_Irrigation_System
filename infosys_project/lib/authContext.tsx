'use client';

import React, { createContext, useContext, useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { FarmerUser, LanguageCode } from '../types';
import { INITIAL_USER } from './mockData';
import { apiService } from './apiService';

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
    state: string;
    district: string;
    preferredLanguage: LanguageCode;
  }) => Promise<{ success: boolean; error?: string }>;
  logout: () => void;
  updateLanguage: (lang: LanguageCode) => void;
  updateUserProfile: (data: Partial<FarmerUser>) => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const STORAGE_KEY = 'krishijal_auth_user';
const TOKEN_KEY = 'krishijal_auth_token';

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<FarmerUser | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const router = useRouter();

  // Check stored auth session on mount
  useEffect(() => {
    try {
      const storedUser = localStorage.getItem(STORAGE_KEY);
      const storedToken = localStorage.getItem(TOKEN_KEY);
      if (storedUser && storedToken) {
        setUser(JSON.parse(storedUser));
      }
    } catch (e) {
      console.error('Failed to load stored auth:', e);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const login = async (identifier: string, pass: string, rememberMe = true) => {
    setIsLoading(true);
    try {
      const res = await apiService.auth.login(identifier, pass);
      setUser(res.user);
      if (rememberMe) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(res.user));
        localStorage.setItem(TOKEN_KEY, res.token);
      } else {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(res.user));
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
    state: string;
    district: string;
    preferredLanguage: LanguageCode;
  }) => {
    setIsLoading(true);
    try {
      const res = await apiService.auth.register(userData);
      setUser(res.user);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(res.user));
      localStorage.setItem(TOKEN_KEY, res.token);
      return { success: true };
    } catch (err: any) {
      return { success: false, error: err.message || 'Registration failed. Please try again.' };
    } finally {
      setIsLoading(false);
    }
  };

  const logout = () => {
    setUser(null);
    try {
      localStorage.removeItem(STORAGE_KEY);
      localStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(STORAGE_KEY);
      sessionStorage.removeItem(TOKEN_KEY);
    } catch (e) {
      console.error('Error clearing auth:', e);
    }
    router.push('/login');
  };

  const updateLanguage = (lang: LanguageCode) => {
    if (user) {
      const updated = { ...user, preferredLanguage: lang };
      setUser(updated);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
    }
  };

  const updateUserProfile = (data: Partial<FarmerUser>) => {
    if (user) {
      const updated = { ...user, ...data };
      setUser(updated);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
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

