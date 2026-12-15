'use client';

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { LanguageCode } from '@/types';
import {
  AppTranslations,
  DEFAULT_LANGUAGE,
  getTranslations,
  LANGUAGE_STORAGE_KEY,
  localizeCropName,
  localizeGrowthStage,
  localizeSoilType,
  normalizeLanguage,
} from './i18n';

interface LanguageContextValue {
  lang: LanguageCode;
  t: AppTranslations;
  setLanguage: (nextLang: LanguageCode) => void;
  localizeCrop: (crop: string) => string;
  localizeStage: (stage: string) => string;
  localizeSoil: (soil: string) => string;
}

const LanguageContext = createContext<LanguageContextValue>({
  lang: DEFAULT_LANGUAGE,
  t: getTranslations(DEFAULT_LANGUAGE),
  setLanguage: () => {},
  localizeCrop: (c) => c,
  localizeStage: (s) => s,
  localizeSoil: (s) => s,
});

export const LanguageProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [lang, setLangState] = useState<LanguageCode>(DEFAULT_LANGUAGE);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    try {
      const saved = localStorage.getItem(LANGUAGE_STORAGE_KEY);
      if (saved === 'en' || saved === 'hi' || saved === 'kn') {
        setLangState(saved);
        document.documentElement.lang = saved;
        return;
      }
      const userRaw =
        localStorage.getItem('krishijal_auth_user') ||
        sessionStorage.getItem('krishijal_auth_user');
      if (userRaw) {
        const parsed = JSON.parse(userRaw);
        const userLang = normalizeLanguage(parsed?.preferredLanguage);
        setLangState(userLang);
        localStorage.setItem(LANGUAGE_STORAGE_KEY, userLang);
        document.documentElement.lang = userLang;
      }
    } catch {
      // Fallback to English safely
    }
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const onLangEvent = (ev: Event) => {
      const custom = ev as CustomEvent<LanguageCode>;
      if (custom.detail === 'en' || custom.detail === 'hi' || custom.detail === 'kn') {
        setLangState(custom.detail);
        document.documentElement.lang = custom.detail;
      }
    };
    const onStorage = (ev: StorageEvent) => {
      if (ev.key === LANGUAGE_STORAGE_KEY && ev.newValue) {
        const next = normalizeLanguage(ev.newValue);
        setLangState(next);
        document.documentElement.lang = next;
      }
    };
    window.addEventListener('krishijal_language_changed', onLangEvent);
    window.addEventListener('storage', onStorage);
    return () => {
      window.removeEventListener('krishijal_language_changed', onLangEvent);
      window.removeEventListener('storage', onStorage);
    };
  }, []);

  const setLanguage = useCallback((nextLang: LanguageCode) => {
    const normalized = normalizeLanguage(nextLang);
    setLangState(normalized);
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem(LANGUAGE_STORAGE_KEY, normalized);
        document.documentElement.lang = normalized;
        window.dispatchEvent(new CustomEvent('krishijal_language_changed', { detail: normalized }));
      } catch {}
    }
  }, []);

  const t = getTranslations(lang);

  return (
    <LanguageContext.Provider
      value={{
        lang,
        t,
        setLanguage,
        localizeCrop: (crop: string) => localizeCropName(crop, lang),
        localizeStage: (stage: string) => localizeGrowthStage(stage, lang),
        localizeSoil: (soil: string) => localizeSoilType(soil, lang),
      }}
    >
      {children}
    </LanguageContext.Provider>
  );
};

export const useTranslation = () => useContext(LanguageContext);
