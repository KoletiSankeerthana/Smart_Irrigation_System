'use client';

import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import {
  History,
  Download,
  Search,
  Droplet,
  Sprout,
  Clock,
  ArrowUpDown,
  RotateCcw,
  Info,
  CalendarDays,
  Database,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
} from 'lucide-react';
import { apiService } from '@/lib/apiService';
import { fieldDataService } from '@/lib/fieldDataService';
import { HistoricalAnalyticsSection } from '@/components/analytics/HistoricalAnalyticsSection';
import { useTranslation } from '@/lib/languageContext';

interface IrrigationRecordRow {
  id: string;
  fieldId: string;
  fieldName: string;
  cropName: string;
  irrigationDate: string;
  startTime: string;
  startedAtIso: string;
  durationMinutes: number;
  waterVolumeLiters: number | null;
  status: string;
  sourceLabel: string;
  mode: string;
  soilMoistureBefore: number | null;
  valveZone: string;
}

export default function IrrigationHistoryPage() {
  const { t, localizeCrop } = useTranslation();
  const [records, setRecords] = useState<IrrigationRecordRow[]>([]);
  const [fieldsList, setFieldsList] = useState<Array<{ id: string; name: string; cropName: string }>>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState('');
  const [fieldFilter, setFieldFilter] = useState('all');
  const [cropFilter, setCropFilter] = useState('all');
  const [periodFilter, setPeriodFilter] = useState<'all' | 'daily' | 'weekly' | 'monthly' | 'custom'>('all');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [sortOrder, setSortOrder] = useState<'desc' | 'asc'>('desc');
  const [exportNotice, setExportNotice] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    if (startDate && endDate && startDate > endDate) {
      setError(t.historyPage.invalidDateRange);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const [historyRows, ownedFields] = await Promise.all([
        apiService.irrigation.getHistory({
          fieldId: fieldFilter !== 'all' ? fieldFilter : undefined,
          period: periodFilter === 'custom' ? 'all' : periodFilter,
          startDate: startDate ? `${startDate}T00:00:00Z` : undefined,
          endDate: endDate ? `${endDate}T23:59:59Z` : undefined,
          limit: 200,
        }),
        fieldDataService.fetchFieldsFromBackend().catch(() => []),
      ]);

      if (Array.isArray(ownedFields) && ownedFields.length > 0) {
        setFieldsList(ownedFields.map((f: any) => ({ id: f.id, name: f.name, cropName: f.cropName })));
      }

      const mapped: IrrigationRecordRow[] = (historyRows || []).map((r: any) => {
        const dt = r.started_at ? new Date(r.started_at) : null;
        const dateStr = dt && !Number.isNaN(dt.getTime()) ? dt.toISOString().slice(0, 10) : t.soil.unavailableValue;
        const timeStr =
          dt && !Number.isNaN(dt.getTime())
            ? dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            : t.soil.unavailableValue;

        const sourceLabel =
          r.source_label ||
          (r.mode === 'physical_iot'
            ? `Physical IoT Valve${r.hardware_controller_id ? ` (${r.hardware_controller_id})` : ''}`
            : `Simulated Valve (${r.trigger_type || 'Manual'})`);

        return {
          id: String(r.id),
          fieldId: r.field_id,
          fieldName: r.field_name,
          cropName: r.crop_name || 'Crop',
          irrigationDate: dateStr,
          startTime: timeStr,
          startedAtIso: r.started_at || '',
          durationMinutes: Number(r.duration_minutes || 0),
          waterVolumeLiters:
            typeof r.water_volume_liters === 'number' ? Number(r.water_volume_liters) : null,
          status: r.status || 'Recorded',
          sourceLabel,
          mode: r.mode || 'simulation',
          soilMoistureBefore:
            typeof r.soil_moisture_before === 'number' ? Number(r.soil_moisture_before) : null,
          valveZone: r.valve_zone || '',
        };
      });

      setRecords(mapped);
    } catch (err: any) {
      setError(err?.message || 'Could not load irrigation history from PostgreSQL.');
      setRecords([]);
    } finally {
      setLoading(false);
    }
  }, [fieldFilter, periodFilter, startDate, endDate, t.historyPage.invalidDateRange, t.soil.unavailableValue]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const uniqueCrops = useMemo(() => {
    return Array.from(new Set(records.map((r) => r.cropName).filter(Boolean)));
  }, [records]);

  const filteredRecords = useMemo(() => {
    return records
      .filter((item) => {
        const q = searchQuery.trim().toLowerCase();
        const matchesSearch =
          !q ||
          item.fieldName.toLowerCase().includes(q) ||
          item.cropName.toLowerCase().includes(q) ||
          item.status.toLowerCase().includes(q) ||
          item.sourceLabel.toLowerCase().includes(q);
        const matchesCrop = cropFilter === 'all' || item.cropName === cropFilter;
        return matchesSearch && matchesCrop;
      })
      .sort((a, b) => {
        const ta = new Date(a.startedAtIso).getTime() || 0;
        const tb = new Date(b.startedAtIso).getTime() || 0;
        return sortOrder === 'desc' ? tb - ta : ta - tb;
      });
  }, [records, searchQuery, cropFilter, sortOrder]);

  const meteredRows = filteredRecords.filter((r) => r.waterVolumeLiters !== null);
  const totalMeteredLiters = meteredRows.reduce((sum, r) => sum + (r.waterVolumeLiters || 0), 0);
  const hasAnyMetered = meteredRows.length > 0;
  const hasUnmeteredRows = filteredRecords.some((r) => r.waterVolumeLiters === null);
  const avgDuration =
    filteredRecords.length > 0
      ? Math.round(
          filteredRecords.reduce((sum, r) => sum + r.durationMinutes, 0) / filteredRecords.length
        )
      : 0;

  const handleResetFilters = () => {
    setSearchQuery('');
    setFieldFilter('all');
    setCropFilter('all');
    setPeriodFilter('all');
    setStartDate('');
    setEndDate('');
  };

  const handleExportCSV = () => {
    if (filteredRecords.length === 0) return;
    const headers = [
      'Activity ID,Date,Start Time,Field Name,Crop,Duration (Minutes),Water Quantity (Liters),Status,Record Source\n',
    ];
    const rows = filteredRecords.map(
      (r) =>
        `"${r.id}","${r.irrigationDate}","${r.startTime}","${r.fieldName}","${r.cropName}","${r.durationMinutes}","${
          r.waterVolumeLiters !== null ? r.waterVolumeLiters : 'Unavailable'
        }","${r.status}","${r.sourceLabel}"`
    );
    const blob = new Blob([headers.join('') + rows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `KrishiJal_Irrigation_History_${new Date().toISOString().split('T')[0]}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    setExportNotice('Irrigation history CSV exported.');
    setTimeout(() => setExportNotice(null), 3500);
  };

  const getStatusBadgeClass = (st: string) => {
    const low = st.toLowerCase();
    if (low === 'completed') return 'bg-emerald-100 text-emerald-800 border-emerald-200';
    if (low === 'running' || low === 'starting') return 'bg-blue-100 text-blue-800 border-blue-200';
    if (low === 'stopped') return 'bg-amber-100 text-amber-800 border-amber-200';
    return 'bg-red-100 text-red-800 border-red-200';
  };

  return (
    <DashboardShell>
      <div className="space-y-6">
        {/* Page Header */}
        <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <div className="h-9 w-9 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800">
                <History className="h-5 w-5" />
              </div>
              <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
                {t.historyPage.pageTitle}
              </h1>
            </div>
            <p className="text-xs text-slate-500 mt-1">{t.historyPage.pageSubtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start md:self-center">
            <button
              onClick={loadHistory}
              disabled={loading}
              className="min-h-[44px] flex items-center gap-2 px-3.5 py-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 text-xs font-bold"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              <span>{t.actions.refresh}</span>
            </button>
            <button
              onClick={handleExportCSV}
              disabled={filteredRecords.length === 0}
              className="min-h-[44px] flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white text-xs font-bold shadow-md disabled:opacity-50"
            >
              <Download className="h-4 w-4" />
              <span>{t.historyPage.exportCsvBtn}</span>
            </button>
          </div>
        </div>

        {/* Authentic Unmetered Volume Notice */}
        {hasUnmeteredRows && (
          <div className="bg-amber-50/70 border border-amber-200 rounded-2xl p-4 flex items-start gap-3 text-xs text-amber-900">
            <Info className="h-5 w-5 text-amber-700 shrink-0 mt-0.5" />
            <div className="leading-relaxed">{t.historyPage.noWaterVolumeBanner}</div>
          </div>
        )}

        {exportNotice && (
          <div className="p-3.5 rounded-xl bg-emerald-800 text-white text-xs font-semibold flex items-center gap-2 shadow-md">
            <CheckCircle2 className="h-4 w-4 text-emerald-300" />
            <span>{exportNotice}</span>
          </div>
        )}

        {error && (
          <div className="p-4 rounded-2xl bg-red-50 border border-red-200 text-xs text-red-800 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 text-red-600 shrink-0" />
              <span>{error}</span>
            </div>
            <button onClick={loadHistory} className="px-3 py-1.5 rounded-xl bg-red-700 text-white font-bold">
              {t.actions.refresh}
            </button>
          </div>
        )}

        {/* Authentic Aggregate KPI Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-500">{t.historyPage.totalCyclesRecorded}</span>
              <div className="h-8 w-8 rounded-lg bg-emerald-100 text-emerald-800 flex items-center justify-center">
                <Database className="h-4 w-4" />
              </div>
            </div>
            <div className="mt-2">
              <span className="text-2xl font-black text-slate-900">
                {loading ? '...' : filteredRecords.length}
              </span>
            </div>
          </div>

          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-500">{t.historyPage.meteredWaterVolume}</span>
              <div className="h-8 w-8 rounded-lg bg-blue-100 text-blue-800 flex items-center justify-center">
                <Droplet className="h-4 w-4" />
              </div>
            </div>
            <div className="mt-2">
              <span className="text-2xl font-black text-slate-900">
                {loading ? '...' : hasAnyMetered ? `${totalMeteredLiters.toLocaleString()} ${t.common.liters}` : t.soil.unavailableValue}
              </span>
            </div>
          </div>

          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-500">{t.historyPage.avgCycleDuration}</span>
              <div className="h-8 w-8 rounded-lg bg-teal-100 text-teal-800 flex items-center justify-center">
                <Clock className="h-4 w-4" />
              </div>
            </div>
            <div className="mt-2">
              <span className="text-2xl font-black text-slate-900">
                {loading ? '...' : filteredRecords.length > 0 ? `${avgDuration} ${t.common.minutes}` : t.soil.unavailableValue}
              </span>
            </div>
          </div>
        </div>

        {/* Search & Filter Toolbar */}
        <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-soft space-y-3">
          <div className="flex flex-col lg:flex-row gap-3">
            <div className="flex-1 relative">
              <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={t.historyPage.searchPlaceholder}
                className="w-full pl-10 pr-3.5 py-2 rounded-xl border border-slate-200 text-xs font-medium focus:outline-hidden focus:border-emerald-600 bg-slate-50/60 text-slate-900"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={fieldFilter}
                onChange={(e) => setFieldFilter(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white"
              >
                <option value="all">{t.historyPage.allFields}</option>
                {fieldsList.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name}
                  </option>
                ))}
              </select>

              <select
                value={cropFilter}
                onChange={(e) => setCropFilter(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white"
              >
                <option value="all">{t.historyPage.allCrops}</option>
                {uniqueCrops.map((crop) => (
                  <option key={crop} value={crop}>
                    {localizeCrop(crop)}
                  </option>
                ))}
              </select>

              <select
                value={periodFilter}
                onChange={(e) => {
                  const val = e.target.value as any;
                  setPeriodFilter(val);
                  if (val !== 'custom') {
                    setStartDate('');
                    setEndDate('');
                  }
                }}
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white"
              >
                <option value="all">{t.soil.periodAll}</option>
                <option value="daily">{t.soil.periodDaily}</option>
                <option value="weekly">{t.soil.periodWeekly}</option>
                <option value="monthly">{t.soil.periodMonthly}</option>
                <option value="custom">{t.historyPage.dateCustom}</option>
              </select>

              {periodFilter === 'custom' && (
                <div className="flex items-center gap-1.5">
                  <input
                    type="date"
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    aria-label={t.historyPage.dateFromLabel}
                    className="px-2.5 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white"
                  />
                  <input
                    type="date"
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    aria-label={t.historyPage.dateToLabel}
                    className="px-2.5 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white"
                  />
                </div>
              )}

              <button
                onClick={() => setSortOrder((prev) => (prev === 'desc' ? 'asc' : 'desc'))}
                className="flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white hover:bg-slate-50"
              >
                <ArrowUpDown className="h-3.5 w-3.5 text-slate-500" />
                <span>{sortOrder === 'desc' ? t.historyPage.sortNewest : t.historyPage.sortOldest}</span>
              </button>

              {(searchQuery || fieldFilter !== 'all' || cropFilter !== 'all' || periodFilter !== 'all') && (
                <button
                  onClick={handleResetFilters}
                  className="flex items-center gap-1 px-3 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>{t.historyPage.resetFilters}</span>
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Desktop Table */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-soft overflow-hidden hidden md:block">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/80 text-slate-600 font-bold uppercase text-[10px] tracking-wider">
                  <th className="py-3.5 px-4">{t.historyPage.colDate}</th>
                  <th className="py-3.5 px-4">{t.historyPage.colStartTime}</th>
                  <th className="py-3.5 px-4">{t.historyPage.colFieldCrop}</th>
                  <th className="py-3.5 px-4">{t.fields.cropVarietyLabel}</th>
                  <th className="py-3.5 px-4">{t.historyPage.colDuration}</th>
                  <th className="py-3.5 px-4">{t.historyPage.colWaterApplied}</th>
                  <th className="py-3.5 px-4">{t.historyPage.colStatus}</th>
                  <th className="py-3.5 px-4">{t.historyPage.colSource}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-medium text-slate-700">
                {!loading && filteredRecords.length > 0 ? (
                  filteredRecords.map((act) => (
                    <tr key={act.id} className="hover:bg-slate-50/80 transition-colors">
                      <td className="py-3.5 px-4 font-mono text-[11px] text-slate-800">
                        <div className="flex items-center gap-1.5 font-semibold">
                          <CalendarDays className="h-3.5 w-3.5 text-emerald-700" />
                          <span>{act.irrigationDate}</span>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-[11px] text-slate-700">{act.startTime}</td>
                      <td className="py-3.5 px-4">
                        <span className="font-bold text-slate-900 block">{act.fieldName}</span>
                        <span className="text-[10px] text-slate-400 font-mono">{act.valveZone || act.fieldId}</span>
                      </td>
                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-1.5">
                          <Sprout className="h-3.5 w-3.5 text-emerald-600" />
                          <span className="font-semibold text-slate-800">{localizeCrop(act.cropName)}</span>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-slate-700 font-semibold">
                        {act.durationMinutes} {t.common.minutes}
                      </td>
                      <td className="py-3.5 px-4 font-bold">
                        {act.waterVolumeLiters !== null ? (
                          <span className="text-blue-900">{act.waterVolumeLiters.toLocaleString()} {t.common.liters}</span>
                        ) : (
                          <span className="text-slate-400 font-medium">{t.historyPage.waterMeterUnavailable}</span>
                        )}
                      </td>
                      <td className="py-3.5 px-4">
                        <span className={`inline-flex px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${getStatusBadgeClass(act.status)}`}>
                          {act.status}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-[11px] text-slate-600">{act.sourceLabel}</td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={8} className="py-12 text-center text-slate-400">
                      <History className="h-8 w-8 mx-auto text-slate-300 mb-2" />
                      <p className="text-sm font-semibold text-slate-600">
                        {loading ? t.reportsPage.loadingCharts : t.historyPage.noMatchingRecords}
                      </p>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Mobile Cards View */}
        <div className="space-y-3 md:hidden">
          {!loading && filteredRecords.length > 0 ? (
            filteredRecords.map((act) => (
              <div key={act.id} className="bg-white rounded-2xl border border-slate-200 p-4 shadow-soft space-y-3">
                <div className="flex items-start justify-between pb-2 border-b border-slate-100">
                  <div>
                    <h4 className="font-bold text-slate-900 text-sm">{act.fieldName}</h4>
                    <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                      <Sprout className="h-3.5 w-3.5 text-emerald-600" />
                      {localizeCrop(act.cropName)}
                    </p>
                  </div>
                  <span className={`inline-flex px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${getStatusBadgeClass(act.status)}`}>
                    {act.status}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">{t.historyPage.colDate}</span>
                    <span className="font-semibold text-slate-800 font-mono text-[11px] mt-0.5 block">
                      {act.irrigationDate} {act.startTime}
                    </span>
                  </div>
                  <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">{t.historyPage.colDuration}</span>
                    <span className="font-semibold text-slate-800 mt-0.5 block">
                      {act.durationMinutes} {t.common.minutes}
                    </span>
                  </div>
                  <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">{t.historyPage.colWaterApplied}</span>
                    <span className="font-bold text-slate-800 mt-0.5 block">
                      {act.waterVolumeLiters !== null
                        ? `${act.waterVolumeLiters.toLocaleString()} ${t.common.liters}`
                        : t.soil.unavailableValue}
                    </span>
                  </div>
                  <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">{t.historyPage.colSource}</span>
                    <span className="font-semibold text-slate-700 text-[11px] mt-0.5 block truncate">{act.sourceLabel}</span>
                  </div>
                </div>
              </div>
            ))
          ) : (
            <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-slate-400">
              <History className="h-8 w-8 mx-auto text-slate-300 mb-2" />
              <p className="text-sm font-semibold text-slate-600">
                {loading ? t.reportsPage.loadingCharts : t.historyPage.noMatchingRecords}
              </p>
            </div>
          )}
        </div>

        {/* Sensor Historical Analytics Section */}
        <HistoricalAnalyticsSection />
      </div>
    </DashboardShell>
  );
}
