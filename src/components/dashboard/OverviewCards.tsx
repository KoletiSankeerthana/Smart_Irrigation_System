'use client';

import React from 'react';
import {
  Sprout,
  Radio,
  AlertCircle,
  Droplet,
  Activity,
} from 'lucide-react';
import { AlertNotification, Field, IrrigationSchedule } from '@/types';
import { getFieldMoistureTier, summarizeSensorStatuses } from '@/lib/moistureStatus';
import { useTranslation } from '@/lib/languageContext';

interface OverviewCardsProps {
  fields: Field[];
  schedules?: IrrigationSchedule[];
  alerts?: AlertNotification[];
}

export const OverviewCards: React.FC<OverviewCardsProps> = ({
  fields,
  schedules = [],
  alerts = [],
}) => {
  const { t, localizeCrop } = useTranslation();

  const totalFields = fields.length;
  const sensorSummary = summarizeSensorStatuses(fields);
  const totalSensors = sensorSummary.total;
  const onlineSensors = sensorSummary.online;
  const staleSensors = sensorSummary.stale;
  const offlineSensors = sensorSummary.offline;
  const nonOnlineSensors = staleSensors + offlineSensors;

  const statusParts: string[] = [
    `${onlineSensors} ${t.overview.onlineLabel}`,
    ...(staleSensors > 0 ? [`${staleSensors} ${t.overview.staleLabel}`] : []),
    ...(offlineSensors > 0 ? [`${offlineSensors} ${t.overview.offlineLabel}`] : []),
  ];
  const nonOnlineParts: string[] = [
    ...(staleSensors > 0 ? [`${staleSensors} ${t.overview.staleLabel}`] : []),
    ...(offlineSensors > 0 ? [`${offlineSensors} ${t.overview.offlineLabel}`] : []),
  ];

  const criticalFields = fields.filter((f) => getFieldMoistureTier(f) === 'critical').length;
  const warningFields = fields.filter((f) => getFieldMoistureTier(f) === 'warning').length;

  const scheduledRequired = schedules.filter((s) => s.irrigationRequired);
  const scheduledVolumeToday = scheduledRequired.reduce(
    (acc, s) => acc + (s.recommendedWaterLiters || 0),
    0
  );
  const waterConservedToday = schedules.reduce(
    (acc, s) => acc + (s.waterConservedLiters || 0),
    0
  );

  const criticalAlertsCount = alerts.filter((a) => a.severity === 'critical').length;

  const cards = [
    {
      title: t.overview.cardRegisteredFields,
      value: `${totalFields}`,
      unit: totalFields === 1 ? t.overview.plotSingular : t.overview.plotPlural,
      subtext:
        totalFields > 0
          ? fields
              .map((f) => localizeCrop(f.cropType || f.cropName))
              .slice(0, 3)
              .join(', ')
          : t.overview.noPlotsYet,
      icon: Sprout,
      badge: totalFields > 0 ? t.overview.activeAccountBadge : t.overview.emptyBadge,
      badgeColor: 'bg-emerald-100 text-emerald-900 border-emerald-200',
      iconBg: 'bg-emerald-800 text-white',
    },
    {
      title: t.overview.cardIoTSensorsOnline,
      value: `${onlineSensors} / ${totalSensors}`,
      unit: t.overview.sensorsUnit,
      subtext:
        totalSensors === 0
          ? t.overview.noSensorsAssigned
          : nonOnlineSensors > 0
          ? statusParts.join(' • ')
          : t.overview.allProbesOnline,
      icon: Radio,
      badge:
        totalSensors === 0
          ? t.overview.unassignedBadge
          : nonOnlineSensors > 0
          ? nonOnlineParts.join(' • ')
          : `${Math.round((onlineSensors / totalSensors) * 100)}${t.overview.onlinePctSuffix}`,
      badgeColor:
        offlineSensors > 0
          ? 'bg-rose-100 text-rose-900 border-rose-200'
          : staleSensors > 0
          ? 'bg-amber-100 text-amber-900 border-amber-200'
          : 'bg-blue-100 text-blue-900 border-blue-200',
      iconBg: 'bg-teal-800 text-white',
    },
    {
      title: t.overview.cardThresholdStatus,
      value: `${criticalFields}`,
      unit: criticalFields === 1 ? t.overview.criticalFieldSingular : t.overview.criticalFieldPlural,
      subtext:
        criticalFields > 0 || warningFields > 0
          ? `${criticalFields} ${t.overview.criticalTag}, ${warningFields} ${t.overview.warningZoneBadge}`
          : totalFields > 0
          ? `${criticalAlertsCount} ${t.overview.activeCriticalAlerts}`
          : t.overview.addFieldTrackStatus,
      icon: AlertCircle,
      badge:
        criticalFields > 0
          ? t.overview.actionNeededBadge
          : warningFields > 0
          ? t.overview.warningZoneBadge
          : t.overview.healthyBadge,
      badgeColor:
        criticalFields > 0
          ? 'bg-red-100 text-red-900 border-red-200'
          : warningFields > 0
          ? 'bg-amber-100 text-amber-900 border-amber-200'
          : 'bg-emerald-100 text-emerald-900 border-emerald-200',
      iconBg:
        criticalFields > 0
          ? 'bg-red-700 text-white'
          : warningFields > 0
          ? 'bg-amber-700 text-white'
          : 'bg-emerald-700 text-white',
    },
    {
      title: t.overview.cardScheduledVolume,
      value:
        scheduledVolumeToday >= 1000
          ? `${(scheduledVolumeToday / 1000).toFixed(1)}k`
          : `${scheduledVolumeToday}`,
      unit: t.common.liters,
      subtext:
        schedules.length === 0
          ? t.overview.runOptimizerBelow
          : `${scheduledRequired.length} ${t.overview.scheduledBadge}${
              waterConservedToday > 0
                ? ` • ${waterConservedToday.toLocaleString()} ${t.overview.savedWithAiSuffix}`
                : ''
            }`,
      icon: Droplet,
      badge:
        scheduledRequired.length > 0
          ? `${scheduledRequired.length} ${t.overview.scheduledBadge}`
          : t.overview.noCycleBadge,
      badgeColor: 'bg-emerald-100 text-emerald-900 border-emerald-200',
      iconBg: 'bg-blue-800 text-white',
    },
  ];

  return (
    <section aria-label={t.overview.summaryTitle}>
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3.5">
        <div>
          <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
            <Activity className="h-5 w-5 text-emerald-800" />
            {t.overview.summaryTitle}
          </h2>
          <p className="text-xs text-slate-600">{t.overview.summarySubtitle}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((card, idx) => {
          const Icon = card.icon;
          return (
            <div
              key={idx}
              className="bg-white rounded-2xl p-4 sm:p-5 border border-emerald-900/10 shadow-soft relative overflow-hidden"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs font-bold text-slate-600 tracking-wide uppercase">
                    {card.title}
                  </p>
                  <div className="flex items-baseline gap-2 mt-1">
                    <span className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
                      {card.value}
                    </span>
                    <span className="text-xs font-semibold text-slate-600">{card.unit}</span>
                  </div>
                </div>

                <div
                  className={`h-11 w-11 rounded-xl ${card.iconBg} flex items-center justify-center shadow-sm shrink-0`}
                >
                  <Icon className="h-5 w-5" />
                </div>
              </div>

              <div className="mt-3 pt-3 border-t border-slate-100 flex items-center justify-between gap-2 text-xs">
                <span className="text-slate-700 truncate" title={card.subtext}>
                  {card.subtext}
                </span>
                <span
                  className={`text-[11px] font-bold px-2 py-0.5 rounded-full border shrink-0 ${card.badgeColor}`}
                >
                  {card.badge}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
};
