'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { WifiOff, RefreshCw, Droplets, Home, AlertTriangle } from 'lucide-react';
import { useTranslation } from '@/lib/languageContext';
import { LanguageSelector } from '@/components/common/LanguageSelector';

export default function OfflinePage() {
  const [isOnline, setIsOnline] = useState(false);
  const { t } = useTranslation();

  useEffect(() => {
    setIsOnline(typeof navigator !== 'undefined' ? navigator.onLine : false);
    const handleOnline = () => setIsOnline(true);
    const handleOffline = () => setIsOnline(false);
    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, []);

  return (
    <div className="min-h-screen bg-[#f8faf8] flex flex-col items-center justify-center p-4 sm:p-6">
      <div className="max-w-md w-full bg-white rounded-3xl p-6 sm:p-8 border border-emerald-900/10 shadow-elevated text-center space-y-5">
        <div className="flex justify-center">
          <LanguageSelector variant="pill" />
        </div>

        <div className="inline-flex items-center justify-center h-16 w-16 rounded-2xl bg-[#163826] text-emerald-300 mx-auto shadow-md">
          {isOnline ? <Droplets className="h-8 w-8" /> : <WifiOff className="h-8 w-8 text-amber-300" />}
        </div>

        <div className="space-y-1.5">
          <h1 className="text-xl font-black text-slate-900">
            {isOnline ? t.offlinePage.connectionRestored : t.offlinePage.currentlyOffline}
          </h1>
          <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
            {isOnline ? t.offlinePage.restoredDesc : t.offlinePage.offlineDesc}
          </p>
        </div>

        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-left text-xs text-amber-900 flex items-start gap-2.5">
          <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold">{t.offlinePage.telemetryPausedTitle}</p>
            <p className="text-[11px] text-amber-800 mt-0.5">
              {t.offlinePage.telemetryPausedDesc}
            </p>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-2.5 pt-1">
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="flex-1 min-h-[44px] px-4 py-2.5 rounded-xl bg-[#163826] hover:bg-emerald-900 text-white text-xs font-bold flex items-center justify-center gap-2 transition-colors"
          >
            <RefreshCw className="h-4 w-4" />
            <span>{t.offlinePage.retryConnection}</span>
          </button>

          <Link
            href="/dashboard"
            className="flex-1 min-h-[44px] px-4 py-2.5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-800 text-xs font-bold flex items-center justify-center gap-2 transition-colors"
          >
            <Home className="h-4 w-4 text-emerald-700" />
            <span>{t.offlinePage.openDashboard}</span>
          </Link>
        </div>
      </div>
    </div>
  );
}
