'use client';

import React, { useState, useEffect, useCallback } from 'react';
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
  Droplet,
  Activity,
  BarChart3,
  AlertCircle,
  RefreshCw,
  Calendar,
  Sprout,
  Info,
} from 'lucide-react';
import { apiService } from '@/lib/apiService';
import { fieldDataService } from '@/lib/fieldDataService';
import { useTranslation } from '@/lib/languageContext';

type WaterPeriod = 'daily' | 'weekly' | 'monthly';

export const ChartsSection: React.FC = () => {
  const { t } = useTranslation();
  const [isMounted, setIsMounted] = useState(false);
  const [selectedField, setSelectedField] = useState<string>('all');
  const [period, setPeriod] = useState<WaterPeriod>('weekly');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [waterData, setWaterData] = useState<any | null>(null);
  const [moistureSeries, setMoistureSeries] = useState<any[]>([]);

  useEffect(() => {
    setIsMounted(true);
  }, []);

  const loadAnalytics = useCallback(async () => {
    if (startDate && endDate && startDate > endDate) {
      setError(t.historyPage.invalidDateRange);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const dateRange = period === 'daily' ? '24h' : period === 'weekly' ? '7d' : '30d';
      const [usageRes, histRes] = await Promise.all([
        apiService.analytics.getWaterUsage({
          fieldId: selectedField,
          period,
          dateRange: startDate || endDate ? 'all' : 'all',
          startDate: startDate ? `${startDate}T00:00:00Z` : undefined,
          endDate: endDate ? `${endDate}T23:59:59Z` : undefined,
        }),
        fieldDataService
          .fetchHistoricalAnalytics({
            fieldId: selectedField,
            dateRange: startDate || endDate ? 'custom' : dateRange,
            startDate: startDate ? `${startDate}T00:00:00Z` : undefined,
            endDate: endDate ? `${endDate}T23:59:59Z` : undefined,
            limit: 500,
          })
          .catch(() => null),
      ]);

      setWaterData(usageRes);
      setMoistureSeries(histRes?.time_series || []);
    } catch (err: any) {
      setError(err?.message || 'Unable to load water usage analytics from PostgreSQL.');
    } finally {
      setLoading(false);
    }
  }, [selectedField, period, startDate, endDate, t.historyPage.invalidDateRange]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  if (!isMounted) {
    return (
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl p-6 border border-emerald-900/10 shadow-soft h-80 flex items-center justify-center text-slate-400 text-sm">
          {t.reportsPage.loadingCharts}
        </div>
        <div className="bg-white rounded-2xl p-6 border border-emerald-900/10 shadow-soft h-80 flex items-center justify-center text-slate-400 text-sm">
          {t.reportsPage.loadingCharts}
        </div>
      </div>
    );
  }

  const buckets = waterData?.buckets || [];
  const fieldBreakdown = waterData?.field_breakdown || [];
  const availableFields = waterData?.available_fields || [];
  const hasRecordedWater = Boolean(waterData?.has_recorded_water_data);

  return (
    <div className="space-y-6">
      {/* Analytics Filter Bar */}
      <div className="bg-white rounded-2xl p-4 sm:p-5 border border-emerald-900/10 shadow-soft flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Period Switcher */}
          <div className="inline-flex bg-slate-100 p-1 rounded-xl border border-slate-200">
            {[
              { id: 'daily' as WaterPeriod, label: t.reportsPage.dailyWaterTab },
              { id: 'weekly' as WaterPeriod, label: t.reportsPage.weeklyWaterTab },
              { id: 'monthly' as WaterPeriod, label: t.reportsPage.monthlyWaterTab },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setPeriod(tab.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  period === tab.id
                    ? 'bg-emerald-800 text-white shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Field Filter */}
          <div className="flex items-center gap-1.5 bg-slate-50 px-3 py-1.5 rounded-xl border border-slate-200 text-xs">
            <Sprout className="h-3.5 w-3.5 text-emerald-700" />
            <select
              value={selectedField}
              onChange={(e) => setSelectedField(e.target.value)}
              className="bg-transparent font-bold text-slate-800 focus:outline-hidden"
            >
              <option value="all">{t.historyPage.allFields}</option>
              {availableFields.map((f: any) => (
                <option key={f.field_id} value={f.field_id}>
                  {f.field_name} ({f.crop_type})
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Date Range + Refresh */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="flex items-center gap-1.5 bg-slate-50 px-2.5 py-1.5 rounded-xl border border-slate-200">
            <Calendar className="h-3.5 w-3.5 text-slate-500" />
            <span className="text-[10px] font-bold text-slate-400 uppercase">{t.historyPage.dateFromLabel}:</span>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="bg-transparent font-semibold text-slate-700 focus:outline-hidden"
            />
            <span className="text-[10px] font-bold text-slate-400 uppercase ml-1">{t.historyPage.dateToLabel}:</span>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="bg-transparent font-semibold text-slate-700 focus:outline-hidden"
            />
          </div>

          <button
            onClick={loadAnalytics}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 font-bold transition-colors"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>{t.actions.refresh}</span>
          </button>
        </div>
      </div>

      {/* Error State */}
      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-2xl text-xs text-red-800 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-5 w-5 text-red-600 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            onClick={loadAnalytics}
            className="px-3 py-1.5 bg-red-700 text-white rounded-xl font-bold"
          >
            {t.actions.refresh}
          </button>
        </div>
      )}

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 1. Water Consumption Over Time (Daily / Weekly / Monthly) */}
        <div className="bg-white rounded-2xl p-5 border border-emerald-900/10 shadow-soft min-w-0">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Droplet className="h-4 w-4 text-blue-700" />
                {t.reportsPage.waterConsumptionTitle}
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">{t.reportsPage.waterConsumptionSubtitle}</p>
            </div>
            <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-blue-50 text-blue-800 border border-blue-200 self-start">
              {hasRecordedWater
                ? `${(waterData?.total_water_liters ?? 0).toLocaleString()} ${t.common.liters}`
                : t.soil.unavailableValue}
            </span>
          </div>

          {!loading && !hasRecordedWater ? (
            <div className="h-64 flex flex-col items-center justify-center text-center p-6 bg-slate-50/70 rounded-xl mt-4 border border-dashed border-slate-200">
              <Info className="h-7 w-7 text-slate-400 mb-2" />
              <p className="text-sm font-bold text-slate-700">{t.reportsPage.waterDataUnavailableTitle}</p>
              <p className="text-xs text-slate-500 mt-1 max-w-sm">
                {waterData?.data_availability_note || t.reportsPage.waterDataUnavailableDesc}
              </p>
            </div>
          ) : (
            <div className="h-64 w-full mt-4">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={buckets} margin={{ top: 10, right: 10, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f2" />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} unit=" L" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#1e293b',
                      borderRadius: '10px',
                      border: 'none',
                      color: '#fff',
                      fontSize: '12px',
                    }}
                  />
                  <Legend iconType="circle" wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                  <Bar
                    dataKey="physical_iot_liters"
                    stackId="water"
                    name={t.reportsPage.traditionalUsage}
                    fill="#047857"
                    radius={[0, 0, 0, 0]}
                    barSize={26}
                  />
                  <Bar
                    dataKey="simulation_liters"
                    stackId="water"
                    name={t.reportsPage.aiOptimizedUsage}
                    fill="#3b82f6"
                    radius={[6, 6, 0, 0]}
                    barSize={26}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 2. Field-wise Water Consumption Comparison */}
        <div className="bg-white rounded-2xl p-5 border border-emerald-900/10 shadow-soft min-w-0">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-emerald-700" />
                {t.reportsPage.fieldComparisonTitle}
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">{t.reportsPage.fieldComparisonSubtitle}</p>
            </div>
            <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 self-start">
              {fieldBreakdown.length} {t.reportsPage.activeFieldsMonitored}
            </span>
          </div>

          {!loading && (!hasRecordedWater || fieldBreakdown.length === 0) ? (
            <div className="h-64 flex flex-col items-center justify-center text-center p-6 bg-slate-50/70 rounded-xl mt-4 border border-dashed border-slate-200">
              <Info className="h-7 w-7 text-slate-400 mb-2" />
              <p className="text-sm font-bold text-slate-700">{t.reportsPage.waterDataUnavailableTitle}</p>
              <p className="text-xs text-slate-500 mt-1 max-w-sm">
                {waterData?.data_availability_note || t.reportsPage.waterDataUnavailableDesc}
              </p>
            </div>
          ) : (
            <div className="h-64 w-full mt-4">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={fieldBreakdown} margin={{ top: 10, right: 10, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f2" />
                  <XAxis dataKey="field_name" tick={{ fontSize: 10, fill: '#64748b' }} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} unit=" L" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#1e293b',
                      borderRadius: '10px',
                      border: 'none',
                      color: '#fff',
                      fontSize: '12px',
                    }}
                  />
                  <Bar
                    dataKey="total_liters"
                    name={t.reportsPage.waterSaved}
                    fill="#0d9488"
                    radius={[6, 6, 0, 0]}
                    barSize={28}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 3. Irrigation Cycle Frequency Chart */}
        <div className="bg-white rounded-2xl p-5 border border-emerald-900/10 shadow-soft min-w-0">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Calendar className="h-4 w-4 text-teal-700" />
                {t.reportsPage.irrigationFrequencyTitle}
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">{t.reportsPage.irrigationFrequencySubtitle}</p>
            </div>
            <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-teal-50 text-teal-800 border border-teal-200 self-start">
              {waterData?.recorded_cycles_count ?? 0} {t.reportsPage.recordedCyclesLabel}
            </span>
          </div>

          {!loading && buckets.length === 0 ? (
            <div className="h-64 flex flex-col items-center justify-center text-center p-6 bg-slate-50/70 rounded-xl mt-4 border border-dashed border-slate-200">
              <Info className="h-7 w-7 text-slate-400 mb-2" />
              <p className="text-xs text-slate-500">{t.historyPage.noMatchingRecords}</p>
            </div>
          ) : (
            <div className="h-64 w-full mt-4">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={buckets} margin={{ top: 10, right: 10, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f2" />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#1e293b',
                      borderRadius: '10px',
                      border: 'none',
                      color: '#fff',
                      fontSize: '12px',
                    }}
                  />
                  <Bar
                    dataKey="irrigation_count"
                    name={t.reportsPage.recordedCyclesLabel}
                    fill="#0f766e"
                    radius={[6, 6, 0, 0]}
                    barSize={24}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 4. Soil Moisture Trend Chart */}
        <div className="bg-white rounded-2xl p-5 border border-emerald-900/10 shadow-soft min-w-0">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Activity className="h-4 w-4 text-emerald-700" />
                {t.reportsPage.moistureTrendTitle}
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">{t.reportsPage.moistureTrendSubtitle}</p>
            </div>
            <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 self-start">
              {moistureSeries.length} {t.soil.moisturePct}
            </span>
          </div>

          {!loading && moistureSeries.length === 0 ? (
            <div className="h-64 flex flex-col items-center justify-center text-center p-6 bg-slate-50/70 rounded-xl mt-4 border border-dashed border-slate-200">
              <Info className="h-7 w-7 text-slate-400 mb-2" />
              <p className="text-xs text-slate-500">{t.soil.noReadingsFound}</p>
            </div>
          ) : (
            <div className="h-64 w-full mt-4">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={moistureSeries} margin={{ top: 10, right: 10, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f2" />
                  <XAxis dataKey="formatted_time" tick={{ fontSize: 10, fill: '#64748b' }} tickLine={false} minTickGap={24} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} unit="%" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#1e293b',
                      borderRadius: '10px',
                      border: 'none',
                      color: '#fff',
                      fontSize: '12px',
                    }}
                  />
                  <ReferenceLine y={35} stroke="#f59e0b" strokeDasharray="4 4" />
                  <ReferenceLine y={75} stroke="#3b82f6" strokeDasharray="4 4" />
                  <Line
                    type="monotone"
                    dataKey="soil_moisture"
                    name={t.soil.moisturePct}
                    stroke="#047857"
                    strokeWidth={2.5}
                    dot={{ r: 2.5 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
