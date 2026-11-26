'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { 
  LayoutDashboard, 
  Sprout, 
  Activity, 
  CloudSun, 
  CalendarClock, 
  Bell, 
  History, 
  BarChart3, 
  Settings, 
  LogOut, 
  Droplets,
  X,
  Languages,
  Bot,
  Sparkles
} from 'lucide-react';
import { useAuth } from '@/lib/authContext';
import { TRANSLATIONS } from '@/lib/translations';
import { LanguageCode } from '@/types';

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ isOpen, onClose }) => {
  const pathname = usePathname();
  const { user, logout, updateLanguage } = useAuth();
  const lang: LanguageCode = user?.preferredLanguage || 'en';
  const t = TRANSLATIONS[lang] || TRANSLATIONS.en;

  const navItems = [
    { label: t.dashboard, href: '/dashboard', icon: LayoutDashboard },
    { label: t.myFields, href: '/my-fields', icon: Sprout },
    { label: t.soilMonitoring, href: '/soil-monitoring', icon: Activity },
    { label: t.weather, href: '/weather', icon: CloudSun },
    { label: t.irrigationSchedule, href: '/irrigation-schedule', icon: CalendarClock },
    { label: t.alerts, href: '/alerts', icon: Bell, badge: '3' },
    { label: t.history, href: '/history', icon: History },
    { label: t.reports, href: '/reports', icon: BarChart3 },
    { label: t.aiAssistant, href: '/ai-assistant', icon: Bot, badge: 'AI' },
    { label: t.settings, href: '/settings', icon: Settings },
  ];

  return (
    <>
      {/* Mobile Backdrop */}
      {isOpen && (
        <div 
          className="fixed inset-0 bg-slate-900/60 z-40 lg:hidden backdrop-blur-xs transition-opacity"
          onClick={onClose}
        />
      )}

      {/* Sidebar Container */}
      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 w-72 bg-gradient-to-b from-[#163826] via-[#1a422d] to-[#122e1f] text-white flex flex-col shadow-2xl transition-transform duration-300 ease-in-out lg:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Logo and Brand */}
        <div className="p-5 border-b border-emerald-800/60 flex items-center justify-between">
          <Link href="/dashboard" className="flex items-center gap-3 group" onClick={onClose}>
            <div className="h-11 w-11 rounded-xl bg-gradient-to-tr from-emerald-500 to-green-400 flex items-center justify-center shadow-lg shadow-emerald-950/40 group-hover:scale-105 transition-transform">
              <Droplets className="h-6 w-6 text-emerald-950 fill-current" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="font-bold text-lg text-white tracking-tight">KrishiJal</span>
                <span className="text-[11px] font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 px-1.5 py-0.5 rounded">AI</span>
              </div>
              <p className="text-[11px] text-emerald-300/80 font-medium tracking-wide">Smart Irrigation System</p>
            </div>
          </Link>

          <button
            onClick={onClose}
            className="lg:hidden p-1.5 text-emerald-200 hover:text-white rounded-lg hover:bg-emerald-800/60 transition-colors"
            aria-label="Close menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Farmer Quick Profile Snippet */}
        <div className="px-5 py-4 bg-emerald-950/40 border-b border-emerald-800/40">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-full bg-emerald-700/80 border border-emerald-500/40 flex items-center justify-center font-bold text-emerald-100 text-sm shadow-inner">
              {user?.fullName ? user.fullName.charAt(0).toUpperCase() : 'F'}
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs text-emerald-300/90 font-medium">Farmer Profile</p>
              <p className="text-sm font-semibold text-white truncate">{user?.fullName || 'Rajesh Patel'}</p>
              <p className="text-[11px] text-emerald-300/70 truncate">{user?.district || 'Dharwad'}, {user?.state || 'Karnataka'}</p>
            </div>
          </div>
        </div>

        {/* Navigation Items */}
        <div className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          <div className="px-3 pb-2 text-[11px] font-semibold tracking-wider text-emerald-400/80 uppercase">
            Menu Navigation
          </div>
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onClose}
                className={`flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all group ${
                  isActive
                    ? 'bg-gradient-to-r from-emerald-600 to-emerald-700 text-white shadow-md shadow-emerald-950/30'
                    : 'text-emerald-100/85 hover:bg-emerald-800/40 hover:text-white'
                }`}
              >
                <div className="flex items-center gap-3">
                  <Icon className={`h-5 w-5 transition-colors ${isActive ? 'text-emerald-200' : 'text-emerald-400/80 group-hover:text-emerald-300'}`} />
                  <span>{item.label}</span>
                </div>
                {item.badge && (
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    isActive ? 'bg-white text-emerald-800' : 'bg-red-500/90 text-white animate-pulse'
                  }`}>
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </div>

        {/* Language Selection (Sarvam AI Ready) */}
        <div className="p-3 mx-3 mb-2 bg-emerald-950/60 rounded-xl border border-emerald-800/40">
          <div className="flex items-center gap-2 mb-2 text-xs font-medium text-emerald-300">
            <Languages className="h-3.5 w-3.5 text-emerald-400" />
            <span>Language / ಭಾಷೆ / भाषा</span>
          </div>
          <div className="grid grid-cols-3 gap-1">
            <button
              onClick={() => updateLanguage('en')}
              className={`py-1 text-[11px] font-semibold rounded transition-colors ${
                lang === 'en' ? 'bg-emerald-600 text-white shadow-sm' : 'text-emerald-200/80 hover:bg-emerald-800/50'
              }`}
            >
              English
            </button>
            <button
              onClick={() => updateLanguage('hi')}
              className={`py-1 text-[11px] font-semibold rounded transition-colors ${
                lang === 'hi' ? 'bg-emerald-600 text-white shadow-sm' : 'text-emerald-200/80 hover:bg-emerald-800/50'
              }`}
            >
              हिन्दी
            </button>
            <button
              onClick={() => updateLanguage('kn')}
              className={`py-1 text-[11px] font-semibold rounded transition-colors ${
                lang === 'kn' ? 'bg-emerald-600 text-white shadow-sm' : 'text-emerald-200/80 hover:bg-emerald-800/50'
              }`}
            >
              ಕನ್ನಡ
            </button>
          </div>
        </div>

        {/* Footer / Logout */}
        <div className="p-3 border-t border-emerald-800/60">
          <button
            onClick={logout}
            className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium text-red-200 hover:text-white hover:bg-red-900/40 transition-colors"
          >
            <LogOut className="h-5 w-5 text-red-300" />
            <span>{t.logout}</span>
          </button>
        </div>
      </aside>
    </>
  );
};

