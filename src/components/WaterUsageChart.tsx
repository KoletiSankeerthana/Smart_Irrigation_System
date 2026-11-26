'use client';

import React, { useState, useEffect } from 'react';
import { 
  BarChart, 
  Bar, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer, 
  Legend 
} from 'recharts';
import { Droplet, Sparkles, TrendingDown, Award } from 'lucide-react';
import { WEEKLY_WATER_USAGE } from '@/lib/mockData';

export const WaterUsageChart: React.FC = () => {
  const [isMounted, setIsMounted] = useState(false);

  useEffect(() => {
    setIsMounted(true);
  }, []);

  const totalTraditional = WEEKLY_WATER_USAGE.reduce((acc, c) => acc + c.traditionalUsage, 0);
  const totalOptimized = WEEKLY_WATER_USAGE.reduce((acc, c) => acc + c.aiOptimizedUsage, 0);
  const totalSaved = WEEKLY_WATER_USAGE.reduce((acc, c) => acc + c.waterSaved, 0);
  const percentSaved = Math.round((totalSaved / totalTraditional) * 100);

  if (!isMounted) {
    return (
      <div className="bg-white rounded-2xl p-6 border border-emerald-900/10 shadow-soft h-80 flex items-center justify-center text-slate-400 text-sm">
        Loading Water Consumption Analytics...
      </div>
    );
  }

  return (
    <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <Droplet className="h-5 w-5 text-blue-700" />
              Water Usage & Conservation Analytics
            </h3>
            <span className="text-[11px] font-bold bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-full border border-emerald-200">
              {percentSaved}% Water Conserved
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Weekly volumetric comparison: AI Predictive Drip vs Conventional Flood Irrigation
          </p>
        </div>

        <span className="text-[11px] font-semibold text-slate-400 bg-slate-100 px-2.5 py-1 rounded-full self-start sm:self-center">
          Illustrative Sample Analytics
        </span>
      </div>

      {/* KPI Stats Pill Row */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 my-4">
        <div className="bg-slate-50 p-3.5 rounded-xl border border-slate-100">
          <span className="text-[10px] font-bold text-slate-400 uppercase">AI Water Applied</span>
          <div className="flex items-baseline gap-1 mt-0.5">
            <span className="text-xl sm:text-2xl font-black text-slate-900">{totalOptimized.toLocaleString()}</span>
            <span className="text-xs text-slate-500 font-semibold">Liters</span>
          </div>
          <p className="text-[10px] text-slate-400 mt-0.5">7-Day Actual Consumption</p>
        </div>

        <div className="bg-slate-50 p-3.5 rounded-xl border border-slate-100">
          <span className="text-[10px] font-bold text-slate-400 uppercase">Traditional Flood Baseline</span>
          <div className="flex items-baseline gap-1 mt-0.5">
            <span className="text-xl sm:text-2xl font-black text-slate-400 line-through">{totalTraditional.toLocaleString()}</span>
            <span className="text-xs text-slate-400">Liters</span>
          </div>
          <p className="text-[10px] text-slate-400 mt-0.5">Without Predictive Telemetry</p>
        </div>

        <div className="bg-emerald-50 p-3.5 rounded-xl border border-emerald-200">
          <span className="text-[10px] font-bold text-emerald-800 uppercase flex items-center gap-1">
            <Sparkles className="h-3 w-3" /> Net Water Conserved
          </span>
          <div className="flex items-baseline gap-1 mt-0.5">
            <span className="text-xl sm:text-2xl font-black text-emerald-900">+{totalSaved.toLocaleString()}</span>
            <span className="text-xs text-emerald-700 font-bold">Liters</span>
          </div>
          <p className="text-[10px] text-emerald-700 font-semibold mt-0.5">~{percentSaved}% Saved this week</p>
        </div>
      </div>

      {/* Recharts Bar Chart */}
      <div className="h-64 sm:h-72 w-full mt-2">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={WEEKLY_WATER_USAGE} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f2" />
            <XAxis dataKey="day" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} />
            <YAxis tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} />
            <Tooltip
              content={({ active, payload, label }) => {
                if (active && payload && payload.length) {
                  const saved = Number(payload[0].value) - Number(payload[1].value);
                  return (
                    <div className="bg-slate-900 text-white p-3 rounded-xl shadow-lg text-xs space-y-1">
                      <p className="font-bold text-emerald-300">{label}</p>
                      <p className="text-slate-300">
                        Traditional Flood: <span className="text-white font-bold">{payload[0].value} L</span>
                      </p>
                      <p className="text-emerald-400 font-semibold">
                        AI Precision Drip: <span className="text-white font-bold">{payload[1].value} L</span>
                      </p>
                      <p className="text-teal-300 text-[10px] pt-1 border-t border-slate-700">
                        Conserved: +{saved} Liters
                      </p>
                    </div>
                  );
                }
                return null;
              }}
            />
            <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} iconType="circle" />
            <Bar dataKey="traditionalUsage" name="Conventional Flood" fill="#94a3b8" radius={[4, 4, 0, 0]} />
            <Bar dataKey="aiOptimizedUsage" name="AI Precision Drip" fill="#1e4c34" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="flex items-center justify-between text-xs text-slate-500 pt-3 border-t border-slate-100 mt-2">
        <span className="flex items-center gap-1.5 text-emerald-800 font-semibold">
          <Award className="h-4 w-4" />
          Reduces water pump motor runtime by ~3.4 hours/day
        </span>
        <span className="text-[11px] font-semibold text-slate-400">
          Precision Drip Model
        </span>
      </div>
    </div>
  );
};

export default WaterUsageChart;

