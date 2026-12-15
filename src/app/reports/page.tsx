'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { HistoricalAnalyticsSection } from '@/components/analytics/HistoricalAnalyticsSection';
import { SustainabilityAnalyticsSection } from '@/components/analytics/SustainabilityAnalyticsSection';
import { ChartsSection } from '@/components/dashboard/ChartsSection';
import { useTranslation } from '@/lib/languageContext';
import { apiService } from '@/lib/apiService';
import { fieldDataService } from '@/lib/fieldDataService';
import { BarChart3, Droplets, Gauge, RefreshCw, Activity, FileDown, Loader2, CheckCircle2, AlertTriangle, Info } from 'lucide-react';
import { Field } from '@/types';

export default function ReportsPage() {
  const { t, lang } = useTranslation();
  const [waterSummary, setWaterSummary] = useState<any | null>(null);
  const [histStats, setHistStats] = useState<any | null>(null);
  const [fieldsList, setFieldsList] = useState<Field[]>([]);
  const [loading, setLoading] = useState(true);

  // Stage 10 PDF Generator State
  const [reportType, setReportType] = useState<string>('comprehensive_farmer');
  const [selectedFieldId, setSelectedFieldId] = useState<string>('all');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');
  const [pdfLang, setPdfLang] = useState<'en' | 'hi' | 'kn'>(lang);
  const [generatingPdf, setGeneratingPdf] = useState(false);
  const [pdfSuccess, setPdfSuccess] = useState<string | null>(null);
  const [pdfError, setPdfError] = useState<string | null>(null);

  useEffect(() => {
    setPdfLang(lang);
  }, [lang]);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    try {
      const [usage, hist, ownedFields] = await Promise.all([
        apiService.analytics.getWaterUsage({ period: 'monthly', dateRange: 'all' }).catch(() => null),
        fieldDataService.fetchHistoricalAnalytics({ dateRange: '30d' }).catch(() => null),
        fieldDataService.fetchFieldsFromBackend().catch(() => []),
      ]);
      setWaterSummary(usage);
      setHistStats(hist?.statistics || null);
      if (Array.isArray(ownedFields)) {
        setFieldsList(ownedFields);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  const handleGeneratePdf = async () => {
    setPdfError(null);
    setPdfSuccess(null);
    if (startDate && endDate && startDate > endDate) {
      setPdfError(t.reportsPage.pdfInvalidDateRange);
      return;
    }
    setGeneratingPdf(true);
    try {
      const { blob, filename } = await apiService.reports.downloadPdf({
        reportType,
        fieldId: selectedFieldId,
        startDate: startDate || undefined,
        endDate: endDate || undefined,
        language: pdfLang,
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
      setPdfSuccess(`${t.reportsPage.pdfSuccessMsg}: ${filename}`);
    } catch (err: any) {
      setPdfError(err?.message || 'Failed to generate PDF report.');
    } finally {
      setGeneratingPdf(false);
    }
  };

  const hasWaterData = Boolean(waterSummary?.has_recorded_water_data);
  const isEmptyTelemetry = !loading && (waterSummary?.recorded_cycles_count ?? 0) === 0 && (histStats?.total_readings ?? 0) === 0;

  return (
    <DashboardShell>
      <div className="space-y-6">
        <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <div className="h-9 w-9 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800 shrink-0">
                <BarChart3 className="h-5 w-5" />
              </div>
              <div>
                <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
                  {t.reportsPage.pageTitle}
                </h1>
                <p className="text-xs text-slate-500 mt-0.5">{t.reportsPage.pageSubtitle}</p>
              </div>
            </div>

            <button
              onClick={loadSummary}
              disabled={loading}
              className="self-start sm:self-center flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 text-xs font-bold transition-colors"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>{t.actions.refresh}</span>
            </button>
          </div>

          {/* Live Database Metrics */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mt-5">
            <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-emerald-800 uppercase">
                  {t.reportsPage.totalMeteredWater}
                </span>
                <Droplets className="h-4 w-4 text-emerald-700" />
              </div>
              <p className="text-2xl font-black text-emerald-950 mt-1">
                {loading
                  ? '...'
                  : hasWaterData
                  ? `${(waterSummary?.total_water_liters ?? 0).toLocaleString()} ${t.common.liters}`
                  : t.soil.unavailableValue}
              </p>
              <p className="text-[11px] text-emerald-700 mt-0.5">
                {hasWaterData ? waterSummary?.data_availability_note : t.reportsPage.waterDataUnavailableDesc}
              </p>
            </div>

            <div className="p-4 rounded-xl bg-teal-50 border border-teal-200">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-teal-800 uppercase">
                  {t.reportsPage.recordedCyclesLabel}
                </span>
                <Activity className="h-4 w-4 text-teal-700" />
              </div>
              <p className="text-2xl font-black text-teal-950 mt-1">
                {loading ? '...' : waterSummary?.recorded_cycles_count ?? 0}
              </p>
              <p className="text-[11px] text-teal-700 mt-0.5">
                {loading
                  ? '...'
                  : `${waterSummary?.actual_iot_cycles_count ?? 0} ${t.reportsPage.actualIotLabel} • ${waterSummary?.simulated_cycles_count ?? 0} ${t.reportsPage.simulatedCyclesLabel}`}
              </p>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-700 uppercase">
                  {t.reportsPage.latestAvgMoisture}
                </span>
                <Gauge className="h-4 w-4 text-emerald-700" />
              </div>
              <p className="text-2xl font-black text-slate-900 mt-1">
                {loading
                  ? '...'
                  : (histStats?.total_readings ?? 0) > 0
                  ? `${histStats.avg_moisture}% VWC`
                  : t.soil.unavailableValue}
              </p>
              <p className="text-[11px] text-slate-600 mt-0.5">
                {loading
                  ? '...'
                  : (histStats?.total_readings ?? 0) > 0
                  ? `${histStats.actual_readings_count ?? 0} ${t.soil.actualReadingBadge} / ${histStats.simulated_readings_count ?? 0} ${t.soil.simulatedReadingBadge}`
                  : t.soil.noReadingsFound}
              </p>
            </div>
          </div>
        </div>

        {/* Server-Side Multilingual PDF Report Generator */}
        <section
          data-testid="pdf-report-generator"
          className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft space-y-4"
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-start gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800 shrink-0">
                <FileDown className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-base sm:text-lg font-extrabold text-slate-900">
                  {t.reportsPage.pdfSectionTitle}
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">{t.reportsPage.pdfSectionSubtitle}</p>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
            <div>
              <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
                {t.reportsPage.pdfReportTypeLabel}
              </label>
              <select
                data-testid="pdf-report-type"
                value={reportType}
                onChange={(e) => setReportType(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
              >
                <option value="comprehensive_farmer">{t.reportsPage.pdfTypeComprehensive}</option>
                <option value="field_monitoring">{t.reportsPage.pdfTypeFieldMonitoring}</option>
                <option value="irrigation_history">{t.reportsPage.pdfTypeIrrigationHistory}</option>
                <option value="water_usage">{t.reportsPage.pdfTypeWaterUsage}</option>
                <option value="soil_moisture_analytics">{t.reportsPage.pdfTypeSoilAnalytics}</option>
                <option value="alert_summary">{t.reportsPage.pdfTypeAlertSummary}</option>
                <option value="sustainability_analytics">{t.reportsPage.pdfTypeSustainability}</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
                {t.reportsPage.pdfFieldLabel}
              </label>
              <select
                data-testid="pdf-field-select"
                value={selectedFieldId}
                onChange={(e) => setSelectedFieldId(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
              >
                <option value="all">{t.reportsPage.pdfAllFieldsOption}</option>
                {fieldsList.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} ({f.cropName})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
                {t.reportsPage.pdfStartDateLabel}
              </label>
              <input
                type="date"
                data-testid="pdf-start-date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
              />
            </div>

            <div>
              <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
                {t.reportsPage.pdfEndDateLabel}
              </label>
              <input
                type="date"
                data-testid="pdf-end-date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
              />
            </div>

            <div>
              <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
                {t.reportsPage.pdfLanguageLabel}
              </label>
              <select
                data-testid="pdf-language-select"
                value={pdfLang}
                onChange={(e) => setPdfLang(e.target.value as 'en' | 'hi' | 'kn')}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-xs font-semibold text-slate-900 bg-white focus:outline-hidden focus:border-emerald-600"
              >
                <option value="en">English</option>
                <option value="hi">हिन्दी (Hindi)</option>
                <option value="kn">ಕನ್ನಡ (Kannada)</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <button
              type="button"
              data-testid="generate-pdf-btn"
              disabled={generatingPdf}
              onClick={handleGeneratePdf}
              className="min-h-[42px] px-5 py-2.5 rounded-xl text-xs font-bold bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white shadow-sm inline-flex items-center gap-2 transition-all disabled:opacity-60"
            >
              {generatingPdf ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileDown className="h-4 w-4" />}
              <span>{generatingPdf ? t.reportsPage.pdfGeneratingBtn : t.reportsPage.pdfGenerateBtn}</span>
            </button>
          </div>

          {isEmptyTelemetry && (
            <div
              data-testid="pdf-empty-hint"
              className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-start gap-2"
            >
              <Info className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
              <span>{t.reportsPage.pdfEmptyHint}</span>
            </div>
          )}

          {pdfSuccess && (
            <div
              data-testid="pdf-success-banner"
              className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs font-semibold text-emerald-900 flex items-center gap-2"
            >
              <CheckCircle2 className="h-4 w-4 text-emerald-700 shrink-0" />
              <span>{pdfSuccess}</span>
            </div>
          )}

          {pdfError && (
            <div
              data-testid="pdf-error-banner"
              className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-900 flex items-center gap-2"
            >
              <AlertTriangle className="h-4 w-4 text-rose-700 shrink-0" />
              <span>{pdfError}</span>
            </div>
          )}
        </section>

        {/* PostgreSQL Water Usage & Field Comparison Charts */}
        <ChartsSection />

        {/* Stage 17 Water Conservation & Sustainability Analytics */}
        <SustainabilityAnalyticsSection />

        {/* PostgreSQL Sensor Timeline & Telemetry Analytics */}
        <HistoricalAnalyticsSection />
      </div>
    </DashboardShell>
  );
}
