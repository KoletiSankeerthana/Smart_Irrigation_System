'use client';

import React from 'react';
import { Languages } from 'lucide-react';
import { SUPPORTED_LANGUAGES } from '@/lib/i18n';
import { useAuth } from '@/lib/authContext';
import { useTranslation } from '@/lib/languageContext';
import { LanguageCode } from '@/types';

interface LanguageSelectorProps {
  variant?: 'pill' | 'select' | 'dark';
  className?: string;
}

export const LanguageSelector: React.FC<LanguageSelectorProps> = ({
  variant = 'pill',
  className = '',
}) => {
  const { updateLanguage } = useAuth();
  const { lang, setLanguage, t } = useTranslation();

  const handleSelect = (next: LanguageCode) => {
    setLanguage(next);
    updateLanguage(next);
  };

  if (variant === 'select') {
    return (
      <div className={`inline-flex items-center gap-1.5 ${className}`}>
        <Languages className="h-4 w-4 text-emerald-800 shrink-0" aria-hidden="true" />
        <select
          aria-label={t.nav.selectLanguage}
          value={lang}
          onChange={(e) => handleSelect(e.target.value as LanguageCode)}
          className="min-h-[40px] px-2.5 py-1.5 rounded-xl border border-slate-200 bg-white text-xs font-bold text-slate-800 focus:outline-hidden focus:ring-2 focus:ring-emerald-600"
        >
          {SUPPORTED_LANGUAGES.map((l) => (
            <option key={l.code} value={l.code}>
              {l.nativeLabel}
            </option>
          ))}
        </select>
      </div>
    );
  }

  const isDark = variant === 'dark';

  return (
    <div
      role="group"
      aria-label={t.nav.selectLanguage}
      className={`inline-flex items-center p-1 rounded-xl border ${
        isDark
          ? 'bg-emerald-950/60 border-emerald-800/50'
          : 'bg-slate-100 border-slate-200'
      } ${className}`}
    >
      {SUPPORTED_LANGUAGES.map((l) => {
        const active = lang === l.code;
        return (
          <button
            key={l.code}
            type="button"
            data-testid={`lang-btn-${l.code}`}
            aria-pressed={active}
            onClick={() => handleSelect(l.code)}
            className={`min-h-[36px] px-2.5 py-1 rounded-lg text-xs font-bold transition-all whitespace-nowrap ${
              active
                ? isDark
                  ? 'bg-emerald-500 text-emerald-950 shadow-xs'
                  : 'bg-[#163826] text-white shadow-xs'
                : isDark
                ? 'text-emerald-100 hover:bg-emerald-800/60'
                : 'text-slate-700 hover:bg-white hover:text-emerald-900'
            }`}
          >
            {l.shortLabel}
          </button>
        );
      })}
    </div>
  );
};
