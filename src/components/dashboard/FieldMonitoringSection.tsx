'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import {
  Sprout,
  Wifi,
  WifiOff,
  Droplet,
  Sliders,
  ArrowRight,
  Play,
  RotateCw,
  Clock,
  MapPin,
  CalendarClock,
  CheckCircle2,
} from 'lucide-react';
import { Field } from '@/types';
import { useTranslation } from '@/lib/languageContext';
import {
  classifySensorStatus,
  formatReadingTimestamp,
  getFieldMoistureTier,
  MoistureTier,
} from '@/lib/moistureStatus';

interface FieldMonitoringSectionProps {
  fields: Field[];
  selectedFieldId?: string;
  onSelectField?: (fieldId: string) => void;
  onQuickIrrigate?: (fieldId: string) => void;
  onEditField?: (field: Field) => void;
  onAddField?: () => void;
}

export const FieldMonitoringSection: React.FC<FieldMonitoringSectionProps> = ({
  fields,
  selectedFieldId,
  onSelectField,
  onQuickIrrigate,
  onEditField,
  onAddField,
}) => {
  const { t, localizeCrop, localizeStage, localizeSoil } = useTranslation();
  const [activeTab, setActiveTab] = useState<'all' | 'attention' | 'healthy'>('all');
  const [irrigatingId, setIrrigatingId] = useState<string | null>(null);

  const getTier = (field: Field): MoistureTier => getFieldMoistureTier(field);

  const filteredFields = fields.filter((field) => {
    const tier = getTier(field);
    if (activeTab === 'attention') {
      return tier === 'critical' || tier === 'warning';
    }
    if (activeTab === 'healthy') {
      return tier === 'healthy';
    }
    return true;
  });

  const attentionCount = fields.filter((f) => {
    const tier = getTier(f);
    return tier === 'critical' || tier === 'warning';
  }).length;
  const healthyCount = fields.filter((f) => getTier(f) === 'healthy').length;

  const handleIrrigate = async (field: Field) => {
    setIrrigatingId(field.id);
    try {
      if (onQuickIrrigate) {
        await Promise.resolve(onQuickIrrigate(field.id));
      }
    } finally {
      setIrrigatingId(null);
    }
  };

  const getTierStyle = (tier: MoistureTier) => {
    switch (tier) {
      case 'critical':
        return {
          cardBorder: 'border-red-300 bg-gradient-to-b from-red-50/40 to-white',
          bg: 'bg-red-100 text-red-900 border-red-300',
          dot: 'bg-red-600',
          label: t.fields.criticalBelowThreshold,
          textColor: 'text-red-800',
          progressColor: 'bg-red-600',
        };
      case 'warning':
        return {
          cardBorder: 'border-amber-300 bg-gradient-to-b from-amber-50/40 to-white',
          bg: 'bg-amber-100 text-amber-900 border-amber-300',
          dot: 'bg-amber-500',
          label: t.fields.warningLevel,
          textColor: 'text-amber-800',
          progressColor: 'bg-amber-500',
        };
      case 'healthy':
        return {
          cardBorder: 'border-emerald-200 bg-gradient-to-b from-emerald-50/30 to-white hover:border-emerald-300',
          bg: 'bg-emerald-100 text-emerald-900 border-emerald-300',
          dot: 'bg-emerald-600',
          label: t.fields.healthyMoisture,
          textColor: 'text-emerald-800',
          progressColor: 'bg-emerald-600',
        };
      default:
        return {
          cardBorder: 'border-slate-200 bg-white',
          bg: 'bg-slate-100 text-slate-800 border-slate-300',
          dot: 'bg-slate-400',
          label: t.fields.awaitingReading,
          textColor: 'text-slate-700',
          progressColor: 'bg-slate-400',
        };
    }
  };

  const getIrrigationStatusBadge = (status: Field['irrigationStatus']) => {
    switch (status) {
      case 'irrigating':
        return (
          <span className="inline-flex items-center gap-1 text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-blue-100 text-blue-900 border border-blue-200">
            <Droplet className="h-3 w-3" />
            {t.fields.valveActive}
          </span>
        );
      case 'scheduled_today':
        return (
          <span className="inline-flex items-center gap-1 text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-900 border border-amber-200">
            <CalendarClock className="h-3 w-3" />
            {t.fields.scheduledToday}
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 border border-slate-200">
            <CheckCircle2 className="h-3 w-3 text-emerald-700" />
            {t.fields.idle}
          </span>
        );
    }
  };

  return (
    <section
      aria-label="Field status monitoring"
      className="bg-white rounded-2xl p-4 sm:p-6 border border-emerald-900/10 shadow-soft"
    >
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <Sprout className="h-5 w-5 text-emerald-800 shrink-0" />
              <span>{t.fields.statusCardsTitle}</span>
            </h2>
            <span className="text-xs font-semibold bg-emerald-100 text-emerald-900 px-2.5 py-0.5 rounded-full border border-emerald-200">
              {fields.length} {t.fields.registeredBadge}
            </span>
          </div>
          <p className="text-xs text-slate-600 mt-1">{t.fields.statusCardsSubtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex flex-wrap items-center gap-1 p-1 bg-slate-100 rounded-xl text-xs font-semibold">
            <button
              type="button"
              onClick={() => setActiveTab('all')}
              className={`min-h-[40px] px-3 py-1.5 rounded-lg transition-all ${
                activeTab === 'all' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {t.fields.tabAll} ({fields.length})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('attention')}
              className={`min-h-[40px] px-3 py-1.5 rounded-lg transition-all ${
                activeTab === 'attention' ? 'bg-white text-red-800 shadow-xs' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {t.fields.tabCriticalWarning} ({attentionCount})
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('healthy')}
              className={`min-h-[40px] px-3 py-1.5 rounded-lg transition-all ${
                activeTab === 'healthy' ? 'bg-white text-emerald-800 shadow-xs' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {t.fields.tabHealthy} ({healthyCount})
            </button>
          </div>

          <Link
            href="/my-fields"
            className="min-h-[40px] inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-emerald-50 text-emerald-900 hover:bg-emerald-100 border border-emerald-200 transition-colors"
          >
            <span>{t.fields.manageFields}</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      {fields.length === 0 ? (
        <div className="py-10 text-center space-y-3">
          <p className="text-sm font-semibold text-slate-700">{t.fields.noRegisteredAccount}</p>
          <p className="text-xs text-slate-500">{t.fields.addFieldPrompt}</p>
          {onAddField && (
            <button
              type="button"
              onClick={onAddField}
              className="min-h-[44px] px-4 py-2 rounded-xl bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold"
            >
              {t.fields.registerFieldPlot}
            </button>
          )}
        </div>
      ) : filteredFields.length === 0 ? (
        <div className="py-8 text-center text-sm text-slate-600">{t.fields.noFilterMatch}</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mt-5">
          {filteredFields.map((field) => {
            const tier = getTier(field);
            const config = getTierStyle(tier);
            const isSelected = selectedFieldId === field.id;
            const isCurrentlyIrrigating =
              irrigatingId === field.id || field.irrigationStatus === 'irrigating';
            const effectiveSensorStatus = classifySensorStatus(
              field.sensorStatus,
              field.latestReadingTimestamp,
              field.hasReading
            );
            const stale = effectiveSensorStatus !== 'online';
            const sensorBadge =
              effectiveSensorStatus === 'online'
                ? {
                    cls: 'bg-emerald-50 text-emerald-900 border-emerald-200',
                    label: t.fields.sensorOnline,
                    online: true,
                  }
                : effectiveSensorStatus === 'stale'
                ? {
                    cls: 'bg-amber-50 text-amber-900 border-amber-200',
                    label: t.fields.sensorStale,
                    online: false,
                  }
                : {
                    cls: 'bg-rose-50 text-rose-900 border-rose-200',
                    label: t.fields.sensorOffline,
                    online: false,
                  };

            return (
              <article
                key={field.id}
                className={`rounded-2xl border transition-all p-4 sm:p-5 flex flex-col justify-between ${config.cardBorder} ${
                  isSelected ? 'ring-2 ring-emerald-700/60' : ''
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[11px] font-bold text-emerald-900 bg-emerald-100/80 border border-emerald-200 px-2 py-0.5 rounded-md">
                          {localizeCrop(field.cropType || field.cropName)}
                        </span>
                        {getIrrigationStatusBadge(field.irrigationStatus)}
                      </div>
                      <h3 className="text-base font-bold text-slate-900 mt-2 truncate">{field.name}</h3>
                      <p className="text-xs text-slate-600 flex items-center gap-1 mt-0.5">
                        <MapPin className="h-3.5 w-3.5 text-slate-500 shrink-0" />
                        <span className="truncate">{field.location}</span>
                      </p>
                    </div>

                    <div className="flex flex-col items-end gap-1 shrink-0">
                      <div
                        className={`flex items-center gap-1 text-[11px] font-bold px-2.5 py-0.5 rounded-md border ${sensorBadge.cls}`}
                        title={field.sensorId}
                      >
                        {sensorBadge.online ? (
                          <Wifi className="h-3 w-3 text-emerald-700" />
                        ) : (
                          <WifiOff className="h-3 w-3 text-amber-700" />
                        )}
                        <span>{sensorBadge.label}</span>
                      </div>
                      <span className="text-[11px] text-slate-500 font-mono">{field.sensorId}</span>
                    </div>
                  </div>

                  <div className="mt-4 p-3.5 rounded-xl bg-white border border-slate-200/80 shadow-xs">
                    <div className="flex items-baseline justify-between">
                      <span className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
                        <Droplet className={`h-4 w-4 ${config.textColor}`} />
                        {t.fields.soilMoistureLabel}
                      </span>
                      <span className={`text-2xl font-black ${config.textColor}`}>
                        {field.hasReading === false ? '--' : `${field.currentMoisture}%`}
                      </span>
                    </div>

                    <div className="mt-2.5">
                      <div className="relative h-2.5 w-full bg-slate-100 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-500 ${config.progressColor}`}
                          style={{
                            width: `${
                              field.hasReading === false
                                ? 0
                                : Math.min(Math.max(field.currentMoisture, 0), 100)
                            }%`,
                          }}
                        />
                      </div>

                      <div className="flex items-center justify-between text-[11px] text-slate-600 mt-1.5 font-medium gap-1">
                        <span>
                          {t.fields.minLabel}: {field.moistureThresholdMin}%
                        </span>
                        <span className="font-bold text-slate-800">
                          {t.fields.targetLabel}: {field.moistureThresholdMin}%–{field.moistureThresholdMax}%
                        </span>
                        <span>
                          {t.fields.maxLabel}: {field.moistureThresholdMax}%
                        </span>
                      </div>
                    </div>

                    <div className="mt-2.5 pt-2 border-t border-slate-100 space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span
                          className={`inline-flex items-center gap-1.5 text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${config.bg}`}
                        >
                          <span className={`h-2 w-2 rounded-full ${config.dot}`} />
                          {config.label}
                        </span>
                        <span className="text-[11px] text-slate-600 flex items-center gap-1">
                          <Clock className="h-3 w-3 shrink-0" />
                          {field.hasReading === false
                            ? t.overview.noReadingYet
                            : formatReadingTimestamp(field.latestReadingTimestamp) || field.lastUpdated}
                        </span>
                      </div>

                      {stale && (
                        <p className="text-[11px] font-bold text-amber-900 bg-amber-50 border border-amber-200 rounded-md px-2 py-1">
                          {t.fields.staleBanner}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2 mt-3 text-xs">
                    <div className="bg-slate-50 p-2.5 rounded-lg border border-slate-200/70">
                      <p className="text-[11px] text-slate-600 uppercase font-bold">{t.fields.growthStage}</p>
                      <p className="font-bold text-slate-900 truncate mt-0.5">
                        {localizeStage(field.growthStage || 'Vegetative')}
                      </p>
                    </div>
                    <div className="bg-slate-50 p-2.5 rounded-lg border border-slate-200/70">
                      <p className="text-[11px] text-slate-600 uppercase font-bold">{t.fields.areaSoil}</p>
                      <p className="font-bold text-slate-900 truncate mt-0.5">
                        {field.area} {field.areaUnit === 'Hectares' ? t.common.hectares : t.common.acres} •{' '}
                        {localizeSoil(field.soilType)}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="mt-4 pt-3 border-t border-slate-100 flex flex-wrap items-center gap-2">
                  {onSelectField && (
                    <button
                      type="button"
                      onClick={() => onSelectField(field.id)}
                      className={`min-h-[44px] px-3 py-2 rounded-xl text-xs font-bold border transition-colors ${
                        isSelected
                          ? 'bg-emerald-900 text-white border-emerald-900'
                          : 'bg-white text-slate-800 border-slate-300 hover:bg-slate-50'
                      }`}
                    >
                      {isSelected ? t.fields.selected : t.fields.focusField}
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => handleIrrigate(field)}
                    disabled={isCurrentlyIrrigating}
                    className={`min-h-[44px] flex-1 py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 transition-all shadow-xs ${
                      tier === 'critical'
                        ? 'bg-red-700 hover:bg-red-800 text-white'
                        : 'bg-emerald-800 hover:bg-emerald-900 text-white'
                    }`}
                  >
                    {isCurrentlyIrrigating ? (
                      <>
                        <RotateCw className="h-3.5 w-3.5 animate-spin" />
                        <span>{t.fields.startingValve}</span>
                      </>
                    ) : (
                      <>
                        <Play className="h-3.5 w-3.5 fill-current" />
                        <span>{tier === 'critical' ? t.fields.urgentIrrigate : t.fields.quickIrrigate}</span>
                      </>
                    )}
                  </button>

                  {onEditField && (
                    <button
                      type="button"
                      onClick={() => onEditField(field)}
                      aria-label={t.fields.editFieldThresholds}
                      className="min-h-[44px] min-w-[44px] p-2.5 rounded-xl text-slate-700 hover:text-emerald-900 hover:bg-emerald-50 border border-slate-300 transition-colors flex items-center justify-center"
                      title={t.fields.editFieldThresholds}
                    >
                      <Sliders className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
};
