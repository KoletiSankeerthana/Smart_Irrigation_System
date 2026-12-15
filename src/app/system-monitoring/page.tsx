'use client';

import React from 'react';
import Link from 'next/link';
import { Cpu, Bell, ArrowRight } from 'lucide-react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { BackgroundMonitorPanel } from '@/components/dashboard/BackgroundMonitorPanel';
import { useTranslation } from '@/lib/languageContext';

export default function SystemMonitoringPage() {
  const { t } = useTranslation();

  return (
    <DashboardShell>
      <div className="space-y-6">
        <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-sm">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-start gap-3">
              <div className="h-10 w-10 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800 shrink-0">
                <Cpu className="h-5 w-5" />
              </div>
              <div>
                <h1 className="text-lg sm:text-xl font-extrabold text-slate-900">
                  {t.alertsPage.monitorPageTitle}
                </h1>
                <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
                  {t.alertsPage.monitorPageSubtitle}
                </p>
              </div>
            </div>

            <Link
              href="/alerts"
              data-testid="open-alerts-center-link"
              className="self-start sm:self-auto min-h-[40px] px-4 py-2 rounded-xl text-xs font-bold bg-emerald-800 hover:bg-emerald-900 text-white shadow-sm inline-flex items-center gap-2 transition-colors shrink-0"
            >
              <Bell className="h-3.5 w-3.5" />
              <span>{t.alertsPage.monitorOpenAlertsBtn}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>

        <BackgroundMonitorPanel />
      </div>
    </DashboardShell>
  );
}
