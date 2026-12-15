'use client';

import React, { useState, useEffect, useCallback } from 'react';
import Link from 'next/link';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import { DashboardShell } from '@/components/layout/DashboardShell';
import {
  Activity,
  Droplet,
  Radio,
  RefreshCw,
  Info,
  AlertTriangle,
  Database,
  Clock,
  Cpu,
  KeyRound,
  Plus,
  Trash2,
  Copy,
  Check,
} from 'lucide-react';
import { fieldDataService } from '@/lib/fieldDataService';
import { apiService } from '@/lib/apiService';
import { Field } from '@/types';
import { useTranslation } from '@/lib/languageContext';

const STALE_THRESHOLD_HOURS = 6;

export default function SoilMonitoringPage() {
  const { t, localizeCrop } = useTranslation();
  const [fields, setFields] = useState<Field[]>([]);
  const [latestReadings, setLatestReadings] = useState<Record<string, any>>({});
  const [timelinesByField, setTimelinesByField] = useState<Record<string, any[]>>({});
  const [period, setPeriod] = useState<'daily' | 'weekly' | 'monthly' | 'all'>('weekly');
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [syncState, setSyncState] = useState<'syncing' | 'synced' | 'offline'>('syncing');
  const [iotDevices, setIotDevices] = useState<Array<{
    device_id: string;
    device_name: string;
    field_id: string;
    field_name: string | null;
    sensor_type: string;
    device_source: string;
    connection_status: string;
    configured_status: string;
    latest_reading_timestamp: string | null;
    latest_soil_moisture: number | null;
    latest_reading_is_simulated: boolean | null;
    has_device_key: boolean;
    device_key_prefix: string | null;
  }>>([]);
  const [newDeviceId, setNewDeviceId] = useState('');
  const [newDeviceName, setNewDeviceName] = useState('');
  const [newDeviceFieldId, setNewDeviceFieldId] = useState('');
  const [newDeviceSource, setNewDeviceSource] = useState<'wokwi' | 'physical'>('wokwi');
  const [iotBusy, setIotBusy] = useState(false);
  const [iotError, setIotError] = useState<string | null>(null);
  const [provisionedKey, setProvisionedKey] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState(false);

  const loadBackendData = useCallback(async () => {
    setIsRefreshing(true);
    setSyncState('syncing');
    try {
      const [syncedFields, devicesRes] = await Promise.all([
        fieldDataService.fetchFieldsFromBackend(),
        apiService.iot.listDevices().catch(() => ({ total: 0, devices: [] })),
      ]);
      setFields(syncedFields);
      setIotDevices(devicesRes.devices || []);
      if (syncedFields.length > 0 && !newDeviceFieldId) {
        setNewDeviceFieldId(syncedFields[0].id);
      }

      const readingsMap: Record<string, any> = {};
      const timelinesMap: Record<string, any[]> = {};

      await Promise.all(
        syncedFields.map(async (f) => {
          const [latest, analytics] = await Promise.all([
            fieldDataService.fetchLatestSensorReading(f.id).catch(() => null),
            fieldDataService
              .fetchHistoricalAnalytics({
                fieldId: f.id,
                dateRange: period,
                limit: 100,
              })
              .catch(() => null),
          ]);
          if (latest) {
            readingsMap[f.id] = latest;
          }
          if (analytics?.time_series) {
            timelinesMap[f.id] = analytics.time_series;
          }
        })
      );

      setLatestReadings(readingsMap);
      setTimelinesByField(timelinesMap);
      setSyncState('synced');
    } catch {
      setSyncState('offline');
    } finally {
      setIsRefreshing(false);
    }
  }, [period, newDeviceFieldId]);

  const handleRegisterIotDevice = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newDeviceId.trim() || !newDeviceName.trim() || !newDeviceFieldId) return;
    setIotBusy(true);
    setIotError(null);
    setProvisionedKey(null);
    try {
      const res = await apiService.iot.registerDevice({
        device_id: newDeviceId.trim(),
        device_name: newDeviceName.trim(),
        field_id: newDeviceFieldId,
        device_source: newDeviceSource,
        connection_status: 'Online',
      });
      setProvisionedKey(res.device_api_key);
      setNewDeviceId('');
      setNewDeviceName('');
      await loadBackendData();
    } catch (err: any) {
      setIotError(err?.message || 'Failed to register IoT device');
    } finally {
      setIotBusy(false);
    }
  };

  const handleRotateDeviceKey = async (deviceId: string) => {
    setIotBusy(true);
    setIotError(null);
    try {
      const res = await apiService.iot.rotateDeviceKey(deviceId);
      setProvisionedKey(res.device_api_key);
      await loadBackendData();
    } catch (err: any) {
      setIotError(err?.message || 'Failed to rotate device key');
    } finally {
      setIotBusy(false);
    }
  };

  const handleToggleDeviceStatus = async (deviceId: string, nextStatus: 'Online' | 'Offline') => {
    setIotBusy(true);
    setIotError(null);
    try {
      await apiService.iot.updateDevice(deviceId, { connection_status: nextStatus });
      await loadBackendData();
    } catch (err: any) {
      setIotError(err?.message || 'Failed to update device status');
    } finally {
      setIotBusy(false);
    }
  };

  const handleDeleteDevice = async (deviceId: string) => {
    setIotBusy(true);
    setIotError(null);
    try {
      await apiService.iot.deleteDevice(deviceId);
      await loadBackendData();
    } catch (err: any) {
      setIotError(err?.message || 'Failed to remove IoT device');
    } finally {
      setIotBusy(false);
    }
  };

  const copyProvisionedKey = async () => {
    if (!provisionedKey) return;
    try {
      await navigator.clipboard.writeText(provisionedKey);
      setCopiedKey(true);
      setTimeout(() => setCopiedKey(false), 2000);
    } catch {}
  };

  useEffect(() => {
    loadBackendData();
  }, [loadBackendData]);

  return (
    <DashboardShell>
      <div className="space-y-6">
        {/* Header */}
        <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <div className="h-9 w-9 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800">
                <Activity className="h-5 w-5" />
              </div>
              <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
                {t.soil.pageTitle}
              </h1>
              <span className="inline-flex items-center gap-1 text-[11px] font-bold bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full border border-emerald-200">
                <Database className="h-3 w-3 text-emerald-700" />
                {syncState === 'syncing'
                  ? t.soil.syncingDb
                  : syncState === 'synced'
                    ? t.soil.syncedDb
                    : t.soil.offlineMode}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-1">{t.soil.pageSubtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start sm:self-center">
            <Link
              href="/sensor-data-input"
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white text-xs font-bold shadow-md"
            >
              <Radio className="h-4 w-4" />
              <span>{t.soil.logNewReading}</span>
            </Link>

            <button
              onClick={loadBackendData}
              disabled={isRefreshing}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 text-xs font-bold disabled:opacity-60"
            >
              <RefreshCw className={`h-4 w-4 ${isRefreshing ? 'animate-spin' : ''}`} />
              <span>{isRefreshing ? t.soil.syncingDb : t.soil.refreshTelemetry}</span>
            </button>
          </div>
        </div>

        {/* Timeline Window Selector */}
        <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold text-slate-900">{t.soil.timelineTitle}</h2>
            <p className="text-xs text-slate-500">{t.soil.timelineSubtitle}</p>
          </div>
          <div className="inline-flex bg-slate-100 p-1 rounded-xl border border-slate-200 self-start sm:self-auto">
            {([
              { id: 'daily', label: t.soil.periodDaily },
              { id: 'weekly', label: t.soil.periodWeekly },
              { id: 'monthly', label: t.soil.periodMonthly },
              { id: 'all', label: t.soil.periodAll },
            ] as const).map((item) => (
              <button
                key={item.id}
                onClick={() => setPeriod(item.id)}
                className={`px-3 py-1 rounded-lg text-xs font-bold transition-all ${period === item.id
                  ? 'bg-emerald-800 text-white shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
                  }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>

        {/* Sensor Cards + Per-Field Moisture Timeline */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {fields.map((field) => {
            const latest = latestReadings[field.id];
            const timeline = timelinesByField[field.id] || [];
            const hasReading = Boolean(latest);
            const moistureVal: number | null =
              hasReading && typeof latest.soil_moisture === 'number' ? latest.soil_moisture : null;
            const soilTemp =
              hasReading && typeof latest.soil_temperature === 'number' ? latest.soil_temperature : null;
            const airTemp =
              hasReading && typeof latest.air_temperature === 'number' ? latest.air_temperature : null;
            const soilPh = hasReading && typeof latest.soil_ph === 'number' ? latest.soil_ph : null;
            const isSimulated = hasReading ? Boolean(latest.is_simulated) : null;

            const readingAgeHours = latest?.reading_timestamp
              ? (Date.now() - new Date(latest.reading_timestamp).getTime()) / 3600000
              : null;
            const isStale =
              field.sensorStatus === 'offline' ||
              (readingAgeHours !== null && readingAgeHours > STALE_THRESHOLD_HOURS);

            const timestampFormatted = latest?.reading_timestamp
              ? new Date(latest.reading_timestamp).toLocaleString([], {
                month: 'short',
                day: 'numeric',
                hour: '2-digit',
                minute: '2-digit',
              })
              : t.soil.unavailableValue;

            const isLow = moistureVal !== null && moistureVal < (field.moistureThresholdMin || 35);
            const isSufficient = moistureVal !== null && moistureVal >= (field.moistureThresholdMax || 75);

            return (
              <div
                key={field.id}
                className="bg-white rounded-2xl border border-slate-200 p-5 shadow-soft space-y-4 min-w-0"
              >
                {/* Header */}
                <div className="flex items-start justify-between pb-3 border-b border-slate-100">
                  <div>
                    <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-800 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                      {localizeCrop(field.cropName)}
                    </span>
                    <h3 className="text-base font-bold text-slate-900 mt-1">{field.name}</h3>
                    <p className="text-xs text-slate-500">{field.location}</p>
                  </div>

                  <div className="text-right space-y-1">
                    <span
                      className={`inline-flex items-center gap-1 text-[11px] font-bold px-2 py-0.5 rounded-full border ${field.sensorStatus === 'online'
                        ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                        : 'bg-amber-50 text-amber-800 border-amber-200'
                        }`}
                    >
                      <Radio className="h-3 w-3" />
                      {field.sensorStatus === 'online' ? t.fields.sensorOnline : t.fields.sensorOffline}
                    </span>
                    {isSimulated !== null && (
                      <div>
                        <span
                          className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold ${isSimulated
                            ? 'bg-amber-100 text-amber-800'
                            : 'bg-emerald-100 text-emerald-800'
                            }`}
                        >
                          {isSimulated ? t.soil.simulatedReadingBadge : t.soil.actualReadingBadge}
                        </span>
                      </div>
                    )}
                    <p className="text-[10px] font-mono text-slate-400">{field.sensorId}</p>
                  </div>
                </div>

                {/* Stale / Offline Banner */}
                {isStale && (
                  <div className="p-2.5 rounded-xl bg-amber-50 border border-amber-200 text-[11px] text-amber-900 flex items-center gap-2">
                    <AlertTriangle className="h-3.5 w-3.5 text-amber-600 shrink-0" />
                    <span>{t.soil.staleSensorWarning}</span>
                  </div>
                )}

                {/* Timestamp & Target */}
                <div className="flex items-center justify-between text-[11px] text-slate-500">
                  <span className="flex items-center gap-1">
                    <Clock className="h-3 w-3 text-slate-400" />
                    {t.soil.lastReadingTime}: <strong className="text-slate-700">{timestampFormatted}</strong>
                  </span>
                  <span className="px-2 py-0.5 rounded-full bg-slate-50 text-slate-600 border border-slate-200 text-[10px] font-bold">
                    {t.soil.thresholdTarget}: {field.moistureThresholdMin}%–{field.moistureThresholdMax}%
                  </span>
                </div>

                {/* Primary Moisture Card */}
                <div className="bg-slate-50/80 rounded-xl p-3.5 border border-slate-100">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-600">{t.soil.moisturePct}</span>
                    <Droplet className="h-4 w-4 text-blue-600" />
                  </div>
                  <div className="flex items-baseline gap-1 mt-1">
                    <span className="text-2xl font-black text-slate-900">
                      {moistureVal !== null ? `${moistureVal}%` : t.soil.unavailableValue}
                    </span>
                    {moistureVal !== null && <span className="text-[10px] text-slate-500">VWC</span>}
                  </div>
                  {moistureVal !== null && (
                    <div className="w-full bg-slate-200 rounded-full h-1.5 mt-2 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${isLow ? 'bg-amber-500' : isSufficient ? 'bg-blue-600' : 'bg-emerald-600'
                          }`}
                        style={{ width: `${Math.min(100, Math.max(0, moistureVal))}%` }}
                      />
                    </div>
                  )}
                </div>

                {/* Temperature & pH */}
                <div className="grid grid-cols-3 gap-2 text-center text-xs">
                  <div className="bg-slate-50 p-2 rounded-xl">
                    <span className="text-[10px] text-slate-400 block font-semibold">{t.soil.soilTemp}</span>
                    <span className="font-bold text-slate-800">
                      {soilTemp !== null ? `${soilTemp}°C` : t.soil.unavailableValue}
                    </span>
                  </div>
                  <div className="bg-slate-50 p-2 rounded-xl">
                    <span className="text-[10px] text-slate-400 block font-semibold">{t.soil.airTemp}</span>
                    <span className="font-bold text-slate-800">
                      {airTemp !== null ? `${airTemp}°C` : t.soil.unavailableValue}
                    </span>
                  </div>
                  <div className="bg-slate-50 p-2 rounded-xl">
                    <span className="text-[10px] text-slate-400 block font-semibold">{t.soil.soilPh}</span>
                    <span className="font-bold text-emerald-800">
                      {soilPh !== null ? soilPh : t.soil.unavailableValue}
                    </span>
                  </div>
                </div>

                {/* Field Moisture Timeline Chart */}
                <div className="pt-2 border-t border-slate-100">
                  {timeline.length > 0 ? (
                    <div className="h-36 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={timeline} margin={{ top: 6, right: 8, left: -24, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                          <XAxis dataKey="formatted_time" tick={{ fontSize: 9, fill: '#64748b' }} minTickGap={20} tickLine={false} />
                          <YAxis domain={[0, 100]} tick={{ fontSize: 9, fill: '#64748b' }} tickLine={false} unit="%" />
                          <Tooltip />
                          <Line
                            type="monotone"
                            dataKey="soil_moisture"
                            stroke="#047857"
                            strokeWidth={2}
                            dot={{ r: 2 }}
                          />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  ) : (
                    <div className="p-3 bg-slate-50 rounded-xl text-center text-[11px] text-slate-500 flex items-center justify-center gap-1.5">
                      <Info className="h-3.5 w-3.5 text-slate-400" />
                      <span>{t.soil.noReadingsFound}</span>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* Registered IoT & Wokwi ESP32 Devices Section */}
        <div className="bg-white rounded-2xl p-5 sm:p-6 border border-slate-200 shadow-soft space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-teal-50 text-teal-800 flex items-center justify-center">
                <Cpu className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-base font-bold text-slate-900">{t.soil.iotDevicesTitle}</h2>
                <p className="text-xs text-slate-500">{t.soil.iotDevicesSubtitle}</p>
              </div>
            </div>
          </div>

          <form onSubmit={handleRegisterIotDevice} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
            <div>
              <label className="block text-[11px] font-bold text-slate-700 uppercase mb-1">
                {t.soil.deviceIdLabel}
              </label>
              <input
                type="text"
                required
                placeholder="ESP32_KJ_001"
                value={newDeviceId}
                onChange={(e) => setNewDeviceId(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs font-mono focus:outline-hidden focus:border-emerald-600"
              />
            </div>
            <div>
              <label className="block text-[11px] font-bold text-slate-700 uppercase mb-1">
                {t.soil.deviceNameLabel}
              </label>
              <input
                type="text"
                required
                placeholder="ESP32 Rice Probe"
                value={newDeviceName}
                onChange={(e) => setNewDeviceName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs focus:outline-hidden focus:border-emerald-600"
              />
            </div>
            <div>
              <label className="block text-[11px] font-bold text-slate-700 uppercase mb-1">
                {t.soil.deviceFieldLabel}
              </label>
              <select
                value={newDeviceFieldId}
                onChange={(e) => setNewDeviceFieldId(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs bg-white focus:outline-hidden focus:border-emerald-600"
              >
                {fields.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-bold text-slate-700 uppercase mb-1">
                {t.soil.deviceSourceLabel}
              </label>
              <select
                value={newDeviceSource}
                onChange={(e) => setNewDeviceSource(e.target.value as 'wokwi' | 'physical')}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs bg-white focus:outline-hidden focus:border-emerald-600"
              >
                <option value="wokwi">{t.soil.sourceWokwi}</option>
                <option value="physical">{t.soil.sourcePhysical}</option>
              </select>
            </div>
            <button
              type="submit"
              disabled={iotBusy || !fields.length}
              className="min-h-[38px] px-4 py-2 rounded-xl bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold flex items-center justify-center gap-1.5 disabled:opacity-50"
            >
              <Plus className="h-3.5 w-3.5" />
              <span>{iotBusy ? t.soil.registeringDeviceBtn : t.soil.registerDeviceBtn}</span>
            </button>
          </form>

          {iotError && (
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-900 font-semibold flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0" />
              <span>{iotError}</span>
            </div>
          )}

          {provisionedKey && (
            <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-300 text-xs text-amber-950 space-y-2">
              <p className="font-bold flex items-center gap-1.5">
                <KeyRound className="h-4 w-4 text-amber-700" />
                <span>{t.soil.deviceKeyNotice}</span>
              </p>
              <div className="flex flex-wrap items-center gap-2">
                <code className="px-2.5 py-1 rounded-lg bg-white border border-amber-200 font-mono text-[11px] break-all">
                  {provisionedKey}
                </code>
                <button
                  type="button"
                  onClick={copyProvisionedKey}
                  className="px-2.5 py-1 rounded-lg bg-amber-700 hover:bg-amber-800 text-white text-[11px] font-bold inline-flex items-center gap-1"
                >
                  {copiedKey ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                  <span>{copiedKey ? 'Copied' : 'Copy'}</span>
                </button>
              </div>
            </div>
          )}

          {iotDevices.length === 0 ? (
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600">
              {t.soil.noDevicesMsg}
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {iotDevices.map((d) => {
                const isWokwiOrSim = d.device_source === 'wokwi' || d.device_source === 'simulated' || d.latest_reading_is_simulated;
                const statusLabel =
                  d.connection_status === 'online'
                    ? t.soil.statusOnline
                    : d.connection_status === 'offline'
                    ? t.soil.statusOffline
                    : t.soil.statusStale;
                return (
                  <div key={d.device_id} className="p-4 rounded-xl border border-slate-200 bg-slate-50/60 space-y-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-bold text-slate-900">{d.device_name}</p>
                        <p className="text-[11px] font-mono text-slate-500">
                          {d.device_id} · {d.field_name || d.field_id}
                        </p>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5 justify-end">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                            d.connection_status === 'online'
                              ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                              : d.connection_status === 'offline'
                              ? 'bg-rose-50 text-rose-800 border-rose-200'
                              : 'bg-amber-50 text-amber-800 border-amber-200'
                          }`}
                        >
                          {statusLabel}
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                            isWokwiOrSim
                              ? 'bg-amber-100 text-amber-900 border-amber-200'
                              : 'bg-emerald-100 text-emerald-900 border-emerald-200'
                          }`}
                        >
                          {d.device_source === 'wokwi'
                            ? t.soil.sourceWokwi
                            : d.device_source === 'physical'
                            ? t.soil.sourcePhysical
                            : d.device_source === 'manual'
                            ? t.soil.sourceManual
                            : t.soil.sourceSimulated}
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
                      <span>
                        {t.soil.moisturePct}:{' '}
                        <strong>
                          {d.latest_soil_moisture !== null ? `${d.latest_soil_moisture}%` : t.soil.unavailableValue}
                        </strong>
                      </span>
                      {d.device_key_prefix && (
                        <span className="font-mono text-[10px] bg-white px-2 py-0.5 rounded border border-slate-200">
                          {d.device_key_prefix}***
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <button
                        type="button"
                        disabled={iotBusy}
                        onClick={() => handleRotateDeviceKey(d.device_id)}
                        className="px-2.5 py-1 rounded-lg bg-white hover:bg-slate-100 border border-slate-200 text-[11px] font-semibold text-slate-700 inline-flex items-center gap-1"
                      >
                        <KeyRound className="h-3 w-3" />
                        <span>{t.soil.rotateKeyBtn}</span>
                      </button>
                      <button
                        type="button"
                        disabled={iotBusy}
                        onClick={() =>
                          handleToggleDeviceStatus(
                            d.device_id,
                            d.configured_status === 'Offline' ? 'Online' : 'Offline'
                          )
                        }
                        className="px-2.5 py-1 rounded-lg bg-white hover:bg-slate-100 border border-slate-200 text-[11px] font-semibold text-slate-700"
                      >
                        {d.configured_status === 'Offline' ? t.soil.toggleOnlineBtn : t.soil.toggleOfflineBtn}
                      </button>
                      <button
                        type="button"
                        disabled={iotBusy}
                        onClick={() => handleDeleteDevice(d.device_id)}
                        className="px-2.5 py-1 rounded-lg bg-rose-50 hover:bg-rose-100 border border-rose-200 text-[11px] font-semibold text-rose-800 inline-flex items-center gap-1 ml-auto"
                      >
                        <Trash2 className="h-3 w-3" />
                        <span>{t.soil.deleteDeviceBtn}</span>
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </DashboardShell>
  );
}
