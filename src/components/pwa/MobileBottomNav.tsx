'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { LayoutDashboard, Sprout, CalendarClock, Bell, Bot } from 'lucide-react';
import { apiService } from '@/lib/apiService';
import { useTranslation } from '@/lib/languageContext';

export const MobileBottomNav: React.FC = () => {
  const pathname = usePathname();
  const { t } = useTranslation();
  const [criticalAlertCount, setCriticalAlertCount] = useState<number>(0);

  const MOBILE_NAV_ITEMS = [
    { label: t.nav.mobileHome, href: '/dashboard', icon: LayoutDashboard },
    { label: t.nav.mobileFields, href: '/my-fields', icon: Sprout },
    { label: t.nav.mobileSchedule, href: '/irrigation-schedule', icon: CalendarClock },
    { label: t.nav.mobileAlerts, href: '/alerts', icon: Bell },
    { label: t.nav.mobileAiHelp, href: '/ai-assistant', icon: Bot },
  ];

  useEffect(() => {
    let cancelled = false;
    const loadCount = async () => {
      try {
        const active = await apiService.alerts.getActive();
        if (!cancelled) {
          setCriticalAlertCount(active.length);
        }
      } catch {
        // Ignore offline/network errors silently in bottom nav badge
      }
    };
    loadCount();
    const onUpdate = () => loadCount();
    window.addEventListener('krishijal_data_updated', onUpdate);
    return () => {
      cancelled = true;
      window.removeEventListener('krishijal_data_updated', onUpdate);
    };
  }, [pathname]);

  return (
    <nav
      aria-label="Mobile quick navigation"
      className="lg:hidden fixed bottom-0 inset-x-0 z-40 bg-white/95 backdrop-blur-md border-t border-emerald-900/15 shadow-elevated pb-[env(safe-area-inset-bottom)]"
    >
      <div className="grid grid-cols-5">
        {MOBILE_NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          const showBadge = item.href === '/alerts' && criticalAlertCount > 0;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? 'page' : undefined}
              className={`relative min-h-[56px] flex flex-col items-center justify-center gap-0.5 px-1 py-1.5 text-[11px] transition-colors border-t-2 ${
                active
                  ? 'text-[#163826] bg-emerald-50 font-bold border-[#163826]'
                  : 'text-slate-600 hover:text-emerald-900 font-semibold border-transparent'
              }`}
            >
              <span className="relative inline-flex">
                <Icon
                  className={`h-5 w-5 ${active ? 'text-[#163826]' : 'text-slate-600'}`}
                  aria-hidden="true"
                />
                {showBadge && (
                  <span
                    aria-label={`${criticalAlertCount} active alerts`}
                    className="absolute -top-1.5 -right-2.5 min-w-[16px] h-4 px-1 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center"
                  >
                    {criticalAlertCount > 9 ? '9+' : criticalAlertCount}
                  </span>
                )}
              </span>
              <span className="truncate max-w-full">{item.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
};
