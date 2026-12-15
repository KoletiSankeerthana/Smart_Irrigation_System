'use client';

import React, { useState, useEffect, useCallback } from 'react';
import {
  CalendarClock,
  Droplet,
  Sparkles,
  CheckCircle2,
  Clock,
  Play,
  Square,
  RotateCw,
  Info,
  AlertTriangle,
  Eye,
  X,
  Cpu,
  CloudRain,
  RefreshCw,
  PauseCircle,
  XCircle,
  Radio,
  HelpCircle,
} from 'lucide-react';
import { IrrigationSchedule } from '@/types';
import { apiService } from '@/lib/apiService';
import { useTranslation } from '@/lib/languageContext';

interface TodayScheduleSectionProps {
  schedules?: IrrigationSchedule[];
  onTriggerSchedule?: (id: string, action: 'start' | 'stop') => void;
}

export const TodayScheduleSection: React.FC<TodayScheduleSectionProps> = ({
  schedules: initialSchedules = [],
  onTriggerSchedule,
}) => {
  const { lang, t, localizeCrop, localizeStage } = useTranslation();
  const [schedules, setSchedules] = useState<IrrigationSchedule[]>(initialSchedules);
  const [fieldOptions, setFieldOptions] = useState<Array<{ fieldId: string; fieldName: string }>>([]);
  const [selectedFieldId, setSelectedFieldId] = useState<string>('all');
  const [activeView, setActiveView] = useState<'upcoming' | 'history'>('upcoming');
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(true);
  const [isOptimizing, setIsOptimizing] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [valveError, setValveError] = useState<string | null>(null);
  const [statusFeedback, setStatusFeedback] = useState<string | null>(null);
  const [detailsModalItem, setDetailsModalItem] = useState<IrrigationSchedule | null>(null);
  const [explanationModalItem, setExplanationModalItem] = useState<IrrigationSchedule | null>(null);

  const registerFieldOptions = useCallback((rows: IrrigationSchedule[]) => {
    if (!rows.length) return;
    setFieldOptions((prev) => {
      const merged = new Map<string, string>(prev.map((p) => [p.fieldId, p.fieldName]));
      rows.forEach((r) => {
        if (r.fieldId && r.fieldName) {
          merged.set(r.fieldId, r.fieldName);
        }
      });
      return Array.from(merged.entries()).map(([fieldId, fieldName]) => ({ fieldId, fieldName }));
    });
  }, []);

  const fetchSchedules = useCallback(async () => {
    setIsRefreshing(true);
    setErrorMsg(null);
    try {
      const realSchedules = await apiService.irrigation.getSchedules({
        view: activeView,
        fieldId: selectedFieldId,
      });
      setSchedules(realSchedules);
      registerFieldOptions(realSchedules);
    } catch (err: any) {
      setErrorMsg(err?.message || t.schedule.unableOptimize);
    } finally {
      setIsRefreshing(false);
    }
  }, [activeView, selectedFieldId, registerFieldOptions, t.schedule.unableOptimize]);

  useEffect(() => {
    fetchSchedules();
  }, [fetchSchedules]);

  const handleOptimizeNow = async () => {
    setIsOptimizing(true);
    setErrorMsg(null);
    setValveError(null);
    setStatusFeedback(null);
    try {
      const optimized = await apiService.irrigation.optimizeSchedules({
        fieldId: selectedFieldId,
        forceRefresh: true,
      });
      if (activeView === 'upcoming') {
        setSchedules(optimized);
      } else {
        setActiveView('upcoming');
      }
      registerFieldOptions(optimized);
      setStatusFeedback(t.schedule.optimizingBanner);
    } catch (err: any) {
      setErrorMsg(err?.message || t.schedule.unableOptimize);
    } finally {
      setIsOptimizing(false);
    }
  };

  const handleLifecycleUpdate = async (
    item: IrrigationSchedule,
    nextStatus: 'completed' | 'postponed' | 'cancelled'
  ) => {
    if (!item.scheduleId) return;
    setUpdatingId(item.id);
    setValveError(null);
    setStatusFeedback(null);
    try {
      const updated = await apiService.irrigation.updateScheduleStatus(item.scheduleId, {
        status: nextStatus,
      });
      setSchedules((prev) => prev.map((s) => (s.id === item.id ? updated : s)));
      setStatusFeedback(t.schedule.statusUpdatedMsg);
    } catch (err: any) {
      setValveError(err?.message || 'Failed to update schedule status.');
    } finally {
      setUpdatingId(null);
    }
  };

  const handleToggleValve = async (item: IrrigationSchedule) => {
    setUpdatingId(item.id);
    setValveError(null);
    setStatusFeedback(null);
    const newStatus = item.status === 'in_progress' ? 'completed' : 'in_progress';
    const action = newStatus === 'in_progress' ? 'start' : 'stop';

    try {
      let res: any = null;
      if (item.fieldId) {
        res = await apiService.irrigation.triggerDripValve({
          field_id: item.fieldId,
          action,
          duration_minutes: Math.min(240, Math.max(1, item.durationMinutes || 30)),
          valve_zone: item.valveZone || undefined,
          target_liters: item.recommendedWaterLiters,
          trigger_reason: `Schedule: ${item.justification || ''}`.slice(0, 80),
        });
      }
      setSchedules((prev) =>
        prev.map((s) => (s.id === item.id ? { ...s, status: newStatus, valveActive: action === 'start' } : s))
      );
      setStatusFeedback(
        res?.message || (action === 'start' ? t.schedule.valveStartedMsg : t.schedule.valveStoppedMsg)
      );
      if (onTriggerSchedule) {
        onTriggerSchedule(item.id, action);
      }
    } catch (e: any) {
      if (e?.status === 409) {
        setSchedules((prev) =>
          prev.map((s) => (s.id === item.id ? { ...s, status: 'in_progress', valveActive: true } : s))
        );
      }
      setValveError(e?.message || 'Valve control request failed.');
    } finally {
      setUpdatingId(null);
    }
  };

  const getLocalizedExplanation = (item: IrrigationSchedule): string => {
    if (item.explanationsI18n && item.explanationsI18n[lang]) {
      return item.explanationsI18n[lang];
    }
    return item.justification;
  };

  const formatVolume = (val: number | null | undefined): string => {
    if (val === null || val === undefined) {
      return t.schedule.unavailableLabel;
    }
    return `${val.toLocaleString()} ${t.common.liters}`;
  };

  const getFreshnessBadge = (item: IrrigationSchedule) => {
    if (item.insufficientData || item.inputFreshness === 'missing' || item.inputFreshness === 'unavailable') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-semibold bg-rose-50 text-rose-700 border border-rose-200">
          <HelpCircle className="h-3 w-3" />
          {t.schedule.freshnessLabel}: {t.schedule.freshnessMissing}
        </span>
      );
    }
    if (item.isStaleSensor || item.inputFreshness === 'stale') {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-semibold bg-orange-50 text-orange-800 border border-orange-200">
          <AlertTriangle className="h-3 w-3" />
          {t.schedule.freshnessLabel}: {t.schedule.freshnessStale}
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
        <Radio className="h-3 w-3" />
        {t.schedule.freshnessLabel}: {t.schedule.freshnessLive}
      </span>
    );
  };

  const getStatusBadge = (item: IrrigationSchedule) => {
    if (item.status === 'in_progress' || item.valveActive) {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-blue-100 text-blue-800 border border-blue-200 animate-pulse">
          <span className="h-2 w-2 rounded-full bg-blue-600 animate-ping" />
          {t.schedule.statusValveRunning}
        </span>
      );
    }
    if (item.insufficientData || item.status === 'insufficient_data') {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-100 text-rose-800 border border-rose-200">
          <HelpCircle className="h-3.5 w-3.5 text-rose-600" />
          {t.schedule.statusInsufficientData}
        </span>
      );
    }
    if (item.isStaleSensor || item.status === 'stale_sensor') {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-orange-100 text-orange-900 border border-orange-200">
          <AlertTriangle className="h-3.5 w-3.5 text-orange-700" />
          {t.schedule.statusStaleSensor}
        </span>
      );
    }
    if (item.weatherDeferral || item.action === 'POSTPONED_RAIN_EXPECTED') {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-sky-100 text-sky-800 border border-sky-200">
          <CloudRain className="h-3.5 w-3.5 text-sky-600" />
          {t.schedule.statusDeferredRain}
        </span>
      );
    }
    if (item.status === 'postponed') {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-sky-100 text-sky-800 border border-sky-200">
          <PauseCircle className="h-3.5 w-3.5 text-sky-600" />
          {t.schedule.statusPostponed}
        </span>
      );
    }
    if (item.status === 'cancelled') {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-300">
          <XCircle className="h-3.5 w-3.5 text-slate-500" />
          {t.schedule.statusCancelled}
        </span>
      );
    }
    if (item.status === 'completed') {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 border border-emerald-200">
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
          {t.schedule.statusCompleted}
        </span>
      );
    }
    if (item.status === 'not_required' || !item.irrigationRequired) {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
          {t.schedule.statusNotRequired}
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-200">
        <Clock className="h-3.5 w-3.5 text-amber-600" />
        {t.schedule.statusScheduledToday}
      </span>
    );
  };

  return (
    <section className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Header & Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
            <CalendarClock className="h-5 w-5 text-emerald-800" />
            {t.schedule.pageTitle}
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">{t.schedule.pageSubtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start lg:self-center">
          {/* Field Selector */}
          <select
            aria-label="Field filter"
            value={selectedFieldId}
            onChange={(e) => setSelectedFieldId(e.target.value)}
            className="min-h-[40px] px-3 py-1.5 rounded-xl border border-slate-200 bg-slate-50 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-600"
          >
            <option value="all">{t.schedule.allFieldsFilter}</option>
            {fieldOptions.map((opt) => (
              <option key={opt.fieldId} value={opt.fieldId}>
                {opt.fieldName}
              </option>
            ))}
          </select>

          {/* Upcoming / History Toggle */}
          <div className="inline-flex rounded-xl bg-slate-100 p-1 border border-slate-200">
            <button
              type="button"
              onClick={() => setActiveView('upcoming')}
              className={`px-3 py-1 rounded-lg text-xs font-semibold transition-colors ${
                activeView === 'upcoming'
                  ? 'bg-white text-emerald-900 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {t.schedule.upcomingTab}
            </button>
            <button
              type="button"
              onClick={() => setActiveView('history')}
              className={`px-3 py-1 rounded-lg text-xs font-semibold transition-colors ${
                activeView === 'history'
                  ? 'bg-white text-emerald-900 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {t.schedule.historyTab}
            </button>
          </div>

          <button
            type="button"
            onClick={handleOptimizeNow}
            disabled={isOptimizing || isRefreshing}
            className="min-h-[40px] text-xs font-bold text-white bg-emerald-800 hover:bg-emerald-900 px-3.5 py-1.5 rounded-xl flex items-center gap-1.5 transition-colors disabled:opacity-60 shadow-xs"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isOptimizing || isRefreshing ? 'animate-spin' : ''}`} />
            <span>{isOptimizing ? t.common.loading : t.schedule.optimizeNowBtn}</span>
          </button>
        </div>
      </div>

      {statusFeedback && !errorMsg && (
        <div className="mt-3 p-2.5 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
            <span>{statusFeedback}</span>
          </div>
          <button
            type="button"
            onClick={() => setStatusFeedback(null)}
            className="text-emerald-700 hover:text-emerald-950 p-0.5"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {valveError && !errorMsg && (
        <div className="mt-3 p-2.5 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-rose-600 shrink-0" />
            <span>{valveError}</span>
          </div>
          <button
            type="button"
            onClick={() => setValveError(null)}
            className="text-rose-700 hover:text-rose-950 p-0.5"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {errorMsg && (
        <div className="mt-4 p-4 rounded-xl bg-rose-50 border border-rose-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-2.5 text-xs text-rose-800">
            <AlertTriangle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
            <div>
              <strong className="block text-rose-900">{t.schedule.unableOptimize}</strong>
              <span>{errorMsg}</span>
            </div>
          </div>
          <button
            type="button"
            onClick={fetchSchedules}
            className="px-3 py-1.5 rounded-lg bg-rose-700 hover:bg-rose-800 text-white text-xs font-bold shrink-0"
          >
            {t.common.retry}
          </button>
        </div>
      )}

      {!errorMsg && isRefreshing && schedules.length === 0 && (
        <div className="py-10 text-center text-xs text-slate-500">
          {t.schedule.runningOptimizer}
        </div>
      )}

      {!errorMsg && !isRefreshing && schedules.length === 0 && (
        <div className="py-10 text-center text-xs text-slate-500">
          {activeView === 'history' ? t.schedule.noHistoryYet : t.schedule.noFieldsAvailable}
        </div>
      )}

      {/* Schedule Items List */}
      {!errorMsg && schedules.length > 0 && (
        <div className="divide-y divide-slate-100 mt-3">
          {schedules.map((schedule) => {
            const isUpdating = updatingId === schedule.id;
            const localizedReasoning = getLocalizedExplanation(schedule);
            const genTimeFormatted = schedule.generatedAt
              ? new Date(schedule.generatedAt).toLocaleString([], {
                  month: 'short',
                  day: 'numeric',
                  hour: '2-digit',
                  minute: '2-digit',
                })
              : t.schedule.unavailableLabel;
            const canMutateLifecycle =
              Boolean(schedule.scheduleId) &&
              ['scheduled', 'postponed'].includes(schedule.status);

            return (
              <div
                key={schedule.id}
                className="py-4 flex flex-col xl:flex-row xl:items-center justify-between gap-4 hover:bg-slate-50/60 p-3 rounded-xl transition-colors"
              >
                {/* Left Details */}
                <div className="flex-1 min-w-0 space-y-2.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm sm:text-base font-bold text-slate-900 truncate">
                      {schedule.fieldName}
                    </h3>
                    <span className="text-xs font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200 px-2 py-0.5 rounded-md">
                      {localizeCrop(schedule.cropType)} • {localizeStage(schedule.growthStage || 'Vegetative')}
                    </span>
                    <span className="text-xs font-mono font-bold bg-slate-100 text-slate-800 px-2 py-0.5 rounded-md">
                      {t.schedule.moistureLabel}:{' '}
                      {schedule.currentSoilMoisture !== null && schedule.currentSoilMoisture !== undefined
                        ? `${schedule.currentSoilMoisture}%`
                        : t.schedule.unavailableLabel}
                    </span>
                    {schedule.thresholdMin !== null && schedule.thresholdMin !== undefined && (
                      <span className="text-[11px] font-medium bg-slate-50 text-slate-600 border border-slate-200 px-2 py-0.5 rounded-md">
                        {t.schedule.thresholdRangeLabel}: {schedule.thresholdMin}%–{schedule.thresholdMax}%
                      </span>
                    )}
                    {getFreshnessBadge(schedule)}
                    {schedule.isSimulatedSensor !== null && schedule.isSimulatedSensor !== undefined && (
                      <span className="text-[11px] font-medium bg-indigo-50 text-indigo-800 border border-indigo-200 px-2 py-0.5 rounded-md">
                        {schedule.isSimulatedSensor ? t.schedule.simulatedSensorBadge : t.schedule.physicalSensorBadge}
                      </span>
                    )}
                    {getStatusBadge(schedule)}
                  </div>

                  {/* Weather & Model Context */}
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-600 bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                    {schedule.weatherConsideration && (
                      <span className="flex items-center gap-1">
                        <CloudRain className="h-3.5 w-3.5 text-teal-700 shrink-0" />
                        <strong>{t.schedule.weatherLabel}:</strong> {schedule.weatherConsideration}
                      </span>
                    )}
                    <span className="flex items-center gap-1">
                      <Cpu className="h-3.5 w-3.5 text-emerald-700 shrink-0" />
                      <strong>{t.schedule.modelLabel}:</strong>{' '}
                      {schedule.modelUsed || 'AgronomicRuleEngine'}
                      {schedule.modelVersion ? ` v${schedule.modelVersion}` : ''}
                      {schedule.aiConfidencePercentage !== null ? ` (${schedule.aiConfidencePercentage}%)` : ''}
                    </span>
                    <span>
                      <strong>{t.schedule.generatedLabel}:</strong> {genTimeFormatted}
                    </span>
                  </div>

                  {/* Explanation */}
                  <p className="text-xs text-slate-700 leading-relaxed">{localizedReasoning}</p>

                  {/* Window & Separated Water Metrics */}
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-slate-700">
                    <span className="flex items-center gap-1.5 font-medium text-slate-800">
                      <Clock className="h-3.5 w-3.5 text-emerald-700" />
                      {t.schedule.startWindowLabel}: {schedule.recommendedDate ? `${schedule.recommendedDate} • ` : ''}
                      {schedule.recommendedTime}
                    </span>
                    <span className="flex items-center gap-1.5 font-medium text-slate-800">
                      <Droplet className="h-3.5 w-3.5 text-blue-600" />
                      {t.schedule.quantityLabel}: {formatVolume(schedule.recommendedVolumeLiters)}
                      {schedule.durationMinutes > 0 ? ` (${schedule.durationMinutes} ${t.common.minutes})` : ''}
                    </span>
                    <span className="text-[11px] bg-slate-100 px-2 py-0.5 rounded text-slate-700">
                      {t.schedule.estimatedReqLabel}: <strong>{formatVolume(schedule.estimatedRequirementLiters)}</strong>
                    </span>
                    <span className="text-[11px] bg-slate-100 px-2 py-0.5 rounded text-slate-700">
                      {t.schedule.actualRecordedLabel}: <strong>{formatVolume(schedule.actualRecordedWaterLiters)}</strong>
                    </span>
                  </div>
                </div>

                {/* Action Buttons */}
                <div className="flex flex-col sm:flex-row flex-wrap items-stretch sm:items-center gap-2 self-stretch xl:self-center shrink-0">
                  <button
                    type="button"
                    onClick={() => setDetailsModalItem(schedule)}
                    className="min-h-[40px] px-3 py-1.5 rounded-xl text-xs font-semibold text-slate-800 bg-slate-100 hover:bg-slate-200 border border-slate-200 flex items-center justify-center gap-1.5 transition-colors"
                  >
                    <Eye className="h-3.5 w-3.5 text-emerald-700" />
                    <span>{t.schedule.viewPredictionDetails}</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setExplanationModalItem(schedule)}
                    className="min-h-[40px] px-3 py-1.5 rounded-xl text-xs font-semibold text-emerald-900 bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 flex items-center justify-center gap-1.5 transition-colors"
                  >
                    <Info className="h-3.5 w-3.5 text-emerald-700" />
                    <span>{t.schedule.viewExplanation}</span>
                  </button>

                  {canMutateLifecycle && (
                    <>
                      <button
                        type="button"
                        onClick={() => handleLifecycleUpdate(schedule, 'completed')}
                        disabled={isUpdating}
                        className="min-h-[40px] px-3 py-1.5 rounded-xl text-xs font-semibold bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-300 flex items-center justify-center gap-1.5 transition-colors"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>{t.schedule.markCompletedBtn}</span>
                      </button>

                      {schedule.status === 'scheduled' && (
                        <button
                          type="button"
                          onClick={() => handleLifecycleUpdate(schedule, 'postponed')}
                          disabled={isUpdating}
                          className="min-h-[40px] px-3 py-1.5 rounded-xl text-xs font-semibold bg-sky-50 hover:bg-sky-100 text-sky-800 border border-sky-200 flex items-center justify-center gap-1.5 transition-colors"
                        >
                          <PauseCircle className="h-3.5 w-3.5" />
                          <span>{t.schedule.postponeBtn}</span>
                        </button>
                      )}

                      <button
                        type="button"
                        onClick={() => handleLifecycleUpdate(schedule, 'cancelled')}
                        disabled={isUpdating}
                        className="min-h-[40px] px-3 py-1.5 rounded-xl text-xs font-semibold bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 flex items-center justify-center gap-1.5 transition-colors"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        <span>{t.schedule.cancelBtn}</span>
                      </button>
                    </>
                  )}

                  {schedule.status === 'in_progress' ? (
                    <button
                      type="button"
                      onClick={() => handleToggleValve(schedule)}
                      disabled={isUpdating}
                      className="min-h-[40px] px-4 py-1.5 rounded-xl text-xs font-bold bg-red-600 hover:bg-red-700 text-white flex items-center justify-center gap-1.5 shadow-xs transition-colors"
                    >
                      {isUpdating ? <RotateCw className="h-3.5 w-3.5 animate-spin" /> : <Square className="h-3.5 w-3.5 fill-current" />}
                      <span>{t.schedule.stopPump}</span>
                    </button>
                  ) : schedule.irrigationRequired && schedule.status === 'scheduled' ? (
                    <button
                      type="button"
                      onClick={() => handleToggleValve(schedule)}
                      disabled={isUpdating}
                      className="min-h-[40px] px-4 py-1.5 rounded-xl text-xs font-bold bg-emerald-700 hover:bg-emerald-800 text-white flex items-center justify-center gap-1.5 shadow-xs transition-colors"
                    >
                      {isUpdating ? <RotateCw className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5 fill-current" />}
                      <span>{t.schedule.startValveNow}</span>
                    </button>
                  ) : null}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Prediction Details Modal */}
      {detailsModalItem && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-5 shadow-2xl border border-slate-200 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-emerald-700" />
                {t.schedule.predictionDetailsTitle} — {detailsModalItem.fieldName}
              </h3>
              <button
                type="button"
                onClick={() => setDetailsModalItem(null)}
                className="p-1 rounded-lg hover:bg-slate-100 text-slate-500"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase block">{t.schedule.cropAndStage}</span>
                <span className="font-bold text-slate-800">
                  {localizeCrop(detailsModalItem.cropType)} ({localizeStage(detailsModalItem.growthStage || 'Vegetative')})
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase block">{t.schedule.moistureLabel}</span>
                <span className="font-bold text-emerald-800">
                  {detailsModalItem.currentSoilMoisture !== null && detailsModalItem.currentSoilMoisture !== undefined
                    ? `${detailsModalItem.currentSoilMoisture}%`
                    : t.schedule.unavailableLabel}
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase block">{t.schedule.estimatedReqLabel}</span>
                <span className="font-bold text-slate-900">{formatVolume(detailsModalItem.estimatedRequirementLiters)}</span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase block">{t.schedule.mlPredictedLabel}</span>
                <span className="font-bold text-slate-900">{formatVolume(detailsModalItem.mlPredictedVolumeLiters)}</span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase block">{t.schedule.actualRecordedLabel}</span>
                <span className="font-bold text-slate-900">{formatVolume(detailsModalItem.actualRecordedWaterLiters)}</span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase block">{t.schedule.volume}</span>
                <span className="font-bold text-slate-900">{formatVolume(detailsModalItem.recommendedVolumeLiters)}</span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase block">{t.schedule.modelLabel}</span>
                <span className="font-mono font-bold text-slate-800">
                  {detailsModalItem.modelUsed || 'AgronomicRuleEngine'}
                  {detailsModalItem.modelVersion ? ` v${detailsModalItem.modelVersion}` : ''}
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                <span className="text-[10px] font-bold text-slate-400 uppercase block">{t.schedule.confidence}</span>
                <span className="font-bold text-emerald-800">
                  {detailsModalItem.aiConfidencePercentage !== null
                    ? `${detailsModalItem.aiConfidencePercentage}%`
                    : t.schedule.unavailableLabel}
                </span>
              </div>
            </div>
            {detailsModalItem.fallbackReason && (
              <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
                <strong className="block mb-0.5">{t.schedule.fallbackReasonLabel}</strong>
                {detailsModalItem.fallbackReason}
              </div>
            )}
            <div className="p-3 rounded-xl bg-emerald-50/70 border border-emerald-200 text-xs text-slate-700">
              <strong className="text-emerald-950 block mb-0.5">{t.schedule.weatherLabel}</strong>
              {detailsModalItem.weatherConsideration || t.schedule.unavailableLabel}
            </div>
          </div>
        </div>
      )}

      {/* Scheduling Explanation Modal */}
      {explanationModalItem && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-5 shadow-2xl border border-slate-200 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Info className="h-4 w-4 text-emerald-700" />
                {t.schedule.schedulingExplanationTitle} — {explanationModalItem.fieldName}
              </h3>
              <button
                type="button"
                onClick={() => setExplanationModalItem(null)}
                className="p-1 rounded-lg hover:bg-slate-100 text-slate-500"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="text-xs text-slate-700 leading-relaxed bg-slate-50 p-3 rounded-xl border border-slate-200">
              {getLocalizedExplanation(explanationModalItem)}
            </p>
            <div className="grid grid-cols-2 gap-2 text-[11px]">
              <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-400 block">{t.schedule.decisionSourceLabel}</span>
                <strong className="text-slate-800">{explanationModalItem.decisionSource || t.schedule.unavailableLabel}</strong>
              </div>
              <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-400 block">{t.schedule.predictionTimestampLabel}</span>
                <strong className="text-slate-800">
                  {explanationModalItem.predictionTimestamp
                    ? new Date(explanationModalItem.predictionTimestamp).toLocaleString()
                    : t.schedule.unavailableLabel}
                </strong>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-2 text-[11px] text-center">
              <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-400 block">{t.schedule.rainDeferralLabel}</span>
                <strong className="text-slate-800">
                  {explanationModalItem.weatherDeferral ? t.schedule.triggeredLabel : t.schedule.notTriggeredLabel}
                </strong>
              </div>
              <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-400 block">{t.schedule.overwaterGuardLabel}</span>
                <strong className="text-slate-800">
                  {explanationModalItem.overwateringPrevented ? t.schedule.protectedLabel : t.schedule.safeLabel}
                </strong>
              </div>
              <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-slate-400 block">{t.schedule.duplicateGuardLabel}</span>
                <strong className="text-slate-800">
                  {explanationModalItem.duplicatePrevented ? t.schedule.blockedLabel : t.schedule.clearLabel}
                </strong>
              </div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
