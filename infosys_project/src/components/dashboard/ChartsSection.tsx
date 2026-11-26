'use client';

import React, { useState, useEffect } from 'react';
import { 
  AreaChart, 
  Area, 
  BarChart, 
  Bar, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer, 
  Legend, 
  ReferenceLine 
} from 'recharts';
import { 
  TrendingUp, 
  Droplet, 
  History, 
  Sparkles, 
  Info,
  Calendar
} from 'lucide-react';
import { 
  MOISTURE_TRENDS_24H, 
  WEEKLY_WATER_USAGE, 
  HISTORICAL_ACTIVITIES 
} from '@/lib/mockData';

export const ChartsSection: React.FC = () => {
  const [isMounted, setIsMounted] = useState(false);
  const [selectedFieldPlot, setSelectedFieldPlot] = useState('North Field - Plot A');

  useEffect(() => {
    setIsMounted(true);
  }, []);

  const totalSavedWeek = WEEKLY_WATER_USAGE.reduce((acc, curr) => acc + curr.waterSaved, 0);

  if (!isMounted) {
    return (
      <div className="bg-white rounded-2xl p-6 border border-emerald-900/10 shadow-soft animate-pulse h-96 flex items-center justify-center text-slate-400 text-sm">
        Loading agricultural analytics and sensor charts...
      </div>
    );
  }

  return (
    <section className="space-y-6">
      {/* Top Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Chart 1: Soil Moisture 24h Trend */}
        <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-slate-100">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm sm:text-base font-bold text-slate-900 flex items-center gap-2">
                  <TrendingUp className="h-4 w-4 text-emerald-800" />
                  24-Hour Soil Moisture Trend (% VWC)
                </h3>
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                Volumetric water content telemetry vs optimal crop threshold band
              </p>
            </div>

            <select
              value={selectedFieldPlot}
              onChange={(e) => setSelectedFieldPlot(e.target.value)}
              className="text-xs font-semibold bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1 text-slate-700 focus:outline-hidden focus:border-emerald-500"
            >
              <option value="North Field - Plot A">North Field - Plot A (Wheat)</option>
              <option value="West Terrace Plot">West Terrace Plot (Cotton)</option>
              <option value="South Polyhouse Zone 1">Polyhouse Zone 1 (Tomato)</option>
            </select>
          </div>

          <div className="h-64 sm:h-72 w-full mt-4">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={MOISTURE_TRENDS_24H} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="moistureGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#1e4c34" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#1e4c34" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f2" />
                <XAxis dataKey="time" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} />
                <YAxis domain={[10, 90]} tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} unit="%" />
                <Tooltip
                  content={({ active, payload, label }) => {
                    if (active && payload && payload.length) {
                      return (
                        <div className="bg-slate-900 text-white p-3 rounded-xl shadow-lg text-xs">
                          <p className="font-bold text-emerald-300">{label} Hrs</p>
                          <p className="text-slate-200 mt-1">
                            Moisture: <span className="font-bold text-white">{payload[0].value}%</span>
                          </p>
                          <p className="text-[10px] text-slate-400 mt-0.5">
                            Optimal Band: 40% - 70%
                          </p>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                {/* Reference optimal line */}
                <ReferenceLine y={40} stroke="#f59e0b" strokeDasharray="3 3" label={{ value: 'Min 40%', fill: '#d97706', fontSize: 10, position: 'insideBottomLeft' }} />
                <ReferenceLine y={70} stroke="#10b981" strokeDasharray="3 3" label={{ value: 'Target 70%', fill: '#059669', fontSize: 10, position: 'insideTopLeft' }} />
                <Area
                  type="monotone"
                  dataKey="moisture"
                  name="Soil Moisture"
                  stroke="#1e4c34"
                  strokeWidth={2.5}
                  fillOpacity={1}
                  fill="url(#moistureGradient)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>

          <div className="flex items-center justify-between text-xs text-slate-500 pt-3 border-t border-slate-100 mt-2">
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-800" />
              Sensor Telemetry Node-01
            </span>
            <span className="text-[11px] font-semibold text-slate-400">
              Sample 24h Data
            </span>
          </div>
        </div>

        {/* Chart 2: Weekly Water Consumption (AI vs Traditional) */}
        <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-slate-100">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm sm:text-base font-bold text-slate-900 flex items-center gap-2">
                  <Droplet className="h-4 w-4 text-blue-700" />
                  Weekly Water Conservation Comparison
                </h3>
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                AI Precision Irrigation vs Conventional Flood Irrigation (Liters)
              </p>
            </div>

            <span className="text-xs font-bold text-emerald-800 bg-emerald-100 px-2.5 py-1 rounded-full self-start sm:self-center">
              ~{totalSavedWeek.toLocaleString()} L Saved (32%)
            </span>
          </div>

          <div className="h-64 sm:h-72 w-full mt-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={WEEKLY_WATER_USAGE} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f2" />
                <XAxis dataKey="day" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} />
                <Tooltip
                  content={({ active, payload, label }) => {
                    if (active && payload && payload.length) {
                      return (
                        <div className="bg-slate-900 text-white p-3 rounded-xl shadow-lg text-xs space-y-1">
                          <p className="font-bold text-emerald-300">{label}</p>
                          <p className="text-slate-300">
                            Traditional Flood: <span className="text-slate-100 font-bold">{payload[0].value} L</span>
                          </p>
                          <p className="text-emerald-400 font-semibold">
                            AI Precision: {payload[1].value} L
                          </p>
                          <p className="text-teal-300 text-[11px] pt-1 border-t border-slate-700">
                            Net Water Conserved: +{(Number(payload[0].value) - Number(payload[1].value))} Liters
                          </p>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <Legend
                  wrapperStyle={{ fontSize: '11px', paddingTop: '10px' }}
                  iconType="circle"
                />
                <Bar dataKey="traditionalUsage" name="Conventional Flood" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="aiOptimizedUsage" name="AI Precision Drip" fill="#1e4c34" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="flex items-center justify-between text-xs text-slate-500 pt-3 border-t border-slate-100 mt-2">
            <span className="flex items-center gap-1.5 text-emerald-800 font-semibold">
              <Sparkles className="h-3.5 w-3.5" />
              Reduces electricity pump runtime by 3.2 hrs/day
            </span>
            <span className="text-[11px] text-slate-400">
              Sample Irrigation Logs
            </span>
          </div>
        </div>
      </div>

      {/* Historical Irrigation Activity Table */}
      <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
        <div className="flex items-center justify-between pb-4 border-b border-slate-100">
          <div>
            <h3 className="text-sm sm:text-base font-bold text-slate-900 flex items-center gap-2">
              <History className="h-4 w-4 text-emerald-800" />
              Historical Irrigation Activities & Efficiency Scores
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Audit log of past watering cycles, duration, and water application efficiency
            </p>
          </div>
          <span className="text-[11px] text-slate-500 bg-slate-100 px-2 py-0.5 rounded-md font-mono">
            Audit Trail
          </span>
        </div>

        <div className="overflow-x-auto mt-4">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 font-semibold uppercase text-[10px] tracking-wider bg-slate-50/60">
                <th className="py-2.5 px-3">Date & Time</th>
                <th className="py-2.5 px-3">Field / Plot</th>
                <th className="py-2.5 px-3">Crop</th>
                <th className="py-2.5 px-3">Method</th>
                <th className="py-2.5 px-3">Duration</th>
                <th className="py-2.5 px-3">Water Applied</th>
                <th className="py-2.5 px-3 text-right">Efficiency Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-medium text-slate-700">
              {HISTORICAL_ACTIVITIES.map((act) => (
                <tr key={act.id} className="hover:bg-slate-50 transition-colors">
                  <td className="py-3 px-3 font-mono text-[11px] text-slate-600">{act.date}</td>
                  <td className="py-3 px-3 font-bold text-slate-900">{act.fieldName}</td>
                  <td className="py-3 px-3">{act.cropName}</td>
                  <td className="py-3 px-3">
                    <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[10px] font-semibold">
                      {act.method}
                    </span>
                  </td>
                  <td className="py-3 px-3">{act.durationMinutes} mins</td>
                  <td className="py-3 px-3 font-semibold text-slate-900">{act.waterAppliedLiters.toLocaleString()} L</td>
                  <td className="py-3 px-3 text-right">
                    <span className="inline-flex items-center px-2 py-0.5 rounded-full font-bold text-[11px] bg-emerald-100 text-emerald-800">
                      {act.efficiencyScore}%
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
};

