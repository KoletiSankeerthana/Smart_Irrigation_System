'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  Droplets,
  OctagonAlert,
  Power,
  PowerOff,
  Radio,
  RefreshCw,
  ShieldCheck,
  WifiOff,
  X,
} from 'lucide-react';
import { FieldValveStatus, ValveCommand, ValveControlOverview } from '@/types';
import { apiService } from '@/lib/apiService';
import { useTranslation } from '@/lib/languageContext';

export const ValveControlSection: React.FC = () => {
  const { t } = useTranslation();
  const vc = t.valveControl;

  const [overview, setOverview] = useState<ValveControlOverview | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  const [durations, setDurations] = useState<Record<string, number>>({});
  const [safetyDrafts, setSafetyDrafts] = useState<
    Record<string, { automation: boolean; maxDur: number; maxVol: string }>
  >({});
  const [confirmTarget, setConfirmTarget] = useState<FieldValveStatus | null>(null);

  const loadOverview = useCallback(async (isManual = false) => {
    if (isManual) setRefreshing(true);
    setErrorMsg(null);
    try {
      const data = await apiService.irrigation.getValveOverview(undefined, 25);
      setOverview(data);
      setSafetyDrafts((prev) => {
        const next = { ...prev };
        for (const f of data.fields) {
          if (!next[f.field_id]) {
            next[f.field_id] = {
              automation: Boolean(f.automation_enabled),
              maxDur: f.max_irrigation_duration_minutes || 60,
              maxVol: f.max_water_volume_liters ? String(f.max_water_volume_liters) : '',
            };
          }
        }
        return next;
      });
      setDurations((prev) => {
        const next = { ...prev };
        for (const f of data.fields) {
          if (next[f.field_id] === undefined) {
            next[f.field_id] = Math.min(20, f.max_irrigation_duration_minutes || 20);
          }
        }
        return next;
      });
    } catch (err: any) {
      setErrorMsg(err?.message || 'Unable to load IoT valve control state.');
    } finally {
      setLoading(false);
      if (isManual) setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadOverview(false);
  }, [loadOverview]);

  const handleConfirmManualOpen = async () => {
    if (!confirmTarget) return;
    const f = confirmTarget;
    const dur = Math.max(1, Math.round(durations[f.field_id] || 20));
    setBusyKey(`open:${f.field_id}`);
    setErrorMsg(null);
    setFeedbackMsg(null);
    setConfirmTarget(null);
    try {
      await apiService.irrigation.issueValveCommand({
        field_id: f.field_id,
        device_id: f.device_id || undefined,
        command_type: 'OPEN',
        duration_minutes: dur,
        confirmed: true,
        trigger_mode: 'manual',
        idempotency_key: `ui-${f.field_id}-${Date.now()}`,
        reason: `Manual valve activation from dashboard (${dur} min)`,
      });
      setFeedbackMsg(vc.commandQueuedNotice);
      await loadOverview(false);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Valve activation failed.');
    } finally {
      setBusyKey(null);
    }
  };

  const handleCloseValve = async (f: FieldValveStatus) => {
    setBusyKey(`close:${f.field_id}`);
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      await apiService.irrigation.issueValveCommand({
        field_id: f.field_id,
        device_id: f.device_id || undefined,
        command_type: 'CLOSE',
        duration_minutes: 1,
        confirmed: true,
        trigger_mode: 'manual',
        reason: 'Manual valve CLOSE requested by farmer',
      });
      setFeedbackMsg(vc.commandQueuedNotice);
      await loadOverview(false);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Close command failed.');
    } finally {
      setBusyKey(null);
    }
  };

  const handleEmergencyStop = async (fieldId?: string) => {
    setBusyKey(fieldId ? `estop:${fieldId}` : 'estop:all');
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      await apiService.irrigation.emergencyStopValves({
        field_id: fieldId,
        reason: 'Farmer activated Emergency Stop',
      });
      setFeedbackMsg(vc.emergencyStopNotice);
      await loadOverview(false);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Emergency stop failed.');
    } finally {
      setBusyKey(null);
    }
  };

  const handleSaveSafety = async (f: FieldValveStatus) => {
    const draft = safetyDrafts[f.field_id];
    if (!draft) return;
    setBusyKey(`safety:${f.field_id}`);
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      const parsedVol = draft.maxVol.trim() ? Number(draft.maxVol) : null;
      await apiService.irrigation.configureFieldAutomation(f.field_id, {
        automation_enabled: draft.automation,
        max_irrigation_duration_minutes: Math.max(5, Math.min(180, Math.round(draft.maxDur || 60))),
        max_water_volume_liters: parsedVol && parsedVol > 0 ? parsedVol : null,
      });
      setFeedbackMsg(vc.safetySavedNotice);
      await loadOverview(false);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to update safety limits.');
    } finally {
      setBusyKey(null);
    }
  };

  const renderCommandStatusBadge = (status: ValveCommand['status']) => {
    switch (status) {
      case 'PENDING':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-amber-100 text-amber-900 border border-amber-200">
            <Clock className="h-3 w-3" />
            {vc.commandPendingBadge}
          </span>
        );
      case 'SENT':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-sky-100 text-sky-900 border border-sky-200">
            {vc.statusSent}
          </span>
        );
      case 'ACKNOWLEDGED':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-indigo-100 text-indigo-900 border border-indigo-200">
            {vc.statusAcknowledged}
          </span>
        );
      case 'RUNNING':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-blue-100 text-blue-900 border border-blue-200 animate-pulse">
            {vc.statusRunning}
          </span>
        );
      case 'COMPLETED':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-900 border border-emerald-200">
            <CheckCircle2 className="h-3 w-3" />
            {vc.statusCompleted}
          </span>
        );
      case 'EMERGENCY_STOPPED':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-rose-100 text-rose-900 border border-rose-300">
            <OctagonAlert className="h-3 w-3" />
            {vc.emergencyStoppedBadge}
          </span>
        );
      case 'TIMEOUT':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-orange-100 text-orange-900 border border-orange-200">
            {vc.statusTimeout}
          </span>
        );
      case 'FAILED':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-rose-100 text-rose-900 border border-rose-200">
            <AlertTriangle className="h-3 w-3" />
            {vc.executionFailedBadge}
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-slate-100 text-slate-700 border border-slate-200">
            {vc.statusCancelled}
          </span>
        );
    }
  };

  return (
    <section
      data-testid="valve-control-section"
      className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft space-y-5"
    >
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
            <Droplets className="h-5 w-5 text-emerald-800" />
            {vc.sectionTitle}
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">{vc.sectionSubtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => handleEmergencyStop(undefined)}
            disabled={busyKey === 'estop:all'}
            className="min-h-[40px] px-3.5 py-1.5 rounded-xl text-xs font-bold bg-rose-700 hover:bg-rose-800 text-white flex items-center gap-1.5 shadow-xs transition-colors disabled:opacity-60"
          >
            <OctagonAlert className="h-4 w-4" />
            <span>{vc.emergencyStopAllBtn}</span>
          </button>

          <button
            type="button"
            onClick={() => loadOverview(true)}
            disabled={refreshing}
            className="min-h-[40px] px-3.5 py-1.5 rounded-xl text-xs font-bold bg-emerald-800 hover:bg-emerald-900 text-white flex items-center gap-1.5 shadow-xs transition-colors disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            <span>{vc.refreshBtn}</span>
          </button>
        </div>
      </div>

      {feedbackMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-700 shrink-0" />
            <span>{feedbackMsg}</span>
          </div>
          <button type="button" onClick={() => setFeedbackMsg(null)} className="p-0.5 text-emerald-700">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-900 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0" />
            <span>{errorMsg}</span>
          </div>
          <button type="button" onClick={() => setErrorMsg(null)} className="p-0.5 text-rose-700">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {loading && !overview && (
        <div className="py-8 text-center text-xs text-slate-500">{t.common.loading}</div>
      )}

      {overview && overview.fields.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {overview.fields.map((f) => {
            const draft = safetyDrafts[f.field_id] || {
              automation: f.automation_enabled,
              maxDur: f.max_irrigation_duration_minutes,
              maxVol: f.max_water_volume_liters ? String(f.max_water_volume_liters) : '',
            };
            const isOnline = f.connection_status === 'online';
            const canOpen =
              Boolean(f.device_id) && isOnline && !f.is_stale_sensor && !f.active_command;
            const isValveOn = f.valve_state === 'ON';

            return (
              <div
                key={f.field_id}
                className="rounded-2xl border border-slate-200 bg-slate-50/60 p-4 space-y-3"
              >
                {/* Field & Status Badges */}
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">{f.field_name}</h3>
                    <p className="text-[11px] text-slate-500 flex items-center gap-1.5 mt-0.5">
                      <Cpu className="h-3.5 w-3.5 text-emerald-700" />
                      {f.device_id ? `${f.device_name || f.device_id} (${f.device_id})` : vc.noDeviceAssigned}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    {f.device_source && (
                      <span
                        className={`px-2 py-0.5 rounded-md text-[11px] font-bold border ${
                          f.device_source === 'physical'
                            ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                            : 'bg-indigo-50 text-indigo-800 border-indigo-200'
                        }`}
                      >
                        {f.device_source === 'physical' ? vc.physicalDeviceBadge : vc.wokwiSimulationBadge}
                      </span>
                    )}

                    <span
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-bold border ${
                        isOnline
                          ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                          : 'bg-rose-50 text-rose-800 border-rose-200'
                      }`}
                    >
                      {isOnline ? <Radio className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
                      {isOnline ? vc.deviceOnlineBadge : vc.deviceOfflineBadge}
                    </span>

                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[11px] font-extrabold border ${
                        isValveOn
                          ? 'bg-blue-600 text-white border-blue-700'
                          : 'bg-slate-200 text-slate-800 border-slate-300'
                      }`}
                    >
                      {isValveOn ? vc.valveOnBadge : vc.valveOffBadge}
                    </span>
                  </div>
                </div>

                {/* Active Command / Last Execution */}
                {f.active_command && (
                  <div className="p-2.5 rounded-xl bg-blue-50/70 border border-blue-200 text-xs flex flex-wrap items-center justify-between gap-2">
                    <div className="space-y-0.5">
                      <strong className="text-blue-950 block">{vc.activeCommandTitle}</strong>
                      <span className="text-[11px] text-blue-800 font-mono">
                        {f.active_command.command_id} • {f.active_command.command_type} (
                        {Math.round((f.active_command.requested_duration_seconds || 0) / 60)}m)
                      </span>
                    </div>
                    {renderCommandStatusBadge(f.active_command.status)}
                  </div>
                )}

                {f.last_execution && (
                  <div className="p-2.5 rounded-xl bg-white border border-slate-200 text-xs flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="text-[10px] font-bold uppercase text-slate-400 block">
                        {vc.lastExecutionTitle}
                      </span>
                      <span className="text-[11px] text-slate-700">
                        {f.last_execution.command_type} •{' '}
                        {f.last_execution.actual_duration_seconds ?? f.last_execution.requested_duration_seconds}s
                        {f.last_execution.actual_water_liters !== null &&
                        f.last_execution.actual_water_liters !== undefined
                          ? ` • ${f.last_execution.actual_water_liters} ${t.common.liters}`
                          : ''}
                      </span>
                    </div>
                    {renderCommandStatusBadge(f.last_execution.status)}
                  </div>
                )}

                {!canOpen && f.device_id && !f.active_command && (
                  <p className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5">
                    {vc.safetyNoticeOfflineOrStale}
                  </p>
                )}

                {/* Manual ON/OFF + Emergency Stop Controls */}
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <div className="flex items-center gap-1.5">
                    <label className="text-[11px] font-semibold text-slate-600">{vc.durationInputLabel}:</label>
                    <input
                      type="number"
                      min={1}
                      max={f.max_irrigation_duration_minutes || 60}
                      value={durations[f.field_id] ?? 20}
                      onChange={(e) =>
                        setDurations((prev) => ({
                          ...prev,
                          [f.field_id]: Number(e.target.value) || 1,
                        }))
                      }
                      className="w-16 px-2 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-bold text-slate-900"
                    />
                  </div>

                  <button
                    type="button"
                    disabled={!canOpen || busyKey === `open:${f.field_id}`}
                    onClick={() => setConfirmTarget(f)}
                    className="min-h-[36px] px-3 py-1.5 rounded-xl text-xs font-bold bg-emerald-700 hover:bg-emerald-800 text-white flex items-center gap-1.5 disabled:opacity-45 transition-colors"
                  >
                    <Power className="h-3.5 w-3.5" />
                    <span>{vc.manualOpenBtn}</span>
                  </button>

                  <button
                    type="button"
                    disabled={!f.device_id || busyKey === `close:${f.field_id}`}
                    onClick={() => handleCloseValve(f)}
                    className="min-h-[36px] px-3 py-1.5 rounded-xl text-xs font-bold bg-slate-700 hover:bg-slate-800 text-white flex items-center gap-1.5 disabled:opacity-45 transition-colors"
                  >
                    <PowerOff className="h-3.5 w-3.5" />
                    <span>{vc.manualCloseBtn}</span>
                  </button>

                  <button
                    type="button"
                    disabled={!f.device_id || busyKey === `estop:${f.field_id}`}
                    onClick={() => handleEmergencyStop(f.field_id)}
                    className="min-h-[36px] px-3 py-1.5 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white flex items-center gap-1.5 disabled:opacity-45 transition-colors"
                  >
                    <OctagonAlert className="h-3.5 w-3.5" />
                    <span>{vc.emergencyStopFieldBtn}</span>
                  </button>
                </div>

                {/* Explicit Opt-In Automation & Safety Limits */}
                <div className="pt-2 border-t border-slate-200/80 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-800 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={draft.automation}
                        onChange={(e) =>
                          setSafetyDrafts((prev) => ({
                            ...prev,
                            [f.field_id]: { ...draft, automation: e.target.checked },
                          }))
                        }
                        className="h-4 w-4 accent-emerald-700 rounded"
                      />
                      <span>{draft.automation ? vc.automationEnabledLabel : vc.automationDisabledLabel}</span>
                    </label>
                    <span className="text-[10px] text-slate-500 flex items-center gap-1">
                      <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
                      {vc.automationOptInNote}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <label className="text-[11px] text-slate-600">
                      {vc.maxDurationLabel}:
                      <input
                        type="number"
                        min={5}
                        max={180}
                        value={draft.maxDur}
                        onChange={(e) =>
                          setSafetyDrafts((prev) => ({
                            ...prev,
                            [f.field_id]: { ...draft, maxDur: Number(e.target.value) || 60 },
                          }))
                        }
                        className="ml-1.5 w-16 px-2 py-1 rounded-lg border border-slate-300 bg-white text-xs font-semibold"
                      />
                    </label>

                    <label className="text-[11px] text-slate-600">
                      {vc.maxVolumeLabel}:
                      <input
                        type="number"
                        min={1}
                        max={500000}
                        placeholder="—"
                        value={draft.maxVol}
                        onChange={(e) =>
                          setSafetyDrafts((prev) => ({
                            ...prev,
                            [f.field_id]: { ...draft, maxVol: e.target.value },
                          }))
                        }
                        className="ml-1.5 w-24 px-2 py-1 rounded-lg border border-slate-300 bg-white text-xs font-semibold"
                      />
                    </label>

                    <button
                      type="button"
                      disabled={busyKey === `safety:${f.field_id}`}
                      onClick={() => handleSaveSafety(f)}
                      className="px-3 py-1 rounded-lg text-[11px] font-bold bg-emerald-100 hover:bg-emerald-200 text-emerald-900 border border-emerald-300 transition-colors"
                    >
                      {vc.saveSafetyBtn}
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Command & Execution History Table */}
      <div className="pt-2 border-t border-slate-100">
        <h3 className="text-xs font-bold uppercase tracking-wide text-slate-500 mb-3">
          {vc.historyTitle}
        </h3>
        {!overview || overview.commands.length === 0 ? (
          <p className="text-xs text-slate-500 py-4">{vc.noCommandsYet}</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-[11px] text-slate-500">
                  <th className="py-2 pr-3 font-semibold">{vc.colField}</th>
                  <th className="py-2 pr-3 font-semibold">{vc.colDevice}</th>
                  <th className="py-2 pr-3 font-semibold">{vc.colCommand}</th>
                  <th className="py-2 pr-3 font-semibold">{vc.colStatus}</th>
                  <th className="py-2 pr-3 font-semibold">{vc.colDuration}</th>
                  <th className="py-2 pr-3 font-semibold">{vc.colSource}</th>
                  <th className="py-2 font-semibold">{vc.colTime}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {overview.commands.map((c) => (
                  <tr key={c.command_id} className="hover:bg-slate-50/70">
                    <td className="py-2.5 pr-3 font-semibold text-slate-900">{c.field_name}</td>
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-700">{c.device_id}</td>
                    <td className="py-2.5 pr-3 font-bold text-slate-800">{c.command_type}</td>
                    <td className="py-2.5 pr-3">{renderCommandStatusBadge(c.status)}</td>
                    <td className="py-2.5 pr-3 text-slate-700">
                      {c.actual_duration_seconds !== null && c.actual_duration_seconds !== undefined
                        ? `${c.actual_duration_seconds}s`
                        : `${Math.round((c.requested_duration_seconds || 0) / 60)}m`}
                    </td>
                    <td className="py-2.5 pr-3 text-[11px] font-semibold">
                      {c.execution_source === 'physical' ? vc.physicalDeviceBadge : vc.wokwiSimulationBadge}
                    </td>
                    <td className="py-2.5 text-[11px] text-slate-500">
                      {c.updated_at ? new Date(c.updated_at).toLocaleString() : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Confirmation Dialog Before Manual Activation */}
      {confirmTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-5 shadow-2xl border border-slate-200 space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-slate-100">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-emerald-700" />
                {vc.confirmDialogTitle}
              </h3>
              <button type="button" onClick={() => setConfirmTarget(null)} className="p-1 text-slate-500">
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="text-xs text-slate-700 leading-relaxed">{vc.confirmDialogBody}</p>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1">
              <div>
                <strong>{vc.colField}:</strong> {confirmTarget.field_name}
              </div>
              <div>
                <strong>{vc.colDevice}:</strong> {confirmTarget.device_id} (
                {confirmTarget.device_source === 'physical' ? vc.physicalDeviceBadge : vc.wokwiSimulationBadge})
              </div>
              <div>
                <strong>{vc.durationInputLabel}:</strong> {durations[confirmTarget.field_id] || 20}{' '}
                {t.common.minutes}
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setConfirmTarget(null)}
                className="px-3.5 py-2 rounded-xl text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200"
              >
                {vc.cancelDialogBtn}
              </button>
              <button
                type="button"
                onClick={handleConfirmManualOpen}
                className="px-4 py-2 rounded-xl text-xs font-bold text-white bg-emerald-700 hover:bg-emerald-800"
              >
                {vc.confirmActivateBtn}
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
