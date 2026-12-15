'use client';

import React, { useState, useEffect, useMemo, useCallback } from 'react';
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  ReferenceLine,
} from 'recharts';
import {
  Activity,
  Droplets,
  Thermometer,
  Calendar,
  Filter,
  Download,
  RefreshCw,
  Database,
  Radio,
  Sprout,
  AlertCircle,
  TrendingDown,
  TrendingUp,
  Clock,
  Sparkles,
  Info,
  CheckCircle2,
  Table as TableIcon,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { fieldDataService } from '@/lib/fieldDataService';
import { useTranslation } from '@/lib/languageContext';

export const HistoricalAnalyticsSection: React.FC = () => {
  const { t } = useTranslation();
  // Filter States
  const [selectedField, setSelectedField] = useState<string>('all');
  const [selectedSensor, setSelectedSensor] = useState<string>('all');
  const [dateRange, setDateRange] = useState<string>('weekly');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');

  // Data States
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [analyticsData, setAnalyticsData] = useState<any | null>(null);
  const [showTablePreview, setShowTablePreview] = useState<boolean>(false);
  const [exportNotice, setExportNotice] = useState<string | null>(null);

  // Fetch data from backend
  const loadAnalytics = useCallback(async () => {
    if (startDate && endDate && startDate > endDate) {
      setError(t.historyPage.invalidDateRange);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await fieldDataService.fetchHistoricalAnalytics({
        fieldId: selectedField,
        sensorId: selectedSensor,
        dateRange: startDate || endDate ? 'custom' : dateRange,
        startDate: startDate ? `${startDate}T00:00:00Z` : undefined,
        endDate: endDate ? `${endDate}T23:59:59Z` : undefined,
        limit: 1000,
      });

      if (data) {
        setAnalyticsData(data);
      } else {
        setError('Failed to fetch historical sensor readings from FastAPI backend.');
      }
    } catch (err: any) {
      console.error('Analytics load error:', err);
      setError(err?.message || 'Could not connect to PostgreSQL database via backend API.');
    } finally {
      setLoading(false);
    }
  }, [selectedField, selectedSensor, dateRange, startDate, endDate, t.historyPage.invalidDateRange]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  // Handle sensor filter reset when field changes
  const handleFieldChange = (newField: string) => {
    setSelectedField(newField);
    setSelectedSensor('all');
  };

  // Filtered Sensors available for the chosen field
  const filteredSensorOptions = useMemo(() => {
    if (!analyticsData?.available_sensors) return [];
    if (selectedField === 'all') return analyticsData.available_sensors;
    return analyticsData.available_sensors.filter((s: any) => s.field_id === selectedField);
  }, [analyticsData, selectedField]);

  // CSV Export Functionality
  const handleExportCSV = () => {
    if (!analyticsData?.time_series || analyticsData.time_series.length === 0) {
      setExportNotice('No data points available to export.');
      setTimeout(() => setExportNotice(null), 3000);
      return;
    }

    const headers = [
      'Reading ID',
      'Timestamp (UTC)',
      'Field ID',
      'Field Name',
      'Sensor ID',
      'Soil Moisture (% VWC)',
      'Soil Temperature (°C)',
      'Air Temperature (°C)',
      'Soil pH',
      'Ambient Humidity (% RH)',
      'Stream Type',
      'Notes',
    ];

    const rows = analyticsData.time_series.map((p: any) => [
      `"${p.reading_id}"`,
      `"${p.timestamp}"`,
      `"${p.field_id}"`,
      `"${p.field_name}"`,
      `"${p.sensor_id}"`,
      p.soil_moisture ?? '',
      p.soil_temperature ?? '',
      p.air_temperature ?? '',
      p.soil_ph ?? '',
      p.humidity ?? '',
      p.is_simulated ? '"Simulated Prototype"' : '"Physical Hardware"',
      `"${(p.notes || '').replace(/"/g, '""')}"`,
    ]);

    const csvContent = [headers.join(','), ...rows.map((r: any) => r.join(','))].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    const cleanField = selectedField === 'all' ? 'all_fields' : selectedField;
    link.setAttribute('download', `krishijal_sensor_readings_${cleanField}_${dateRange}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);

    setExportNotice(`Exported ${analyticsData.time_series.length} records to CSV.`);
    setTimeout(() => setExportNotice(null), 4000);
  };

  const stats = analyticsData?.statistics;
  const timeSeries = analyticsData?.time_series || [];
  const dailyActivity = analyticsData?.daily_activity || [];
  const fieldsList = analyticsData?.available_fields || [];

  return (
    <section className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft space-y-6">
      {/* 1. Header & Section Context */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <div className="h-9 w-9 rounded-xl bg-emerald-100 text-emerald-800 flex items-center justify-center font-bold">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg sm:text-xl font-black text-slate-900 tracking-tight flex items-center gap-2">
                {t.historyPage.historicalAnalyticsTitle}
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                {t.historyPage.historicalAnalyticsSubtitle}
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start lg:self-center">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-bold bg-emerald-50 text-emerald-800 border border-emerald-200 px-3 py-1 rounded-full">
            <Database className="h-3 w-3 text-emerald-600" />
            <span>PostgreSQL Historical Store</span>
          </span>

          <span className="inline-flex items-center gap-1.5 text-[11px] font-bold bg-teal-50 text-teal-800 border border-teal-200 px-2.5 py-1 rounded-full">
            <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
            <span>FastAPI REST Ingested</span>
          </span>
        </div>
      </div>

      {/* 2. Interactive Filter Toolbar */}
      <div className="bg-slate-50/80 rounded-2xl p-4 border border-slate-200/80 flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs">
        {/* Dropdowns */}
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Field Selection */}
          <div className="flex items-center gap-1.5 bg-white px-2.5 py-1.5 rounded-xl border border-slate-200 shadow-2xs">
            <Sprout className="h-3.5 w-3.5 text-emerald-700 shrink-0" />
            <label className="text-[11px] font-bold text-slate-500 uppercase">{t.overview.selectedFieldLabel}:</label>
            <select
              value={selectedField}
              onChange={(e) => handleFieldChange(e.target.value)}
              className="bg-transparent font-bold text-slate-800 focus:outline-hidden text-xs cursor-pointer"
            >
              <option value="all">{t.historyPage.allFields}</option>
              {fieldsList.map((f: any) => (
                <option key={f.field_id} value={f.field_id}>
                  {f.field_name} ({f.crop_type})
                </option>
              ))}
            </select>
          </div>

          {/* Sensor Selection */}
          <div className="flex items-center gap-1.5 bg-white px-2.5 py-1.5 rounded-xl border border-slate-200 shadow-2xs">
            <Radio className="h-3.5 w-3.5 text-teal-700 shrink-0" />
            <label className="text-[11px] font-bold text-slate-500 uppercase">Sensor:</label>
            <select
              value={selectedSensor}
              onChange={(e) => setSelectedSensor(e.target.value)}
              className="bg-transparent font-bold text-slate-800 focus:outline-hidden text-xs cursor-pointer"
            >
              <option value="all">All IoT Nodes</option>
              {filteredSensorOptions.map((s: any) => (
                <option key={s.sensor_id} value={s.sensor_id}>
                  {s.sensor_id} ({s.sensor_type?.split(' ')[0] || 'Node'})
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Date Range Buttons & Action Buttons */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Date Range Pills */}
          <div className="inline-flex bg-slate-200/80 p-0.5 rounded-xl border border-slate-300/60">
            {[
              { id: 'daily', label: t.soil.periodDaily },
              { id: 'weekly', label: t.soil.periodWeekly },
              { id: 'monthly', label: t.soil.periodMonthly },
              { id: 'all', label: t.soil.periodAll },
            ].map((r) => (
              <button
                key={r.id}
                onClick={() => {
                  setStartDate('');
                  setEndDate('');
                  setDateRange(r.id);
                }}
                className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-all ${
                  !startDate && !endDate && dateRange === r.id
                    ? 'bg-emerald-800 text-white shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {r.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1.5 bg-white px-2 py-1 rounded-xl border border-slate-200">
            <span className="text-[10px] font-bold text-slate-400 uppercase">{t.historyPage.dateFromLabel}:</span>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              aria-label={t.historyPage.dateFromLabel}
              className="text-xs font-semibold text-slate-700 bg-transparent focus:outline-hidden"
            />
            <span className="text-[10px] font-bold text-slate-400 uppercase ml-1">{t.historyPage.dateToLabel}:</span>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              aria-label={t.historyPage.dateToLabel}
              className="text-xs font-semibold text-slate-700 bg-transparent focus:outline-hidden"
            />
          </div>

          {/* Refresh Button */}
          <button
            onClick={loadAnalytics}
            disabled={loading}
            className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-100 text-slate-700 font-bold transition-colors shadow-2xs"
            title="Reload from PostgreSQL"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin text-emerald-700' : ''}`} />
            <span className="hidden sm:inline">{t.actions.refresh}</span>
          </button>

          {/* CSV Export Button */}
          <button
            onClick={handleExportCSV}
            disabled={loading || timeSeries.length === 0}
            className="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-emerald-800 hover:bg-emerald-900 text-white font-bold transition-all shadow-xs disabled:opacity-50"
          >
            <Download className="h-3.5 w-3.5" />
            <span>{t.historyPage.exportCsvBtn}</span>
          </button>
        </div>
      </div>

      {/* Export Feedback Toast */}
      {exportNotice && (
        <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 flex items-center gap-2 animate-in fade-in">
          <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
          <span>{exportNotice}</span>
        </div>
      )}

      {/* Error State Banner */}
      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-2xl text-xs text-red-800 flex items-center justify-between gap-3 animate-in fade-in">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-5 w-5 text-red-600 shrink-0" />
            <div>
              <p className="font-bold">Error loading database analytics</p>
              <p className="text-[11px] text-red-700 mt-0.5">{error}</p>
            </div>
          </div>
          <button
            onClick={loadAnalytics}
            className="px-3 py-1.5 bg-red-600 hover:bg-red-700 text-white rounded-xl font-bold transition-colors shadow-xs"
          >
            Retry Connection
          </button>
        </div>
      )}

      {/* Stale or Offline Sensor Warning */}
      {!loading && stats?.latest_reading_is_stale && (
        <div className="p-3.5 bg-amber-50 border border-amber-200 rounded-2xl text-xs text-amber-900 flex items-start gap-2.5">
          <AlertCircle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold">{t.soil.staleSensorWarning}</p>
            {stats.stale_warning && (
              <p className="text-[11px] text-amber-800 mt-0.5">{stats.stale_warning}</p>
            )}
          </div>
        </div>
      )}

      {/* 3. Five Historical Statistics Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
        {/* Stat 1: Total Readings */}
        <div className="bg-slate-50 p-3.5 rounded-2xl border border-slate-100 flex flex-col justify-between">
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Total Readings</span>
          <div className="mt-1 flex items-baseline gap-1">
            <span className="text-2xl font-black text-slate-900">
              {loading ? '...' : stats?.total_readings ?? 0}
            </span>
            <span className="text-[10px] font-semibold text-slate-500">Records</span>
          </div>
          <span className="text-[10px] font-semibold text-emerald-700 mt-1 block">
            {loading
              ? '...'
              : `${stats?.actual_readings_count ?? 0} ${t.soil.actualReadingBadge} / ${stats?.simulated_readings_count ?? 0} ${t.soil.simulatedReadingBadge}`}
          </span>
        </div>

        {/* Stat 2: Average Moisture */}
        <div className="bg-slate-50 p-3.5 rounded-2xl border border-slate-100 flex flex-col justify-between">
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Avg Soil Moisture</span>
          <div className="mt-1 flex items-baseline gap-1">
            <span className="text-2xl font-black text-emerald-800">
              {loading ? '...' : `${stats?.avg_moisture ?? 0}%`}
            </span>
            <span className="text-[10px] font-semibold text-slate-500">VWC</span>
          </div>
          <span className="text-[10px] font-semibold text-slate-500 mt-1 block">
            Optimal Root Range
          </span>
        </div>

        {/* Stat 3: Min Moisture */}
        <div className="bg-slate-50 p-3.5 rounded-2xl border border-slate-100 flex flex-col justify-between">
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Min Soil Moisture</span>
          <div className="mt-1 flex items-baseline gap-1">
            <span className="text-2xl font-black text-red-700">
              {loading ? '...' : `${stats?.min_moisture ?? 0}%`}
            </span>
            <span className="text-[10px] font-semibold text-slate-500">VWC</span>
          </div>
          <span className="text-[10px] font-semibold text-red-600/80 mt-1 block">
            Lowest Trough
          </span>
        </div>

        {/* Stat 4: Max Moisture */}
        <div className="bg-slate-50 p-3.5 rounded-2xl border border-slate-100 flex flex-col justify-between">
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Max Soil Moisture</span>
          <div className="mt-1 flex items-baseline gap-1">
            <span className="text-2xl font-black text-blue-700">
              {loading ? '...' : `${stats?.max_moisture ?? 0}%`}
            </span>
            <span className="text-[10px] font-semibold text-slate-500">VWC</span>
          </div>
          <span className="text-[10px] font-semibold text-blue-600/80 mt-1 block">
            Peak Field Capacity
          </span>
        </div>

        {/* Stat 5: Latest Reading & Timestamp */}
        <div className="bg-gradient-to-br from-emerald-50 via-teal-50/50 to-white p-3.5 rounded-2xl border border-emerald-200/80 col-span-2 sm:col-span-1 flex flex-col justify-between">
          <span className="text-[10px] font-bold text-emerald-800 uppercase tracking-wider">Latest Telemetry</span>
          <div className="mt-1 flex items-baseline gap-1.5">
            <span className="text-2xl font-black text-emerald-950">
              {loading ? '...' : stats?.latest_reading_moisture !== undefined ? `${stats.latest_reading_moisture}%` : 'N/A'}
            </span>
            <span className="text-[10px] font-bold text-emerald-700">VWC</span>
          </div>
          <p className="text-[10px] text-slate-500 mt-1 truncate">
            {stats?.latest_reading_timestamp
              ? new Date(stats.latest_reading_timestamp).toLocaleString('en-US', {
                  month: 'short',
                  day: 'numeric',
                  hour: '2-digit',
                  minute: '2-digit',
                })
              : 'Synced from DB'}
          </p>
        </div>
      </div>

      {/* Empty State */}
      {!loading && timeSeries.length === 0 && !error && (
        <div className="p-8 text-center bg-slate-50 rounded-2xl border border-slate-200 space-y-3">
          <div className="h-12 w-12 rounded-full bg-slate-200 text-slate-500 mx-auto flex items-center justify-center">
            <Filter className="h-6 w-6" />
          </div>
          <h3 className="font-bold text-slate-800 text-sm">No Sensor Readings Found</h3>
          <p className="text-xs text-slate-500 max-w-sm mx-auto">
            No sensor readings in <code className="font-mono">krishijal_db</code> match the selected field, sensor, or date range window.
          </p>
          <button
            onClick={() => {
              setSelectedField('all');
              setSelectedSensor('all');
              setStartDate('');
              setEndDate('');
              setDateRange('all');
            }}
            className="px-3 py-1.5 rounded-xl bg-emerald-800 text-white text-xs font-bold hover:bg-emerald-900 transition-colors shadow-xs"
          >
            {t.historyPage.resetFilters}
          </button>
        </div>
      )}

      {/* 4. Chart 1: Soil Moisture Trend Line Chart */}
      {timeSeries.length > 0 && (
        <div className="bg-slate-50/50 rounded-2xl p-4 sm:p-5 border border-slate-200/80 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-slate-200/60">
            <div>
              <h3 className="text-sm sm:text-base font-bold text-slate-900 flex items-center gap-2">
                <Droplets className="h-4 w-4 text-emerald-700" />
                Soil Moisture Trend (% VWC) Against Timestamp
              </h3>
              <p className="text-[11px] text-slate-500 mt-0.5">
                Volumetric water content chronologically recorded across root-zone capacitive IoT nodes
              </p>
            </div>
            <div className="flex items-center gap-2 text-[10px] text-slate-500 font-semibold">
              <span className="flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-emerald-700" /> VWC Curve
              </span>
              <span className="flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-amber-500" /> 35% Min Wilting Threshold
              </span>
              <span className="flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-blue-500" /> 75% Optimal Ceiling
              </span>
            </div>
          </div>

          <div className="h-72 w-full pt-2">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={timeSeries} margin={{ top: 10, right: 15, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                <XAxis
                  dataKey="formatted_time"
                  tick={{ fontSize: 10, fill: '#64748b' }}
                  tickLine={false}
                  minTickGap={24}
                />
                <YAxis
                  domain={[10, 90]}
                  tick={{ fontSize: 10, fill: '#64748b' }}
                  tickLine={false}
                  unit="%"
                />
                <Tooltip
                  content={({ active, payload }) => {
                    if (active && payload && payload.length) {
                      const pt = payload[0].payload;
                      return (
                        <div className="bg-slate-900 text-white p-3 rounded-xl shadow-xl text-xs space-y-1 border border-slate-800">
                          <div className="flex items-center justify-between gap-2 border-b border-slate-700 pb-1">
                            <span className="font-bold text-emerald-400">{pt.formatted_time}</span>
                            <span className="text-[10px] text-slate-400 font-mono">{pt.sensor_id}</span>
                          </div>
                          <p className="text-slate-200">
                            Field: <strong className="text-white">{pt.field_name}</strong>
                          </p>
                          <p className="text-emerald-300 font-bold text-sm">
                            Soil Moisture: {pt.soil_moisture}% VWC
                          </p>
                          {pt.soil_temperature !== null && (
                            <p className="text-slate-300 text-[11px]">
                              Soil Temp: {pt.soil_temperature}°C
                            </p>
                          )}
                          <div className="text-[10px] text-slate-400 pt-1 border-t border-slate-800 flex items-center justify-between gap-2">
                            <span>Target: 35% – 75%</span>
                            <span className={pt.soil_moisture < 35 ? 'text-red-400 font-bold' : 'text-emerald-400'}>
                              {pt.soil_moisture < 35 ? 'Below Threshold' : 'Hydrated'}
                            </span>
                          </div>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <ReferenceLine
                  y={35}
                  stroke="#f59e0b"
                  strokeDasharray="4 4"
                  label={{ value: '35% Min Threshold', fill: '#d97706', fontSize: 10, position: 'insideBottomLeft' }}
                />
                <ReferenceLine
                  y={75}
                  stroke="#3b82f6"
                  strokeDasharray="4 4"
                  label={{ value: '75% Capacity', fill: '#2563eb', fontSize: 10, position: 'insideTopLeft' }}
                />
                <Line
                  type="monotone"
                  dataKey="soil_moisture"
                  stroke="#047857"
                  strokeWidth={2.5}
                  dot={{ r: 3, fill: '#047857', strokeWidth: 1.5, stroke: '#fff' }}
                  activeDot={{ r: 6, fill: '#10b981' }}
                  name="Soil Moisture (% VWC)"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* 5. Chart 2: Temperature & Microclimate Humidity Dynamics */}
      {timeSeries.length > 0 && (
        <div className="bg-slate-50/50 rounded-2xl p-4 sm:p-5 border border-slate-200/80 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-slate-200/60">
            <div>
              <h3 className="text-sm sm:text-base font-bold text-slate-900 flex items-center gap-2">
                <Thermometer className="h-4 w-4 text-amber-700" />
                Soil Temperature, Air Temperature &amp; Relative Humidity
              </h3>
              <p className="text-[11px] text-slate-500 mt-0.5">
                Thermal dissipation and canopy moisture dynamics across time
              </p>
            </div>
            <div className="flex items-center gap-2 text-[10px] text-slate-500 font-semibold">
              <span className="flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-amber-600" /> Soil Temp (°C)
              </span>
              <span className="flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-red-500" /> Air Temp (°C)
              </span>
              <span className="flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-blue-500" /> Humidity (% RH)
              </span>
            </div>
          </div>

          <div className="h-72 w-full pt-2">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={timeSeries} margin={{ top: 10, right: 15, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                <XAxis
                  dataKey="formatted_time"
                  tick={{ fontSize: 10, fill: '#64748b' }}
                  tickLine={false}
                  minTickGap={24}
                />
                <YAxis
                  yAxisId="temp"
                  domain={[15, 45]}
                  tick={{ fontSize: 10, fill: '#64748b' }}
                  tickLine={false}
                  unit="°C"
                />
                <YAxis
                  yAxisId="humidity"
                  orientation="right"
                  domain={[20, 100]}
                  tick={{ fontSize: 10, fill: '#3b82f6' }}
                  tickLine={false}
                  unit="%"
                />
                <Tooltip
                  content={({ active, payload }) => {
                    if (active && payload && payload.length) {
                      const pt = payload[0].payload;
                      return (
                        <div className="bg-slate-900 text-white p-3 rounded-xl shadow-xl text-xs space-y-1 border border-slate-800">
                          <p className="font-bold text-slate-300 border-b border-slate-700 pb-1">
                            {pt.formatted_time} • {pt.field_name}
                          </p>
                          <p className="text-amber-300">
                            Soil Temp: <strong className="text-white">{pt.soil_temperature ?? 'N/A'}°C</strong>
                          </p>
                          <p className="text-red-300">
                            Air Temp: <strong className="text-white">{pt.air_temperature ?? 'N/A'}°C</strong>
                          </p>
                          <p className="text-blue-300">
                            Ambient Humidity: <strong className="text-white">{pt.humidity ?? 'N/A'}% RH</strong>
                          </p>
                          <p className="text-[10px] text-slate-400 pt-1 border-t border-slate-800">
                            Soil pH: {pt.soil_ph ?? 'N/A'}
                          </p>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <Legend iconType="circle" wrapperStyle={{ fontSize: 11, paddingTop: 6 }} />
                <Line
                  yAxisId="temp"
                  type="monotone"
                  dataKey="soil_temperature"
                  stroke="#d97706"
                  strokeWidth={2}
                  dot={{ r: 2 }}
                  name="Soil Temp (°C)"
                  connectNulls
                />
                <Line
                  yAxisId="temp"
                  type="monotone"
                  dataKey="air_temperature"
                  stroke="#ef4444"
                  strokeWidth={2}
                  dot={{ r: 2 }}
                  name="Air Temp (°C)"
                  connectNulls
                />
                <Line
                  yAxisId="humidity"
                  type="monotone"
                  dataKey="humidity"
                  stroke="#3b82f6"
                  strokeWidth={2}
                  strokeDasharray="4 2"
                  dot={{ r: 2 }}
                  name="Humidity (% RH)"
                  connectNulls
                />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="p-2.5 rounded-xl bg-amber-50/60 border border-amber-200/60 text-[11px] text-amber-900 flex items-center gap-2">
            <Info className="h-4 w-4 text-amber-700 shrink-0" />
            <span>
              <strong>Sensor Parameter Note: </strong>
              Soil and air temperatures are measured in-situ by field sensor probes. Relative humidity (%) is correlated from associated meteorological records (<code className="font-mono">weather_data</code>), as capacitive in-ground probes do not measure air humidity.
            </span>
          </div>
        </div>
      )}

      {/* 6. Chart 3: Sensor Activity & Logging Frequency */}
      {dailyActivity.length > 0 && (
        <div className="bg-slate-50/50 rounded-2xl p-4 sm:p-5 border border-slate-200/80 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-slate-200/60">
            <div>
              <h3 className="text-sm sm:text-base font-bold text-slate-900 flex items-center gap-2">
                <Calendar className="h-4 w-4 text-teal-700" />
                Sensor Telemetry Activity (Readings Collected Per Day)
              </h3>
              <p className="text-[11px] text-slate-500 mt-0.5">
                Daily ingestion packet volume stored in PostgreSQL database
              </p>
            </div>
            <span className="text-[11px] font-bold text-teal-800 bg-teal-50 px-2.5 py-0.5 rounded-full border border-teal-200">
              {dailyActivity.length} Days Recorded
            </span>
          </div>

          <div className="h-60 w-full pt-2">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dailyActivity} margin={{ top: 10, right: 15, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                <XAxis
                  dataKey="label"
                  tick={{ fontSize: 10, fill: '#64748b' }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fontSize: 10, fill: '#64748b' }}
                  tickLine={false}
                  allowDecimals={false}
                  unit=" pkts"
                />
                <Tooltip
                  content={({ active, payload }) => {
                    if (active && payload && payload.length) {
                      const item = payload[0].payload;
                      return (
                        <div className="bg-slate-900 text-white p-3 rounded-xl shadow-xl text-xs space-y-1 border border-slate-800">
                          <p className="font-bold text-teal-400 border-b border-slate-700 pb-1">
                            {item.date} ({item.label})
                          </p>
                          <p className="text-white font-bold text-sm">
                            Readings Ingested: {item.count}
                          </p>
                          <p className="text-slate-300 text-[11px]">
                            Daily Avg Moisture: {item.avg_moisture}% VWC
                          </p>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <Bar
                  dataKey="count"
                  fill="#0d9488"
                  radius={[6, 6, 0, 0]}
                  name="Readings Logged"
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* 7. Filtered Telemetry Data Table Preview */}
      {timeSeries.length > 0 && (
        <div className="border border-slate-200 rounded-2xl overflow-hidden">
          <button
            onClick={() => setShowTablePreview(!showTablePreview)}
            className="w-full px-4 py-3 bg-slate-50 hover:bg-slate-100 flex items-center justify-between text-xs font-bold text-slate-800 transition-colors"
          >
            <div className="flex items-center gap-2">
              <TableIcon className="h-4 w-4 text-emerald-800" />
              <span>{showTablePreview ? t.historyPage.hideDataTable : t.historyPage.showDataTable} ({timeSeries.length})</span>
            </div>
            <div className="flex items-center gap-1 text-slate-500 text-[11px]">
              <span>{showTablePreview ? t.historyPage.hideDataTable : t.historyPage.showDataTable}</span>
              {showTablePreview ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            </div>
          </button>

          {showTablePreview && (
            <div className="max-h-80 overflow-y-auto divide-y divide-slate-100 text-[11px]">
              <table className="w-full text-left">
                <thead className="bg-slate-100 text-slate-600 sticky top-0 font-bold">
                  <tr>
                    <th className="p-2.5">Timestamp (UTC)</th>
                    <th className="p-2.5">Field</th>
                    <th className="p-2.5">Sensor ID</th>
                    <th className="p-2.5">Moisture</th>
                    <th className="p-2.5">Soil Temp</th>
                    <th className="p-2.5">Air Temp</th>
                    <th className="p-2.5">Humidity</th>
                    <th className="p-2.5">pH</th>
                    <th className="p-2.5">Type</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {timeSeries.map((row: any) => (
                    <tr key={row.reading_id} className="hover:bg-slate-50/80">
                      <td className="p-2.5 font-mono text-slate-700">{row.formatted_time}</td>
                      <td className="p-2.5 font-semibold text-slate-900">{row.field_name}</td>
                      <td className="p-2.5 font-mono text-emerald-800 font-bold">{row.sensor_id}</td>
                      <td className="p-2.5 font-black text-slate-900">{row.soil_moisture}%</td>
                      <td className="p-2.5 text-slate-700">{row.soil_temperature !== null ? `${row.soil_temperature}°C` : '-'}</td>
                      <td className="p-2.5 text-slate-700">{row.air_temperature !== null ? `${row.air_temperature}°C` : '-'}</td>
                      <td className="p-2.5 text-blue-700">{row.humidity !== null ? `${row.humidity}%` : '-'}</td>
                      <td className="p-2.5 text-slate-700">{row.soil_ph !== null ? row.soil_ph : '-'}</td>
                      <td className="p-2.5">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          row.is_simulated
                            ? 'bg-amber-100 text-amber-800'
                            : 'bg-emerald-100 text-emerald-800'
                        }`}>
                          {row.is_simulated ? t.soil.simulatedReadingBadge : t.soil.actualReadingBadge}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </section>
  );
};
