'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  Droplets,
  Mail,
  Lock,
  Eye,
  EyeOff,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  ShieldCheck,
  UserCheck,
} from 'lucide-react';
import { useAuth } from '@/lib/authContext';
import { useTranslation } from '@/lib/languageContext';
import { LanguageSelector } from '@/components/common/LanguageSelector';

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const { t } = useTranslation();

  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);

  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [forgotPasswordNotice, setForgotPasswordNotice] = useState(false);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      if (params.get('expired') === '1') {
        setErrorMessage(t.auth.sessionExpired);
      }
    }
  }, [t.auth.sessionExpired]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage('');

    if (!identifier.trim()) {
      setErrorMessage(t.auth.validationIdentifierRequired);
      return;
    }

    if (!password) {
      setErrorMessage(t.auth.validationPasswordRequired);
      return;
    }

    if (password.length < 6) {
      setErrorMessage(t.auth.validationPasswordMin);
      return;
    }

    setIsLoading(true);
    const result = await login(identifier, password, rememberMe);
    setIsLoading(false);

    if (result.success) {
      router.push('/dashboard');
    } else {
      setErrorMessage(result.error || t.auth.loginFailed);
    }
  };

  const demoEmail = process.env.NEXT_PUBLIC_DEMO_EMAIL?.trim() || '';
  const demoPassword = process.env.NEXT_PUBLIC_DEMO_PASSWORD || '';
  const demoAutofillEnabled = Boolean(demoEmail && demoPassword);

  const fillDemoAccount = async () => {
    if (!demoAutofillEnabled) return;
    setIdentifier(demoEmail);
    setPassword(demoPassword);
    setErrorMessage('');
    setIsLoading(true);
    const result = await login(demoEmail, demoPassword, rememberMe);
    setIsLoading(false);

    if (result.success) {
      router.push('/dashboard');
    } else {
      setErrorMessage(result.error || t.auth.loginFailed);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#122e1f] via-[#1a422d] to-[#0e2418] flex flex-col justify-center py-10 sm:px-6 lg:px-8 relative overflow-hidden">
      <div className="absolute inset-0 opacity-10 bg-[radial-gradient(#52b788_1px,transparent_1px)] [background-size:24px_24px] pointer-events-none" />
      <div className="absolute -top-32 -right-32 w-96 h-96 bg-emerald-500/20 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-32 -left-32 w-96 h-96 bg-green-500/15 rounded-full blur-3xl pointer-events-none" />

      <div className="sm:mx-auto sm:w-full sm:max-w-md relative z-10 px-4">
        <div className="flex justify-center mb-4">
          <LanguageSelector variant="dark" />
        </div>

        <div className="text-center">
          <div className="inline-flex items-center justify-center h-16 w-16 rounded-2xl bg-gradient-to-tr from-emerald-500 to-green-400 shadow-xl shadow-emerald-950/50 mb-4 ring-4 ring-emerald-500/20">
            <Droplets className="h-9 w-9 text-emerald-950 fill-current" />
          </div>

          <div className="flex items-center justify-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-black text-white tracking-tight">
              {t.appShortName} <span className="text-emerald-400">AI</span>
            </h1>
          </div>
          <p className="text-xs sm:text-sm text-emerald-200/90 font-medium mt-1">
            {t.appTagline}
          </p>
        </div>

        <div className="mt-7 bg-white/95 backdrop-blur-md py-8 px-6 sm:px-10 shadow-elevated rounded-3xl border border-white/20">
          <div className="mb-6">
            <h2 className="text-xl font-bold text-slate-900">{t.auth.loginHeading}</h2>
            <p className="text-xs text-slate-500 mt-1">{t.auth.loginSubtitle}</p>
          </div>

          {errorMessage && (
            <div className="mb-5 p-3 rounded-xl bg-red-50 border border-red-200 flex items-start gap-2.5 text-xs text-red-700">
              <AlertCircle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
              <span>{errorMessage}</span>
            </div>
          )}

          {forgotPasswordNotice && (
            <div className="mb-5 p-3 rounded-xl bg-emerald-50 border border-emerald-200 flex items-start gap-2.5 text-xs text-emerald-800">
              <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
              <span>{t.auth.forgotPasswordNote}</span>
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1.5">
                {t.auth.emailOrMobile}
              </label>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-600">
                  <Mail className="h-4 w-4" />
                </div>
                <input
                  type="text"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  placeholder={t.auth.emailOrMobilePlaceholder}
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600 transition-colors"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide">
                  {t.auth.password}
                </label>
                <button
                  type="button"
                  onClick={() => setForgotPasswordNotice(true)}
                  className="text-xs font-semibold text-emerald-800 hover:text-emerald-900 transition-colors"
                >
                  {t.auth.forgotPassword}
                </button>
              </div>

              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-600">
                  <Lock className="h-4 w-4" />
                </div>
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-10 pr-10 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600 transition-colors"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute inset-y-0 right-0 pr-3.5 flex items-center text-slate-600 hover:text-slate-800"
                  aria-label="Toggle password visibility"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between pt-1">
              <label className="flex items-center gap-2 cursor-pointer text-xs font-medium text-slate-800">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-emerald-700 focus:ring-emerald-600 accent-emerald-700 cursor-pointer"
                />
                <span>{t.auth.rememberMe}</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full min-h-[44px] mt-2 py-3 px-4 rounded-xl text-sm font-bold bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white shadow-lg shadow-emerald-950/20 flex items-center justify-center gap-2 transition-all"
            >
              {isLoading ? (
                <span>{t.auth.signingIn}</span>
              ) : (
                <>
                  <span>{t.auth.signInBtn}</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </form>

          {demoAutofillEnabled && (
            <div className="mt-5 pt-4 border-t border-slate-100">
              <button
                type="button"
                disabled={isLoading}
                onClick={fillDemoAccount}
                className="w-full min-h-[44px] py-2 px-3 rounded-xl bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 text-xs font-semibold text-emerald-800 flex items-center justify-center gap-2 transition-colors disabled:opacity-50"
              >
                <UserCheck className="h-4 w-4 text-emerald-700 shrink-0" />
                <span>{isLoading ? t.auth.signingIn : t.auth.demoAutofillBtn}</span>
              </button>
            </div>
          )}

          <div className="mt-6 text-center text-xs text-slate-600">
            {t.auth.noAccountYet}{' '}
            <Link
              href="/register"
              className="font-bold text-emerald-800 hover:text-emerald-900 underline underline-offset-2 ml-1"
            >
              {t.auth.registerHere}
            </Link>
          </div>
        </div>

        <div className="mt-6 text-center text-xs text-emerald-200/70 flex items-center justify-center gap-1.5">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          <span>{t.auth.secureBanner}</span>
        </div>
      </div>
    </div>
  );
}
