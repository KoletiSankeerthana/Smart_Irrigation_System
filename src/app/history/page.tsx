'use client';

import React, { useState, useEffect, useMemo } from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { 
  History, 
  Download, 
  Calendar, 
  Filter, 
  Search, 
  Droplet, 
  Sprout, 
  Gauge, 
  CheckCircle2, 
  Clock, 
  Sparkles, 
  ArrowUpDown, 
  RotateCcw,
  SlidersHorizontal,
  ChevronDown,
  Layers,
  Info,
  CalendarDays,
  Database
} from 'lucide-react';
import { HISTORICAL_ACTIVITIES } from '@/lib/mockData';
import { fieldDataService } from '@/lib/fieldDataService';
import { HistoricalAnalyticsSection } from '@/components/analytics/HistoricalAnalyticsSection';
import { HistoricalIrrigationActivity } from '@/types';

export default function IrrigationHistoryPage() {
  const [activities, setActivities] = useState<HistoricalIrrigationActivity[]>(HISTORICAL_ACTIVITIES);
  const [dbSyncCount, setDbSyncCount] = useState<number>(0);
  const [searchQuery, setSearchQuery] = useState('');
  const [fieldFilter, setFieldFilter] = useState('all');
  const [cropFilter, setCropFilter] = useState('all');
  const [methodFilter, setMethodFilter] = useState('all');
  const [dateFilter, setDateFilter] = useState('all');
  const [customDate, setCustomDate] = useState('');
  const [sortOrder, setSortOrder] = useState<'desc' | 'asc'>('desc');
  const [exportNotice, setExportNotice] = useState<string | null>(null);

  useEffect(() => {
    const loadHistoricalFromDb = async () => {
      try {
        const records = await fieldDataService.fetchHistoricalSensorReadings();
        if (records && records.length > 0) {
          setDbSyncCount(records.length);
          const mappedFromDb: HistoricalIrrigationActivity[] = records.map((r: any) => ({
            id: r.reading_id,
            date: r.reading_timestamp ? r.reading_timestamp.slice(0, 16).replace('T', ' ') : 'Recent',
            fieldName: r.field_id === 'fld-01' ? 'Field 1 – Rice' : r.field_id === 'fld-02' ? 'Field 2 – Wheat' : 'Field 3 – Cotton',
            fieldId: r.field_id,
            cropName: r.field_id === 'fld-01' ? 'Rice (Basmati)' : r.field_id === 'fld-02' ? 'Wheat (Sharbati)' : 'Cotton (Bt Hybrid)',
            cropType: r.field_id === 'fld-01' ? 'Rice' : r.field_id === 'fld-02' ? 'Wheat' : 'Cotton',
            durationMinutes: 45,
            waterAppliedLiters: Math.round(r.soil_moisture * 30),
            method: 'Drip',
            efficiencyScore: Math.min(99, Math.max(85, Math.round(100 - (100 - r.soil_moisture) * 0.15))),
            triggerType: r.is_simulated ? 'Simulated Telemetry' : 'IoT Hardware Log',
            soilMoistureBefore: Math.max(15, Math.round(r.soil_moisture - 18)),
            soilMoistureAfter: Math.round(r.soil_moisture),
          }));
          setActivities(mappedFromDb);
        }
      } catch {
        setActivities(HISTORICAL_ACTIVITIES);
      }
    };
    loadHistoricalFromDb();
  }, []);

  // Extract unique fields, crops, and methods for filter dropdowns
  const uniqueFields = useMemo(() => {
    return Array.from(new Set(activities.map(a => a.fieldName)));
  }, [activities]);

  const uniqueCrops = useMemo(() => {
    return Array.from(new Set(activities.map(a => a.cropName.split(' ')[0])));
  }, [activities]);

  const uniqueMethods = useMemo(() => {
    return Array.from(new Set(activities.map(a => a.method)));
  }, [activities]);

  // Filter and Sort logic
  const filteredActivities = useMemo(() => {
    return activities.filter(item => {
      // Search query filter
      const matchesSearch = 
        item.fieldName.toLowerCase().includes(searchQuery.toLowerCase()) ||
        item.cropName.toLowerCase().includes(searchQuery.toLowerCase()) ||
        item.method.toLowerCase().includes(searchQuery.toLowerCase()) ||
        (item.triggerType && item.triggerType.toLowerCase().includes(searchQuery.toLowerCase()));

      // Field filter
      const matchesField = fieldFilter === 'all' || item.fieldName === fieldFilter;

      // Crop filter
      const matchesCrop = cropFilter === 'all' || item.cropName.toLowerCase().includes(cropFilter.toLowerCase());

      // Method filter
      const matchesMethod = methodFilter === 'all' || item.method.toLowerCase() === methodFilter.toLowerCase();

      // Date filter
      let matchesDate = true;
      if (dateFilter === 'custom' && customDate) {
        matchesDate = item.date.startsWith(customDate);
      } else if (dateFilter === 'today') {
        matchesDate = item.date.startsWith('2026-11-05') || item.date.startsWith('2026-11-13');
      } else if (dateFilter === '7days') {
        matchesDate = item.date >= '2026-11-06';
      } else if (dateFilter === '30days') {
        matchesDate = item.date >= '2026-10-14';
      }

      return matchesSearch && matchesField && matchesCrop && matchesMethod && matchesDate;
    }).sort((a, b) => {
      const dateA = new Date(a.date.replace(' ', 'T')).getTime();
      const dateB = new Date(b.date.replace(' ', 'T')).getTime();
      return sortOrder === 'desc' ? dateB - dateA : dateA - dateB;
    });
  }, [activities, searchQuery, fieldFilter, cropFilter, methodFilter, dateFilter, customDate, sortOrder]);

  // Aggregate metrics
  const totalWaterUsedLiters = filteredActivities.reduce((acc, curr) => acc + curr.waterAppliedLiters, 0);
  const avgEfficiency = filteredActivities.length > 0 
    ? Math.round(filteredActivities.reduce((acc, curr) => acc + curr.efficiencyScore, 0) / filteredActivities.length)
    : 0;
  const estimatedWaterSavedLiters = Math.round(totalWaterUsedLiters * 0.36); // ~36% saved vs flood

  // Reset all filters
  const handleResetFilters = () => {
    setSearchQuery('');
    setFieldFilter('all');
    setCropFilter('all');
    setMethodFilter('all');
    setDateFilter('all');
    setCustomDate('');
  };

  // CSV Export handler
  const handleExportCSV = () => {
    const headers = ['Activity ID,Timestamp,Field Name,Crop Cultivar,Irrigation Method,Duration (Minutes),Water Applied (Liters),Efficiency Score (%),Trigger Type\n'];
    const rows = filteredActivities.map(a => 
      `"${a.id}","${a.date}","${a.fieldName}","${a.cropName}","${a.method}","${a.durationMinutes}","${a.waterAppliedLiters}","${a.efficiencyScore}%","${a.triggerType || 'Automated'}"`
    );
    const blob = new Blob([headers.join('') + rows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `KrishiJal_Irrigation_History_${new Date().toISOString().split('T')[0]}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setExportNotice('Irrigation history CSV exported successfully.');
    setTimeout(() => setExportNotice(null), 3500);
  };

  // Efficiency badge styling
  const getEfficiencyBadge = (score: number) => {
    if (score >= 95) {
      return {
        bg: 'bg-emerald-100 text-emerald-800 border-emerald-200',
        label: 'Optimal',
      };
    } else if (score >= 90) {
      return {
        bg: 'bg-teal-100 text-teal-800 border-teal-200',
        label: 'High',
      };
    } else {
      return {
        bg: 'bg-blue-100 text-blue-800 border-blue-200',
        label: 'Good',
      };
    }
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
                Irrigation History & Water Audit Logs
              </h1>
              <span className="hidden sm:inline-flex items-center gap-1 text-[11px] font-bold bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full border border-emerald-200">
                <Sparkles className="h-3 w-3 text-emerald-600" />
                Audit Trail Active
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Historical ledger of automated AI and manual irrigation cycles, water volumes applied, and efficiency metrics across all registered fields
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start md:self-center">
            <button
              onClick={handleExportCSV}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white text-xs font-bold shadow-md shadow-emerald-950/20 transition-all transform active:scale-95"
            >
              <Download className="h-4 w-4" />
              <span>Export CSV</span>
            </button>
          </div>
        </div>

        {/* Demo Data Notice Banner */}
        <div className="bg-emerald-50/60 border border-emerald-200/80 rounded-2xl p-4 flex items-start gap-3 text-xs text-slate-700">
          <Info className="h-5 w-5 text-emerald-700 shrink-0 mt-0.5" />
          <div className="leading-relaxed">
            <span className="font-bold text-emerald-900">Demonstration Data Notice: </span>
            Showing historical telemetry cycles collected from IoT solenoid valves, smart moisture probes, and AI predictive irrigation schedules.
          </div>
        </div>

        {/* Export Success Notification */}
        {exportNotice && (
          <div className="p-3.5 rounded-xl bg-emerald-800 text-white text-xs font-semibold flex items-center gap-2 animate-in fade-in shadow-md">
            <CheckCircle2 className="h-4 w-4 text-emerald-300" />
            <span>{exportNotice}</span>
          </div>
        )}

        {/* PostgreSQL Historical Data Insights & Analytics Section */}
        <HistoricalAnalyticsSection />

        {/* Aggregate KPI Summary Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-500">Irrigation Cycles</span>
              <div className="h-8 w-8 rounded-lg bg-emerald-100 text-emerald-800 flex items-center justify-center">
                <Clock className="h-4 w-4" />
              </div>
            </div>
            <div className="mt-2">
              <span className="text-2xl font-black text-slate-900">{filteredActivities.length}</span>
              <span className="text-xs text-slate-500 font-medium ml-1">Runs recorded</span>
            </div>
            <p className="text-[11px] text-emerald-700 font-semibold mt-1">
              Active season log
            </p>
          </div>

          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-500">Total Water Applied</span>
              <div className="h-8 w-8 rounded-lg bg-blue-100 text-blue-800 flex items-center justify-center">
                <Droplet className="h-4 w-4" />
              </div>
            </div>
            <div className="mt-2">
              <span className="text-2xl font-black text-slate-900">
                {(totalWaterUsedLiters / 1000).toFixed(1)}k
              </span>
              <span className="text-xs text-slate-500 font-medium ml-1">Liters</span>
            </div>
            <p className="text-[11px] text-slate-500 mt-1">
              {totalWaterUsedLiters.toLocaleString()} Liters total
            </p>
          </div>

          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-500">Avg. Water Efficiency</span>
              <div className="h-8 w-8 rounded-lg bg-teal-100 text-teal-800 flex items-center justify-center">
                <Gauge className="h-4 w-4" />
              </div>
            </div>
            <div className="mt-2">
              <span className="text-2xl font-black text-slate-900">{avgEfficiency}%</span>
              <span className="text-xs text-slate-500 font-medium ml-1">Root uptake</span>
            </div>
            <p className="text-[11px] text-teal-700 font-semibold mt-1">
              High Precision Drip Rate
            </p>
          </div>

          <div className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-500">Estimated Water Saved</span>
              <div className="h-8 w-8 rounded-lg bg-emerald-100 text-emerald-800 flex items-center justify-center">
                <Sparkles className="h-4 w-4" />
              </div>
            </div>
            <div className="mt-2">
              <span className="text-2xl font-black text-emerald-800">
                ~{(estimatedWaterSavedLiters / 1000).toFixed(1)}k
              </span>
              <span className="text-xs text-slate-500 font-medium ml-1">Liters</span>
            </div>
            <p className="text-[11px] text-emerald-700 font-semibold mt-1">
              vs Traditional Flood Irrigation
            </p>
          </div>
        </div>

        {/* Search & Filter Toolbar */}
        <div className="bg-white rounded-2xl p-4 sm:p-5 border border-slate-200 shadow-soft space-y-3">
          <div className="flex flex-col lg:flex-row gap-3">
            {/* Search Input */}
            <div className="flex-1 relative">
              <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search history by field, crop, method or trigger..."
                className="w-full pl-10 pr-3.5 py-2 rounded-xl border border-slate-200 text-xs font-medium focus:outline-hidden focus:border-emerald-600 bg-slate-50/60 text-slate-900 placeholder:text-slate-400"
              />
            </div>

            {/* Filter Controls Row */}
            <div className="flex flex-wrap items-center gap-2">
              {/* Field Filter */}
              <select
                value={fieldFilter}
                onChange={(e) => setFieldFilter(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white focus:outline-hidden focus:border-emerald-600"
              >
                <option value="all">All Fields ({uniqueFields.length})</option>
                {uniqueFields.map(fld => (
                  <option key={fld} value={fld}>{fld}</option>
                ))}
              </select>

              {/* Crop Filter */}
              <select
                value={cropFilter}
                onChange={(e) => setCropFilter(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white focus:outline-hidden focus:border-emerald-600"
              >
                <option value="all">All Crops</option>
                {uniqueCrops.map(crop => (
                  <option key={crop} value={crop}>{crop}</option>
                ))}
              </select>

              {/* Method Filter */}
              <select
                value={methodFilter}
                onChange={(e) => setMethodFilter(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white focus:outline-hidden focus:border-emerald-600"
              >
                <option value="all">All Methods</option>
                {uniqueMethods.map(m => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>

              {/* Date Filter Preset */}
              <select
                value={dateFilter}
                onChange={(e) => setDateFilter(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white focus:outline-hidden focus:border-emerald-600"
              >
                <option value="all">All Dates</option>
                <option value="today">Today</option>
                <option value="7days">Last 7 Days</option>
                <option value="30days">Last 30 Days</option>
                <option value="custom">Custom Date</option>
              </select>

              {/* Custom Date Input */}
              {dateFilter === 'custom' && (
                <input
                  type="date"
                  value={customDate}
                  onChange={(e) => setCustomDate(e.target.value)}
                  className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white focus:outline-hidden focus:border-emerald-600"
                />
              )}

              {/* Sort Order Toggle */}
              <button
                onClick={() => setSortOrder(prev => prev === 'desc' ? 'asc' : 'desc')}
                className="flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white hover:bg-slate-50 transition-colors"
                title="Toggle Date Sort Order"
              >
                <ArrowUpDown className="h-3.5 w-3.5 text-slate-500" />
                <span>{sortOrder === 'desc' ? 'Newest First' : 'Oldest First'}</span>
              </button>

              {/* Reset Filters Button */}
              {(searchQuery || fieldFilter !== 'all' || cropFilter !== 'all' || methodFilter !== 'all' || dateFilter !== 'all') && (
                <button
                  onClick={handleResetFilters}
                  className="flex items-center gap-1 px-3 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition-colors"
                  title="Reset all search filters"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Reset</span>
                </button>
              )}
            </div>
          </div>

          <div className="flex items-center justify-between text-xs text-slate-500 pt-1">
            <span>
              Showing <strong>{filteredActivities.length}</strong> of {activities.length} irrigation runs
              {dbSyncCount > 0 && (
                <span className="ml-2 inline-flex items-center gap-1 text-[10px] font-bold text-emerald-800 bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200">
                  <Database className="h-2.5 w-2.5" />
                  PostgreSQL Historical Stream
                </span>
              )}
            </span>
            <span className="text-[11px] text-slate-400">
              KrishiJal Telemetry Service v1.2
            </span>
          </div>
        </div>

        {/* Irrigation History Table (Desktop & Tablet) */}
        <div className="bg-white rounded-2xl border border-slate-200 shadow-soft overflow-hidden hidden md:block">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/80 text-slate-600 font-bold uppercase text-[10px] tracking-wider">
                  <th className="py-3.5 px-4">Date & Time</th>
                  <th className="py-3.5 px-4">Field / Plot</th>
                  <th className="py-3.5 px-4">Crop Name</th>
                  <th className="py-3.5 px-4">Irrigation Method</th>
                  <th className="py-3.5 px-4">Duration</th>
                  <th className="py-3.5 px-4">Water Applied</th>
                  <th className="py-3.5 px-4">Moisture Impact</th>
                  <th className="py-3.5 px-4 text-right">Water Efficiency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-medium text-slate-700">
                {filteredActivities.length > 0 ? (
                  filteredActivities.map((act) => {
                    const eff = getEfficiencyBadge(act.efficiencyScore);
                    return (
                      <tr key={act.id} className="hover:bg-slate-50/80 transition-colors">
                        {/* Date & Time */}
                        <td className="py-3.5 px-4 font-mono text-[11px] text-slate-800">
                          <div className="flex items-center gap-1.5 font-semibold">
                            <CalendarDays className="h-3.5 w-3.5 text-emerald-700" />
                            <span>{act.date}</span>
                          </div>
                          {act.triggerType && (
                            <span className="text-[10px] text-slate-400 block font-sans">
                              {act.triggerType}
                            </span>
                          )}
                        </td>

                        {/* Field Name */}
                        <td className="py-3.5 px-4">
                          <span className="font-bold text-slate-900 block">{act.fieldName}</span>
                          <span className="text-[10px] text-slate-400 font-mono">{act.fieldId || 'Sector Plot'}</span>
                        </td>

                        {/* Crop Name */}
                        <td className="py-3.5 px-4">
                          <div className="flex items-center gap-1.5">
                            <Sprout className="h-3.5 w-3.5 text-emerald-600" />
                            <span className="font-semibold text-slate-800">{act.cropName}</span>
                          </div>
                        </td>

                        {/* Irrigation Method */}
                        <td className="py-3.5 px-4">
                          <span className="inline-flex items-center px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-900 border border-emerald-200/80 text-[11px] font-semibold">
                            {act.method}
                          </span>
                        </td>

                        {/* Duration */}
                        <td className="py-3.5 px-4 text-slate-700 font-semibold">
                          <div className="flex items-center gap-1">
                            <Clock className="h-3 w-3 text-slate-400" />
                            <span>{act.durationMinutes} mins</span>
                          </div>
                        </td>

                        {/* Water Applied */}
                        <td className="py-3.5 px-4 font-bold text-slate-900">
                          <div className="flex items-center gap-1 text-blue-900">
                            <Droplet className="h-3.5 w-3.5 text-blue-600 fill-blue-500/20" />
                            <span>{act.waterAppliedLiters.toLocaleString()} L</span>
                          </div>
                        </td>

                        {/* Moisture Impact */}
                        <td className="py-3.5 px-4 text-slate-600">
                          {act.soilMoistureBefore !== undefined && act.soilMoistureAfter !== undefined ? (
                            <div className="flex items-center gap-1.5 text-[11px]">
                              <span className="text-amber-700 font-bold">{act.soilMoistureBefore}%</span>
                              <span className="text-slate-400">→</span>
                              <span className="text-emerald-700 font-bold">{act.soilMoistureAfter}%</span>
                            </div>
                          ) : (
                            <span className="text-slate-400 text-[11px]">Optimal Hydration</span>
                          )}
                        </td>

                        {/* Water Usage Efficiency */}
                        <td className="py-3.5 px-4 text-right">
                          <div className="inline-flex flex-col items-end">
                            <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-bold text-[11px] border ${eff.bg}`}>
                              <CheckCircle2 className="h-3 w-3" />
                              <span>{act.efficiencyScore}% {eff.label}</span>
                            </span>
                            <div className="w-16 bg-slate-100 rounded-full h-1 mt-1 overflow-hidden">
                              <div
                                className="bg-emerald-600 h-full rounded-full"
                                style={{ width: `${act.efficiencyScore}%` }}
                              />
                            </div>
                          </div>
                        </td>
                      </tr>
                    );
                  })
                ) : (
                  <tr>
                    <td colSpan={8} className="py-12 text-center text-slate-400">
                      <History className="h-8 w-8 mx-auto text-slate-300 mb-2" />
                      <p className="text-sm font-semibold text-slate-600">No irrigation records matched your search criteria.</p>
                      <button
                        onClick={handleResetFilters}
                        className="mt-3 px-3.5 py-1.5 rounded-xl bg-emerald-800 text-white text-xs font-bold hover:bg-emerald-900 transition-colors"
                      >
                        Reset All Filters
                      </button>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Irrigation History Cards (Mobile View) */}
        <div className="space-y-3 md:hidden">
          {filteredActivities.length > 0 ? (
            filteredActivities.map((act) => {
              const eff = getEfficiencyBadge(act.efficiencyScore);
              return (
                <div
                  key={act.id}
                  className="bg-white rounded-2xl border border-slate-200 p-4 shadow-soft space-y-3"
                >
                  <div className="flex items-start justify-between pb-2 border-b border-slate-100">
                    <div>
                      <h4 className="font-bold text-slate-900 text-sm">{act.fieldName}</h4>
                      <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                        <Sprout className="h-3.5 w-3.5 text-emerald-600" />
                        {act.cropName}
                      </p>
                    </div>
                    <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-bold text-[11px] border ${eff.bg}`}>
                      {act.efficiencyScore}% {eff.label}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <span className="text-[10px] uppercase font-bold text-slate-400 block">Date & Time</span>
                      <span className="font-semibold text-slate-800 font-mono text-[11px] mt-0.5 block">{act.date}</span>
                    </div>

                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <span className="text-[10px] uppercase font-bold text-slate-400 block">Method</span>
                      <span className="font-semibold text-emerald-900 mt-0.5 block">{act.method}</span>
                    </div>

                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <span className="text-[10px] uppercase font-bold text-slate-400 block">Duration</span>
                      <span className="font-semibold text-slate-800 mt-0.5 block">{act.durationMinutes} mins</span>
                    </div>

                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <span className="text-[10px] uppercase font-bold text-slate-400 block">Water Volume</span>
                      <span className="font-bold text-blue-900 mt-0.5 block">{act.waterAppliedLiters.toLocaleString()} Liters</span>
                    </div>
                  </div>

                  {act.soilMoistureBefore !== undefined && act.soilMoistureAfter !== undefined && (
                    <div className="flex items-center justify-between text-xs pt-2 border-t border-slate-100">
                      <span className="text-slate-500">Moisture Transition:</span>
                      <span className="font-semibold">
                        <span className="text-amber-700 font-bold">{act.soilMoistureBefore}%</span>
                        <span className="text-slate-400 mx-1">→</span>
                        <span className="text-emerald-700 font-bold">{act.soilMoistureAfter}%</span>
                      </span>
                    </div>
                  )}
                </div>
              );
            })
          ) : (
            <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-slate-400">
              <History className="h-8 w-8 mx-auto text-slate-300 mb-2" />
              <p className="text-sm font-semibold text-slate-600">No records found matching filters.</p>
              <button
                onClick={handleResetFilters}
                className="mt-3 px-3.5 py-1.5 rounded-xl bg-emerald-800 text-white text-xs font-bold hover:bg-emerald-900 transition-colors"
              >
                Reset Filters
              </button>
            </div>
          )}
        </div>
      </div>
    </DashboardShell>
  );
}
