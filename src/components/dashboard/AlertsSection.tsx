'use client';

import React, { useState, useEffect, useCallback } from 'react';
import Link from 'next/link';
import {
  Bell,
  Droplet,
  Sun,
  Radio,
  Sparkles,
  CloudRain,
  ArrowRight,
  Filter,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  Check,
  X,
  Cpu,
  ShieldAlert,
  Clock,
  EyeOff,
} from 'lucide-react';
import { AlertNotification, AlertCategory, AlertSummaryCounts, Field } from '@/types';
import { apiService } from '@/lib/apiService';
import { fieldDataService } from '@/lib/fieldDataService';
import { useTranslation } from '@/lib/languageContext';
import {
  TriggerValveModal,
  CheckDiagnosticsModal,
  ViewForecastModal,
} from './AlertActionModals';

interface AlertsSectionProps {
  alerts?: AlertNotification[];
  compact?: boolean;
  isLoading?: boolean;
  error?: string | null;
  onRefresh?: () => void;
  refreshTrigger?: number;
}

export const AlertsSection: React.FC<AlertsSectionProps> = ({
  alerts: propAlerts,
  compact = false,
  isLoading: propLoading,
  error: propError,
  onRefresh,
  refreshTrigger = 0,
}) => {
  const { t } = useTranslation();
  const [alerts, setAlerts] = useState<AlertNotification[]>(propAlerts || []);
  const [summary, setSummary] = useState<AlertSummaryCounts | null>(null);
  const [fieldsList, setFieldsList] = useState<Field[]>([]);
  const [internalLoading, setInternalLoading] = useState<boolean>(false);
  const [internalError, setInternalError] = useState<string | null>(null);
  const [busyAlertId, setBusyAlertId] = useState<string | null>(null);

  // Filters
  const [statusFilter, setStatusFilter] = useState<string>(compact ? 'active' : 'all');
  const [severityFilter, setSeverityFilter] = useState<string>('all');
  const [fieldFilter, setFieldFilter] = useState<string>('all');
  const [sourceFilter, setSourceFilter] = useState<string>('all');
  const [filterCategory, setFilterCategory] = useState<string>('all');

  const [activeModal, setActiveModal] = useState<'valve' | 'diagnostics' | 'forecast' | null>(null);
  const [selectedAlert, setSelectedAlert] = useState<AlertNotification | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const loadLiveAlerts = useCallback(async () => {
    setInternalLoading(true);
    setInternalError(null);
    try {
      if (compact) {
        const live = await apiService.alerts.getActive();
        setAlerts(live);
      } else {
        const [{ alerts: rows, summary: sum }, ownedFields] = await Promise.all([
          apiService.alerts.getListWithSummary({
            fieldId: fieldFilter,
            status: statusFilter,
            severity: severityFilter,
            source: sourceFilter,
          }),
          fieldDataService.fetchFieldsFromBackend().catch(() => []),
        ]);
        setAlerts(rows);
        setSummary(sum);
        if (Array.isArray(ownedFields)) {
          setFieldsList(ownedFields);
        }
      }
    } catch (err: any) {
      setInternalError(err?.message || t.overview.couldNotLoadAlerts);
    } finally {
      setInternalLoading(false);
    }
  }, [compact, fieldFilter, statusFilter, severityFilter, sourceFilter, t.overview.couldNotLoadAlerts]);

  useEffect(() => {
    if (propAlerts !== undefined) {
      setAlerts(propAlerts);
      return;
    }
    loadLiveAlerts();
  }, [propAlerts, loadLiveAlerts, refreshTrigger]);

  const effectiveLoading = propLoading ?? internalLoading;
  const effectiveError = propError ?? internalError;
  const handleRefresh = onRefresh || loadLiveAlerts;

  const showToast = (msg: string) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(null), 5000);
  };

  const handleLifecycleAction = async (
    alert: AlertNotification,
    action: 'acknowledge' | 'resolve' | 'dismiss'
  ) => {
    setBusyAlertId(alert.id);
    try {
      if (action === 'acknowledge') {
        await apiService.alerts.acknowledge(alert.id);
        showToast(t.alertsPage.acknowledgedToast);
      } else if (action === 'resolve') {
        await apiService.alerts.resolve(alert.id);
        showToast(t.alertsPage.resolvedToast);
      } else {
        await apiService.alerts.dismiss(alert.id);
        showToast(t.alertsPage.dismissedToast);
      }
      if (onRefresh) {
        onRefresh();
      } else {
        await loadLiveAlerts();
      }
    } catch (err: any) {
      setInternalError(err?.message || t.overview.couldNotLoadAlerts);
    } finally {
      setBusyAlertId(null);
    }
  };

  const handleActionButtonClick = (alert: AlertNotification) => {
    const action = (alert.actionRequired || '').toLowerCase();
    setSelectedAlert(alert);
    if (action.includes('valve') || action.includes('drip') || action.includes('trigger') || action.includes('irrigate')) {
      setActiveModal('valve');
    } else if (action.includes('diagnostic') || action.includes('sensor') || action.includes('check') || action.includes('log')) {
      setActiveModal('diagnostics');
    } else if (action.includes('forecast') || action.includes('weather') || action.includes('rain')) {
      setActiveModal('forecast');
    } else if (alert.status === 'active') {
      handleLifecycleAction(alert, 'acknowledge');
    }
  };

  const getAlertIcon = (category: AlertCategory, source?: 'rule' | 'ml') => {
    if (source === 'ml') {
      return <Cpu className="h-5 w-5 text-purple-700" />;
    }
    switch (category) {
      case 'low_moisture':
        return <Droplet className="h-5 w-5 text-red-600" />;
      case 'drought_risk':
        return <Sun className="h-5 w-5 text-amber-600" />;
      case 'overwatering_warning':
        return <CloudRain className="h-5 w-5 text-blue-600" />;
      case 'sensor_disconnected':
        return <Radio className="h-5 w-5 text-amber-700" />;
      case 'irrigation_recommendation':
      default:
        return <Sparkles className="h-5 w-5 text-emerald-700" />;
    }
  };

  const getCategoryLabel = (category: AlertCategory) => {
    switch (category) {
      case 'low_moisture':
        return t.alertsPage.lowMoisture;
      case 'overwatering_warning':
        return t.alertsPage.excessMoisture;
      case 'sensor_disconnected':
        return t.alertsPage.sensors;
      case 'drought_risk':
      case 'irrigation_recommendation':
      default:
        return t.alertsPage.weatherAdvisory;
    }
  };

  const getSeverityBadge = (severity: AlertNotification['severity']) => {
    switch (severity) {
      case 'critical':
        return (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-red-100 text-red-800 border border-red-200">
            {t.alertsPage.severityCritical}
          </span>
        );
      case 'high':
      case 'warning':
        return (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-orange-100 text-orange-800 border border-orange-200">
            {severity === 'high' ? t.alertsPage.severityHigh : t.alertsPage.severityWarning}
          </span>
        );
      case 'medium':
        return (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 border border-amber-200">
            {t.alertsPage.severityMedium}
          </span>
        );
      case 'low':
      case 'info':
      default:
        return (
          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-blue-100 text-blue-800 border border-blue-200">
            {severity === 'low' ? t.alertsPage.severityLow : t.alertsPage.severityInfo}
          </span>
        );
    }
  };

  const getStatusBadge = (st?: string) => {
    const val = (st || 'active').toLowerCase();
    if (val === 'acknowledged') {
      return (
        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-teal-100 text-teal-800 border border-teal-200">
          {t.alertsPage.statusAcknowledged}
        </span>
      );
    }
    if (val === 'resolved') {
      return (
        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 border border-emerald-200">
          {t.alertsPage.statusResolved}
        </span>
      );
    }
    if (val === 'dismissed') {
      return (
        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-200 text-slate-700 border border-slate-300">
          {t.alertsPage.statusDismissed}
        </span>
      );
    }
    return (
      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-100 text-rose-800 border border-rose-200">
        {t.alertsPage.statusActive}
      </span>
    );
  };

  const filteredAlerts = alerts.filter((a) => {
    if (filterCategory !== 'all' && a.category !== filterCategory) return false;
    return true;
  });

  const displayedAlerts = compact ? filteredAlerts.slice(0, 4) : filteredAlerts;
  const openCount = summary
    ? summary.activeCount + summary.acknowledgedCount
    : alerts.filter((a) => !a.status || a.status === 'active' || a.status === 'acknowledged').length;

  return (
    <section className="bg-white rounded-2xl p-4 sm:p-6 border border-emerald-900/10 shadow-soft min-w-0">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <Bell className="h-5 w-5 text-emerald-800 shrink-0" />
              <span>{t.alertsPage.sectionTitle}</span>
            </h2>
            <span className="text-[11px] font-semibold bg-red-100 text-red-800 px-2 py-0.5 rounded-full border border-red-200">
              {openCount} {t.alertsPage.unresolvedSuffix}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">{t.alertsPage.sectionSubtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleRefresh}
            className="min-h-[40px] text-xs font-semibold text-slate-700 hover:text-emerald-900 px-3 py-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 inline-flex items-center gap-1.5 transition-colors"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${effectiveLoading ? 'animate-spin' : ''}`} />
            <span>{t.actions.refresh}</span>
          </button>
          {compact && (
            <Link
              href="/alerts"
              className="min-h-[40px] flex items-center gap-1 text-xs font-bold text-emerald-900 bg-emerald-50 hover:bg-emerald-100 px-3 py-1.5 rounded-xl border border-emerald-200 transition-colors"
            >
              <span>{t.nav.viewAll}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </div>
      </div>

      {/* ML Unavailable Non-Fatal Notice */}
      {!compact && summary && !summary.mlAvailable && (
        <div className="mt-3 p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-amber-600 shrink-0" />
          <span>{t.alertsPage.mlUnavailableNotice}</span>
        </div>
      )}

      {/* Full Filters Toolbar (non-compact Alerts page) */}
      {!compact && (
        <div className="space-y-3 py-3 border-b border-slate-100 text-xs">
          {/* Lifecycle Status Tabs */}
          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { id: 'all', label: t.alertsPage.statusAll, count: summary ? summary.activeCount + summary.acknowledgedCount + summary.resolvedCount + summary.dismissedCount : undefined },
              { id: 'active', label: t.alertsPage.statusActive, count: summary?.activeCount },
              { id: 'acknowledged', label: t.alertsPage.statusAcknowledged, count: summary?.acknowledgedCount },
              { id: 'resolved', label: t.alertsPage.statusResolved, count: summary?.resolvedCount },
              { id: 'dismissed', label: t.alertsPage.statusDismissed, count: summary?.dismissedCount },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setStatusFilter(tab.id)}
                className={`min-h-[38px] px-3 py-1.5 rounded-xl font-bold transition-colors inline-flex items-center gap-1.5 ${
                  statusFilter === tab.id
                    ? 'bg-emerald-800 text-white shadow-xs'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
              >
                <span>{tab.label}</span>
                {tab.count !== undefined && (
                  <span
                    className={`px-1.5 py-0.2 rounded-full text-[10px] ${
                      statusFilter === tab.id ? 'bg-emerald-700 text-white' : 'bg-white text-slate-600'
                    }`}
                  >
                    {tab.count}
                  </span>
                )}
              </button>
            ))}
          </div>

          {/* Severity, Field, Source & Category Filters */}
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-slate-600 font-semibold flex items-center gap-1">
              <Filter className="h-3.5 w-3.5" /> {t.alertsPage.filterLabel}
            </span>

            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              aria-label={t.alertsPage.allSeveritiesOption}
              className="min-h-[38px] px-2.5 py-1.5 rounded-xl border border-slate-200 bg-white text-slate-800 font-semibold"
            >
              <option value="all">{t.alertsPage.allSeveritiesOption}</option>
              <option value="critical">{t.alertsPage.severityCritical}</option>
              <option value="high">{t.alertsPage.severityHigh}</option>
              <option value="medium">{t.alertsPage.severityMedium}</option>
              <option value="low">{t.alertsPage.severityLow}</option>
            </select>

            <select
              value={fieldFilter}
              onChange={(e) => setFieldFilter(e.target.value)}
              aria-label={t.alertsPage.allFieldsOption}
              className="min-h-[38px] px-2.5 py-1.5 rounded-xl border border-slate-200 bg-white text-slate-800 font-semibold"
            >
              <option value="all">{t.alertsPage.allFieldsOption}</option>
              {fieldsList.map((fld) => (
                <option key={fld.id} value={fld.id}>
                  {fld.name}
                </option>
              ))}
            </select>

            <select
              value={sourceFilter}
              onChange={(e) => setSourceFilter(e.target.value)}
              aria-label={t.alertsPage.sourceAll}
              className="min-h-[38px] px-2.5 py-1.5 rounded-xl border border-slate-200 bg-white text-slate-800 font-semibold"
            >
              <option value="all">{t.alertsPage.sourceAll}</option>
              <option value="rule">{t.alertsPage.sourceRuleBadge}</option>
              <option value="ml">{t.alertsPage.sourceMlBadge}</option>
            </select>

            {[
              { id: 'all', label: t.alertsPage.allAlerts },
              { id: 'low_moisture', label: t.alertsPage.lowMoisture },
              { id: 'overwatering_warning', label: t.alertsPage.excessMoisture },
              { id: 'sensor_disconnected', label: t.alertsPage.sensors },
              { id: 'irrigation_recommendation', label: t.alertsPage.weatherAdvisory },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilterCategory(tab.id)}
                className={`min-h-[36px] px-2.5 py-1 rounded-xl font-semibold transition-colors ${
                  filterCategory === tab.id
                    ? 'bg-teal-800 text-white'
                    : 'bg-slate-50 text-slate-700 border border-slate-200 hover:bg-slate-100'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Alert Items List */}
      <div className="divide-y divide-slate-100 mt-2">
        {effectiveError ? (
          <div
            role="alert"
            className="my-3 p-4 rounded-xl bg-rose-50 border border-rose-200 flex flex-wrap items-center justify-between gap-2 text-xs text-rose-900"
          >
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-rose-600 shrink-0" />
              <span>{effectiveError}</span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {/(expired|invalid token|authentication|401)/i.test(effectiveError) && (
                <Link
                  href="/login?expired=1"
                  className="min-h-[36px] px-3 py-1.5 rounded-lg bg-emerald-800 hover:bg-emerald-900 text-white font-bold inline-flex items-center"
                >
                  {t.auth.signInBtn}
                </Link>
              )}
              <button
                type="button"
                onClick={handleRefresh}
                className="min-h-[36px] px-3 py-1.5 rounded-lg bg-rose-700 hover:bg-rose-800 text-white font-bold"
              >
                {t.common.retry}
              </button>
            </div>
          </div>
        ) : effectiveLoading && alerts.length === 0 ? (
          <div className="py-8 text-center text-slate-600 text-sm">{t.alertsPage.evaluatingMsg}</div>
        ) : displayedAlerts.length === 0 ? (
          <div className="py-8 text-center text-slate-600 text-sm flex flex-col items-center gap-1.5">
            <CheckCircle2 className="h-6 w-6 text-emerald-600" />
            <span className="font-semibold">{t.alertsPage.noAlertsMatch}</span>
          </div>
        ) : (
          displayedAlerts.map((alert) => {
            const isOpen = !alert.status || alert.status === 'active' || alert.status === 'acknowledged';
            const isBusy = busyAlertId === alert.id;

            return (
              <div
                key={`${alert.id}-${alert.dbId || alert.status}`}
                className={`py-4 px-3 rounded-xl flex flex-col sm:flex-row sm:items-start gap-3 transition-colors ${
                  alert.status === 'active'
                    ? 'bg-emerald-50/35 hover:bg-emerald-50/60'
                    : 'hover:bg-slate-50/80'
                }`}
              >
                <div className="p-2.5 rounded-xl bg-white border border-slate-200 shadow-xs shrink-0 self-start">
                  {getAlertIcon(alert.category, alert.source)}
                </div>

                <div className="flex-1 min-w-0 space-y-2">
                  {/* Top Title + Badges Row */}
                  <div className="flex flex-wrap items-center gap-1.5">
                    <h4 className="text-sm font-bold text-slate-900 leading-tight">{alert.title}</h4>
                    {getSeverityBadge(alert.severity)}
                    {getStatusBadge(alert.status)}
                    <span
                      className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                        alert.source === 'ml'
                          ? 'bg-purple-50 text-purple-800 border-purple-200'
                          : 'bg-slate-100 text-slate-700 border-slate-200'
                      }`}
                    >
                      {alert.source === 'ml' ? t.alertsPage.sourceMlBadge : t.alertsPage.sourceRuleBadge}
                    </span>
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                      {getCategoryLabel(alert.category)}
                    </span>
                  </div>

                  {/* Description */}
                  <p className="text-xs text-slate-700 leading-relaxed">{alert.message}</p>

                  {/* Telemetry / Threshold / ML Grounding Strip */}
                  {(alert.currentMoisture !== undefined ||
                    alert.thresholdMin !== undefined ||
                    alert.mlConfidencePct !== null && alert.mlConfidencePct !== undefined) && (
                    <div className="flex flex-wrap items-center gap-2 text-[11px]">
                      {alert.currentMoisture !== undefined && (
                        <span className="px-2 py-0.5 rounded-lg bg-slate-100 text-slate-800 font-semibold">
                          {t.alertsPage.readingThresholdLabel}: {alert.currentMoisture}%
                          {alert.thresholdMin !== undefined && alert.thresholdMax !== undefined
                            ? ` (${alert.thresholdMin}%–${alert.thresholdMax}%)`
                            : ''}
                        </span>
                      )}
                      {alert.source === 'ml' && alert.mlConfidencePct !== null && alert.mlConfidencePct !== undefined && (
                        <span className="px-2 py-0.5 rounded-lg bg-purple-50 text-purple-800 font-semibold border border-purple-200">
                          {t.alertsPage.mlConfidenceLabel}: {alert.mlConfidencePct}%
                          {alert.mlModelName ? ` • ${alert.mlModelName}` : ''}
                        </span>
                      )}
                    </div>
                  )}

                  {/* Recommended Action */}
                  {alert.recommendedAction && (
                    <div className="p-2 rounded-lg bg-slate-50 border border-slate-200/80 text-[11px] text-slate-700">
                      <span className="font-bold text-slate-900">{t.alertsPage.recommendedActionLabel}: </span>
                      <span>{alert.recommendedAction}</span>
                    </div>
                  )}

                  {/* Meta & Lifecycle Controls */}
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px] text-slate-500">
                    <div className="flex flex-wrap items-center gap-2.5">
                      {alert.fieldName && (
                        <span className="font-semibold text-emerald-900 bg-emerald-100/70 px-2 py-0.5 rounded">
                          {alert.fieldName}
                        </span>
                      )}
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3 text-slate-400" />
                        {t.alertsPage.detectedAtLabel}: {alert.timestamp}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      {isOpen && alert.status === 'active' && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleLifecycleAction(alert, 'acknowledge')}
                          className="min-h-[36px] px-2.5 py-1 rounded-xl border border-teal-300 bg-teal-50 hover:bg-teal-100 text-teal-900 font-bold inline-flex items-center gap-1 disabled:opacity-50"
                        >
                          <Check className="h-3.5 w-3.5" />
                          <span>{t.alertsPage.acknowledgeBtn}</span>
                        </button>
                      )}
                      {isOpen && !compact && (
                        <>
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleLifecycleAction(alert, 'resolve')}
                            className="min-h-[36px] px-2.5 py-1 rounded-xl border border-emerald-300 bg-emerald-50 hover:bg-emerald-100 text-emerald-900 font-bold inline-flex items-center gap-1 disabled:opacity-50"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            <span>{t.alertsPage.resolveBtn}</span>
                          </button>
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleLifecycleAction(alert, 'dismiss')}
                            className="min-h-[36px] px-2.5 py-1 rounded-xl border border-slate-300 bg-white hover:bg-slate-100 text-slate-700 font-semibold inline-flex items-center gap-1 disabled:opacity-50"
                          >
                            <EyeOff className="h-3.5 w-3.5" />
                            <span>{t.alertsPage.dismissBtn}</span>
                          </button>
                        </>
                      )}
                      {isOpen && alert.actionRequired && (
                        <button
                          type="button"
                          onClick={() => handleActionButtonClick(alert)}
                          className="min-h-[36px] font-bold text-xs text-emerald-800 hover:text-emerald-950 bg-white border border-emerald-300 hover:bg-emerald-50 px-3 py-1 rounded-xl transition-all inline-flex items-center gap-1.5"
                        >
                          <span>{alert.actionRequired}</span>
                          <ArrowRight className="h-3 w-3 text-emerald-700" />
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Action Feedback Toast */}
      {toastMessage && (
        <div className="mt-4 p-3 bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl text-xs flex items-center justify-between gap-2 animate-in fade-in">
          <div className="flex items-center gap-2">
            <Check className="h-4 w-4 text-emerald-600 shrink-0" />
            <span>{toastMessage}</span>
          </div>
          <button
            type="button"
            onClick={() => setToastMessage(null)}
            className="text-slate-400 hover:text-slate-700 p-1"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Interactive Modals */}
      {activeModal === 'valve' && selectedAlert && (
        <TriggerValveModal
          alert={selectedAlert}
          onClose={() => {
            setActiveModal(null);
            setSelectedAlert(null);
          }}
          onSuccess={(msg) => {
            showToast(msg);
            if (selectedAlert.status === 'active') {
              handleLifecycleAction(selectedAlert, 'acknowledge');
            }
          }}
        />
      )}

      {activeModal === 'diagnostics' && selectedAlert && (
        <CheckDiagnosticsModal
          alert={selectedAlert}
          onClose={() => {
            setActiveModal(null);
            setSelectedAlert(null);
          }}
        />
      )}

      {activeModal === 'forecast' && selectedAlert && (
        <ViewForecastModal
          alert={selectedAlert}
          onClose={() => {
            setActiveModal(null);
            setSelectedAlert(null);
          }}
        />
      )}
    </section>
  );
};
