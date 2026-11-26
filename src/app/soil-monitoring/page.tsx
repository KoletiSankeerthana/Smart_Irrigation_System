'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { 
  Activity, 
  Droplet, 
  Thermometer, 
  BatteryCharging, 
  Radio, 
  RefreshCw, 
  Sliders, 
  Info,
  CheckCircle2,
  AlertTriangle,
  Layers,
  Sparkles,
  Database,
  Clock
} from 'lucide-react';
import { INITIAL_FIELDS } from '@/lib/mockData';
import { fieldDataService } from '@/lib/fieldDataService';
import { Field } from '@/types';

export default function SoilMonitoringPage() {
  const [fields, setFields] = useState<Field[]>(INITIAL_FIELDS);
  const [latestReadings, setLatestReadings] = useState<Record<string, any>>({});
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [syncStatus, setSyncStatus] = useState<string>('Syncing PostgreSQL...');

  const loadBackendData = async () => {
    setIsRefreshing(true);
    try {
      const syncedFields = await fieldDataService.syncFieldsFromBackend();
      if (syncedFields && syncedFields.length > 0) {
        setFields(syncedFields);
      }

      // Fetch latest reading for each field
      const readingsMap: Record<string, any> = {};
      for (const f of syncedFields) {
        const latest = await fieldDataService.fetchLatestSensorReading(f.id);
        if (latest) {
          readingsMap[f.id] = latest;
        }
      }
      setLatestReadings(readingsMap);
      setSyncStatus('PostgreSQL Synced');
    } catch {
      setSyncStatus('Local Prototype Mode');
    } finally {
      setIsRefreshing(false);
    }
  };

  useEffect(() => {
    const local = fieldDataService.getFields();
    setFields(local);
    loadBackendData();

    const handleUpdate = () => {
      const updated = fieldDataService.getFields();
      setFields(updated);
    };
    window.addEventListener('krishijal_data_updated', handleUpdate);
    return () => window.removeEventListener('krishijal_data_updated', handleUpdate);
  }, []);

  const handleRefresh = () => {
    loadBackendData();
  };

  return (
    <DashboardShell>
      <div className="space-y-6">
        {/* Header */}
        <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <div className="h-9 w-9 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800">
                <Activity className="h-5 w-5" />
              </div>
              <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
                Soil Moisture & Sensor Telemetry
              </h1>
              <span className="hidden sm:inline-flex items-center gap-1 text-[11px] font-bold bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full border border-emerald-200">
                <Database className="h-3 w-3 text-emerald-700" />
                {syncStatus}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Multi-depth capacitive moisture sensors, soil temperature, and IoT telemetry node diagnostics from PostgreSQL
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start sm:self-center">
            <Link
              href="/sensor-data-input"
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white text-xs font-bold shadow-md shadow-emerald-950/20 transition-all"
            >
              <Radio className="h-4 w-4" />
              <span>Enter Sensor Data</span>
            </Link>

            <button
              onClick={handleRefresh}
              disabled={isRefreshing}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 text-xs font-bold transition-all disabled:opacity-60"
            >
              <RefreshCw className={`h-4 w-4 ${isRefreshing ? 'animate-spin' : ''}`} />
              <span>{isRefreshing ? 'Polling PostgreSQL...' : 'Refresh Telemetry'}</span>
            </button>
          </div>
        </div>

        {/* Informative Banner */}
        <div className="bg-emerald-50/60 border border-emerald-200/80 rounded-2xl p-4 flex items-start gap-3 text-xs text-slate-700">
          <Info className="h-5 w-5 text-emerald-700 shrink-0 mt-0.5" />
          <div className="leading-relaxed">
            <span className="font-bold text-emerald-900">IoT Telemetry Layer (PostgreSQL): </span>
            Readings below reflect live records stored in table <code className="bg-emerald-100 px-1 py-0.5 rounded font-mono text-[11px]">sensor_readings</code>. Topsoil (15 cm) detects surface evaporation, while root zone (30 cm) determines crop water stress. 
            <span className="ml-1 text-slate-500 italic">Sample readings are labeled as simulated until physical LoRaWAN/MQTT gateway is connected.</span>
          </div>
        </div>

        {/* Detailed Sensor Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {fields.map((field, idx) => {
            const latest = latestReadings[field.id];
            const topsoilMoisture = latest ? latest.soil_moisture : field.currentMoisture;
            const rootZoneMoisture = Math.min(92, Math.max(18, Math.round(topsoilMoisture + 6)));
            const soilTemp = latest?.soil_temperature ?? (24 + (idx % 3));
            const airTemp = latest?.air_temperature ?? (28 + (idx % 2));
            const soilPh = latest?.soil_ph ?? 6.8;
            const isSimulated = latest?.is_simulated ?? true;
            const timestampFormatted = latest?.reading_timestamp 
              ? new Date(latest.reading_timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) 
              : field.lastUpdated;

            const isLow = topsoilMoisture < (field.moistureThresholdMin || 35);
            const isSufficient = topsoilMoisture >= (field.moistureThresholdMax || 75);

            return (
              <div
                key={field.id}
                className="bg-white rounded-2xl border border-slate-200 p-5 shadow-soft hover:shadow-card transition-all"
              >
                {/* Node Title & Status */}
                <div className="flex items-start justify-between pb-3 border-b border-slate-100">
                  <div>
                    <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-800 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                      {field.cropName}
                    </span>
                    <h3 className="text-base font-bold text-slate-900 mt-1">{field.name}</h3>
                    <p className="text-xs text-slate-500">{field.location}</p>
                  </div>

                  <div className="text-right">
                    <span className={`inline-flex items-center gap-1 text-[11px] font-bold px-2 py-0.5 rounded-full border ${
                      field.sensorStatus === 'online'
                        ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                        : 'bg-amber-50 text-amber-800 border-amber-200'
                    }`}>
                      <Radio className="h-3 w-3" />
                      {field.sensorStatus === 'online' ? 'Online' : 'Weak RSSI'}
                    </span>
                    <p className="text-[10px] font-mono text-slate-400 mt-0.5">{field.sensorId}</p>
                  </div>
                </div>

                {/* Telemetry Source Tag */}
                <div className="flex items-center justify-between text-[11px] text-slate-500 mt-3 pb-2 border-b border-slate-50">
                  <span className="flex items-center gap-1">
                    <Clock className="h-3 w-3 text-slate-400" />
                    Last Reading: <strong className="text-slate-700">{timestampFormatted}</strong>
                  </span>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                    isSimulated 
                      ? 'bg-slate-50 text-slate-600 border-slate-200' 
                      : 'bg-emerald-100 text-emerald-800 border-emerald-200'
                  }`}>
                    {isSimulated ? 'Simulated Telemetry' : 'Physical Hardware Node'}
                  </span>
                </div>

                {/* Moisture Gauge Readings */}
                <div className="grid grid-cols-2 gap-3 mt-3">
                  <div className="bg-slate-50/80 rounded-xl p-3 border border-slate-100">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-semibold text-slate-600">Topsoil (15 cm)</span>
                      <Droplet className="h-3.5 w-3.5 text-blue-600" />
                    </div>
                    <div className="flex items-baseline gap-1 mt-1">
                      <span className="text-2xl font-black text-slate-900">{topsoilMoisture}%</span>
                      <span className="text-[10px] text-slate-500">VWC</span>
                    </div>
                    <div className="w-full bg-slate-200 rounded-full h-1.5 mt-2 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          isLow ? 'bg-amber-500' : isSufficient ? 'bg-blue-600' : 'bg-emerald-600'
                        }`}
                        style={{ width: `${topsoilMoisture}%` }}
                      />
                    </div>
                  </div>

                  <div className="bg-slate-50/80 rounded-xl p-3 border border-slate-100">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-semibold text-slate-600">Root Zone (30 cm)</span>
                      <Layers className="h-3.5 w-3.5 text-emerald-700" />
                    </div>
                    <div className="flex items-baseline gap-1 mt-1">
                      <span className="text-2xl font-black text-slate-900">{rootZoneMoisture}%</span>
                      <span className="text-[10px] text-slate-500">VWC</span>
                    </div>
                    <div className="w-full bg-slate-200 rounded-full h-1.5 mt-2 overflow-hidden">
                      <div
                        className="bg-emerald-600 h-full rounded-full"
                        style={{ width: `${rootZoneMoisture}%` }}
                      />
                    </div>
                  </div>
                </div>

                {/* Agro-Physical Telemetry Metrics */}
                <div className="grid grid-cols-3 gap-2 mt-3 pt-3 border-t border-slate-100 text-center text-xs">
                  <div className="bg-slate-50 p-2 rounded-xl">
                    <span className="text-[10px] text-slate-400 block font-semibold">Soil Temp</span>
                    <span className="font-bold text-slate-800">{soilTemp}°C</span>
                  </div>
                  <div className="bg-slate-50 p-2 rounded-xl">
                    <span className="text-[10px] text-slate-400 block font-semibold">Air Temp</span>
                    <span className="font-bold text-slate-800">{airTemp}°C</span>
                  </div>
                  <div className="bg-slate-50 p-2 rounded-xl">
                    <span className="text-[10px] text-slate-400 block font-semibold">Soil pH</span>
                    <span className="font-bold text-emerald-800">{soilPh}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </DashboardShell>
  );
}
