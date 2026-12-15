'use client';

import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { Download, WifiOff, X, Smartphone, Monitor, CheckCircle2, Share, MoreVertical } from 'lucide-react';
import { useTranslation } from '@/lib/languageContext';

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>;
}

interface PwaContextType {
  isOnline: boolean;
  isStandalone: boolean;
  canInstall: boolean;
  swRegistered: boolean;
  lastSyncedAt: string | null;
  promptInstall: () => Promise<void>;
  openInstallGuide: () => void;
  markSynced: () => void;
}

const PwaContext = createContext<PwaContextType>({
  isOnline: true,
  isStandalone: false,
  canInstall: false,
  swRegistered: false,
  lastSyncedAt: null,
  promptInstall: async () => {},
  openInstallGuide: () => {},
  markSynced: () => {},
});

export const usePwa = () => useContext(PwaContext);

export const PwaProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { t } = useTranslation();
  const [isOnline, setIsOnline] = useState<boolean>(true);
  const [isStandalone, setIsStandalone] = useState<boolean>(false);
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [swRegistered, setSwRegistered] = useState<boolean>(false);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);
  const [showGuideModal, setShowGuideModal] = useState<boolean>(false);
  const [dismissedBanner, setDismissedBanner] = useState<boolean>(false);

  const markSynced = useCallback(() => {
    const nowIso = new Date().toISOString();
    setLastSyncedAt(nowIso);
    try {
      localStorage.setItem('krishijal_last_sync_utc', nowIso);
    } catch {}
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;

    setIsOnline(navigator.onLine);
    try {
      const savedSync = localStorage.getItem('krishijal_last_sync_utc');
      if (savedSync) setLastSyncedAt(savedSync);
    } catch {}

    const checkStandalone = () => {
      const mediaStandalone = window.matchMedia?.('(display-mode: standalone)')?.matches;
      const iosStandalone = (window.navigator as any).standalone === true;
      setIsStandalone(Boolean(mediaStandalone || iosStandalone));
    };
    checkStandalone();

    const handleOnline = () => {
      setIsOnline(true);
      markSynced();
    };
    const handleOffline = () => setIsOnline(false);

    const handleBeforeInstallPrompt = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
    };

    const handleAppInstalled = () => {
      setDeferredPrompt(null);
      setIsStandalone(true);
      setShowGuideModal(false);
    };

    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    window.addEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
    window.addEventListener('appinstalled', handleAppInstalled);

    // Register Service Worker
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker
        .register('/sw.js', { scope: '/' })
        .then((reg) => {
          setSwRegistered(true);
          reg.update().catch(() => {});
        })
        .catch((err) => {
          console.warn('Service worker registration failed:', err);
          setSwRegistered(false);
        });
    }

    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
      window.removeEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
      window.removeEventListener('appinstalled', handleAppInstalled);
    };
  }, [markSynced]);

  const promptInstall = useCallback(async () => {
    if (deferredPrompt) {
      try {
        await deferredPrompt.prompt();
        const choice = await deferredPrompt.userChoice;
        if (choice.outcome === 'accepted') {
          setDeferredPrompt(null);
          setIsStandalone(true);
        }
      } catch (err) {
        console.warn('Install prompt failed:', err);
        setShowGuideModal(true);
      }
    } else {
      setShowGuideModal(true);
    }
  }, [deferredPrompt]);

  const openInstallGuide = useCallback(() => {
    setShowGuideModal(true);
  }, []);

  return (
    <PwaContext.Provider
      value={{
        isOnline,
        isStandalone,
        canInstall: Boolean(deferredPrompt),
        swRegistered,
        lastSyncedAt,
        promptInstall,
        openInstallGuide,
        markSynced,
      }}
    >
      {/* Global Offline / Stale Telemetry Warning Banner */}
      {!isOnline && (
        <div
          role="status"
          className="sticky top-0 z-50 bg-amber-950 text-amber-50 px-4 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2 border-b border-amber-700"
        >
          <div className="flex items-center gap-2">
            <WifiOff className="h-4 w-4 text-amber-300 shrink-0" />
            <span>
              <strong>{t.common.offline}:</strong> {t.offlinePage.offlineDesc}
              {lastSyncedAt ? ` (${t.common.lastSync}: ${new Date(lastSyncedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })})` : ''}.
            </span>
          </div>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="px-2.5 py-1 rounded-lg bg-amber-800 hover:bg-amber-700 text-white font-bold text-[11px]"
          >
            {t.common.retry}
          </button>
        </div>
      )}

      {/* Install Prompt Banner (when browser offers native A2HS and not yet installed) */}
      {isOnline && !isStandalone && deferredPrompt && !dismissedBanner && (
        <div className="bg-[#163826] text-white px-4 py-2 text-xs flex items-center justify-between gap-3 border-b border-emerald-800">
          <div className="flex items-center gap-2 min-w-0">
            <Smartphone className="h-4 w-4 text-emerald-300 shrink-0" />
            <span className="truncate font-medium">
              Install <strong>KrishiJal</strong> on your device for instant home-screen access.
            </span>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={promptInstall}
              className="min-h-[34px] px-3 py-1 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-emerald-950 font-bold text-[11px] flex items-center gap-1"
            >
              <Download className="h-3.5 w-3.5" />
              <span>Install App</span>
            </button>
            <button
              type="button"
              onClick={() => setDismissedBanner(true)}
              aria-label="Dismiss install prompt"
              className="p-1 text-emerald-200 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {children}

      {/* Manual Install Instructions Modal */}
      {showGuideModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-5 sm:p-6 shadow-2xl border border-emerald-900/10 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <div className="h-8 w-8 rounded-lg bg-[#163826] text-emerald-300 flex items-center justify-center">
                  <Smartphone className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">{t.nav.installApp}</h3>
                  <p className="text-[11px] text-slate-500">{t.appTagline}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setShowGuideModal(false)}
                className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {isStandalone ? (
              <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-700 shrink-0" />
                <span>KrishiJal is already running in standalone installed PWA mode.</span>
              </div>
            ) : (
              <div className="space-y-3 text-xs text-slate-700">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  <p className="font-bold text-slate-900 flex items-center gap-1.5">
                    <MoreVertical className="h-3.5 w-3.5 text-emerald-700" />
                    Android Chrome / Brave / Edge
                  </p>
                  <p>
                    Tap the browser <strong>Menu (⋮)</strong> in the top-right corner and select{' '}
                    <strong>&quot;Add to Home screen&quot;</strong> or <strong>&quot;Install app&quot;</strong>.
                  </p>
                </div>

                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  <p className="font-bold text-slate-900 flex items-center gap-1.5">
                    <Share className="h-3.5 w-3.5 text-emerald-700" />
                    iPhone / iPad (Safari)
                  </p>
                  <p>
                    Tap the <strong>Share</strong> icon in Safari, scroll down, and tap{' '}
                    <strong>&quot;Add to Home Screen&quot;</strong>.
                  </p>
                </div>

                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  <p className="font-bold text-slate-900 flex items-center gap-1.5">
                    <Monitor className="h-3.5 w-3.5 text-emerald-700" />
                    Desktop Chrome / Edge
                  </p>
                  <p>
                    Click the <strong>Install KrishiJal</strong> icon in the address bar or open browser settings →{' '}
                    <strong>&quot;Install KrishiJal&quot;</strong>.
                  </p>
                </div>
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              {deferredPrompt && (
                <button
                  type="button"
                  onClick={promptInstall}
                  className="min-h-[40px] px-4 py-2 rounded-xl bg-[#163826] hover:bg-emerald-900 text-white text-xs font-bold flex items-center gap-1.5"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Install Now</span>
                </button>
              )}
              <button
                type="button"
                onClick={() => setShowGuideModal(false)}
                className="min-h-[40px] px-4 py-2 rounded-xl border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-bold"
              >
                {t.common.close}
              </button>
            </div>
          </div>
        </div>
      )}
    </PwaContext.Provider>
  );
};
