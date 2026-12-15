'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  Menu,
  Bell,
  CloudSun,
  User,
  CheckCircle2,
  AlertTriangle,
  Sparkles,
  LogOut,
  ChevronDown,
  Bot,
} from 'lucide-react';
import { useAuth } from '@/lib/authContext';
import { useTranslation } from '@/lib/languageContext';
import { LanguageSelector } from '@/components/common/LanguageSelector';
import { apiService } from '@/lib/apiService';
import { fieldDataService } from '@/lib/fieldDataService';
import { mapApiWeatherToCondition } from '@/lib/weatherUtils';
import { AlertNotification, WeatherCondition } from '@/types';

interface HeaderProps {
  onMenuToggle: () => void;
}

export const Header: React.FC<HeaderProps> = ({ onMenuToggle }) => {
  const { user, logout } = useAuth();
  const { lang, t } = useTranslation();
  const [showNotifications, setShowNotifications] = useState(false);
  const [showProfileMenu, setShowProfileMenu] = useState(false);

  const [currentDateFormatted, setCurrentDateFormatted] = useState<string>('');
  const [liveWeather, setLiveWeather] = useState<WeatherCondition | null>(null);
  const [weatherError, setWeatherError] = useState<boolean>(false);
  const [liveAlerts, setLiveAlerts] = useState<AlertNotification[]>([]);
  const [alertsLoaded, setAlertsLoaded] = useState<boolean>(false);

  useEffect(() => {
    const locale = lang === 'hi' ? 'hi-IN' : lang === 'kn' ? 'kn-IN' : 'en-IN';
    try {
      const formatted = new Intl.DateTimeFormat(locale, {
        weekday: 'long',
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      }).format(new Date());
      setCurrentDateFormatted(formatted);
    } catch {
      setCurrentDateFormatted(new Date().toLocaleDateString());
    }
  }, [lang]);

  useEffect(() => {
    let cancelled = false;
    const loadHeaderWeatherAndAlerts = async (syncRemoteFields: boolean = false) => {
      try {
        const synced = syncRemoteFields
          ? await fieldDataService.fetchFieldsFromBackend()
          : fieldDataService.getFields();
        const fieldId = synced?.[0]?.id;
        if (fieldId) {
          const data = await fieldDataService.fetchWeatherForField(fieldId);
          if (!cancelled) {
            setLiveWeather(mapApiWeatherToCondition(data));
            setWeatherError(false);
          }
        }
      } catch {
        if (!cancelled) {
          setLiveWeather(null);
          setWeatherError(true);
        }
      }

      try {
        const alertsData = await apiService.alerts.getActive();
        if (!cancelled) {
          setLiveAlerts(alertsData);
          setAlertsLoaded(true);
        }
      } catch {
        if (!cancelled) {
          setLiveAlerts([]);
          setAlertsLoaded(true);
        }
      }
    };

    loadHeaderWeatherAndAlerts(true);
    const onDataUpdated = () => {
      loadHeaderWeatherAndAlerts(false);
    };
    window.addEventListener('krishijal_data_updated', onDataUpdated);
    return () => {
      cancelled = true;
      window.removeEventListener('krishijal_data_updated', onDataUpdated);
    };
  }, [user?.id]);

  const unreadAlerts = liveAlerts.filter((a) => !a.read);

  return (
    <header className="sticky top-0 z-30 bg-white/95 backdrop-blur-md border-b border-emerald-900/10 px-3 sm:px-6 py-3 shadow-soft">
      <div className="flex items-center justify-between gap-2 sm:gap-4">
        {/* Left Side: Mobile Menu Button & Farmer Greeting */}
        <div className="flex items-center gap-2 sm:gap-3 min-w-0">
          <button
            type="button"
            onClick={onMenuToggle}
            className="lg:hidden min-h-[40px] min-w-[40px] p-2 rounded-xl text-emerald-900 hover:bg-emerald-50 transition-colors flex items-center justify-center shrink-0"
            aria-label={t.nav.menuTitle}
          >
            <Menu className="h-6 w-6" />
          </button>

          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h1 className="text-sm sm:text-lg font-bold text-slate-800 truncate">
                {t.welcome},{' '}
                <span className="text-emerald-800">{user?.fullName?.split(' ')[0] || t.nav.farmerRole}</span>
              </h1>
              <span className="hidden md:inline-flex items-center gap-1 text-[11px] font-semibold bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-full border border-emerald-200 shrink-0">
                <Sparkles className="h-3 w-3 text-emerald-600" />
                {t.nav.aiActive}
              </span>
            </div>
            <p className="text-[11px] sm:text-xs text-slate-500 font-medium truncate">
              {currentDateFormatted ? `${currentDateFormatted} • ` : ''}
              {user?.district || 'Dharwad'}, {user?.state || 'Karnataka'}
            </p>
          </div>
        </div>

        {/* Right Side: Language Selector, Weather pill, AI, Notifications, Profile Menu */}
        <div className="flex items-center gap-1.5 sm:gap-3 shrink-0">
          {/* Persistent Mobile & Desktop Language Switcher */}
          <LanguageSelector variant="pill" />

          {/* Quick Weather Capsule */}
          <Link
            href="/weather"
            className="hidden xl:flex items-center gap-2.5 px-3 py-1.5 rounded-xl bg-gradient-to-r from-emerald-50 to-green-50 border border-emerald-200/80 hover:border-emerald-300 transition-all text-xs font-semibold text-slate-700 shadow-xs"
            title={t.weather}
          >
            <div className="h-7 w-7 rounded-lg bg-emerald-600 text-white flex items-center justify-center">
              <CloudSun className="h-4 w-4" />
            </div>
            <div className="text-left">
              {liveWeather ? (
                <>
                  <div className="flex items-center gap-1.5">
                    <span className="text-emerald-950 font-bold">{liveWeather.currentTemp}°C</span>
                    <span className="text-slate-400 font-normal">|</span>
                    <span className="text-emerald-800">{liveWeather.condition}</span>
                  </div>
                  <div className="text-[10px] text-slate-500 font-normal">
                    {t.overview.rainProb}: {liveWeather.rainfallProbability}% • {t.overview.humidityLabel}: {liveWeather.humidity}%
                  </div>
                </>
              ) : weatherError ? (
                <div className="text-[11px] text-rose-700 font-semibold">{t.common.unavailable}</div>
              ) : (
                <div className="text-[11px] text-slate-500 font-medium">{t.common.loading}</div>
              )}
            </div>
          </Link>

          {/* Landing Page Shortcut */}
          <Link
            href="/"
            className="hidden 2xl:flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-100 hover:bg-emerald-50 text-slate-700 hover:text-emerald-900 text-xs font-semibold border border-slate-200/80 transition-all"
            title={t.nav.landingPage}
          >
            <span>{t.nav.landingPage}</span>
          </Link>

          {/* Quick AI Assistant Shortcut */}
          <Link
            href="/ai-assistant"
            className="hidden sm:flex items-center gap-1.5 px-3 py-2 rounded-xl bg-gradient-to-r from-emerald-800 to-green-700 text-white text-xs font-semibold hover:from-emerald-900 hover:to-green-800 shadow-xs transition-all"
            title={t.aiAssistant}
          >
            <Bot className="h-4 w-4 text-emerald-300" />
            <span className="hidden md:inline">{t.aiAssistant}</span>
          </Link>

          {/* Notifications Dropdown */}
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setShowNotifications(!showNotifications);
                setShowProfileMenu(false);
              }}
              className="relative min-h-[40px] min-w-[40px] p-2 rounded-xl text-slate-600 hover:text-emerald-800 hover:bg-emerald-50 transition-colors border border-transparent hover:border-emerald-100 flex items-center justify-center"
              aria-label={t.alerts}
            >
              <Bell className="h-5 w-5" />
              {unreadAlerts.length > 0 && (
                <span className="absolute top-1 right-1 h-4 min-w-4 px-1 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center ring-2 ring-white">
                  {unreadAlerts.length}
                </span>
              )}
            </button>

            {showNotifications && (
              <div className="absolute right-0 mt-2 w-80 sm:w-96 max-w-[calc(100vw-24px)] bg-white rounded-2xl shadow-elevated border border-slate-100 py-2 z-50">
                <div className="px-4 py-2.5 border-b border-slate-100 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm text-slate-800">{t.alerts}</span>
                    <span className="text-xs bg-red-100 text-red-700 font-semibold px-2 py-0.5 rounded-full">
                      {unreadAlerts.length} {t.nav.newBadge}
                    </span>
                  </div>
                  <Link
                    href="/alerts"
                    onClick={() => setShowNotifications(false)}
                    className="text-xs text-emerald-700 hover:text-emerald-800 font-semibold shrink-0"
                  >
                    {t.nav.viewAll}
                  </Link>
                </div>

                <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                  {liveAlerts.length === 0 ? (
                    <div className="p-4 text-center text-xs text-slate-500">
                      {alertsLoaded ? t.overview.noCriticalAlerts : t.common.loading}
                    </div>
                  ) : (
                    liveAlerts.slice(0, 4).map((alert) => (
                      <div
                        key={alert.id}
                        className={`p-3.5 hover:bg-slate-50 transition-colors text-xs ${
                          !alert.read ? 'bg-emerald-50/40' : ''
                        }`}
                      >
                        <div className="flex items-start gap-2.5">
                          {alert.severity === 'critical' ? (
                            <AlertTriangle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
                          ) : (
                            <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                          )}
                          <div className="flex-1 min-w-0">
                            <p className="font-semibold text-slate-800 leading-tight">{alert.title}</p>
                            <p className="text-slate-600 text-[11px] mt-0.5 line-clamp-2">{alert.message}</p>
                            <div className="flex items-center justify-between mt-1 text-[10px] text-slate-500">
                              <span>{alert.fieldName || t.appShortName}</span>
                              <span>{alert.timestamp}</span>
                            </div>
                          </div>
                        </div>
                      </div>
                    ))
                  )}
                </div>

                <div className="p-2 border-t border-slate-100 text-center">
                  <Link
                    href="/alerts"
                    onClick={() => setShowNotifications(false)}
                    className="block py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-50 rounded-lg transition-colors"
                  >
                    {t.nav.openAlertCenter}
                  </Link>
                </div>
              </div>
            )}
          </div>

          {/* Farmer Profile Menu */}
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setShowProfileMenu(!showProfileMenu);
                setShowNotifications(false);
              }}
              aria-label={t.nav.farmerProfile}
              className="min-h-[40px] flex items-center gap-2 p-1.5 rounded-xl border border-slate-200 hover:border-emerald-300 hover:bg-emerald-50/50 transition-all text-left"
            >
              <div className="h-8 w-8 rounded-lg bg-emerald-800 text-white flex items-center justify-center font-bold text-xs shadow-xs">
                {user?.fullName?.charAt(0) || 'F'}
              </div>
              <div className="hidden md:block text-xs">
                <p className="font-semibold text-slate-800 leading-tight">{user?.fullName || t.nav.farmerRole}</p>
                <p className="text-[10px] text-slate-500">
                  {lang.toUpperCase()} • {t.nav.farmerRole}
                </p>
              </div>
              <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
            </button>

            {showProfileMenu && (
              <div className="absolute right-0 mt-2 w-64 bg-white rounded-2xl shadow-elevated border border-slate-100 py-2 z-50">
                <div className="px-4 py-3 border-b border-slate-100">
                  <p className="font-bold text-sm text-slate-800">{user?.fullName || t.nav.farmerRole}</p>
                  <p className="text-xs text-slate-500">{user?.email || ''}</p>
                  <p className="text-xs text-slate-500 font-mono mt-0.5">{user?.mobile || ''}</p>
                </div>

                <div className="py-1 text-xs">
                  <Link
                    href="/settings"
                    onClick={() => setShowProfileMenu(false)}
                    className="flex items-center gap-2.5 px-4 py-2 hover:bg-slate-50 text-slate-700"
                  >
                    <User className="h-4 w-4 text-emerald-700" />
                    <span>{t.settingsPage.pageTitle}</span>
                  </Link>
                </div>

                <div className="pt-1 border-t border-slate-100">
                  <button
                    type="button"
                    onClick={() => {
                      setShowProfileMenu(false);
                      logout();
                    }}
                    className="w-full flex items-center gap-2.5 px-4 py-2 hover:bg-red-50 text-red-600 text-xs font-semibold"
                  >
                    <LogOut className="h-4 w-4" />
                    <span>{t.logout}</span>
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};
