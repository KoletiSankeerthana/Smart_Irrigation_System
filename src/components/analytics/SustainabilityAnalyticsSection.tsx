'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  ComposedChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import {
  Leaf,
  Droplets,
  Sparkles,
  Scale,
  AlertTriangle,
  RefreshCw,
  Loader2,
  Info,
  Sprout,
  RotateCcw,
} from 'lucide-react';
import { apiService } from '@/lib/apiService';
import { useTranslation } from '@/lib/languageContext';

type PeriodOption = 'daily' | 'weekly' | 'monthly' | 'seasonal';
type DateWindowOption = '24h' | '7d' | '14d' | '30d' | '90d' | 'all' | 'custom';

interface SustainabilityData {
  period: string;
  date_range: string;
  generated_at: string;
  actual_recorded_water_liters: number | null;
  estimated_requirement_liters: number | null;
  ml_predicted_volume_liters: number | null;
  recommended_volume_liters: number | null;
  actual_vs_estimated_diff_liters: number | null;
  potential_savings_opportunity_liters: number | null;
  is_verified_measured_savings: boolean;
  efficiency_indicator_pct: number | null;
  total_irrigation_cycles: number;
  metered_cycles_count: number;
  unmetered_cycles_count: number;
  physical_iot_cycles_count: number;
  simulated_cycles_count: number;
  water_completeness_pct: number | null;
  fresh_telemetry_fields_count: number;
  stale_or_missing_fields_count: number;
  total_fields_count: number;
  availability_status: string;
  calculation_methodology: Record<string, string>;
  limitations: Array<Record<string, string>>;
  time_series: Array<{
    period_key: string;
    label: string;
    actual_water_liters: number | null;
    metered_cycles: number;
    unmetered_cycles: number;
    total_cycles: number;
    expected_rainfall_mm: number | null;
    avg_soil_moisture_pct: number | null;
    physical_iot_liters: number;
    simulated_liters: number;
  }>;
  field_comparisons: Array<{
    field_id: string;
    field_name: string;
    crop_type: string | null;
    area_acres: number | null;
    actual_recorded_water_liters: number | null;
    estimated_requirement_liters: number | null;
    ml_predicted_volume_liters: number | null;
    recommended_volume_liters: number | null;
    actual_vs_estimated_diff_liters: number | null;
    potential_savings_opportunity_liters: number | null;
    efficiency_indicator_pct: number | null;
    irrigation_frequency: number;
    metered_cycles: number;
    unmetered_cycles: number;
    avg_soil_moisture_pct: number | null;
    sensor_status: string;
    is_stale_sensor: boolean;
    has_missing_data: boolean;
    data_source_note: string;
  }>;
  crop_breakdown: Array<{
    crop_type: string;
    fields_count: number;
    actual_water_liters: number | null;
    estimated_requirement_liters: number | null;
    seasonal_requirement_liters: number | null;
    irrigation_frequency: number;
    metered_cycles: number;
    unmetered_cycles: number;
    avg_soil_moisture_pct: number | null;
  }>;
  recommendations: Array<{
    key: string;
    severity: string;
    field_id: string | null;
    field_name: string | null;
    limitation_note: string | null;
    title_i18n: Record<string, string>;
    description_i18n: Record<string, string>;
  }>;
  available_fields: Array<{ id: string; field_name: string; crop_type?: string | null }>;
  available_crops: string[];
}

export const SustainabilityAnalyticsSection: React.FC = () => {
  const { lang, t, localizeCrop } = useTranslation();
  const s = t.reportsPage.sustainability;

  const [period, setPeriod] = useState<PeriodOption>('weekly');
  const [dateRange, setDateRange] = useState<DateWindowOption>('all');
  const [fieldId, setFieldId] = useState<string>('all');
  const [cropType, setCropType] = useState<string>('all');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');

  const [data, setData] = useState<SustainabilityData | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    if (startDate && endDate && startDate > endDate) {
      setError(t.reportsPage.pdfInvalidDateRange);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const effectiveRange: DateWindowOption = startDate || endDate ? 'custom' : dateRange;
      const res = await apiService.analytics.getSustainability({
        period,
        dateRange: effectiveRange,
        fieldId,
        cropType,
        startDate: startDate ? `${startDate}T00:00:00Z` : undefined,
        endDate: endDate ? `${endDate}T23:59:59Z` : undefined,
      });
      setData(res);
    } catch (err: any) {
      setError(err?.message || s.errorFallback);
    } finally {
      setLoading(false);
    }
  }, [period, dateRange, fieldId, cropType, startDate, endDate, s.errorFallback, t.reportsPage.pdfInvalidDateRange]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const handleReset = () => {
    setPeriod('weekly');
    setDateRange('all');
    setFieldId('all');
    setCropType('all');
    setStartDate('');
    setEndDate('');
  };

  const formatLiters = (val: number | null | undefined, emptyText = s.unavailableLabel): string => {
    if (val === null || val === undefined || Number.isNaN(val)) return emptyText;
    return `${Number(val).toLocaleString(undefined, { maximumFractionDigits: 1 })} L`;
  };

  const formatPct = (val: number | null | undefined): string => {
    if (val === null || val === undefined || Number.isNaN(val)) return s.unavailableLabel;
    return `${Number(val).toFixed(1)}%`;
  };

  const fieldComparisonChartData = useMemo(() => {
    if (!data?.field_comparisons) return [];
    return data.field_comparisons
      .filter(
        (f) =>
          f.actual_recorded_water_liters !== null ||
          f.estimated_requirement_liters !== null ||
          f.ml_predicted_volume_liters !== null
      )
      .map((f) => ({
        name: f.field_name,
        actual: f.actual_recorded_water_liters,
        estimated: f.estimated_requirement_liters,
        ml: f.ml_predicted_volume_liters,
      }));
  }, [data]);

  const cropChartData = useMemo(() => {
    if (!data?.crop_breakdown) return [];
    return data.crop_breakdown.map((c) => ({
      crop: localizeCrop(c.crop_type),
      actual: c.actual_water_liters,
      estimated: c.estimated_requirement_liters,
      cycles: c.irrigation_frequency,
    }));
  }, [data, localizeCrop]);

  const trendChartData = useMemo(() => {
    if (!data?.time_series) return [];
    return data.time_series.map((b) => ({
      label: b.label,
      actual: b.actual_water_liters,
      rainfall: b.expected_rainfall_mm,
      moisture: b.avg_soil_moisture_pct,
    }));
  }, [data]);

  const methodologyEntries = useMemo(() => {
    if (!data?.calculation_methodology) return [];
    return Object.entries(data.calculation_methodology).map(([, value]) => value).filter(Boolean);
  }, [data]);

  return (
    <section
      data-testid="sustainability-analytics-section"
      className="bg-white rounded-2xl border border-slate-200 shadow-xs p-5 sm:p-6 space-y-6"
    >
      {/* Header & Non-Fabrication Notice */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 border-b border-slate-100 pb-4">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-xl bg-emerald-50 text-emerald-700 border border-emerald-200 shrink-0">
            <Leaf className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-extrabold text-slate-900">{s.sectionTitle}</h2>
            <p className="text-xs text-slate-500 mt-0.5">{s.sectionSubtitle}</p>
            <div className="mt-2 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-teal-50 border border-teal-200 text-[11px] font-semibold text-teal-800">
              <Info className="w-3.5 h-3.5 shrink-0" />
              <span>{s.notVerifiedBadge}</span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            {s.resetFiltersBtn}
          </button>
          <button
            type="button"
            onClick={() => void loadAnalytics()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 text-white text-xs font-bold hover:bg-emerald-700 disabled:opacity-60 transition-colors"
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
            {s.refreshBtn}
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 bg-slate-50 p-3.5 rounded-xl border border-slate-200">
        <div>
          <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
            {s.periodLabel}
          </label>
          <select
            data-testid="sustainability-period-select"
            value={period}
            onChange={(e) => setPeriod(e.target.value as PeriodOption)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
          >
            <option value="daily">{s.periodDaily}</option>
            <option value="weekly">{s.periodWeekly}</option>
            <option value="monthly">{s.periodMonthly}</option>
            <option value="seasonal">{s.periodSeasonal}</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
            {s.dateWindowLabel}
          </label>
          <select
            data-testid="sustainability-range-select"
            value={startDate || endDate ? 'custom' : dateRange}
            onChange={(e) => {
              const val = e.target.value as DateWindowOption;
              if (val !== 'custom') {
                setStartDate('');
                setEndDate('');
                setDateRange(val);
              }
            }}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
          >
            <option value="all">{s.dateAll}</option>
            <option value="24h">{s.date24h}</option>
            <option value="7d">{s.date7d}</option>
            <option value="14d">{s.date14d}</option>
            <option value="30d">{s.date30d}</option>
            <option value="90d">{s.date90d}</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
            {s.fieldFilterLabel}
          </label>
          <select
            data-testid="sustainability-field-select"
            value={fieldId}
            onChange={(e) => setFieldId(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
          >
            <option value="all">{t.reportsPage.pdfAllFieldsOption}</option>
            {(data?.available_fields || []).map((f) => (
              <option key={f.id} value={f.id}>
                {f.field_name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
            {s.cropFilterLabel}
          </label>
          <select
            data-testid="sustainability-crop-select"
            value={cropType}
            onChange={(e) => setCropType(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
          >
            <option value="all">{s.allCropsOption}</option>
            {(data?.available_crops || []).map((c) => (
              <option key={c} value={c}>
                {localizeCrop(c)}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
            {s.startDateLabel}
          </label>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
          />
        </div>

        <div>
          <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
            {s.endDateLabel}
          </label>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
          />
        </div>
      </div>

      {/* Loading State */}
      {loading && (
        <div className="flex items-center justify-center gap-2.5 py-12 text-xs font-semibold text-slate-500">
          <Loader2 className="w-4 h-4 animate-spin text-emerald-600" />
          <span>{s.loadingText}</span>
        </div>
      )}

      {/* Error State */}
      {!loading && error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-red-700">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadAnalytics()}
            className="px-3 py-1.5 rounded-lg bg-red-600 text-white text-xs font-bold hover:bg-red-700 self-start sm:self-auto"
          >
            {s.retryBtn}
          </button>
        </div>
      )}

      {/* Empty State */}
      {!loading && !error && data && data.total_fields_count === 0 && data.total_irrigation_cycles === 0 && (
        <div className="p-8 rounded-2xl bg-slate-50 border border-slate-200 text-center space-y-2">
          <Sprout className="w-8 h-8 text-slate-400 mx-auto" />
          <h3 className="text-sm font-bold text-slate-800">{s.emptyStateTitle}</h3>
          <p className="text-xs text-slate-500 max-w-xl mx-auto">{s.emptyStateSubtitle}</p>
        </div>
      )}

      {/* Main Content */}
      {!loading && !error && data && (data.total_fields_count > 0 || data.total_irrigation_cycles > 0) && (
        <div className="space-y-6">
          {/* Limitations Banner */}
          {data.limitations && data.limitations.length > 0 && (
            <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 space-y-1.5">
              <div className="flex items-center gap-2 text-xs font-bold text-amber-900">
                <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
                <span>{s.limitationsTitle}</span>
              </div>
              <ul className="list-disc pl-5 space-y-1 text-xs text-amber-800">
                {data.limitations.map((lim, idx) => (
                  <li key={idx}>{lim[lang] || lim.en}</li>
                ))}
              </ul>
            </div>
          )}

          {/* KPI Summary Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-6 gap-3.5">
            <div className="p-4 rounded-xl bg-teal-50/70 border border-teal-200">
              <div className="flex items-center justify-between text-[11px] font-bold text-teal-800 uppercase">
                <span>{s.cardActualTitle}</span>
                <Droplets className="w-4 h-4 text-teal-600" />
              </div>
              <div className="mt-1.5 text-lg font-extrabold text-slate-900">
                {formatLiters(data.actual_recorded_water_liters, s.unmeteredLabel)}
              </div>
              <p className="mt-1 text-[11px] text-teal-700">{s.cardActualHint}</p>
            </div>

            <div className="p-4 rounded-xl bg-blue-50/70 border border-blue-200">
              <div className="flex items-center justify-between text-[11px] font-bold text-blue-800 uppercase">
                <span>{s.cardEstimatedTitle}</span>
                <Scale className="w-4 h-4 text-blue-600" />
              </div>
              <div className="mt-1.5 text-lg font-extrabold text-slate-900">
                {formatLiters(data.estimated_requirement_liters)}
              </div>
              <p className="mt-1 text-[11px] text-blue-700">{s.cardEstimatedHint}</p>
            </div>

            <div className="p-4 rounded-xl bg-violet-50/70 border border-violet-200">
              <div className="flex items-center justify-between text-[11px] font-bold text-violet-800 uppercase">
                <span>{s.cardMlTitle}</span>
                <Sparkles className="w-4 h-4 text-violet-600" />
              </div>
              <div className="mt-1.5 text-lg font-extrabold text-slate-900">
                {formatLiters(data.ml_predicted_volume_liters)}
              </div>
              <p className="mt-1 text-[11px] text-violet-700">{s.cardMlHint}</p>
            </div>

            <div className="p-4 rounded-xl bg-emerald-50/70 border border-emerald-200">
              <div className="flex items-center justify-between text-[11px] font-bold text-emerald-800 uppercase">
                <span>{s.cardGapTitle}</span>
                <Leaf className="w-4 h-4 text-emerald-600" />
              </div>
              <div className="mt-1.5 text-lg font-extrabold text-slate-900">
                {formatLiters(data.potential_savings_opportunity_liters)}
              </div>
              <p className="mt-1 text-[11px] text-emerald-700">{s.cardGapHint}</p>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-[11px] font-bold text-slate-600 uppercase">
                {s.cardEfficiencyTitle}
              </div>
              <div className="mt-1.5 text-lg font-extrabold text-slate-900">
                {formatPct(data.efficiency_indicator_pct)}
              </div>
              <p className="mt-1 text-[11px] text-slate-500">{s.cardEfficiencyHint}</p>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-[11px] font-bold text-slate-600 uppercase">
                {s.cardCompletenessTitle}
              </div>
              <div className="mt-1.5 text-lg font-extrabold text-slate-900">
                {formatPct(data.water_completeness_pct)}
              </div>
              <p className="mt-1 text-[11px] text-slate-500">
                {data.metered_cycles_count}/{data.total_irrigation_cycles} ({s.cardCompletenessHint})
              </p>
            </div>
          </div>

          {/* Charts Grid */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            {/* Chart 1: Field Actual vs Estimated vs ML */}
            <div className="p-4 rounded-xl border border-slate-200 bg-white">
              <h3 className="text-sm font-bold text-slate-900">{s.chartComparisonTitle}</h3>
              <p className="text-[11px] text-slate-500 mb-3">{s.chartComparisonSubtitle}</p>
              {fieldComparisonChartData.length === 0 ? (
                <div className="h-60 flex items-center justify-center text-xs text-slate-400">
                  {s.unavailableLabel}
                </div>
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={fieldComparisonChartData} margin={{ top: 10, right: 12, left: 0, bottom: 10 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(v: any) => (v !== null && v !== undefined ? `${Number(v).toLocaleString()} L` : s.unavailableLabel)} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar dataKey="actual" name={s.seriesActual} fill="#0d9488" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="estimated" name={s.seriesEstimated} fill="#2563eb" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="ml" name={s.seriesMl} fill="#7c3aed" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            {/* Chart 2: Crop-wise Usage & Irrigation Frequency */}
            <div className="p-4 rounded-xl border border-slate-200 bg-white">
              <h3 className="text-sm font-bold text-slate-900">{s.chartCropTitle}</h3>
              <p className="text-[11px] text-slate-500 mb-3">{s.chartCropSubtitle}</p>
              {cropChartData.length === 0 ? (
                <div className="h-60 flex items-center justify-center text-xs text-slate-400">
                  {s.unavailableLabel}
                </div>
              ) : (
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={cropChartData} margin={{ top: 10, right: 12, left: 0, bottom: 10 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="crop" tick={{ fontSize: 11 }} />
                      <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                      <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar yAxisId="left" dataKey="actual" name={s.seriesActual} fill="#0d9488" radius={[4, 4, 0, 0]} />
                      <Bar yAxisId="left" dataKey="estimated" name={s.seriesEstimated} fill="#60a5fa" radius={[4, 4, 0, 0]} />
                      <Line yAxisId="right" type="monotone" dataKey="cycles" name={s.seriesCycles} stroke="#d97706" strokeWidth={2.5} dot={{ r: 3 }} />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* Chart 3: Historical Metered Water vs Expected Rainfall & Moisture Trend */}
          <div className="p-4 rounded-xl border border-slate-200 bg-white">
            <h3 className="text-sm font-bold text-slate-900">{s.chartTrendTitle}</h3>
            <p className="text-[11px] text-slate-500 mb-3">{s.chartTrendSubtitle}</p>
            {trendChartData.length === 0 ? (
              <div className="h-56 flex items-center justify-center text-xs text-slate-400">
                {s.unavailableLabel}
              </div>
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={trendChartData} margin={{ top: 10, right: 12, left: 0, bottom: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar yAxisId="left" dataKey="actual" name={s.seriesActual} fill="#0d9488" radius={[4, 4, 0, 0]} />
                    <Line yAxisId="right" type="monotone" dataKey="rainfall" name={s.seriesRainfall} stroke="#0284c7" strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
                    <Line yAxisId="right" type="monotone" dataKey="moisture" name={s.seriesMoisture} stroke="#16a34a" strokeWidth={2} strokeDasharray="4 2" dot={{ r: 3 }} connectNulls={false} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Field-Wise Comparison Table */}
          <div className="space-y-2">
            <h3 className="text-sm font-bold text-slate-900">{s.tableFieldHeader}</h3>
            <div className="overflow-x-auto rounded-xl border border-slate-200">
              <table className="min-w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase text-[11px]">
                  <tr>
                    <th className="px-3.5 py-2.5 font-bold">{s.tableFieldCol}</th>
                    <th className="px-3.5 py-2.5 font-bold">{s.tableCropCol}</th>
                    <th className="px-3.5 py-2.5 font-bold">{s.tableActualCol}</th>
                    <th className="px-3.5 py-2.5 font-bold">{s.tableEstimatedCol}</th>
                    <th className="px-3.5 py-2.5 font-bold">{s.tableMlCol}</th>
                    <th className="px-3.5 py-2.5 font-bold">{s.tableGapCol}</th>
                    <th className="px-3.5 py-2.5 font-bold">{s.tableEfficiencyCol}</th>
                    <th className="px-3.5 py-2.5 font-bold">{s.tableFrequencyCol}</th>
                    <th className="px-3.5 py-2.5 font-bold">{s.tableStatusCol}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.field_comparisons.map((fc) => (
                    <tr key={fc.field_id} className="hover:bg-slate-50/70">
                      <td className="px-3.5 py-2.5 font-bold text-slate-900">{fc.field_name}</td>
                      <td className="px-3.5 py-2.5 text-slate-700">
                        {fc.crop_type ? localizeCrop(fc.crop_type) : s.unavailableLabel}
                      </td>
                      <td className="px-3.5 py-2.5 font-semibold text-teal-800">
                        {formatLiters(fc.actual_recorded_water_liters, s.unmeteredLabel)}
                      </td>
                      <td className="px-3.5 py-2.5 text-blue-800">
                        {formatLiters(fc.estimated_requirement_liters)}
                      </td>
                      <td className="px-3.5 py-2.5 text-violet-800">
                        {formatLiters(fc.ml_predicted_volume_liters)}
                      </td>
                      <td className="px-3.5 py-2.5 text-emerald-800">
                        {formatLiters(fc.potential_savings_opportunity_liters)}
                      </td>
                      <td className="px-3.5 py-2.5 text-slate-700">
                        {formatPct(fc.efficiency_indicator_pct)}
                      </td>
                      <td className="px-3.5 py-2.5 text-slate-700">
                        {fc.irrigation_frequency} ({fc.metered_cycles}/{fc.unmetered_cycles})
                      </td>
                      <td className="px-3.5 py-2.5">
                        {fc.is_stale_sensor || fc.has_missing_data ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold text-[11px]">
                            <AlertTriangle className="w-3 h-3" />
                            {s.staleOrMissingBadge}
                          </span>
                        ) : (
                          <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-semibold text-[11px]">
                            {s.freshBadge}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Recommendations + Methodology */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <div className="lg:col-span-2 p-4 rounded-xl border border-slate-200 bg-slate-50/70 space-y-3">
              <h3 className="text-sm font-bold text-slate-900">{s.recommendationsTitle}</h3>
              {data.recommendations.length === 0 ? (
                <p className="text-xs text-slate-500">{s.noRecommendationsText}</p>
              ) : (
                <div className="space-y-2.5">
                  {data.recommendations.map((rec, i) => (
                    <div
                      key={`${rec.key}-${i}`}
                      className={`p-3 rounded-xl border text-xs space-y-1 ${
                        rec.severity === 'high'
                          ? 'bg-red-50/80 border-red-200'
                          : rec.severity === 'warning'
                          ? 'bg-amber-50/80 border-amber-200'
                          : 'bg-white border-slate-200'
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-slate-900">
                          {rec.title_i18n?.[lang] || rec.title_i18n?.en}
                        </span>
                        {rec.field_name && (
                          <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-semibold text-[11px]">
                            {rec.field_name}
                          </span>
                        )}
                      </div>
                      <p className="text-slate-700 leading-relaxed">
                        {rec.description_i18n?.[lang] || rec.description_i18n?.en}
                      </p>
                      {rec.limitation_note && (
                        <p className="text-[11px] text-amber-800 font-medium">
                          {s.sourceNoteLabel}: {rec.limitation_note}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="p-4 rounded-xl border border-slate-200 bg-white space-y-2">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <Info className="w-4 h-4 text-emerald-600" />
                <span>{s.methodologyTitle}</span>
              </div>
              <ul className="space-y-1.5 text-xs text-slate-600 leading-relaxed list-disc pl-4">
                {methodologyEntries.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
