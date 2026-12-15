'use client';

import React, { useState, useEffect, useCallback } from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { FarmerMobileOverview } from '@/components/dashboard/FarmerMobileOverview';
import { OverviewCards } from '@/components/dashboard/OverviewCards';
import { FieldMonitoringSection } from '@/components/dashboard/FieldMonitoringSection';
import { WeatherSection } from '@/components/dashboard/WeatherSection';
import { TodayScheduleSection } from '@/components/dashboard/TodayScheduleSection';
import { AlertsSection } from '@/components/dashboard/AlertsSection';
import { ChartsSection } from '@/components/dashboard/ChartsSection';
import { FieldFormModal } from '@/components/fields/FieldFormModal';
import { MlDatasetSection } from '@/components/dashboard/MlDatasetSection';
import { apiService } from '@/lib/apiService';
import { fieldDataService } from '@/lib/fieldDataService';
import { mapApiWeatherToCondition } from '@/lib/weatherUtils';
import { useAuth } from '@/lib/authContext';
import { useTranslation } from '@/lib/languageContext';
import {
  AlertNotification,
  Field,
  IrrigationSchedule,
  WeatherCondition,
} from '@/types';
import { usePwa } from '@/components/pwa/PwaProvider';

export default function DashboardPage() {
  const { user } = useAuth();
  const { t } = useTranslation();
  const { isOnline, lastSyncedAt, markSynced } = usePwa();

  const [fields, setFields] = useState<Field[]>([]);
  const [fieldsLoading, setFieldsLoading] = useState<boolean>(true);
  const [fieldsError, setFieldsError] = useState<string | null>(null);
  const [isUsingCachedFields, setIsUsingCachedFields] = useState<boolean>(false);

  const [selectedFieldId, setSelectedFieldId] = useState<string>('');
  const [weather, setWeather] = useState<WeatherCondition | null>(null);
  const [weatherLoading, setWeatherLoading] = useState<boolean>(false);
  const [weatherError, setWeatherError] = useState<string | null>(null);

  const [schedules, setSchedules] = useState<IrrigationSchedule[]>([]);
  const [schedulesLoading, setSchedulesLoading] = useState<boolean>(true);
  const [schedulesError, setSchedulesError] = useState<string | null>(null);

  const [alerts, setAlerts] = useState<AlertNotification[]>([]);
  const [alertsLoading, setAlertsLoading] = useState<boolean>(true);
  const [alertsError, setAlertsError] = useState<string | null>(null);

  const [selectedFieldForEdit, setSelectedFieldForEdit] = useState<Field | null>(null);
  const [isFieldModalOpen, setIsFieldModalOpen] = useState(false);

  const loadWeatherForField = useCallback(async (fieldId: string) => {
    if (!fieldId) {
      setWeather(null);
      setWeatherLoading(false);
      return;
    }
    setWeatherLoading(true);
    setWeatherError(null);
    try {
      const w = await fieldDataService.fetchWeatherForField(fieldId);
      setWeather(mapApiWeatherToCondition(w));
    } catch (err: any) {
      setWeather(null);
      setWeatherError(err?.message || 'Unable to fetch live weather from backend API.');
    } finally {
      setWeatherLoading(false);
    }
  }, []);

  const loadAlerts = useCallback(async () => {
    setAlertsLoading(true);
    setAlertsError(null);
    try {
      const liveAlerts = await apiService.alerts.getActive();
      setAlerts(liveAlerts);
    } catch (err: any) {
      setAlerts([]);
      setAlertsError(err?.message || 'Unable to evaluate live alerts.');
    } finally {
      setAlertsLoading(false);
    }
  }, []);

  const loadSchedules = useCallback(async () => {
    setSchedulesLoading(true);
    setSchedulesError(null);
    try {
      const liveSchedules = await apiService.irrigation.getSchedules();
      setSchedules(liveSchedules);
    } catch (err: any) {
      setSchedules([]);
      setSchedulesError(err?.message || 'Unable to load optimized schedule.');
    } finally {
      setSchedulesLoading(false);
    }
  }, []);

  const loadDashboardData = useCallback(async (options?: { silent?: boolean }) => {
    const silent = options?.silent === true;
    if (!silent) {
      setFieldsLoading(true);
      setFieldsError(null);
    }
    let activeFieldId = '';

    try {
      const remoteFields = await fieldDataService.fetchFieldsFromBackend();
      setFields(remoteFields);
      setIsUsingCachedFields(false);
      markSynced();

      if (remoteFields.length > 0) {
        activeFieldId =
          selectedFieldId && remoteFields.some((f) => f.id === selectedFieldId)
            ? selectedFieldId
            : remoteFields[0].id;
        setSelectedFieldId(activeFieldId);
      } else {
        setSelectedFieldId('');
        setWeather(null);
      }
    } catch (err: any) {
      setFieldsError(err?.message || 'Unable to fetch registered fields from backend.');
      // Only check browser cache if backend is unreachable; mark explicitly as cached/stale
      if (typeof window !== 'undefined') {
        try {
          const cachedRaw = localStorage.getItem('krishijal_fields');
          if (cachedRaw) {
            const parsed = JSON.parse(cachedRaw);
            if (Array.isArray(parsed) && parsed.length > 0) {
              setFields(parsed);
              setIsUsingCachedFields(true);
              activeFieldId =
                selectedFieldId && parsed.some((f: Field) => f.id === selectedFieldId)
                  ? selectedFieldId
                  : parsed[0].id;
              setSelectedFieldId(activeFieldId);
            }
          }
        } catch {
          // Ignore malformed cache
        }
      }
    } finally {
      setFieldsLoading(false);
    }

    if (activeFieldId) {
      loadWeatherForField(activeFieldId);
    }
    loadAlerts();
    loadSchedules();
  }, [loadAlerts, loadSchedules, loadWeatherForField, markSynced, selectedFieldId]);

  useEffect(() => {
    loadDashboardData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  // Periodically poll backend telemetry while online and tab is visible (60s interval)
  useEffect(() => {
    if (!isOnline) return;
    const pollId = window.setInterval(() => {
      if (typeof document === 'undefined' || document.visibilityState === 'visible') {
        loadDashboardData({ silent: true });
      }
    }, 60_000);
    return () => window.clearInterval(pollId);
  }, [isOnline, loadDashboardData]);

  const handleFieldSelection = (fieldId: string) => {
    setSelectedFieldId(fieldId);
    loadWeatherForField(fieldId);
  };

  const handleQuickIrrigate = async (fieldId: string) => {
    try {
      await apiService.irrigation.triggerDripValve({
        field_id: fieldId,
        action: 'start',
        duration_minutes: 20,
        trigger_reason: 'Quick Irrigate from Field Monitoring',
      });
      setFields((prev) =>
        prev.map((f) =>
          f.id === fieldId ? { ...f, irrigationStatus: 'irrigating' as const } : f
        )
      );
      await Promise.all([loadSchedules(), loadAlerts()]);
    } catch (err) {
      console.warn('Quick irrigate valve trigger notice:', err);
    }
  };

  const handleAddField = () => {
    setSelectedFieldForEdit(null);
    setIsFieldModalOpen(true);
  };

  const handleEditField = (field: Field) => {
    setSelectedFieldForEdit(field);
    setIsFieldModalOpen(true);
  };

  const handleSaveField = async (savedData: Partial<Field>) => {
    setIsFieldModalOpen(false);
    await fieldDataService.saveFieldRemote(savedData);
    await loadDashboardData();
  };

  const farmerLocation =
    user?.district && user?.state
      ? `${user.district}, ${user.state}`
      : user?.state || undefined;

  return (
    <DashboardShell>
      <div className="space-y-6">
        {/* Offline or Cached Snapshot Banner */}
        {(!isOnline || isUsingCachedFields) && (
          <div
            role="status"
            className="p-3.5 rounded-2xl bg-amber-50 border border-amber-300 text-xs text-amber-950 flex flex-wrap items-center justify-between gap-2"
          >
            <span>
              <strong>{t.common.cachedNoticeTitle}</strong> {t.common.cachedNoticeBody}
              {!isOnline ? ` (${t.common.whileOffline})` : ''}. {t.common.notLiveNotice}
              {lastSyncedAt ? ` (${t.common.lastSyncedAt}: ${new Date(lastSyncedAt).toLocaleString()})` : ''}
            </span>
          </div>
        )}

        {/* Section A: Mobile-First Farmer Dashboard Overview */}
        <FarmerMobileOverview
          farmerName={user?.fullName || 'Farmer'}
          farmerLocation={farmerLocation}
          fields={fields}
          selectedFieldId={selectedFieldId}
          onSelectField={handleFieldSelection}
          weather={weather}
          weatherLoading={weatherLoading}
          weatherError={weatherError}
          onRetryWeather={() => loadWeatherForField(selectedFieldId)}
          schedules={schedules}
          schedulesLoading={schedulesLoading}
          schedulesError={schedulesError}
          alerts={alerts}
          alertsLoading={alertsLoading}
          alertsError={alertsError}
          onRetryAlerts={loadAlerts}
          onRefreshDashboard={() => loadDashboardData()}
          onAddField={handleAddField}
          isLoadingFields={fieldsLoading}
          fieldsError={fieldsError}
        />

        {/* Section B: Farm Operational Summary Cards */}
        <OverviewCards fields={fields} schedules={schedules} alerts={alerts} />

        {/* Section C: Field Status Cards with Per-Field Threshold Tiers */}
        <FieldMonitoringSection
          fields={fields}
          selectedFieldId={selectedFieldId}
          onSelectField={handleFieldSelection}
          onQuickIrrigate={handleQuickIrrigate}
          onEditField={handleEditField}
          onAddField={handleAddField}
        />

        {/* Section D: Live Weather Forecast */}
        <WeatherSection
          weather={weather}
          fields={fields}
          selectedFieldId={selectedFieldId}
          onFieldChange={handleFieldSelection}
          onRefresh={() => loadWeatherForField(selectedFieldId)}
          isLoading={weatherLoading}
          error={weatherError}
        />

        {/* Section E: AI Smart Irrigation & ML Pipeline */}
        <MlDatasetSection />

        {/* Section F: Today's Irrigation Schedule */}
        <TodayScheduleSection schedules={schedules} />

        {/* Section G: Smart Alerts & Diagnostics (Compact) */}
        <AlertsSection
          alerts={alerts}
          compact={true}
          isLoading={alertsLoading}
          error={alertsError}
          onRefresh={loadAlerts}
        />

        {/* Section H: Charts & Historical Data */}
        <ChartsSection />
      </div>

      {/* Add / Edit Field & Per-Field Threshold Modal */}
      <FieldFormModal
        isOpen={isFieldModalOpen}
        onClose={() => setIsFieldModalOpen(false)}
        onSave={handleSaveField}
        initialData={selectedFieldForEdit}
      />
    </DashboardShell>
  );
}
