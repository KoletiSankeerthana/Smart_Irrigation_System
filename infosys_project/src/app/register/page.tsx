'use client';

import React, { useState } from 'react';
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
  Languages, 
  CheckCircle2, 
  AlertCircle, 
  ArrowRight,
  ShieldCheck,
  Check
} from 'lucide-react';
import { useAuth } from '@/lib/authContext';
import { INDIAN_STATES_DISTRICTS } from '@/lib/mockData';
import { LanguageCode } from '@/types';

export default function RegisterPage() {
  const router = useRouter();
  const { register } = useAuth();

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
  const [preferredLanguage, setPreferredLanguage] = useState<LanguageCode>('en');
  const [termsAccepted, setTermsAccepted] = useState(false);

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(false);
  const [serverError, setServerError] = useState('');

  // Update districts when state changes
  const handleStateChange = (newState: string) => {
    setState(newState);
    const districts = INDIAN_STATES_DISTRICTS[newState] || [];
    setDistrict(districts[0] || '');
  };

  // Password strength calculation
  const calculatePasswordStrength = (pass: string) => {
    if (!pass) return { score: 0, label: 'None', color: 'bg-slate-200' };
    let score = 0;
    if (pass.length >= 6) score += 1;
    if (pass.length >= 8) score += 1;
    if (/[A-Z]/.test(pass) || /[0-9]/.test(pass)) score += 1;
    if (/[^A-Za-z0-9]/.test(pass)) score += 1;

    switch (score) {
      case 1:
        return { score: 25, label: 'Weak', color: 'bg-red-500' };
      case 2:
        return { score: 50, label: 'Fair', color: 'bg-amber-500' };
      case 3:
        return { score: 75, label: 'Good', color: 'bg-blue-500' };
      case 4:
      default:
        return { score: 100, label: 'Strong', color: 'bg-emerald-600' };
    }
  };

  const passwordStrength = calculatePasswordStrength(password);

  const validate = () => {
    const err: Record<string, string> = {};

    if (!fullName.trim()) {
      err.fullName = 'Full name is required';
    }

    if (!email.trim()) {
      err.email = 'Email address is required';
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      err.email = 'Please enter a valid email address';
    }

    if (!mobile.trim()) {
      err.mobile = 'Mobile number is required';
    } else if (!/^[6-9]\d{9}$/.test(mobile.replace(/\s+/g, ''))) {
      err.mobile = 'Please enter a valid 10-digit Indian mobile number';
    }

    if (!password) {
      err.password = 'Password is required';
    } else if (password.length < 6) {
      err.password = 'Password must be at least 6 characters';
    }

    if (!confirmPassword) {
      err.confirmPassword = 'Confirmation password is required';
    } else if (password !== confirmPassword) {
      err.confirmPassword = 'Passwords do not match';
    }

    if (!state) {
      err.state = 'Please select your state';
    }

    if (!district) {
      err.district = 'Please select your district';
    }

    if (!termsAccepted) {
      err.terms = 'You must accept the terms of use and agricultural privacy policy';
    }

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
      setServerError(result.error || 'Registration failed. Please try again.');
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#122e1f] via-[#1a422d] to-[#0e2418] flex flex-col justify-center py-10 sm:px-6 lg:px-8 relative overflow-hidden">
      {/* Agricultural grid background */}
      <div className="absolute inset-0 opacity-10 bg-[radial-gradient(#52b788_1px,transparent_1px)] [background-size:24px_24px] pointer-events-none" />

      <div className="sm:mx-auto sm:w-full sm:max-w-xl relative z-10 px-4">
        {/* Header Branding */}
        <div className="text-center mb-6">
          <Link href="/login" className="inline-flex items-center justify-center h-14 w-14 rounded-2xl bg-gradient-to-tr from-emerald-500 to-green-400 shadow-xl mb-3">
            <Droplets className="h-8 w-8 text-emerald-950 fill-current" />
          </Link>
          <h1 className="text-2xl font-black text-white tracking-tight">
            Farmer Registration
          </h1>
          <p className="text-xs text-emerald-200 mt-1">
            Join KrishiJal AI to automate water conservation & monitor field telemetry
          </p>
        </div>

        {/* Card */}
        <div className="bg-white/95 backdrop-blur-md py-8 px-6 sm:px-10 shadow-elevated rounded-3xl border border-white/20">
          {serverError && (
            <div className="mb-4 p-3 rounded-xl bg-red-50 border border-red-200 flex items-start gap-2.5 text-xs text-red-700">
              <AlertCircle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
              <span>{serverError}</span>
            </div>
          )}

          <form onSubmit={handleRegister} className="space-y-4">
            {/* Full Name */}
            <div>
              <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                Farmer Full Name <span className="text-red-500">*</span>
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

            {/* Email and Mobile Number */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                  Email Address <span className="text-red-500">*</span>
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
                  Mobile Number <span className="text-red-500">*</span>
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

            {/* Password and Confirm Password */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                  Password <span className="text-red-500">*</span>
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
                  Confirm Password <span className="text-red-500">*</span>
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

            {/* Password Strength Meter */}
            {password && (
              <div className="space-y-1">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="text-slate-600 font-medium">Password Strength:</span>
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

            {/* State, District and Village Selection */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1">
                  State <span className="text-red-500">*</span>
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
                  District <span className="text-red-500">*</span>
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
                  Village <span className="text-slate-400 text-[10px] font-normal">(Optional)</span>
                </label>
                <input
                  type="text"
                  value={village}
                  onChange={(e) => setVillage(e.target.value)}
                  placeholder="e.g. Navalgund"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                />
              </div>
            </div>

            {/* Preferred Language (English, Hindi, Kannada) */}
            <div>
              <label className="block text-xs font-semibold text-slate-900 uppercase tracking-wide mb-1.5">
                Preferred Interface Language (Sarvam AI Ready)
              </label>
              <div className="grid grid-cols-3 gap-2">
                {[
                  { code: 'en', label: 'English', sub: 'English' },
                  { code: 'hi', label: 'हिन्दी', sub: 'Hindi' },
                  { code: 'kn', label: 'ಕನ್ನಡ', sub: 'Kannada' },
                ].map((l) => (
                  <button
                    key={l.code}
                    type="button"
                    onClick={() => setPreferredLanguage(l.code as LanguageCode)}
                    className={`py-2 px-3 rounded-xl border text-xs font-bold flex flex-col items-center justify-center transition-all ${
                      preferredLanguage === l.code
                        ? 'border-emerald-700 bg-emerald-50 text-emerald-950 shadow-xs ring-1 ring-emerald-600'
                        : 'border-slate-200 text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    <span>{l.label}</span>
                    <span className="text-[10px] font-normal text-slate-500">{l.sub}</span>
                  </button>
                ))}
              </div>
            </div>

            {/* Terms and Conditions Checkbox */}
            <div className="pt-2">
              <label className="flex items-start gap-2.5 cursor-pointer text-xs text-slate-800">
                <input
                  type="checkbox"
                  checked={termsAccepted}
                  onChange={(e) => setTermsAccepted(e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-emerald-700 focus:ring-emerald-600 accent-emerald-700 cursor-pointer"
                />
                <span>
                  I agree to the Terms of Service and consent to soil telemetry and predictive water analytics for agricultural purposes.
                </span>
              </label>
              {errors.terms && <p className="text-red-500 text-xs mt-1">{errors.terms}</p>}
            </div>

            {/* Register Button */}
            <button
              type="submit"
              disabled={isLoading}
              className="w-full mt-4 py-3 px-4 rounded-xl text-sm font-bold bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white shadow-lg shadow-emerald-950/20 flex items-center justify-center gap-2 transition-all transform active:scale-[0.99]"
            >
              {isLoading ? (
                <span>Registering Farmer Profile...</span>
              ) : (
                <>
                  <span>Complete Registration & Go to Dashboard</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </form>

          {/* Login Link */}
          <div className="mt-6 text-center text-xs text-slate-600 pt-4 border-t border-slate-100">
            Already registered with KrishiJal?{' '}
            <Link
              href="/login"
              className="font-bold text-emerald-800 hover:text-emerald-900 underline underline-offset-2 ml-1"
            >
              Log in to your dashboard
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
