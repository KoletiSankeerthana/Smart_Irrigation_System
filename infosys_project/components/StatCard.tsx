'use client';

import React from 'react';
import { LucideIcon } from 'lucide-react';

interface StatCardProps {
  title: string;
  value: string | number;
  unit?: string;
  description: string;
  icon: LucideIcon;
  badge?: string;
  badgeType?: 'success' | 'warning' | 'info' | 'critical';
  iconBgColor?: string;
}

export const StatCard: React.FC<StatCardProps> = ({
  title,
  value,
  unit,
  description,
  icon: Icon,
  badge,
  badgeType = 'success',
  iconBgColor = 'bg-emerald-800 text-white',
}) => {
  const getBadgeClasses = () => {
    switch (badgeType) {
      case 'critical':
        return 'bg-red-100 text-red-800 border-red-200 animate-pulse';
      case 'warning':
        return 'bg-amber-100 text-amber-800 border-amber-200';
      case 'info':
        return 'bg-blue-100 text-blue-800 border-blue-200';
      case 'success':
      default:
        return 'bg-emerald-100 text-emerald-800 border-emerald-200';
    }
  };

  return (
    <div className="bg-white rounded-2xl p-5 border border-emerald-900/10 shadow-soft hover:shadow-card transition-all relative overflow-hidden group">
      {/* Top Agricultural Accent Bar */}
      <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-emerald-700 via-emerald-500 to-green-400" />

      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-bold text-slate-500 uppercase tracking-wider">{title}</p>
          <div className="flex items-baseline gap-1.5 mt-1.5">
            <span className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">{value}</span>
            {unit && <span className="text-xs font-semibold text-slate-500">{unit}</span>}
          </div>
        </div>

        <div className={`h-11 w-11 rounded-xl ${iconBgColor} flex items-center justify-center shadow-md shrink-0 group-hover:scale-105 transition-transform`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>

      <div className="mt-3.5 pt-3 border-t border-slate-100 flex items-center justify-between text-xs gap-2">
        <span className="text-slate-600 truncate font-medium" title={description}>
          {description}
        </span>
        {badge && (
          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border shrink-0 ${getBadgeClasses()}`}>
            {badge}
          </span>
        )}
      </div>
    </div>
  );
};

export default StatCard;

