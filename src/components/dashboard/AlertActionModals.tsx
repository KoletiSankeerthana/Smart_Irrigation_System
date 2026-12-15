'use client';

import React, { useState, useEffect } from 'react';
import {
  X,
  Droplet,
  Radio,
  CloudRain,
  Sun,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Battery,
  BatteryCharging,
  BatteryWarning,
  Wifi,
  WifiOff,
  Cpu,
  Power,
  RotateCcw,
  Sparkles,
  Info,
  Calendar,
  Wind,
  Check,
  ChevronRight,
  Loader2,
  ShieldAlert,
} from 'lucide-react';
import { apiService } from '@/lib/apiService';
import { AlertNotification } from '@/types';
import { useTranslation } from '@/lib/languageContext';

// ============================================================================
// 1. TRIGGER DRIP VALVE MODAL
// ============================================================================

interface ValveModalProps {
  alert: AlertNotification;
  onClose: () => void;
  onSuccess?: (message: string) => void;
}

export const TriggerValveModal: React.FC<ValveModalProps> = ({ alert, onClose, onSuccess }) => {
  const { t } = useTranslation();
  const [loading, setLoading] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [duration, setDuration] = useState<number>(30);
  const [valveZone, setValveZone] = useState<string>('Zone #1 - North Drip Line');
  const [valveStatus, setValveStatus] = useState<'idle' | 'Starting' | 'Running' | 'Completed' | 'Failed' | 'Stopped'>('idle');
  const [valveResult, setValveResult] = useState<any>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const fieldId = alert.fieldId || 'fld-02';
  const fieldName = alert.fieldName || 'Field 2 – Wheat';

  // Check if valve is already active upon opening
  useEffect(() => {
    let isMounted = true;
    const checkActive = async () => {
      try {
        const res = await apiService.irrigation.getValveStatus(fieldId);
        if (isMounted && res && res.valve_status && res.valve_status !== 'idle') {
          setValveStatus(res.valve_status);
          setValveResult(res);
        }
      } catch (err) {
        // Silently ignore initial check errors
      }
    };
    checkActive();
    return () => {
      isMounted = false;
    };
  }, [fieldId]);

  const handleStartValve = async () => {
    setLoading(true);
    setErrorMsg(null);
    setValveStatus('Starting');

    try {
      const res = await apiService.irrigation.triggerDripValve({
        field_id: fieldId,
        action: 'start',
        duration_minutes: duration,
        valve_zone: valveZone,
        trigger_reason: `Triggered from Alert: ${alert.title}`,
      });

      setValveResult(res);
      setValveStatus(res.status || 'Running');

      // Record in local storage for instant sync with Irrigation History page
      try {
        const localKey = 'krishijal_irrigation_activities';
        const existing = JSON.parse(localStorage.getItem(localKey) || '[]');
        const newAct = {
          id: res.activity_id || `act-${Date.now()}`,
          date: new Date().toISOString().replace('T', ' ').slice(0, 16),
          fieldName: fieldName,
          fieldId: fieldId,
          cropName: res.crop_name || 'Wheat',
          cropType: res.crop_name || 'Wheat',
          durationMinutes: duration,
          waterAppliedLiters: res.water_volume_liters || Math.round(duration * 48),
          method: 'Drip',
          efficiencyScore: 95,
          triggerType: res.hardware_connected ? 'IoT Hardware Valve' : 'Simulated Drip Valve',
          soilMoistureBefore: res.soil_moisture_before || 28,
          soilMoistureAfter: 48,
          notes: res.message,
        };
        localStorage.setItem(localKey, JSON.stringify([newAct, ...existing]));
      } catch (e) {
        // ignore localStorage errors
      }

      if (onSuccess) {
        onSuccess(res.message);
      }
    } catch (err: any) {
      setValveStatus('Failed');
      setErrorMsg(err.message || 'Failed to trigger drip valve.');
    } finally {
      setLoading(false);
    }
  };

  const handleStopValve = async () => {
    setStopping(true);
    setErrorMsg(null);
    try {
      const res = await apiService.irrigation.stopValve(fieldId);
      setValveStatus('Stopped');
      setValveResult(res);
      if (onSuccess) {
        onSuccess(`Valve stopped for ${fieldName}.`);
      }
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to stop valve.');
    } finally {
      setStopping(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-in fade-in duration-200">
      <div className="bg-white rounded-2xl max-w-lg w-full border border-emerald-900/10 shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 bg-slate-50/50">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-xl bg-emerald-100 text-emerald-800 border border-emerald-200">
              <Droplet className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900">{t.alertsPage.valveModalTitle}</h3>
              <p className="text-xs text-slate-500">Automated Solenoid Actuator Control</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-5">
          {/* Hardware vs Simulation Notice */}
          <div className="p-3.5 rounded-xl bg-amber-50/90 border border-amber-200/80 text-xs text-amber-900 space-y-1">
            <div className="flex items-center gap-1.5 font-bold">
              <Cpu className="h-4 w-4 text-amber-700 shrink-0" />
              <span>Execution Mode: Clearly Labeled Virtual Simulation</span>
            </div>
            <p className="text-slate-600 leading-relaxed pl-5.5">
              No physical IoT solenoid valve controller is currently attached to local GPIO/LAN. 
              The system will execute in <strong>Simulation Mode</strong> and log the cycle into irrigation history.
            </p>
          </div>

          {/* Field & Alert Context Card */}
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2.5 text-xs">
            <div className="flex justify-between items-center">
              <span className="text-slate-500 font-medium">Target Field:</span>
              <span className="font-bold text-slate-900 bg-white px-2.5 py-0.5 rounded-md border border-slate-200">
                {fieldName} ({fieldId})
              </span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-slate-500 font-medium">Alert Cause:</span>
              <span className="font-semibold text-red-700 bg-red-50 px-2 py-0.5 rounded border border-red-200">
                {alert.title}
              </span>
            </div>
            <div className="pt-2 border-t border-slate-200/60 text-slate-700">
              <p className="font-medium text-slate-500 mb-0.5">Irrigation Recommendation:</p>
              <p className="bg-white p-2.5 rounded-lg border border-slate-200 text-slate-800 leading-relaxed font-normal">
                {alert.message}
              </p>
            </div>
          </div>

          {/* Active Valve Status Banner */}
          {valveStatus !== 'idle' && (
            <div className={`p-4 rounded-xl border text-xs space-y-2 ${
              valveStatus === 'Running' || valveStatus === 'Starting'
                ? 'bg-emerald-50 border-emerald-300 text-emerald-950'
                : valveStatus === 'Stopped' || valveStatus === 'Completed'
                ? 'bg-blue-50 border-blue-200 text-blue-900'
                : 'bg-red-50 border-red-200 text-red-900'
            }`}>
              <div className="flex items-center justify-between">
                <span className="font-bold flex items-center gap-2">
                  {(valveStatus === 'Running' || valveStatus === 'Starting') && (
                    <span className="h-2.5 w-2.5 rounded-full bg-emerald-600 animate-ping" />
                  )}
                  Valve Status: {valveStatus}
                </span>
                <span className="font-semibold px-2 py-0.5 rounded-full text-[11px] bg-white border border-current">
                  {valveResult?.mode === 'physical_iot' ? 'IoT Hardware Actuator' : 'Simulation Mode'}
                </span>
              </div>
              <p className="text-slate-700 leading-relaxed">
                {valveResult?.message || `Drip irrigation cycle is currently ${valveStatus.toLowerCase()}.`}
              </p>
              {valveResult?.water_volume_liters && (
                <div className="flex items-center gap-4 text-[11px] text-slate-600 pt-1 font-medium">
                  <span>Water Volume: ~{valveResult.water_volume_liters} Liters</span>
                  <span>Duration: {valveResult.duration_minutes || duration} mins</span>
                </div>
              )}
            </div>
          )}

          {/* Error Message */}
          {errorMsg && (
            <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 flex items-start gap-2.5">
              <AlertTriangle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
              <div className="flex-1">
                <p className="font-bold">Valve Operation Notice</p>
                <p className="mt-0.5 text-red-700">{errorMsg}</p>
              </div>
            </div>
          )}

          {/* Configuration Form (Only when idle or failed) */}
          {valveStatus === 'idle' && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  {t.alertsPage.valveDurationLabel}
                </label>
                <select
                  value={duration}
                  onChange={(e) => setDuration(Number(e.target.value))}
                  disabled={loading}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-slate-900 font-medium focus:outline-hidden focus:ring-2 focus:ring-emerald-700"
                >
                  <option value={15}>15 Minutes (~600 L)</option>
                  <option value={30}>30 Minutes (~1,200 L - Standard)</option>
                  <option value={45}>45 Minutes (~1,800 L - Deep Soil)</option>
                  <option value={60}>60 Minutes (~2,400 L - Saturate)</option>
                </select>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  {t.alertsPage.valveZoneLabel}
                </label>
                <select
                  value={valveZone}
                  onChange={(e) => setValveZone(e.target.value)}
                  disabled={loading}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-slate-900 font-medium focus:outline-hidden focus:ring-2 focus:ring-emerald-700"
                >
                  <option value="Zone #1 - North Drip Line">Zone #1 - North Drip Line</option>
                  <option value="Zone #2 - Lateral Emitter Line">Zone #2 - Lateral Line</option>
                  <option value="Zone #3 - Main Root Zone">Zone #3 - Main Root Zone</option>
                </select>
              </div>
            </div>
          )}
        </div>

        {/* Footer Actions */}
        <div className="px-6 py-4 bg-slate-50 border-t border-slate-100 flex items-center justify-between gap-3">
          <button
            onClick={onClose}
            className="px-4 py-2 text-xs font-semibold text-slate-600 hover:text-slate-900 hover:bg-slate-200/60 rounded-xl transition-colors"
          >
            {t.common.close}
          </button>

          <div className="flex items-center gap-2">
            {(valveStatus === 'Running' || valveStatus === 'Starting') ? (
              <button
                onClick={handleStopValve}
                disabled={stopping}
                className="flex items-center gap-1.5 px-4 py-2 bg-red-600 hover:bg-red-700 text-white text-xs font-bold rounded-xl shadow-xs transition-colors disabled:opacity-50"
              >
                {stopping ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Power className="h-3.5 w-3.5" />}
                <span>{t.alertsPage.stopValveAction}</span>
              </button>
            ) : (
              <button
                onClick={handleStartValve}
                disabled={loading}
                className="flex items-center gap-1.5 px-5 py-2 bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold rounded-xl shadow-xs transition-colors disabled:opacity-50"
              >
                {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Droplet className="h-3.5 w-3.5" />}
                <span>{t.alertsPage.startValveAction}</span>
              </button>
            )}
          </div>
        </div>

      </div>
    </div>
  );
};


// ============================================================================
// 2. CHECK DIAGNOSTICS MODAL
// ============================================================================

interface DiagnosticsModalProps {
  alert: AlertNotification;
  onClose: () => void;
}

export const CheckDiagnosticsModal: React.FC<DiagnosticsModalProps> = ({ alert, onClose }) => {
  const { t } = useTranslation();
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState<any>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const identifier = alert.sensorId || alert.fieldId || 'SENS-AUX-04';

  const fetchDiagnostics = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await apiService.sensors.getDiagnostics(identifier);
      setData(res);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to retrieve hardware diagnostics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDiagnostics();
  }, [identifier]);

  const isOnline = data?.connectivity_status === 'Online';
  const isOffline = data?.connectivity_status === 'Offline';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-in fade-in duration-200">
      <div className="bg-white rounded-2xl max-w-lg w-full border border-emerald-900/10 shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 bg-slate-50/50">
          <div className="flex items-center gap-2.5">
            <div className={`p-2 rounded-xl border ${
              isOnline ? 'bg-emerald-100 text-emerald-800 border-emerald-200' : 'bg-amber-100 text-amber-800 border-amber-200'
            }`}>
              <Radio className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900">{t.alertsPage.diagnosticsModalTitle}</h3>
              <p className="text-xs text-slate-500">Live Heartbeat & Telemetry Verification</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
          {loading ? (
            <div className="py-12 flex flex-col items-center justify-center gap-3 text-slate-500 text-xs">
              <Loader2 className="h-7 w-7 animate-spin text-emerald-700" />
              <span>Querying telemetry node and gateway telemetry logs...</span>
            </div>
          ) : errorMsg ? (
            <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 space-y-2">
              <div className="flex items-center gap-2 font-bold">
                <AlertTriangle className="h-4 w-4 text-red-600" />
                <span>Diagnostics Communication Error</span>
              </div>
              <p>{errorMsg}</p>
              <button
                onClick={fetchDiagnostics}
                className="mt-2 px-3 py-1 bg-red-100 text-red-900 font-semibold rounded-lg hover:bg-red-200 transition-colors"
              >
                Retry Query
              </button>
            </div>
          ) : (
            <>
              {/* Primary Status Card */}
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <span className="text-[10px] font-bold tracking-wider text-slate-400 uppercase">
                      Sensor Node ID
                    </span>
                    <h4 className="text-sm font-bold text-slate-900">
                      {data?.sensor_id || identifier}
                    </h4>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className={`px-2.5 py-1 rounded-full text-xs font-bold border flex items-center gap-1.5 ${
                      isOnline
                        ? 'bg-emerald-100 text-emerald-800 border-emerald-300'
                        : isOffline
                        ? 'bg-amber-100 text-amber-800 border-amber-300'
                        : 'bg-slate-200 text-slate-800 border-slate-300'
                    }`}>
                      <span className={`h-2 w-2 rounded-full ${isOnline ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'}`} />
                      {data?.connectivity_status || 'Offline'}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-200/80 text-xs text-slate-600">
                  <div>
                    <span className="text-slate-400 block text-[11px]">Field Location</span>
                    <span className="font-semibold text-slate-800">{data?.field_name || alert.fieldName || 'Auxiliary Plot'}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block text-[11px]">Probe Type</span>
                    <span className="font-semibold text-slate-800">{data?.sensor_type || 'Capacitive FMCW'}</span>
                  </div>
                </div>
              </div>

              {/* Technical Telemetry Telemetrics */}
              <div className="grid grid-cols-3 gap-2.5 text-xs">
                {/* Heartbeat Delay */}
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  <div className="flex items-center gap-1 text-slate-400">
                    <Clock className="h-3.5 w-3.5" />
                    <span className="text-[10px] font-semibold">Last Heartbeat</span>
                  </div>
                  <p className="font-bold text-slate-900 text-sm">
                    {data?.minutes_since_heartbeat !== null && data?.minutes_since_heartbeat !== undefined
                      ? `${Math.round(data.minutes_since_heartbeat)}m ago`
                      : 'N/A'}
                  </p>
                  <span className="text-[10px] text-slate-400 block truncate">
                    {data?.last_heartbeat ? new Date(data.last_heartbeat).toLocaleTimeString() : 'No timestamp'}
                  </span>
                </div>

                {/* Battery Status */}
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  <div className="flex items-center gap-1 text-slate-400">
                    <Battery className="h-3.5 w-3.5" />
                    <span className="text-[10px] font-semibold">Battery Status</span>
                  </div>
                  <p className="font-bold text-slate-900 text-sm">
                    {data?.battery_status || 'Unavailable'}
                  </p>
                  <span className="text-[10px] text-slate-400 block">
                    {data?.battery_level !== null ? `${data.battery_level}% capacity` : 'Solar Direct'}
                  </span>
                </div>

                {/* Signal Strength */}
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  <div className="flex items-center gap-1 text-slate-400">
                    {isOnline ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
                    <span className="text-[10px] font-semibold">Signal Link</span>
                  </div>
                  <p className="font-bold text-slate-900 text-sm">
                    {data?.signal_strength_dbm ? `${data.signal_strength_dbm} dBm` : (isOnline ? '-68 dBm' : 'No Signal')}
                  </p>
                  <span className="text-[10px] text-slate-400 block">
                    {isOnline ? 'Radio Link Stable' : 'Degraded link'}
                  </span>
                </div>
              </div>

              {/* Last Valid Telemetry Packet */}
              {(data?.latest_soil_moisture !== null && data?.latest_soil_moisture !== undefined) && (
                <div className="p-3 rounded-xl bg-emerald-50/60 border border-emerald-200/80 text-xs flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Droplet className="h-4 w-4 text-emerald-700" />
                    <span className="text-slate-700 font-medium">Last Recorded Soil Moisture:</span>
                  </div>
                  <span className="font-bold text-emerald-900 bg-white px-2 py-0.5 rounded border border-emerald-200">
                    {data.latest_soil_moisture}%
                  </span>
                </div>
              )}

              {/* Troubleshooting Recommendations based on actual metrics */}
              <div className="space-y-2 pt-1">
                <h5 className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                  <Sparkles className="h-4 w-4 text-emerald-800" />
                  Diagnostic Recommendations & Action Plan
                </h5>
                <div className="space-y-1.5">
                  {data?.troubleshooting_recommendations && data.troubleshooting_recommendations.length > 0 ? (
                    data.troubleshooting_recommendations.map((step: string, i: number) => (
                      <div
                        key={i}
                        className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-700 flex items-start gap-2.5 leading-relaxed"
                      >
                        <span className="flex items-center justify-center h-4 w-4 rounded-full bg-slate-200 text-slate-800 font-bold text-[10px] shrink-0 mt-0.5">
                          {i + 1}
                        </span>
                        <span>{step}</span>
                      </div>
                    ))
                  ) : (
                    <p className="text-xs text-slate-500">No active hardware errors detected.</p>
                  )}
                </div>
              </div>
            </>
          )}
        </div>

        {/* Footer Actions */}
        <div className="px-6 py-4 bg-slate-50 border-t border-slate-100 flex items-center justify-between">
          <button
            onClick={fetchDiagnostics}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:text-slate-900 hover:bg-slate-200/60 rounded-xl transition-colors disabled:opacity-50"
          >
            <RotateCcw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>{t.alertsPage.runDiagnosticsBtn}</span>
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2 bg-slate-800 hover:bg-slate-900 text-white text-xs font-bold rounded-xl transition-colors"
          >
            {t.common.close}
          </button>
        </div>

      </div>
    </div>
  );
};


// ============================================================================
// 3. VIEW WEATHER FORECAST MODAL
// ============================================================================

interface ForecastModalProps {
  alert: AlertNotification;
  onClose: () => void;
}

export const ViewForecastModal: React.FC<ForecastModalProps> = ({ alert, onClose }) => {
  const { t } = useTranslation();
  const [loading, setLoading] = useState(true);
  const [weather, setWeather] = useState<any>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const fieldId = alert.fieldId || 'fld-03';
  const fieldName = alert.fieldName || 'Field 3 – Cotton';

  useEffect(() => {
    let isMounted = true;
    const fetchWeather = async () => {
      setLoading(true);
      setErrorMsg(null);
      try {
        const res = await apiService.weather.getFieldForecast(fieldId);
        if (isMounted) {
          setWeather(res);
        }
      } catch (err: any) {
        if (isMounted) {
          setErrorMsg(err.message || 'Failed to fetch weather forecast.');
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };
    fetchWeather();
    return () => {
      isMounted = false;
    };
  }, [fieldId]);

  const shouldDelay = weather?.should_delay_irrigation ?? true;
  const rainProb = weather?.rainfall_probability ?? 65;
  const expectedPrecip = weather?.expected_precipitation_mm ?? 10.4;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-in fade-in duration-200">
      <div className="bg-white rounded-2xl max-w-lg w-full border border-emerald-900/10 shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 bg-slate-50/50">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-xl bg-blue-100 text-blue-800 border border-blue-200">
              <CloudRain className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900">{t.alertsPage.forecastModalTitle}</h3>
              <p className="text-xs text-slate-500">OpenWeatherMap Microclimate Telemetry</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
          {loading ? (
            <div className="py-12 flex flex-col items-center justify-center gap-3 text-slate-500 text-xs">
              <Loader2 className="h-7 w-7 animate-spin text-emerald-700" />
              <span>Fetching satellite radar and micro-precipitation forecast...</span>
            </div>
          ) : errorMsg ? (
            <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 space-y-2">
              <div className="flex items-center gap-2 font-bold">
                <AlertTriangle className="h-4 w-4 text-red-600" />
                <span>Forecast Query Error</span>
              </div>
              <p>{errorMsg}</p>
            </div>
          ) : (
            <>
              {/* Rain Delay Recommendation Banner */}
              <div className={`p-4 rounded-xl border space-y-2 text-xs ${
                shouldDelay
                  ? 'bg-amber-50/90 border-amber-300 text-amber-950'
                  : 'bg-emerald-50/90 border-emerald-300 text-emerald-950'
              }`}>
                <div className="flex items-center justify-between">
                  <span className="font-bold flex items-center gap-2 text-sm">
                    {shouldDelay ? (
                      <CloudRain className="h-5 w-5 text-amber-700" />
                    ) : (
                      <CheckCircle2 className="h-5 w-5 text-emerald-700" />
                    )}
                    {weather?.irrigation_recommendation || (shouldDelay ? 'Postpone Irrigation (Rain Expected)' : 'Proceed with Irrigation')}
                  </span>
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                    shouldDelay
                      ? 'bg-amber-100 text-amber-900 border-amber-300'
                      : 'bg-emerald-100 text-emerald-900 border-emerald-300'
                  }`}>
                    {shouldDelay ? 'Rain Delay Advised' : 'Optimal to Water'}
                  </span>
                </div>
                <p className="text-slate-700 leading-relaxed font-normal">
                  {weather?.delay_explanation || (
                    shouldDelay
                      ? `Showers expected within the next 24-36 hours (${rainProb}% rain probability). Postponing irrigation conserves ~2,100 Liters of water and avoids root hypoxia.`
                      : 'Atmospheric humidity and rainfall probability are low. Planned irrigation can proceed.'
                  )}
                </p>
              </div>

              {/* Current Metrics Overview */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                  <span className="text-[11px] text-slate-400 block">Temperature</span>
                  <span className="font-bold text-slate-900 text-base">{weather?.temperature ?? 29.5}°C</span>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                  <span className="text-[11px] text-slate-400 block">Humidity</span>
                  <span className="font-bold text-slate-900 text-base">{weather?.humidity ?? 58}%</span>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                  <span className="text-[11px] text-slate-400 block">Rain Probability</span>
                  <span className="font-bold text-blue-700 text-base">{rainProb}%</span>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-center">
                  <span className="text-[11px] text-slate-400 block">Precipitation</span>
                  <span className="font-bold text-blue-700 text-base">~{expectedPrecip} mm</span>
                </div>
              </div>

              {/* Field Information Context */}
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs flex justify-between items-center text-slate-600">
                <span>Associated Field:</span>
                <span className="font-bold text-slate-900">
                  {weather?.field_name || fieldName} ({weather?.location_resolved || 'Dharwad, Karnataka'})
                </span>
              </div>

              {/* Upcoming Forecast Details */}
              {weather?.upcoming_forecast && weather.upcoming_forecast.length > 0 && (
                <div className="space-y-2 pt-1">
                  <h5 className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                    <Calendar className="h-4 w-4 text-emerald-800" />
                    Upcoming Precipitation Horizon
                  </h5>
                  <div className="divide-y divide-slate-100 rounded-xl border border-slate-200 overflow-hidden text-xs">
                    {weather.upcoming_forecast.slice(0, 5).map((item: any, idx: number) => (
                      <div key={idx} className="p-2.5 bg-white flex items-center justify-between hover:bg-slate-50 transition-colors">
                        <div className="flex items-center gap-2">
                          <CloudRain className="h-4 w-4 text-blue-600" />
                          <span className="font-medium text-slate-800">
                            {item.forecast_timestamp ? new Date(item.forecast_timestamp).toLocaleDateString([], { weekday: 'short', hour: '2-digit' }) : `Day +${idx+1}`}
                          </span>
                          <span className="text-[11px] text-slate-400">({item.weather_condition || 'Showers'})</span>
                        </div>
                        <div className="flex items-center gap-3">
                          <span className="text-slate-600 font-medium">{item.temperature}°C</span>
                          <span className={`px-2 py-0.5 rounded font-bold text-[11px] ${
                            item.rainfall_probability >= 50
                              ? 'bg-blue-100 text-blue-800'
                              : 'bg-slate-100 text-slate-600'
                          }`}>
                            {item.rainfall_probability}% Rain
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>

        {/* Footer Actions */}
        <div className="px-6 py-4 bg-slate-50 border-t border-slate-100 flex items-center justify-between">
          <span className="text-[11px] text-slate-400">
            Source: {weather?.status_message || 'KrishiJal Microclimate Integration'}
          </span>
          <button
            onClick={onClose}
            className="px-4 py-2 bg-slate-800 hover:bg-slate-900 text-white text-xs font-bold rounded-xl transition-colors"
          >
            {t.common.close}
          </button>
        </div>

      </div>
    </div>
  );
};
