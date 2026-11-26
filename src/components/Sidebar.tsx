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
  BarChart3, 
  Settings, 
  LogOut, 
  Droplets, 
  X, 
  Languages, 
  User, 
  MapPin, 
  FileText, 
  Radio, 
  PlusCircle, 
  SlidersHorizontal,
  History,
  Bot,
  Sparkles 
} from 'lucide-react';
import { useAuth } from '@/lib/authContext';
import { LanguageCode } from '@/types';

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
  activeTab?: string;
  onTabChange?: (tab: string) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ 
  isOpen, 
  onClose,
  activeTab = 'dashboard',
  onTabChange
}) => {
  const pathname = usePathname();
  const { user, logout, updateLanguage } = useAuth();
  const lang: LanguageCode = user?.preferredLanguage || 'en';

  const navItems = [
    { id: 'dashboard', label: 'Dashboard', href: '/', icon: LayoutDashboard },
    { id: 'my-fields', label: 'My Fields', href: '/my-fields', icon: Sprout },
    { id: 'field-registration', label: 'Farm/Field Registration', href: '/field-registration', icon: PlusCircle, highlight: true },
    { id: 'soil-monitoring', label: 'Soil Monitoring', href: '/soil-monitoring', icon: Activity },
    { id: 'sensor-data-input', label: 'Sensor Data Input', href: '/sensor-data-input', icon: Radio, highlight: true },
    { id: 'weather', label: 'Weather Forecast', href: '/weather', icon: CloudSun },
    { id: 'irrigation-schedule', label: 'Irrigation Schedule', href: '/irrigation-schedule', icon: CalendarClock },
    { id: 'history', label: 'Irrigation History', href: '/history', icon: History },
    { id: 'alerts', label: 'Alerts & Notifications', href: '/alerts', icon: Bell, badge: '3' },
    { id: 'reports', label: 'Water Usage Reports', href: '/reports', icon: BarChart3 },
    { id: 'ai-assistant', label: 'KrishiJal AI Assistant', href: '/ai-assistant', icon: Bot, badge: 'AI', highlight: true },
    { id: 'settings', label: 'Settings', href: '/settings', icon: Settings },
  ];

  const handleNavClick = (item: typeof navItems[0]) => {
    if (onTabChange) {
      onTabChange(item.id);
    }
    onClose();
  };

  return (
    <>
      {/* Mobile Backdrop */}
      {isOpen && (
        <div 
          className="fixed inset-0 bg-slate-900/60 z-40 lg:hidden backdrop-blur-xs transition-opacity"
          onClick={onClose}
        />
      )}

      {/* Sidebar Drawer */}
      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 w-72 bg-gradient-to-b from-[#143d26] via-[#1a4b30] to-[#0f2d1c] text-white flex flex-col shadow-2xl transition-transform duration-300 ease-in-out lg:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Application Logo & Name: Smart Irrigation */}
        <div className="p-5 border-b border-emerald-800/60 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-3 group" onClick={onClose}>
            <div className="h-11 w-11 rounded-xl bg-gradient-to-tr from-emerald-400 to-green-500 flex items-center justify-center shadow-lg shadow-emerald-950/40 group-hover:scale-105 transition-transform">
              <Droplets className="h-6 w-6 text-emerald-950 fill-current" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="font-bold text-lg text-white tracking-tight">Smart Irrigation</span>
              </div>
              <p className="text-[11px] text-emerald-300/80 font-medium tracking-wide">KrishiJal AI Platform</p>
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

        {/* Farmer Profile Section */}
        <div className="px-5 py-3.5 bg-emerald-950/50 border-b border-emerald-800/40">
          <div className="flex items-center gap-3">
            {/* Profile Picture Placeholder */}
            <div className="h-10 w-10 rounded-full bg-gradient-to-br from-emerald-600 to-teal-700 border-2 border-emerald-400/50 flex items-center justify-center font-bold text-white text-sm shadow-inner shrink-0 relative">
              <span>{user?.fullName?.charAt(0) || 'R'}</span>
              <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full bg-emerald-400 border-2 border-emerald-950" />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-[10px] text-emerald-300 uppercase font-bold tracking-wider">Farmer Profile</p>
              <p className="text-xs font-bold text-white truncate">{user?.fullName || 'Rajesh Patel'}</p>
              <p className="text-[11px] text-emerald-200/80 flex items-center gap-1 truncate">
                <MapPin className="h-3 w-3 text-emerald-400 shrink-0" />
                <span>{user?.district || 'Dharwad'}, {user?.state || 'Karnataka'}</span>
              </p>
            </div>
          </div>
        </div>

        {/* Sidebar Navigation Options */}
        <div className="flex-1 overflow-y-auto px-3 py-3 space-y-1">
          <div className="px-3 pb-1.5 text-[10px] font-bold tracking-wider text-emerald-400/80 uppercase">
            Navigation Menu
          </div>
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id || pathname === item.href;
            return (
              <Link
                key={item.id}
                href={item.href}
                onClick={() => handleNavClick(item)}
                className={`flex items-center justify-between px-3 py-2 rounded-xl text-xs font-semibold transition-all group ${
                  isActive
                    ? 'bg-gradient-to-r from-emerald-600 to-emerald-700 text-white shadow-md shadow-emerald-950/40 font-bold'
                    : item.highlight
                    ? 'text-emerald-200 hover:bg-emerald-800/50 hover:text-white bg-emerald-900/30 border border-emerald-700/30'
                    : 'text-emerald-100/85 hover:bg-emerald-800/40 hover:text-white'
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <Icon className={`h-4 w-4 transition-colors ${
                    isActive ? 'text-emerald-200' : item.highlight ? 'text-emerald-300' : 'text-emerald-400/80 group-hover:text-emerald-300'
                  }`} />
                  <span className="truncate">{item.label}</span>
                </div>
                {item.badge && (
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    isActive ? 'bg-white text-emerald-900' : 'bg-red-500 text-white animate-pulse'
                  }`}>
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </div>

        {/* Language Selection Option (English, Hindi, Kannada) */}
        <div className="p-2.5 mx-3 mb-2 bg-emerald-950/60 rounded-xl border border-emerald-800/40">
          <div className="flex items-center gap-1.5 mb-1.5 text-xs font-medium text-emerald-300">
            <Languages className="h-3 w-3 text-emerald-400" />
            <span className="font-semibold text-[10px]">Language / भाषा / ಭಾಷೆ</span>
          </div>
          <div className="grid grid-cols-3 gap-1">
            <button
              onClick={() => updateLanguage('en')}
              className={`py-1 text-[10px] font-bold rounded transition-colors ${
                lang === 'en' ? 'bg-emerald-600 text-white shadow-xs' : 'text-emerald-200/80 hover:bg-emerald-800/50'
              }`}
            >
              English
            </button>
            <button
              onClick={() => updateLanguage('hi')}
              className={`py-1 text-[10px] font-bold rounded transition-colors ${
                lang === 'hi' ? 'bg-emerald-600 text-white shadow-xs' : 'text-emerald-200/80 hover:bg-emerald-800/50'
              }`}
            >
              हिन्दी
            </button>
            <button
              onClick={() => updateLanguage('kn')}
              className={`py-1 text-[10px] font-bold rounded transition-colors ${
                lang === 'kn' ? 'bg-emerald-600 text-white shadow-xs' : 'text-emerald-200/80 hover:bg-emerald-800/50'
              }`}
            >
              ಕನ್ನಡ
            </button>
          </div>
        </div>

        {/* Logout Option */}
        <div className="p-3 border-t border-emerald-800/60">
          <button
            onClick={logout}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-bold text-red-200 hover:text-white hover:bg-red-900/40 transition-colors"
          >
            <LogOut className="h-4 w-4 text-red-300" />
            <span>Logout</span>
          </button>
        </div>
      </aside>
    </>
  );
};

export default Sidebar;
