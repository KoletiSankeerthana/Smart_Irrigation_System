'use client';

import React from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { AlertsSection } from '@/components/dashboard/AlertsSection';
import { INITIAL_ALERTS } from '@/lib/mockData';

export default function AlertsPage() {
  return (
    <DashboardShell>
      <div className="space-y-6">
        <AlertsSection alerts={INITIAL_ALERTS} compact={false} />
      </div>
    </DashboardShell>
  );
}

