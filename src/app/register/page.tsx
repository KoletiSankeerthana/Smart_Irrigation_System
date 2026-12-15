'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  Droplets,
  User,
  Mail,
  Phone,
  Lock,
  Eye,
  EyeOff,
  MapPin,
  AlertCircle,
  ArrowRight,
} from 'lucide-react';
import { useAuth } from '@/lib/authContext';
import { useTranslation } from '@/lib/languageContext';
import { LanguageSelector } from '@/components/common/LanguageSelector';
import { INDIAN_STATES_DISTRICTS } from '@/lib/mockData';
import { SUPPORTED_LANGUAGES } from '@/lib/i18n';
import { LanguageCode } from '@/types';

export default function RegisterPage() {
  const router = useRouter();
  const { register } = useAuth();
  const { lang, t, setLanguage } = useTranslation();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [mobile, setMobile] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [state, setState] = useState('Karnataka');
  const [district, setDistrict] = useState('Dharwad');
  const [village, setVillage] = useState('');
  const [preferredLanguage, setPreferredLanguage] = useState<LanguageCode>(lang);
  const [termsAccepted, setTermsAccepted] = useState(false);

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(false);
  const [serverError, setServerError] = useState('');

  useEffect(() => {
    setPreferredLanguage(lang);
  }, [lang]);

  const handleStateChange = (newState: string) => {
    setState(newState);
    const districts = INDIAN_STATES_DISTRICTS[newState] || [];
    setDistrict(districts[0] || '');
  };

  const calculatePasswordStrength = (pass: string) => {
    if (!pass) return { score: 0, label: t.auth.strengthNone, color: 'bg-slate-200' };
    let score = 0;
    if (pass.length >= 6) score += 1;
    if (pass.length >= 8) score += 1;
    if (/[A-Z]/.test(pass) || /[0-9]/.test(pass)) score += 1;
    if (/[^A-Za-z0-9]/.test(pass)) score += 1;

    switch (score) {
      case 1:
        return { score: 25, label: t.auth.strengthWeak, color: 'bg-red-500' };
      case 2:
        return { score: 50, label: t.auth.strengthFair, color: 'bg-amber-500' };
      case 3:
        return { score: 75, label: t.auth.strengthGood, color: 'bg-blue-500' };
      case 4:
      default:
        return { score: 100, label: t.auth.strengthStrong, color: 'bg-emerald-600' };
    }
  };

  const passwordStrength = calculatePasswordStrength(password);

  const validate = () => {
    const err: Record<string, string> = {};

    if (!fullName.trim()) err.fullName = t.auth.valFullName;
    if (!email.trim()) {
      err.email = t.auth.valEmailReq;
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      err.email = t.auth.valEmailInvalid;
    }

    if (!mobile.trim()) {
      err.mobile = t.auth.valMobileReq;
    } else if (!/^[6-9]\d{9}$/.test(mobile.replace(/\s+/g, ''))) {
      err.mobile = t.auth.valMobileInvalid;
    }

    if (!password) {
      err.password = t.auth.validationPasswordRequired;
    } else if (password.length < 6) {
      err.password = t.auth.validationPasswordMin;
    }

    if (!confirmPassword) {
      err.confirmPassword = t.auth.valConfirmReq;
    } else if (password !== confirmPassword) {
      err.confirmPassword = t.auth.valPasswordMismatch;
    }

    if (!state) err.state = t.auth.valStateReq;
    if (!district) err.district = t.auth.valDistrictReq;
    if (!termsAccepted) err.terms = t.auth.valTermsReq;

    setErrors(err);
    return Object.keys(err).length === 0;
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setServerError('');

    if (!validate()) return;

    setIsLoading(true);
    const result = await register({
      fullName,
      email,
      mobile,
      password,
      state,
      district,
      village: village.trim() || undefined,
      preferredLanguage,
    });
    setIsLoading(false);

    if (result.success) {
      router.push('/dashboard');
    } else {
      setServerError(result.error || t.auth.loginFailed);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#122e1f] via-[#1a422d] to-[#0e2418] flex flex-col justify-center py-10 sm:px-6 lg:px-8 relative overflow-hidden">
      <div className="absolute inset-0 opacity-10 bg-[radial-gradient(#52b788_1px,transparent_1px)] [background-size:24px_24px] pointer-events-none" />

      <div className="sm:mx-auto sm:w-full sm:max-w-xl relative z-10 px-4">
        <div className="flex justify-center mb-4">
          <LanguageSelector variant="dark" />
        </div>

        <div className="text-center mb-6">
          <Link
            href="/login"
            className="inline-flex items-center justify-center h-14 w-14 rounded-2xl bg-gradient-to-tr from-emerald-500 to-green-400 shadow-xl mb-3"
          >
            <Droplets className="h-8 w-8 text-emerald-950 fill-current" />
          </Link>
          <h1 className="text-2xl font-black text-white tracking-tight">{t.auth.registerHeading}</h1>
          <p className="text-xs text-emerald-200 mt-1">{t.auth.registerSubtitle}</p>
        </div>

        <div className="bg-white/95 backdrop-blur-md py-8 px-6 sm:px-10 shadow-elevated rounded-3xl border border-white/20">
          {serverError && (
            <div className="mb-4 p-3 rounded-xl bg-red-50 border border-red-200 flex items-start gap-2.5 text-xs text-red-700">
              <AlertCircle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
              <span>{serverError}</span>
            </div>
          )}

          <form onSubmit={handleRegister} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                {t.auth.fullName} <span className="text-red-500">*</span>
              </label>
              <div className="relative">
                <User className="h-4 w-4 text-slate-600 absolute left-3.5 top-3" />
                <input
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className={`w-full pl-10 pr-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${
                    errors.fullName ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                  }`}
                />
              </div>
              {errors.fullName && <p className="text-red-500 text-xs mt-1">{errors.fullName}</p>}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                  {t.auth.emailAddress} <span className="text-red-500">*</span>
                </label>
                <div className="relative">
                  <Mail className="h-4 w-4 text-slate-600 absolute left-3.5 top-3" />
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className={`w-full pl-10 pr-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${
                      errors.email ? 'border-red-500' : 'border-slate-300 focus:border-emerald-600'
                    }`}
                  />
                </div>
                {errors.email && <p className="text-red-500 text-xs mt-1">{errors.email}</p>}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                  {t.auth.mobileNumber} <span className="text-red-500">*</span>
                </label>
                <div className="relative">
                  <Phone className="h-4 w-4 text-slate-600 absolute left-3.5 top-3" />
                  <input
                    type="tel"
                    value={mobile}
                    onChange={(e) => setMobile(e.target.value)}
                    maxLength={10}
                    className={`w-full pl-10 pr-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${
                      errors.mobile ? 'border-red-500' : 'border-slate-300 focus:border-emerald-600'
                    }`}
                  />
                </div>
                {errors.mobile && <p className="text-red-500 text-xs mt-1">{errors.mobile}</p>}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                  {t.auth.password} <span className="text-red-500">*</span>
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-slate-600 absolute left-3.5 top-3" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className={`w-full pl-10 pr-10 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${
                      errors.password ? 'border-red-500' : 'border-slate-300 focus:border-emerald-600'
                    }`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-3 text-slate-600 hover:text-slate-800"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {errors.password && <p className="text-red-500 text-xs mt-1">{errors.password}</p>}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                  {t.auth.confirmPassword} <span className="text-red-500">*</span>
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-slate-600 absolute left-3.5 top-3" />
                  <input
                    type={showConfirmPassword ? 'text' : 'password'}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className={`w-full pl-10 pr-10 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${
                      errors.confirmPassword ? 'border-red-500' : 'border-slate-300 focus:border-emerald-600'
                    }`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                    className="absolute right-3 top-3 text-slate-600 hover:text-slate-800"
                  >
                    {showConfirmPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {errors.confirmPassword && <p className="text-red-500 text-xs mt-1">{errors.confirmPassword}</p>}
              </div>
            </div>

            {password && (
              <div className="space-y-1">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="text-slate-600 font-medium">{t.auth.password}:</span>
                  <span className="font-semibold text-slate-900">{passwordStrength.label}</span>
                </div>
                <div className="h-1.5 w-full bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full ${passwordStrength.color} transition-all duration-300`}
                    style={{ width: `${passwordStrength.score}%` }}
                  />
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                  {t.auth.state} <span className="text-red-500">*</span>
                </label>
                <div className="relative">
                  <MapPin className="h-4 w-4 text-slate-600 absolute left-3.5 top-3 pointer-events-none" />
                  <select
                    value={state}
                    onChange={(e) => handleStateChange(e.target.value)}
                    className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                  >
                    {Object.keys(INDIAN_STATES_DISTRICTS).map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                  {t.auth.district} <span className="text-red-500">*</span>
                </label>
                <select
                  value={district}
                  onChange={(e) => setDistrict(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                >
                  {(INDIAN_STATES_DISTRICTS[state] || []).map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                  {t.auth.villageOptional}
                </label>
                <input
                  type="text"
                  value={village}
                  onChange={(e) => setVillage(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1.5">
                {t.auth.preferredLanguage}
              </label>
              <div className="grid grid-cols-3 gap-2">
                {SUPPORTED_LANGUAGES.map((l) => (
                  <button
                    key={l.code}
                    type="button"
                    onClick={() => {
                      setPreferredLanguage(l.code);
                      setLanguage(l.code);
                    }}
                    className={`min-h-[44px] py-2 px-3 rounded-xl border text-xs font-bold flex flex-col items-center justify-center transition-all ${
                      preferredLanguage === l.code
                        ? 'border-emerald-700 bg-emerald-50 text-emerald-950 shadow-xs ring-1 ring-emerald-600'
                        : 'border-slate-200 text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    <span>{l.nativeLabel}</span>
                    <span className="text-[10px] font-normal text-slate-500">{l.label}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="pt-2">
              <label className="flex items-start gap-2.5 cursor-pointer text-xs text-slate-800">
                <input
                  type="checkbox"
                  checked={termsAccepted}
                  onChange={(e) => setTermsAccepted(e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-emerald-700 focus:ring-emerald-600 accent-emerald-700 cursor-pointer"
                />
                <span>
                  {t.auth.termsPrefix} {t.auth.termsLink}
                </span>
              </label>
              {errors.terms && <p className="text-red-500 text-xs mt-1">{errors.terms}</p>}
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full min-h-[44px] mt-4 py-3 px-4 rounded-xl text-sm font-bold bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white shadow-lg shadow-emerald-950/20 flex items-center justify-center gap-2 transition-all"
            >
              {isLoading ? (
                <span>{t.auth.creatingAccount}</span>
              ) : (
                <>
                  <span>{t.auth.createAccountBtn}</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </form>

          <div className="mt-6 text-center text-xs text-slate-600 pt-4 border-t border-slate-100">
            {t.auth.alreadyHaveAccount}{' '}
            <Link
              href="/login"
              className="font-bold text-emerald-800 hover:text-emerald-900 underline underline-offset-2 ml-1"
            >
              {t.auth.signInLink}
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
