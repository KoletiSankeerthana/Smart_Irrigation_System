'use client';

import React from 'react';
import { 
  Sprout, 
  Radio, 
  AlertCircle, 
  Droplet, 
  ArrowUpRight, 
  TrendingDown, 
  Activity,
  Layers
} from 'lucide-react';
import { Field } from '@/types';

interface OverviewCardsProps {
  fields: Field[];
}

export const OverviewCards: React.FC<OverviewCardsProps> = ({ fields }) => {
  const totalFields = fields.length;
  const activeSensors = fields.filter(f => f.sensorStatus === 'online').length;
  const totalSensors = fields.filter(f => !!f.sensorId).length;
  const fieldsNeedingWater = fields.filter(f => f.moistureStatus === 'low').length;
  
  // Calculate total water used today across fields
  const waterUsageToday = fields.reduce((acc, f) => acc + (f.waterQuantityTodayLiters || 0), 0);
  const waterSavedThisWeek = 9950; // Liters estimated from AI scheduling model

  const cards = [
    {
      title: 'Total Registered Fields',
      value: `${totalFields}`,
      unit: 'Active Plots',
      subtext: `${fields.map(f => f.cropName.split(' ')[0]).slice(0, 3).join(', ')}...`,
      icon: Sprout,
      badge: 'All Monitored',
      badgeColor: 'bg-emerald-100 text-emerald-800 border-emerald-200',
      iconBg: 'bg-emerald-700 text-white',
      trend: '+1 Plot added this season',
      trendType: 'positive',
    },
    {
      title: 'Active IoT Sensors',
      value: `${activeSensors} / ${totalSensors}`,
      unit: 'Nodes Online',
      subtext: `${totalSensors - activeSensors > 0 ? `${totalSensors - activeSensors} weak signal node` : 'All nodes reporting healthy'}`,
      icon: Radio,
      badge: `${Math.round((activeSensors / (totalSensors || 1)) * 100)}% Health`,
      badgeColor: 'bg-blue-100 text-blue-800 border-blue-200',
      iconBg: 'bg-teal-700 text-white',
      trend: 'Telemetry live every 15m',
      trendType: 'neutral',
    },
    {
      title: 'Irrigation Needed',
      value: `${fieldsNeedingWater}`,
      unit: 'Fields Critical',
      subtext: fieldsNeedingWater > 0 ? 'Soil moisture below crop threshold' : 'All plots at optimal moisture',
      icon: AlertCircle,
      badge: fieldsNeedingWater > 0 ? 'Urgent Attention' : 'Optimal',
      badgeColor: fieldsNeedingWater > 0 ? 'bg-red-100 text-red-800 border-red-200 animate-pulse' : 'bg-emerald-100 text-emerald-800 border-emerald-200',
      iconBg: fieldsNeedingWater > 0 ? 'bg-amber-600 text-white' : 'bg-emerald-600 text-white',
      trend: fieldsNeedingWater > 0 ? 'AI schedules recommended below' : 'No moisture deficit',
      trendType: fieldsNeedingWater > 0 ? 'warning' : 'positive',
    },
    {
      title: 'Water Consumption Today',
      value: `${(waterUsageToday / 1000).toFixed(1)}k`,
      unit: 'Liters Applied',
      subtext: `~${waterSavedThisWeek.toLocaleString()} L saved this week with AI`,
      icon: Droplet,
      badge: '34% Saved vs Flood',
      badgeColor: 'bg-emerald-100 text-emerald-800 border-emerald-200',
      iconBg: 'bg-blue-700 text-white',
      trend: 'Precision Drip Optimization',
      trendType: 'positive',
    },
  ];

  return (
    <section>
      <div className="flex items-center justify-between mb-3.5">
        <div>
          <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
            <Activity className="h-5 w-5 text-emerald-800" />
            Farm Operational Overview
          </h2>
          <p className="text-xs text-slate-500">Live summary of farm telemetry and automated water management</p>
        </div>
        <span className="text-[11px] font-semibold text-slate-500 bg-slate-100 border border-slate-200 px-2.5 py-1 rounded-full">
          Illustrative Demo Data
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((card, idx) => {
          const Icon = card.icon;
          return (
            <div
              key={idx}
              className="bg-white rounded-2xl p-4 sm:p-5 border border-emerald-900/10 shadow-soft hover:shadow-card transition-all relative overflow-hidden group agri-card"
            >
              {/* Subtle accent bar on top */}
              <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-emerald-600 via-teal-500 to-green-400" />

              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold text-slate-500 tracking-wide uppercase">{card.title}</p>
                  <div className="flex items-baseline gap-2 mt-1">
                    <span className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">{card.value}</span>
                    <span className="text-xs font-medium text-slate-500">{card.unit}</span>
                  </div>
                </div>

                <div className={`h-11 w-11 rounded-xl ${card.iconBg} flex items-center justify-center shadow-md shrink-0 group-hover:scale-105 transition-transform`}>
                  <Icon className="h-5 w-5" />
                </div>
              </div>

              <div className="mt-3 pt-3 border-t border-slate-100 flex items-center justify-between text-xs">
                <span className="text-slate-600 truncate max-w-[150px] sm:max-w-[170px]" title={card.subtext}>
                  {card.subtext}
                </span>
                <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${card.badgeColor}`}>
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

