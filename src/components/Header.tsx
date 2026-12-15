'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  Menu,
  Bell,
  CloudSun,
  User,
  ChevronDown,
  Languages,
  LogOut,
  Check,
  AlertTriangle,
  CheckCircle2,
  Sparkles
} from 'lucide-react';
import { useAuth } from '@/lib/authContext';
import { INITIAL_ALERTS } from '@/lib/mockData';
import { fieldDataService } from '@/lib/fieldDataService';
import { mapApiWeatherToCondition } from '@/lib/weatherUtils';
import { LanguageCode, WeatherCondition } from '@/types';

interface HeaderProps {
  onMenuToggle: () => void;
  weather?: WeatherCondition;
}

export const Header: React.FC<HeaderProps> = ({ onMenuToggle, weather }) => {
  const { user, logout, updateLanguage } = useAuth();
  const [showNotifications, setShowNotifications] = useState(false);
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  const [showLanguageMenu, setShowLanguageMenu] = useState(false);

  const [fetchedWeather, setFetchedWeather] = useState<WeatherCondition | null>(null);
  const activeWeather = weather || fetchedWeather;
  const lang: LanguageCode = user?.preferredLanguage || 'en';
  const unreadAlerts = INITIAL_ALERTS.filter(a => !a.read);

  // Formatted date calculated via useEffect after mount to prevent unstable value during SSR/hydration
  const [currentDateFormatted, setCurrentDateFormatted] = useState<string>('');

  useEffect(() => {
    try {
      const formatted = new Intl.DateTimeFormat('en-IN', {
        weekday: 'short',
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      }).format(new Date());
      setCurrentDateFormatted(formatted);
    } catch {
      setCurrentDateFormatted(new Date().toLocaleDateString());
    }

    if (!weather) {
      fieldDataService
        .syncFieldsFromBackend()
        .then((synced) => fieldDataService.fetchWeatherForField(synced?.[0]?.id || 'fld-01'))
        .then((data) => setFetchedWeather(mapApiWeatherToCondition(data)))
        .catch(() => setFetchedWeather(null));
    }
  }, [weather]);

  return (
    <header className="sticky top-0 z-30 bg-white/95 backdrop-blur-md border-b border-emerald-900/10 px-4 sm:px-6 py-3 shadow-soft">
      <div className="flex items-center justify-between gap-3">
        {/* Left Side: Mobile Menu Button & Title */}
        <div className="flex items-center gap-3">
          <button
            onClick={onMenuToggle}
            className="lg:hidden p-2 rounded-xl text-emerald-900 hover:bg-emerald-50 transition-colors"
            aria-label="Toggle navigation menu"
          >
            <Menu className="h-6 w-6" />
          </button>

          <div>
            <div className="flex items-center gap-2">
              <span className="font-extrabold text-base sm:text-lg text-slate-900 tracking-tight">
                Smart Irrigation
              </span>
              <span className="hidden sm:inline-flex items-center gap-1 text-[10px] font-bold bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-full border border-emerald-200">
                <Sparkles className="h-3 w-3 text-emerald-600" />
                AI Active
              </span>
            </div>
            <p className="text-[11px] text-slate-500 font-medium hidden sm:block">
              {currentDateFormatted ? `${currentDateFormatted} • ` : ''}{user?.district || 'Dharwad'}, {user?.state || 'Karnataka'}
            </p>
          </div>
        </div>

        {/* Right Side: DB status, Weather pill, Language, Notifications, Farmer Profile */}
        <div className="flex items-center gap-2 sm:gap-3">
          {/* PostgreSQL Connection Pill */}
          <div className="hidden xl:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-700">
            <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
            <span>PostgreSQL: krishijal_db</span>
          </div>

          {/* Quick Weather Capsule */}
          <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-emerald-50/80 border border-emerald-200/80 text-xs font-semibold text-slate-700">
            <CloudSun className="h-4 w-4 text-emerald-700" />
            {activeWeather ? (
              <>
                <span>{activeWeather.currentTemp}°C</span>
                <span className="text-slate-300">|</span>
                <span className="text-emerald-800">{activeWeather.condition}</span>
              </>
            ) : (
              <span className="text-slate-500">Live Weather</span>
            )}
          </div>

          {/* KrishiJal AI Assistant Shortcut */}
          <Link
            href="/ai-assistant"
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-gradient-to-r from-emerald-700 to-green-600 text-white text-xs font-semibold hover:from-emerald-800 hover:to-green-700 shadow-xs transition-all"
            title="Ask KrishiJal AI Assistant"
          >
            <Sparkles className="h-3.5 w-3.5 animate-pulse text-amber-200" />
            <span className="hidden sm:inline">AI Assistant</span>
          </Link>

          {/* Language Selection Dropdown */}
          <div className="relative">
            <button
              onClick={() => {
                setShowLanguageMenu(!showLanguageMenu);
                setShowNotifications(false);
                setShowProfileMenu(false);
              }}
              className="flex items-center gap-1.5 p-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 transition-colors"
              title="Change Language"
            >
              <Languages className="h-4 w-4 text-emerald-700" />
              <span className="hidden sm:inline uppercase text-[11px]">{lang}</span>
              <ChevronDown className="h-3 w-3 text-slate-400" />
            </button>

            {showLanguageMenu && (
              <div className="absolute right-0 mt-2 w-44 bg-white rounded-2xl shadow-elevated border border-slate-100 py-1.5 z-50 animate-in fade-in">
                <p className="px-3 py-1.5 text-[10px] font-bold text-slate-400 uppercase tracking-wider">Select Language</p>
                {[
                  { code: 'en', label: 'English' },
                  { code: 'hi', label: 'हिन्दी (Hindi)' },
                  { code: 'kn', label: 'ಕನ್ನಡ (Kannada)' },
                ].map((l) => (
                  <button
                    key={l.code}
                    onClick={() => {
                      updateLanguage(l.code as LanguageCode);
                      setShowLanguageMenu(false);
                    }}
                    className={`w-full px-3 py-2 text-xs flex items-center justify-between text-left hover:bg-emerald-50 ${lang === l.code ? 'font-bold text-emerald-900 bg-emerald-50/60' : 'text-slate-700'
                      }`}
                  >
                    <span>{l.label}</span>
                    {lang === l.code && <Check className="h-3.5 w-3.5 text-emerald-700" />}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Notification Bell with Badge */}
          <div className="relative">
            <button
              onClick={() => {
                setShowNotifications(!showNotifications);
                setShowProfileMenu(false);
                setShowLanguageMenu(false);
              }}
              className="relative p-2 rounded-xl text-slate-600 hover:text-emerald-800 hover:bg-emerald-50 border border-slate-200 transition-colors"
              aria-label="Alerts"
            >
              <Bell className="h-4.5 w-4.5" />
              {unreadAlerts.length > 0 && (
                <span className="absolute -top-1 -right-1 h-4 min-w-4 px-1 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center ring-2 ring-white">
                  {unreadAlerts.length}
                </span>
              )}
            </button>

            {/* Notifications Popover */}
            {showNotifications && (
              <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white rounded-2xl shadow-elevated border border-slate-100 py-2 z-50 animate-in fade-in">
                <div className="px-4 py-2 border-b border-slate-100 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-xs text-slate-900">Notifications</span>
                    <span className="text-[10px] bg-red-100 text-red-800 font-bold px-2 py-0.5 rounded-full">
                      {unreadAlerts.length} New
                    </span>
                  </div>
                  <button
                    onClick={() => setShowNotifications(false)}
                    className="text-xs text-emerald-800 font-bold hover:underline"
                  >
                    Close
                  </button>
                </div>

                <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                  {INITIAL_ALERTS.map((alert) => (
                    <div
                      key={alert.id}
                      className={`p-3 hover:bg-slate-50 transition-colors text-xs ${!alert.read ? 'bg-emerald-50/30' : ''
                        }`}
                    >
                      <div className="flex items-start gap-2.5">
                        {alert.severity === 'critical' ? (
                          <AlertTriangle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
                        ) : (
                          <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                        )}
                        <div className="flex-1">
                          <p className="font-bold text-slate-900 leading-tight">{alert.title}</p>
                          <p className="text-slate-600 text-[11px] mt-0.5">{alert.message}</p>
                          <div className="flex items-center justify-between mt-1 text-[10px] text-slate-400">
                            <span>{alert.fieldName || 'System'}</span>
                            <span>{alert.timestamp}</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Farmer Profile Section */}
          <div className="relative">
            <button
              onClick={() => {
                setShowProfileMenu(!showProfileMenu);
                setShowNotifications(false);
                setShowLanguageMenu(false);
              }}
              className="flex items-center gap-2 p-1.5 pl-2 rounded-xl border border-slate-200 hover:border-emerald-300 hover:bg-emerald-50/40 transition-all text-left"
            >
              {/* Profile Picture Placeholder */}
              <div className="h-8 w-8 rounded-full bg-emerald-800 text-white flex items-center justify-center font-bold text-xs shadow-xs">
                {user?.fullName?.charAt(0) || 'R'}
              </div>
              <div className="hidden sm:block text-xs">
                <p className="font-bold text-slate-900 leading-tight">{user?.fullName || 'Rajesh Patel'}</p>
                <p className="text-[10px] text-slate-500">{user?.district || 'Dharwad'}</p>
              </div>
              <ChevronDown className="h-3 w-3 text-slate-400" />
            </button>

            {/* Profile Menu Dropdown */}
            {showProfileMenu && (
              <div className="absolute right-0 mt-2 w-60 bg-white rounded-2xl shadow-elevated border border-slate-100 py-2 z-50 animate-in fade-in">
                <div className="px-4 py-2.5 border-b border-slate-100">
                  <p className="font-bold text-xs text-slate-900">{user?.fullName || 'Rajesh Patel'}</p>
                  <p className="text-[11px] text-slate-500">{user?.email || 'demo.farmer@example.com'}</p>
                  <p className="text-[11px] text-emerald-800 font-semibold mt-0.5">{user?.district || 'Dharwad'}, {user?.state || 'Karnataka'}</p>
                </div>

                <div className="py-1">
                  <button
                    onClick={() => {
                      setShowProfileMenu(false);
                      logout();
                    }}
                    className="w-full flex items-center gap-2 px-4 py-2 hover:bg-red-50 text-red-600 text-xs font-bold transition-colors"
                  >
                    <LogOut className="h-4 w-4" />
                    <span>Logout</span>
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

export default Header;

