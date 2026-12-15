'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Bell,
  CheckCircle2,
  Clock,
  Layers,
  Mail,
  PauseCircle,
  RefreshCw,
} from 'lucide-react';
import { apiService } from '@/lib/apiService';
import { useTranslation } from '@/lib/languageContext';

export type MonitorStatusPayload = Awaited<
  ReturnType<typeof apiService.alerts.getMonitorStatus>
>;

interface BackgroundMonitorPanelProps {
  onCycleUpdated?: () => void;
}

function formatMonitorTimestamp(iso: string | null | undefined, fallback: string): string {
  if (!iso) return fallback;
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return fallback;
  return parsed.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export const BackgroundMonitorPanel: React.FC<BackgroundMonitorPanelProps> = ({
  onCycleUpdated,
}) => {
  const { t } = useTranslation();
  const [statusData, setStatusData] = useState<MonitorStatusPayload | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const prevCycleRef = useRef<string | null>(null);

  const fetchStatus = useCallback(
    async (isManual = false) => {
      if (isManual) setRefreshing(true);
      setLoadError(null);
      try {
        const res = await apiService.alerts.getMonitorStatus(10);
        setStatusData(res);

        const newStamp = res.last_cycle_finished_at || res.last_cycle_started_at || null;
        if (
          prevCycleRef.current !== null &&
          newStamp !== null &&
          prevCycleRef.current !== newStamp
        ) {
          onCycleUpdated?.();
        }
        prevCycleRef.current = newStamp;
      } catch (err: any) {
        setLoadError(err?.message || t.alertsPage.monitorLoadError);
      } finally {
        setLoading(false);
        if (isManual) setRefreshing(false);
      }
    },
    [onCycleUpdated, t.alertsPage.monitorLoadError]
  );

  useEffect(() => {
    fetchStatus(false);
    const timer = setInterval(() => {
      if (typeof document === 'undefined' || document.visibilityState === 'visible') {
        fetchStatus(false);
      }
    }, 25000);
    return () => clearInterval(timer);
  }, [fetchStatus]);

  const handleManualRefresh = async () => {
    await fetchStatus(true);
    onCycleUpdated?.();
  };

  const renderStatusBadge = (workerStatus: MonitorStatusPayload['worker_status']) => {
    if (workerStatus === 'running') {
      return (
        <span
          data-testid="monitor-status-badge"
          data-status="running"
          className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-800 border border-emerald-200"
        >
          <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
          <span>{t.alertsPage.monitorStatusRunning}</span>
        </span>
      );
    }
    if (workerStatus === 'error') {
      return (
        <span
          data-testid="monitor-status-badge"
          data-status="error"
          className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-rose-50 text-rose-800 border border-rose-200"
        >
          <AlertTriangle className="h-3.5 w-3.5 text-rose-700" />
          <span>{t.alertsPage.monitorStatusError}</span>
        </span>
      );
    }
    return (
      <span
        data-testid="monitor-status-badge"
        data-status="stopped"
        className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-slate-100 text-slate-700 border border-slate-300"
      >
        <PauseCircle className="h-3.5 w-3.5 text-slate-600" />
        <span>{t.alertsPage.monitorStatusStopped}</span>
      </span>
    );
  };

  return (
    <section
      data-testid="background-monitor-panel"
      className="bg-white rounded-2xl border border-emerald-900/10 shadow-sm p-4 sm:p-6 space-y-5"
    >
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-4 border-b border-slate-100">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-base sm:text-lg font-extrabold text-slate-900 flex items-center gap-2">
              <Activity className="h-5 w-5 text-emerald-700 shrink-0" />
              <span>{t.alertsPage.monitorTitle}</span>
            </h2>
            {statusData && renderStatusBadge(statusData.worker_status)}
          </div>
          <p className="text-xs text-slate-500">{t.alertsPage.monitorSubtitle}</p>
        </div>

        <button
          type="button"
          data-testid="monitor-refresh-btn"
          disabled={loading || refreshing}
          onClick={handleManualRefresh}
          className="self-start sm:self-auto min-h-[38px] px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-50 hover:bg-emerald-100 text-emerald-900 border border-emerald-200 inline-flex items-center gap-1.5 transition-all disabled:opacity-50 shrink-0"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
          <span>{t.alertsPage.monitorRefreshBtn}</span>
        </button>
      </div>

      {/* Loading State */}
      {loading && !statusData && (
        <div data-testid="monitor-loading" className="grid grid-cols-1 sm:grid-cols-3 gap-3 animate-pulse">
          <div className="h-16 rounded-xl bg-slate-100" />
          <div className="h-16 rounded-xl bg-slate-100" />
          <div className="h-16 rounded-xl bg-slate-100" />
        </div>
      )}

      {/* Fetch Error State */}
      {loadError && (
        <div
          data-testid="monitor-load-error"
          className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-900 flex flex-wrap items-center justify-between gap-2"
        >
          <div className="flex items-center gap-2 font-semibold">
            <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0" />
            <span>{loadError}</span>
          </div>
          <button
            type="button"
            onClick={handleManualRefresh}
            className="px-3 py-1 rounded-lg bg-rose-700 text-white font-bold hover:bg-rose-800"
          >
            {t.common.retry}
          </button>
        </div>
      )}

      {statusData && (
        <>
          {/* Schedule Strip */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
              <p className="text-[11px] font-bold text-slate-500 uppercase flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5 text-emerald-700" />
                <span>{t.alertsPage.monitorIntervalLabel}</span>
              </p>
              <p data-testid="monitor-interval-value" className="mt-1 text-base font-extrabold text-slate-900">
                {Math.round(statusData.interval_seconds)}s
              </p>
            </div>

            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
              <p className="text-[11px] font-bold text-slate-500 uppercase flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" />
                <span>{t.alertsPage.monitorLastSuccessLabel}</span>
              </p>
              <p
                data-testid="monitor-last-success-value"
                title={statusData.last_successful_at || undefined}
                className="mt-1 text-sm font-bold text-slate-900 break-words"
              >
                {formatMonitorTimestamp(statusData.last_successful_at, t.alertsPage.monitorNeverLabel)}
              </p>
            </div>

            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
              <p className="text-[11px] font-bold text-slate-500 uppercase flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5 text-blue-600" />
                <span>{t.alertsPage.monitorNextRunLabel}</span>
              </p>
              <p
                data-testid="monitor-next-run-value"
                title={statusData.next_scheduled_at || undefined}
                className="mt-1 text-sm font-bold text-slate-900 break-words"
              >
                {formatMonitorTimestamp(statusData.next_scheduled_at, t.alertsPage.monitorPausedLabel)}
              </p>
            </div>
          </div>

          {/* Worker / Cycle Error Banner */}
          {(statusData.last_error || statusData.last_cycle_errors > 0) && (
            <div
              data-testid="monitor-error-banner"
              className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-900 flex items-start gap-2.5"
            >
              <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                <p className="font-bold">{t.alertsPage.monitorErrorsTitle}</p>
                <p>{statusData.last_error || `${statusData.last_cycle_errors}`}</p>
              </div>
            </div>
          )}

          {/* Last Farmer Cycle Summary Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="p-3 rounded-xl bg-emerald-50/50 border border-emerald-900/10">
              <p className="text-[11px] font-bold text-slate-600 uppercase flex items-center gap-1">
                <Layers className="h-3.5 w-3.5 text-emerald-700" />
                <span>{t.alertsPage.monitorFieldsCheckedLabel}</span>
              </p>
              <p data-testid="monitor-fields-checked" className="mt-1 text-xl font-extrabold text-slate-900">
                {statusData.last_cycle_fields_checked}
              </p>
            </div>

            <div className="p-3 rounded-xl bg-amber-50/50 border border-amber-200/80">
              <p className="text-[11px] font-bold text-slate-600 uppercase">
                {t.alertsPage.monitorCreatedLabel}
              </p>
              <p data-testid="monitor-alerts-created" className="mt-1 text-xl font-extrabold text-amber-900">
                {statusData.last_cycle_alerts_created}
              </p>
            </div>

            <div className="p-3 rounded-xl bg-blue-50/50 border border-blue-200/80">
              <p className="text-[11px] font-bold text-slate-600 uppercase">
                {t.alertsPage.monitorUpdatedLabel}
              </p>
              <p data-testid="monitor-alerts-updated" className="mt-1 text-xl font-extrabold text-blue-900">
                {statusData.last_cycle_alerts_updated}
              </p>
            </div>

            <div className="p-3 rounded-xl bg-emerald-50/70 border border-emerald-200/80">
              <p className="text-[11px] font-bold text-slate-600 uppercase">
                {t.alertsPage.monitorResolvedLabel}
              </p>
              <p data-testid="monitor-alerts-resolved" className="mt-1 text-xl font-extrabold text-emerald-900">
                {statusData.last_cycle_alerts_resolved}
              </p>
            </div>
          </div>

          {/* Web Push & Email Dispatch Results (Last Cycle) */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
            <div
              data-testid="monitor-push-summary"
              className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5"
            >
              <p className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
                <Bell className="h-4 w-4 text-emerald-700 shrink-0" />
                <span>{t.alertsPage.monitorPushTitle}</span>
              </p>
              <div className="flex flex-wrap items-center gap-1.5 text-xs">
                <span className="px-2.5 py-1 rounded-lg bg-emerald-100 text-emerald-900 font-bold">
                  {t.alertsPage.monitorPushSentLabel}: {statusData.last_cycle_pushes_sent}
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-rose-100 text-rose-900 font-bold">
                  {t.alertsPage.monitorPushFailedLabel}: {statusData.last_cycle_pushes_failed}
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-amber-100 text-amber-900 font-bold">
                  {t.alertsPage.monitorPushRemovedLabel}: {statusData.last_cycle_pushes_removed_invalid}
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-slate-200 text-slate-800 font-bold">
                  {t.alertsPage.monitorPushSkippedLabel}: {statusData.last_cycle_pushes_skipped_duplicate}
                </span>
              </div>
            </div>

            <div
              data-testid="monitor-email-summary"
              className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5"
            >
              <p className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
                <Mail className="h-4 w-4 text-emerald-700 shrink-0" />
                <span>{t.alertsPage.monitorEmailTitle}</span>
              </p>
              <div className="flex flex-wrap items-center gap-1.5 text-xs">
                <span className="px-2.5 py-1 rounded-lg bg-emerald-100 text-emerald-900 font-bold">
                  {t.alertsPage.monitorEmailSentLabel}: {statusData.last_cycle_emails_sent ?? 0}
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-rose-100 text-rose-900 font-bold">
                  {t.alertsPage.monitorEmailFailedLabel}: {statusData.last_cycle_emails_failed ?? 0}
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-slate-200 text-slate-800 font-bold">
                  {t.alertsPage.monitorEmailSkippedLabel}: {statusData.last_cycle_emails_skipped ?? 0}
                </span>
              </div>
            </div>
          </div>

          {/* Stage 15 Valve Command Execution Telemetry */}
          <div
            data-testid="monitor-valve-summary"
            className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5"
          >
            <p className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
              <Activity className="h-4 w-4 text-emerald-700 shrink-0" />
              <span>{t.alertsPage.monitorValveTitle}</span>
            </p>
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              <span className="px-2.5 py-1 rounded-lg bg-slate-200 text-slate-800 font-bold">
                {t.alertsPage.monitorValveSent}: {statusData.valve_commands_sent ?? 0}
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-blue-100 text-blue-900 font-bold">
                {t.alertsPage.monitorValveAck}: {statusData.valve_commands_acknowledged ?? 0}
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-emerald-100 text-emerald-900 font-bold">
                {t.alertsPage.monitorValveCompleted}: {statusData.valve_commands_completed ?? 0}
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-rose-100 text-rose-900 font-bold">
                {t.alertsPage.monitorValveFailed}: {statusData.valve_commands_failed ?? 0}
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-amber-100 text-amber-900 font-bold">
                {t.alertsPage.monitorValveTimeout}: {statusData.valve_commands_timeout ?? 0}
              </span>
            </div>
          </div>

          {/* Stage 16 Telegram Bot Delivery Telemetry */}
          <div
            data-testid="monitor-telegram-summary"
            className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5"
          >
            <div className="space-y-0.5">
              <p className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
                <Bell className="h-4 w-4 text-sky-700 shrink-0" />
                <span>{t.alertsPage.monitorTelegramTitle}</span>
              </p>
              <p className="text-[11px] text-slate-500">
                {t.alertsPage.monitorTelegramLastSuccess}:{' '}
                {formatMonitorTimestamp(statusData.telegram_last_successful_at, t.alertsPage.monitorNeverLabel)}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              <span className="px-2.5 py-1 rounded-lg bg-sky-100 text-sky-900 font-bold">
                {t.alertsPage.monitorTelegramSent}: {statusData.last_cycle_telegram_sent ?? 0}
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-emerald-100 text-emerald-900 font-bold">
                {t.alertsPage.monitorTelegramDelivered}: {statusData.telegram_total_sent ?? 0}
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-rose-100 text-rose-900 font-bold">
                {t.alertsPage.monitorTelegramFailed}: {statusData.telegram_total_failed ?? 0}
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-slate-200 text-slate-800 font-bold">
                {t.alertsPage.monitorTelegramSkipped}: {statusData.telegram_total_skipped ?? 0}
              </span>
            </div>
          </div>

          {/* Recent Farmer Monitoring Activity History */}
          <div className="space-y-2.5" data-testid="monitor-history-section">
            <h3 className="text-xs font-extrabold text-slate-700 uppercase tracking-wide">
              {t.alertsPage.monitorHistoryTitle}
            </h3>

            {statusData.recent_history.length === 0 ? (
              <div
                data-testid="monitor-history-empty"
                className="p-4 rounded-xl bg-slate-50 border border-dashed border-slate-300 text-xs text-slate-600 text-center"
              >
                {t.alertsPage.monitorNoHistory}
              </div>
            ) : (
              <>
                {/* Mobile Responsive Cards */}
                <div className="md:hidden space-y-2" data-testid="monitor-history-mobile">
                  {statusData.recent_history.map((item) => (
                    <div
                      key={item.id}
                      className="p-3 rounded-xl border border-slate-200 bg-slate-50/70 space-y-1.5 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-slate-800">
                          {formatMonitorTimestamp(item.started_at, t.alertsPage.monitorNeverLabel)}
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[11px] font-bold border ${
                            item.status === 'error'
                              ? 'bg-rose-50 text-rose-800 border-rose-200'
                              : 'bg-emerald-50 text-emerald-800 border-emerald-200'
                          }`}
                        >
                          {item.status === 'error'
                            ? t.alertsPage.monitorHistoryError
                            : t.alertsPage.monitorHistorySuccess}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-x-4 gap-y-1 text-slate-600">
                        <span>
                          {t.alertsPage.monitorColFields}: <strong>{item.fields_checked}</strong>
                        </span>
                        <span>
                          {t.alertsPage.monitorColAlerts}:{' '}
                          <strong>
                            {item.alerts_created} / {item.alerts_updated} / {item.alerts_resolved}
                          </strong>
                        </span>
                        <span>
                          {t.alertsPage.monitorColPush}: <strong>{item.pushes_sent}</strong>
                        </span>
                        <span>
                          {t.alertsPage.monitorColEmail}: <strong>{item.emails_sent ?? 0}</strong>
                        </span>
                      </div>
                      {item.error_message && (
                        <p className="text-rose-700 font-semibold">{item.error_message}</p>
                      )}
                    </div>
                  ))}
                </div>

                {/* Desktop Table */}
                <div className="hidden md:block overflow-x-auto rounded-xl border border-slate-200">
                  <table className="w-full text-left text-xs" data-testid="monitor-history-table">
                    <thead className="bg-slate-50 text-slate-600 font-bold border-b border-slate-200">
                      <tr>
                        <th className="py-2.5 px-3">{t.alertsPage.monitorColTime}</th>
                        <th className="py-2.5 px-3">{t.alertsPage.monitorColStatus}</th>
                        <th className="py-2.5 px-3">{t.alertsPage.monitorColFields}</th>
                        <th className="py-2.5 px-3">{t.alertsPage.monitorColAlerts}</th>
                        <th className="py-2.5 px-3">{t.alertsPage.monitorColPush}</th>
                        <th className="py-2.5 px-3">{t.alertsPage.monitorColEmail}</th>
                        <th className="py-2.5 px-3">{t.alertsPage.monitorColError}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {statusData.recent_history.map((item) => (
                        <tr key={item.id} className="hover:bg-slate-50/80">
                          <td className="py-2 px-3 font-medium text-slate-800 whitespace-nowrap">
                            {formatMonitorTimestamp(item.started_at, t.alertsPage.monitorNeverLabel)}
                          </td>
                          <td className="py-2 px-3">
                            <span
                              className={`inline-flex px-2 py-0.5 rounded-full text-[11px] font-bold border ${
                                item.status === 'error'
                                  ? 'bg-rose-50 text-rose-800 border-rose-200'
                                  : 'bg-emerald-50 text-emerald-800 border-emerald-200'
                              }`}
                            >
                              {item.status === 'error'
                                ? t.alertsPage.monitorHistoryError
                                : t.alertsPage.monitorHistorySuccess}
                            </span>
                          </td>
                          <td className="py-2 px-3 font-bold text-slate-800">{item.fields_checked}</td>
                          <td className="py-2 px-3 font-semibold text-slate-700">
                            {item.alerts_created} / {item.alerts_updated} / {item.alerts_resolved}
                          </td>
                          <td className="py-2 px-3 font-semibold text-slate-700">
                            {item.pushes_sent}
                            {item.pushes_failed > 0 ? ` (${item.pushes_failed} err)` : ''}
                          </td>
                          <td className="py-2 px-3 font-semibold text-slate-700">
                            {item.emails_sent ?? 0}
                            {(item.emails_failed ?? 0) > 0 ? ` (${item.emails_failed} err)` : ''}
                          </td>
                          <td className="py-2 px-3 text-slate-600 max-w-xs truncate" title={item.error_message || undefined}>
                            {item.error_message || t.alertsPage.monitorNoErrors}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        </>
      )}
    </section>
  );
};
