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
  Bot
} from 'lucide-react';
import { useAuth } from '@/lib/authContext';
import { INITIAL_WEATHER, INITIAL_ALERTS } from '@/lib/mockData';
import { TRANSLATIONS } from '@/lib/translations';

interface HeaderProps {
  onMenuToggle: () => void;
}

export const Header: React.FC<HeaderProps> = ({ onMenuToggle }) => {
  const { user, logout } = useAuth();
  const [showNotifications, setShowNotifications] = useState(false);
  const [showProfileMenu, setShowProfileMenu] = useState(false);

  const lang = user?.preferredLanguage || 'en';
  const t = TRANSLATIONS[lang] || TRANSLATIONS.en;

  // Format today's date safely in useEffect to prevent Next.js unstable value new Date() error
  const [currentDateFormatted, setCurrentDateFormatted] = useState<string>('');

  useEffect(() => {
    try {
      const formatted = new Intl.DateTimeFormat('en-IN', {
        weekday: 'long',
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      }).format(new Date());
      setCurrentDateFormatted(formatted);
    } catch {
      setCurrentDateFormatted(new Date().toLocaleDateString());
    }
  }, []);

  const unreadAlerts = INITIAL_ALERTS.filter(a => !a.read);

  return (
    <header className="sticky top-0 z-30 bg-white/95 backdrop-blur-md border-b border-emerald-900/10 px-4 sm:px-6 py-3.5 shadow-soft">
      <div className="flex items-center justify-between gap-4">
        {/* Left Side: Mobile Menu Button & Farmer Greeting */}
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
              <h1 className="text-base sm:text-lg font-bold text-slate-800">
                {t.welcome}, <span className="text-emerald-800">{user?.fullName?.split(' ')[0] || 'Rajesh'}</span>
              </h1>
              <span className="hidden md:inline-flex items-center gap-1 text-[11px] font-semibold bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-full border border-emerald-200">
                <Sparkles className="h-3 w-3 text-emerald-600" />
                AI Active
              </span>
            </div>
            <p className="text-xs text-slate-500 font-medium">
              {currentDateFormatted ? `${currentDateFormatted} • ` : ''}{user?.district || 'Dharwad'}, {user?.state || 'Karnataka'}
            </p>
          </div>
        </div>

        {/* Right Side: Weather pill, Notifications, Profile Menu */}
        <div className="flex items-center gap-2 sm:gap-4">
          {/* Quick Weather Capsule */}
          <Link
            href="/weather"
            className="hidden sm:flex items-center gap-2.5 px-3 py-1.5 rounded-xl bg-gradient-to-r from-emerald-50 to-green-50 border border-emerald-200/80 hover:border-emerald-300 transition-all text-xs font-semibold text-slate-700 shadow-xs"
            title="View full weather forecast"
          >
            <div className="h-7 w-7 rounded-lg bg-emerald-600 text-white flex items-center justify-center">
              <CloudSun className="h-4 w-4" />
            </div>
            <div className="text-left">
              <div className="flex items-center gap-1.5">
                <span className="text-emerald-950 font-bold">{INITIAL_WEATHER.currentTemp}°C</span>
                <span className="text-slate-400 font-normal">|</span>
                <span className="text-emerald-800">{INITIAL_WEATHER.condition}</span>
              </div>
              <div className="text-[10px] text-slate-500 font-normal">
                Rain: {INITIAL_WEATHER.rainfallProbability}% • RH: {INITIAL_WEATHER.humidity}%
              </div>
            </div>
          </Link>

          {/* Landing Page Shortcut */}
          <Link
            href="/"
            className="hidden sm:flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-100 hover:bg-emerald-50 text-slate-700 hover:text-emerald-900 text-xs font-semibold border border-slate-200/80 transition-all"
            title="View Public Landing Page"
          >
            <span>Landing Page</span>
          </Link>

          {/* Quick AI Assistant Shortcut */}
          <Link
            href="/ai-assistant"
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-gradient-to-r from-emerald-800 to-green-700 text-white text-xs font-semibold hover:from-emerald-900 hover:to-green-800 shadow-xs transition-all"
            title="Ask KrishiJal AI Assistant"
          >
            <Bot className="h-4 w-4 text-emerald-300" />
            <span className="hidden md:inline">AI Assistant</span>
          </Link>

          {/* Notifications Dropdown */}
          <div className="relative">
            <button
              onClick={() => {
                setShowNotifications(!showNotifications);
                setShowProfileMenu(false);
              }}
              className="relative p-2.5 rounded-xl text-slate-600 hover:text-emerald-800 hover:bg-emerald-50 transition-colors border border-transparent hover:border-emerald-100"
              aria-label="Alerts and notifications"
            >
              <Bell className="h-5 w-5" />
              {unreadAlerts.length > 0 && (
                <span className="absolute top-1.5 right-1.5 h-4 min-w-4 px-1 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center ring-2 ring-white">
                  {unreadAlerts.length}
                </span>
              )}
            </button>

            {/* Notification Menu Popup */}
            {showNotifications && (
              <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white rounded-2xl shadow-elevated border border-slate-100 py-2 z-50 animate-in fade-in slide-in-from-top-2">
                <div className="px-4 py-2.5 border-b border-slate-100 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm text-slate-800">{t.alerts}</span>
                    <span className="text-xs bg-red-100 text-red-700 font-semibold px-2 py-0.5 rounded-full">
                      {unreadAlerts.length} New
                    </span>
                  </div>
                  <Link
                    href="/alerts"
                    onClick={() => setShowNotifications(false)}
                    className="text-xs text-emerald-700 hover:text-emerald-800 font-semibold"
                  >
                    View All
                  </Link>

          {/* Landing Page Shortcut */}
          <Link
            href="/"
            className="hidden sm:flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-100 hover:bg-emerald-50 text-slate-700 hover:text-emerald-900 text-xs font-semibold border border-slate-200/80 transition-all"
            title="View Public Landing Page"
          >
            <span>Landing Page</span>
          </Link>

          {/* Quick AI Assistant Shortcut */}
          <Link
            href="/ai-assistant"
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-gradient-to-r from-emerald-800 to-green-700 text-white text-xs font-semibold hover:from-emerald-900 hover:to-green-800 shadow-xs transition-all"
            title="Ask KrishiJal AI Assistant"
          >
            <Bot className="h-4 w-4 text-emerald-300" />
            <span className="hidden md:inline">AI Assistant</span>
          </Link>
                </div>

                <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                  {INITIAL_ALERTS.slice(0, 4).map((alert) => (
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
                        <div className="flex-1">
                          <p className="font-semibold text-slate-800 leading-tight">{alert.title}</p>
                          <p className="text-slate-600 text-[11px] mt-0.5 line-clamp-2">{alert.message}</p>
                          <div className="flex items-center justify-between mt-1 text-[10px] text-slate-400">
                            <span>{alert.fieldName || 'General'}</span>
                            <span>{alert.timestamp}</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>

                <div className="p-2 border-t border-slate-100 text-center">
                  <Link
                    href="/alerts"
                    onClick={() => setShowNotifications(false)}
                    className="block py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-50 rounded-lg transition-colors"
                  >
                    Open Alert Center
                  </Link>
                </div>
              </div>
            )}
          </div>

          {/* Farmer Profile Menu */}
          <div className="relative">
            <button
              onClick={() => {
                setShowProfileMenu(!showProfileMenu);
                setShowNotifications(false);
              }}
              className="flex items-center gap-2 p-1.5 pl-2.5 rounded-xl border border-slate-200 hover:border-emerald-300 hover:bg-emerald-50/50 transition-all text-left"
            >
              <div className="h-8 w-8 rounded-lg bg-emerald-800 text-white flex items-center justify-center font-bold text-xs shadow-xs">
                {user?.fullName?.charAt(0) || 'R'}
              </div>
              <div className="hidden md:block text-xs">
                <p className="font-semibold text-slate-800 leading-tight">{user?.fullName || 'Rajesh Patel'}</p>
                <p className="text-[10px] text-slate-500">{user?.preferredLanguage?.toUpperCase() || 'EN'} • Farmer</p>
              </div>
              <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
            </button>

            {/* Profile Dropdown */}
            {showProfileMenu && (
              <div className="absolute right-0 mt-2 w-64 bg-white rounded-2xl shadow-elevated border border-slate-100 py-2 z-50">
                <div className="px-4 py-3 border-b border-slate-100">
                  <p className="font-bold text-sm text-slate-800">{user?.fullName || 'Rajesh Patel'}</p>
                  <p className="text-xs text-slate-500">{user?.email || 'rajesh.farmer@example.com'}</p>
                  <p className="text-xs text-slate-500 font-mono mt-0.5">{user?.mobile || '9876543210'}</p>
                </div>

                <div className="py-1 text-xs">
                  <Link
                    href="/settings"
                    onClick={() => setShowProfileMenu(false)}
                    className="flex items-center gap-2.5 px-4 py-2 hover:bg-slate-50 text-slate-700"
                  >
                    <User className="h-4 w-4 text-emerald-700" />
                    <span>Farmer Profile & Settings</span>
                  </Link>
                </div>

                <div className="pt-1 border-t border-slate-100">
                  <button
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

