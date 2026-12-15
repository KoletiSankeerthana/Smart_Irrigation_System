'use client';

import React, { useEffect, useState, useCallback } from 'react';
import Link from 'next/link';
import {
  Sprout,
  Droplets,
  CloudSun,
  CalendarClock,
  AlertTriangle,
  Sparkles,
  RefreshCw,
  Clock,
  CheckCircle2,
  Plus,
  WifiOff,
  ChevronRight,
  Thermometer,
  CloudRain,
  Loader2,
} from 'lucide-react';
import {
  AlertNotification,
  Field,
  IrrigationSchedule,
  WeatherCondition,
} from '@/types';
import { fieldDataService } from '@/lib/fieldDataService';
import { useTranslation } from '@/lib/languageContext';
import {
  formatReadingTimestamp,
  getFieldMoistureTier,
  isReadingStale,
} from '@/lib/moistureStatus';

interface FarmerMobileOverviewProps {
  farmerName: string;
  farmerLocation?: string;
  fields: Field[];
  selectedFieldId: string;
  onSelectField: (fieldId: string) => void;
  weather: WeatherCondition | null;
  weatherLoading?: boolean;
  weatherError?: string | null;
  onRetryWeather?: () => void;
  schedules: IrrigationSchedule[];
  schedulesLoading?: boolean;
  schedulesError?: string | null;
  alerts: AlertNotification[];
  alertsLoading?: boolean;
  alertsError?: string | null;
  onRetryAlerts?: () => void;
  onRefreshDashboard?: () => void;
  onAddField?: () => void;
  isLoadingFields?: boolean;
  fieldsError?: string | null;
}

export const FarmerMobileOverview: React.FC<FarmerMobileOverviewProps> = ({
  farmerName,
  farmerLocation,
  fields,
  selectedFieldId,
  onSelectField,
  weather,
  weatherLoading = false,
  weatherError = null,
  onRetryWeather,
  schedules,
  schedulesLoading = false,
  schedulesError = null,
  alerts,
  alertsLoading = false,
  alertsError = null,
  onRetryAlerts,
  onRefreshDashboard,
  onAddField,
  isLoadingFields = false,
  fieldsError = null,
}) => {
  const { t, localizeCrop, localizeStage } = useTranslation();

  const selectedField =
    fields.find((f) => f.id === selectedFieldId) || fields[0] || null;

  const [prediction, setPrediction] = useState<any | null>(null);
  const [predLoading, setPredLoading] = useState<boolean>(false);
  const [predError, setPredError] = useState<string | null>(null);

  const loadPrediction = useCallback(async (fieldId: string) => {
    setPredLoading(true);
    setPredError(null);
    try {
      const res = await fieldDataService.predictIrrigation({ field_id: fieldId });
      setPrediction(res);
    } catch (err: any) {
      setPrediction(null);
      setPredError(err?.message || t.overview.predictionUnavailable);
    } finally {
      setPredLoading(false);
    }
  }, [t.overview.predictionUnavailable]);

  useEffect(() => {
    if (selectedField?.id) {
      loadPrediction(selectedField.id);
    } else {
      setPrediction(null);
      setPredError(null);
    }
  }, [selectedField?.id, loadPrediction]);

  const hr = new Date().getHours();
  const timeGreeting =
    hr < 12
      ? t.overview.morningGreeting
      : hr < 17
      ? t.overview.afternoonGreeting
      : t.overview.eveningGreeting;

  const criticalAlerts = alerts.filter((a) => a.severity === 'critical');
  const selectedSchedule = selectedField
    ? schedules.find((s) => s.fieldId === selectedField.id) || null
    : null;
  const scheduledTodayCount = schedules.filter((s) => s.irrigationRequired).length;

  const moistureTier = selectedField ? getFieldMoistureTier(selectedField) : 'unknown';
  const stale = selectedField
    ? Boolean(
        selectedField.isStaleReading ??
          isReadingStale(selectedField.latestReadingTimestamp, selectedField.sensorStatus)
      )
    : false;

  const tierStyle =
    moistureTier === 'critical'
      ? {
          badge: 'bg-red-100 text-red-900 border-red-300',
          accent: 'border-l-4 border-l-red-600',
          label: t.overview.criticalMoisture,
        }
      : moistureTier === 'warning'
      ? {
          badge: 'bg-amber-100 text-amber-900 border-amber-300',
          accent: 'border-l-4 border-l-amber-500',
          label: t.overview.warningMoisture,
        }
      : moistureTier === 'healthy'
      ? {
          badge: 'bg-emerald-100 text-emerald-900 border-emerald-300',
          accent: 'border-l-4 border-l-emerald-600',
          label: t.overview.healthyMoisture,
        }
      : {
          badge: 'bg-slate-100 text-slate-800 border-slate-300',
          accent: 'border-l-4 border-l-slate-400',
          label: t.overview.noReadingYet,
        };

  return (
    <section
      aria-label="Farmer Mobile Overview"
      className="space-y-4 w-full max-w-full overflow-hidden"
    >
      {/* Welcome Banner + Selected Field Switcher */}
      <div className="rounded-2xl bg-gradient-to-br from-emerald-900 via-emerald-800 to-teal-900 text-white p-4 sm:p-6 shadow-md border border-emerald-700/40">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1 min-w-0">
            <p className="text-xs font-semibold uppercase tracking-wider text-emerald-200">
              {timeGreeting} • {farmerLocation || t.overview.registeredFarm}
            </p>
            <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-white break-words">
              {t.overview.welcomeFarmer}, {farmerName || t.nav.farmerRole}
            </h1>
            <p className="text-sm text-emerald-100/90">{t.overview.mobileHeroSubtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {onRefreshDashboard && (
              <button
                type="button"
                onClick={onRefreshDashboard}
                aria-label={t.overview.refreshBtn}
                className="min-h-[44px] px-4 py-2 rounded-xl bg-white/15 hover:bg-white/25 text-white text-sm font-semibold inline-flex items-center gap-2 transition-colors border border-white/20"
              >
                <RefreshCw className="h-4 w-4 shrink-0" />
                <span>{t.overview.refreshBtn}</span>
              </button>
            )}
            {onAddField && (
              <button
                type="button"
                onClick={onAddField}
                aria-label={t.overview.addFieldBtn}
                className="min-h-[44px] px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-emerald-950 text-sm font-bold inline-flex items-center gap-2 transition-colors shadow-xs"
              >
                <Plus className="h-4 w-4 shrink-0" />
                <span>{t.overview.addFieldBtn}</span>
              </button>
            )}
          </div>
        </div>

        {/* Selected Field Control */}
        <div className="mt-4 pt-4 border-t border-white/15">
          {isLoadingFields && fields.length === 0 ? (
            <div className="flex items-center gap-2 text-sm text-emerald-100 py-2">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>{t.overview.loadingFields}</span>
            </div>
          ) : fieldsError && fields.length === 0 ? (
            <div
              role="alert"
              className="rounded-xl bg-red-950/60 border border-red-400/40 px-4 py-3 text-sm text-red-100 flex flex-wrap items-center justify-between gap-2"
            >
              <span>
                {t.overview.unableLoadFields} {fieldsError}
              </span>
              {onRefreshDashboard && (
                <button
                  type="button"
                  onClick={onRefreshDashboard}
                  className="min-h-[40px] px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-500 text-white text-xs font-bold"
                >
                  {t.common.retry}
                </button>
              )}
            </div>
          ) : fields.length === 0 ? (
            <div className="rounded-xl bg-white/10 border border-white/15 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div>
                <p className="text-sm font-bold text-white">{t.overview.noFieldsTitle}</p>
                <p className="text-xs text-emerald-100 mt-0.5">{t.overview.noFieldsDesc}</p>
              </div>
              {onAddField && (
                <button
                  type="button"
                  onClick={onAddField}
                  className="min-h-[44px] px-4 py-2 rounded-xl bg-white text-emerald-950 text-sm font-bold inline-flex items-center justify-center gap-2 shrink-0"
                >
                  <Plus className="h-4 w-4" />
                  <span>{t.overview.registerFirstField}</span>
                </button>
              )}
            </div>
          ) : (
            <div className="space-y-2.5">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                <label
                  htmlFor="dashboard-selected-field"
                  className="text-xs font-bold uppercase tracking-wider text-emerald-200 flex items-center gap-1.5"
                >
                  <Sprout className="h-4 w-4 text-emerald-300" />
                  <span>
                    {t.overview.selectedFieldLabel} ({fields.length} {t.overview.registeredSuffix})
                  </span>
                </label>
                <select
                  id="dashboard-selected-field"
                  aria-label={t.overview.selectedFieldLabel}
                  value={selectedField?.id || ''}
                  onChange={(e) => onSelectField(e.target.value)}
                  className="min-h-[44px] w-full sm:w-auto sm:min-w-[240px] px-3.5 py-2 rounded-xl bg-white text-slate-900 text-sm font-bold border border-emerald-200 focus:outline-hidden focus:ring-2 focus:ring-emerald-300"
                >
                  {fields.map((field) => (
                    <option key={field.id} value={field.id}>
                      {field.name} ({localizeCrop(field.cropType)})
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex flex-wrap gap-2" role="tablist" aria-label={t.overview.selectedFieldLabel}>
                {fields.map((field) => {
                  const isSelected = selectedField?.id === field.id;
                  const fTier = getFieldMoistureTier(field);
                  const dotColor =
                    fTier === 'critical'
                      ? 'bg-red-500'
                      : fTier === 'warning'
                      ? 'bg-amber-400'
                      : fTier === 'healthy'
                      ? 'bg-emerald-400'
                      : 'bg-slate-400';

                  return (
                    <button
                      key={field.id}
                      type="button"
                      role="tab"
                      aria-selected={isSelected}
                      onClick={() => onSelectField(field.id)}
                      className={`min-h-[44px] px-3.5 py-2 rounded-xl text-xs sm:text-sm font-semibold inline-flex items-center gap-2 transition-colors border ${
                        isSelected
                          ? 'bg-white text-emerald-950 border-white shadow-xs'
                          : 'bg-white/10 text-white border-white/20 hover:bg-white/20'
                      }`}
                    >
                      <span className={`h-2.5 w-2.5 rounded-full shrink-0 ${dotColor}`} aria-hidden="true" />
                      <span className="truncate max-w-[180px]">{field.name}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Active Critical Alerts Strip */}
      {alertsError ? (
        <div
          role="alert"
          className="rounded-2xl bg-rose-50 border border-rose-200 p-4 flex flex-wrap items-center justify-between gap-3"
        >
          <div className="flex items-start gap-2.5 text-sm text-rose-900">
            <AlertTriangle className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold">{t.overview.couldNotLoadAlerts}</p>
              <p className="text-xs text-rose-700">{alertsError}</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {/(expired|invalid token|authentication|bearer|401)/i.test(alertsError) && (
              <Link
                href="/login?expired=1"
                className="min-h-[44px] px-4 py-2 rounded-xl bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold inline-flex items-center"
              >
                {t.auth.signInBtn}
              </Link>
            )}
            {onRetryAlerts && (
              <button
                type="button"
                onClick={onRetryAlerts}
                className="min-h-[44px] px-4 py-2 rounded-xl bg-rose-700 hover:bg-rose-800 text-white text-xs font-bold"
              >
                {t.overview.retryAlerts}
              </button>
            )}
          </div>
        </div>
      ) : criticalAlerts.length > 0 ? (
        <div
          role="region"
          aria-label={t.overview.activeCriticalAlerts}
          className="rounded-2xl bg-red-50 border border-red-200 p-4 space-y-2.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 text-red-700 shrink-0" />
              <h2 className="text-sm sm:text-base font-extrabold text-red-950">
                {t.overview.activeCriticalAlerts} ({criticalAlerts.length})
              </h2>
            </div>
            <Link
              href="/alerts"
              className="min-h-[44px] px-3 py-2 rounded-xl bg-red-700 hover:bg-red-800 text-white text-xs font-bold inline-flex items-center gap-1.5"
            >
              <span>{t.overview.viewAllAlerts}</span>
              <ChevronRight className="h-4 w-4" />
            </Link>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {criticalAlerts.slice(0, 2).map((alert) => (
              <div
                key={alert.id}
                className="rounded-xl bg-white border border-red-200 p-3 flex flex-col justify-between gap-1.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-bold text-slate-900 leading-snug">{alert.title}</p>
                  <span className="shrink-0 text-[11px] font-bold uppercase px-2 py-0.5 rounded-full bg-red-100 text-red-900">
                    {t.overview.criticalTag}
                  </span>
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">{alert.message}</p>
                <p className="text-[11px] font-medium text-slate-500">
                  {t.overview.recordedAt}: {alert.timestamp}
                </p>
              </div>
            ))}
          </div>
        </div>
      ) : !alertsLoading && fields.length > 0 ? (
        <div className="rounded-2xl bg-emerald-50/70 border border-emerald-200 px-4 py-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm text-emerald-950">
            <CheckCircle2 className="h-5 w-5 text-emerald-700 shrink-0" />
            <span className="font-semibold">
              {t.overview.noCriticalAlerts}{' '}
              {alerts.length > 0
                ? `${alerts.length} ${t.overview.advisoryAlertsSuffix}`
                : t.overview.allFieldsSafe}
            </span>
          </div>
          <Link
            href="/alerts"
            className="text-xs font-bold text-emerald-800 hover:text-emerald-950 underline inline-flex items-center min-h-[36px]"
          >
            {t.overview.alertsCenter}
          </Link>
        </div>
      ) : null}

      {/* 4 Core Farmer Decision Cards */}
      {selectedField && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3.5">
          {/* Card 1: Current Soil Moisture */}
          <div
            className={`bg-white rounded-2xl p-4 border border-slate-200 shadow-soft flex flex-col justify-between gap-3 ${tierStyle.accent}`}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  {t.overview.currentSoilMoisture}
                </p>
                <p className="text-xs font-semibold text-slate-500 mt-0.5 truncate max-w-[180px]">
                  {selectedField.name}
                </p>
              </div>
              <Droplets className="h-5 w-5 text-emerald-700 shrink-0" />
            </div>

            <div className="flex items-baseline justify-between gap-2">
              <span className="text-3xl font-extrabold text-slate-900">
                {selectedField.hasReading === false ? '--' : `${selectedField.currentMoisture}%`}
              </span>
              <span className={`text-xs font-bold px-2.5 py-1 rounded-full border ${tierStyle.badge}`}>
                {tierStyle.label}
              </span>
            </div>

            <div className="space-y-1.5 text-xs">
              <p className="font-semibold text-slate-700">
                {t.overview.fieldThreshold}: {selectedField.moistureThresholdMin}% –{' '}
                {selectedField.moistureThresholdMax}%
              </p>
              <div className="flex flex-wrap items-center gap-1.5 text-slate-600">
                <Clock className="h-3.5 w-3.5 shrink-0 text-slate-500" />
                <span>
                  {selectedField.hasReading === false
                    ? t.overview.noReadingLogged
                    : `${t.overview.updatedLabel}: ${formatReadingTimestamp(selectedField.latestReadingTimestamp)}`}
                </span>
              </div>
              {stale && (
                <div className="inline-flex items-center gap-1.5 px-2 py-1 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-[11px] font-bold">
                  <WifiOff className="h-3.5 w-3.5 shrink-0" />
                  <span>
                    {selectedField.sensorStatus === 'offline'
                      ? t.overview.sensorOfflineNotLive
                      : t.overview.staleNotLive}
                  </span>
                </div>
              )}
            </div>
          </div>

          {/* Card 2: Current Weather */}
          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft flex flex-col justify-between gap-3">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  {t.overview.currentWeather}
                </p>
                <p className="text-xs font-semibold text-slate-500 mt-0.5 truncate max-w-[180px]">
                  {weather?.location || `${selectedField.district || selectedField.location}`}
                </p>
              </div>
              <CloudSun className="h-5 w-5 text-amber-600 shrink-0" />
            </div>

            {weatherLoading ? (
              <div className="py-3 flex items-center gap-2 text-sm text-slate-600">
                <Loader2 className="h-4 w-4 animate-spin text-emerald-700" />
                <span>{t.overview.fetchingWeather}</span>
              </div>
            ) : weatherError || !weather ? (
              <div className="space-y-2">
                <p className="text-xs text-rose-700 font-medium">
                  {weatherError || t.overview.weatherUnavailable}
                </p>
                {onRetryWeather && (
                  <button
                    type="button"
                    onClick={onRetryWeather}
                    className="min-h-[40px] px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-bold"
                  >
                    {t.overview.retryWeather}
                  </button>
                )}
              </div>
            ) : (
              <>
                <div className="flex items-baseline justify-between gap-2">
                  <span className="text-3xl font-extrabold text-slate-900 inline-flex items-center gap-1">
                    <Thermometer className="h-5 w-5 text-amber-600" />
                    {weather.currentTemp}°C
                  </span>
                  <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-sky-50 text-sky-900 border border-sky-200">
                    {weather.condition}
                  </span>
                </div>
                <div className="space-y-1 text-xs text-slate-700">
                  <p className="flex items-center gap-1.5 font-medium">
                    <CloudRain className="h-3.5 w-3.5 text-sky-700 shrink-0" />
                    <span>
                      {t.overview.rainProb}: {weather.rainfallProbability}% • {t.overview.humidityLabel}:{' '}
                      {weather.humidity}%
                    </span>
                  </p>
                  <p className="text-[11px] text-slate-500">
                    {weather.isLive ? t.common.live : t.common.lastSync}: {weather.lastUpdated}
                  </p>
                </div>
              </>
            )}
          </div>

          {/* Card 3: Irrigation Requirement (ML) */}
          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft flex flex-col justify-between gap-3">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  {t.overview.irrigationRequirement}
                </p>
                <p className="text-xs font-semibold text-slate-500 mt-0.5 truncate">
                  {localizeCrop(selectedField.cropType)} • {localizeStage(selectedField.growthStage)}
                </p>
              </div>
              <Sparkles className="h-5 w-5 text-emerald-700 shrink-0" />
            </div>

            {predLoading ? (
              <div className="py-3 flex items-center gap-2 text-sm text-slate-600">
                <Loader2 className="h-4 w-4 animate-spin text-emerald-700" />
                <span>{t.overview.evaluatingMl}</span>
              </div>
            ) : predError || !prediction ? (
              <div className="space-y-2">
                <p className="text-xs text-rose-700 font-medium">
                  {predError || t.overview.predictionUnavailable}
                </p>
                <button
                  type="button"
                  onClick={() => loadPrediction(selectedField.id)}
                  className="min-h-[40px] px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-bold"
                >
                  {t.overview.retryPrediction}
                </button>
              </div>
            ) : (
              <>
                <div className="flex items-baseline justify-between gap-2">
                  <span className="text-2xl font-extrabold text-slate-900">
                    {prediction.irrigation_required
                      ? `${Math.round(prediction.recommended_volume_liters || 0).toLocaleString()} ${t.common.liters}`
                      : `0 ${t.common.liters}`}
                  </span>
                  <span
                    className={`text-xs font-bold px-2.5 py-1 rounded-full border ${
                      prediction.irrigation_required
                        ? 'bg-amber-100 text-amber-900 border-amber-300'
                        : 'bg-emerald-100 text-emerald-900 border-emerald-300'
                    }`}
                  >
                    {prediction.irrigation_required ? t.overview.wateringNeeded : t.overview.optimalStatus}
                  </span>
                </div>
                <div className="space-y-1 text-xs text-slate-700">
                  <p className="font-medium">
                    {prediction.irrigation_required
                      ? `${t.overview.windowPrefix}: ${prediction.recommended_start_time || '06:00 AM'} (${
                          prediction.estimated_duration_minutes || 30
                        } ${t.common.minutes})`
                      : t.overview.noWaterNeededNow}
                  </p>
                  <p className="text-[11px] text-slate-500">
                    {prediction.model_used || 'ML Model'} • {t.overview.confidenceLabel}:{' '}
                    {prediction.confidence_pct ?? '--'}%
                  </p>
                </div>
              </>
            )}
          </div>

          {/* Card 4: Today's Irrigation Schedule */}
          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft flex flex-col justify-between gap-3">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  {t.overview.todaysSchedule}
                </p>
                <p className="text-xs font-semibold text-slate-500 mt-0.5">
                  {scheduledTodayCount} {t.overview.fieldsQueued}
                </p>
              </div>
              <CalendarClock className="h-5 w-5 text-teal-700 shrink-0" />
            </div>

            {schedulesLoading ? (
              <div className="py-3 flex items-center gap-2 text-sm text-slate-600">
                <Loader2 className="h-4 w-4 animate-spin text-emerald-700" />
                <span>{t.overview.optimizingSchedule}</span>
              </div>
            ) : schedulesError ? (
              <p className="text-xs text-rose-700 font-medium">{schedulesError}</p>
            ) : selectedSchedule ? (
              <>
                <div className="space-y-1">
                  <p className="text-lg font-extrabold text-slate-900">
                    {selectedSchedule.recommendedStartTime || selectedSchedule.recommendedTime}
                  </p>
                  <p className="text-xs font-semibold text-slate-700">
                    {selectedSchedule.irrigationRequired
                      ? `${selectedSchedule.recommendedWaterLiters.toLocaleString()} ${t.common.liters} • ${selectedSchedule.durationMinutes} ${t.common.minutes}`
                      : t.overview.noCycleNeededField}
                  </p>
                </div>
                <Link
                  href="/irrigation-schedule"
                  className="min-h-[44px] px-3.5 py-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-900 border border-emerald-200 text-xs font-bold inline-flex items-center justify-between gap-2 transition-colors"
                >
                  <span>{t.overview.openFullSchedule}</span>
                  <ChevronRight className="h-4 w-4 shrink-0" />
                </Link>
              </>
            ) : (
              <div className="space-y-2">
                <p className="text-xs text-slate-600">{t.overview.noScheduleYet}</p>
                <Link
                  href="/irrigation-schedule"
                  className="min-h-[44px] px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-bold inline-flex items-center justify-between gap-2"
                >
                  <span>{t.overview.viewSchedulePage}</span>
                  <ChevronRight className="h-4 w-4 shrink-0" />
                </Link>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
};
