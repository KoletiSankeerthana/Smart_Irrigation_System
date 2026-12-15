'use client';

import React, { useCallback, useState } from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { AlertsSection } from '@/components/dashboard/AlertsSection';
import { BackgroundMonitorPanel } from '@/components/dashboard/BackgroundMonitorPanel';

export default function AlertsPage() {
  const [refreshTick, setRefreshTick] = useState(0);

  const handleMonitorUpdated = useCallback(() => {
    setRefreshTick((prev) => prev + 1);
  }, []);

  return (
    <DashboardShell>
      <div className="space-y-6">
        <BackgroundMonitorPanel onCycleUpdated={handleMonitorUpdated} />
        <AlertsSection compact={false} refreshTrigger={refreshTick} />
      </div>
    </DashboardShell>
  );
}
