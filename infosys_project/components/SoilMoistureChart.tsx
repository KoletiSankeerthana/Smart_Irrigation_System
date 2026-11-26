'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { 
  LineChart, 
  Line, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  ResponsiveContainer, 
  ReferenceLine, 
  Legend 
} from 'recharts';
import { Activity, Droplet, Radio, Wifi, Layers, Calendar, PlusCircle } from 'lucide-react';
import { SEVEN_DAY_MOISTURE_TRENDS } from '@/lib/mockData';
import { Field } from '@/types';

interface SoilMoistureChartProps {
  fields: Field[];
}

export const SoilMoistureChart: React.FC<SoilMoistureChartProps> = ({ fields }) => {
  const [isMounted, setIsMounted] = useState(false);
  const [selectedFieldKey, setSelectedFieldKey] = useState<'field1Rice' | 'field2Wheat' | 'field3Cotton'>('field2Wheat');

  useEffect(() => {
    setIsMounted(true);
  }, []);

  const selectedField = fields.find(f => {
    if (selectedFieldKey === 'field1Rice') return f.name.includes('Rice');
    if (selectedFieldKey === 'field2Wheat') return f.name.includes('Wheat');
    return f.name.includes('Cotton');
  }) || fields[0];

  const getConditionDetails = (moisture: number) => {
    if (moisture < 38) {
      return { label: 'Low Moisture', color: 'text-red-700 bg-red-100 border-red-200' };
    } else if (moisture > 75) {
      return { label: 'High Saturation', color: 'text-blue-700 bg-blue-100 border-blue-200' };
    }
    return { label: 'Optimal Condition', color: 'text-emerald-800 bg-emerald-100 border-emerald-200' };
  };

  const condition = getConditionDetails(selectedField?.currentMoisture || 28);

  if (!isMounted) {
    return (
      <div className="bg-white rounded-2xl p-6 border border-emerald-900/10 shadow-soft h-80 flex items-center justify-center text-slate-400 text-sm">
        Loading 7-Day Soil Moisture Chart...
      </div>
    );
  }

  return (
    <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Header with Field Selector & Sensor Status */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <Activity className="h-5 w-5 text-emerald-800" />
              Soil Moisture Monitoring (7-Day Trend)
            </h3>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Volumetric Water Content (% VWC) recorded across IoT capacitive depth nodes
          </p>
        </div>

        {/* Field Selector Dropdown & Enter Reading Link */}
        <div className="flex items-center gap-2">
          <select
            value={selectedFieldKey}
            onChange={(e) => setSelectedFieldKey(e.target.value as any)}
            className="text-xs font-semibold bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5 text-slate-800 focus:outline-hidden focus:border-emerald-600"
          >
            <option value="field2Wheat">Field 2 – Wheat (28% - Action Required)</option>
            <option value="field1Rice">Field 1 – Rice (72% - Optimal)</option>
            <option value="field3Cotton">Field 3 – Cotton (48% - Rain Postponed)</option>
          </select>

          <Link
            href="/sensor-data-input"
            className="hidden sm:inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 text-xs font-bold transition-colors whitespace-nowrap"
            title="Log new sensor telemetry"
          >
            <PlusCircle className="h-3.5 w-3.5 text-emerald-600" />
            <span>Log Reading</span>
          </Link>
        </div>
      </div>

      {/* Moisture & Sensor Status Quick Bar */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 my-4">
        <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
          <p className="text-[10px] font-bold text-slate-400 uppercase">Current Moisture</p>
          <div className="flex items-baseline gap-1 mt-0.5">
            <span className="text-xl sm:text-2xl font-black text-slate-900">{selectedField.currentMoisture}%</span>
            <span className="text-[10px] text-slate-500 font-semibold">VWC</span>
          </div>
        </div>

        <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
          <p className="text-[10px] font-bold text-slate-400 uppercase">Moisture Status</p>
          <span className={`inline-block text-xs font-bold px-2 py-0.5 rounded-full border mt-1 ${condition.color}`}>
            {condition.label}
          </span>
        </div>

        <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
          <p className="text-[10px] font-bold text-slate-400 uppercase">IoT Sensor Node</p>
          <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-800 mt-1">
            <Wifi className="h-3.5 w-3.5 text-emerald-600" />
            {selectedField.sensorStatus === 'online' ? 'Connected' : 'Disconnected'}
          </span>
          <span className="text-[10px] text-slate-400 block font-mono">{selectedField.sensorId}</span>
        </div>

        <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
          <p className="text-[10px] font-bold text-slate-400 uppercase">Optimal Crop Range</p>
          <p className="text-xs font-bold text-slate-800 mt-1">
            {selectedField.moistureThresholdMin}% – {selectedField.moistureThresholdMax}%
          </p>
          <span className="text-[10px] text-slate-400 block">{selectedField.cropName.split(' ')[0]} Specific</span>
        </div>
      </div>

      {/* Recharts Line Chart */}
      <div className="h-64 sm:h-72 w-full mt-2">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={SEVEN_DAY_MOISTURE_TRENDS} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f2" />
            <XAxis dataKey="day" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} />
            <YAxis domain={[15, 90]} tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} unit="%" />
            <Tooltip
              content={({ active, payload, label }) => {
                if (active && payload && payload.length) {
                  const dataPoint = payload[0].payload as any;
                  return (
                    <div className="bg-slate-900 text-white p-3 rounded-xl shadow-lg text-xs space-y-1">
                      <p className="font-bold text-emerald-300">{label} ({dataPoint.date})</p>
                      <p className="text-slate-100">
                        {selectedField.name}: <span className="font-bold text-emerald-400">{payload[0].value}% VWC</span>
                      </p>
                      <p className="text-[10px] text-slate-400 pt-1 border-t border-slate-700">
                        Target Crop Moisture: {selectedField.moistureThresholdMin}% – {selectedField.moistureThresholdMax}%
                      </p>
                    </div>
                  );
                }
                return null;
              }}
            />
            {/* Target optimal threshold line */}
            <ReferenceLine y={40} stroke="#f59e0b" strokeDasharray="3 3" label={{ value: 'Min Threshold', fill: '#d97706', fontSize: 10, position: 'insideBottomLeft' }} />
            <ReferenceLine y={70} stroke="#10b981" strokeDasharray="3 3" label={{ value: 'Optimal Ceiling', fill: '#059669', fontSize: 10, position: 'insideTopLeft' }} />
            
            <Line
              type="monotone"
              dataKey={selectedFieldKey}
              name={selectedField.name}
              stroke="#1e4c34"
              strokeWidth={3}
              dot={{ r: 4, fill: '#1e4c34', strokeWidth: 2, stroke: '#fff' }}
              activeDot={{ r: 6, fill: '#22c55e' }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="flex flex-wrap items-center justify-between text-xs text-slate-500 pt-3 border-t border-slate-100 mt-2 gap-2">
        <span className="flex items-center gap-1.5 text-slate-600">
          <Calendar className="h-3.5 w-3.5 text-emerald-700" />
          7-Day Historical Sensor Telemetry (Daily Average % VWC)
        </span>
        <span className="text-[11px] font-semibold text-slate-400 bg-slate-100 px-2.5 py-0.5 rounded-full">
          Demonstration Telemetry Data
        </span>
      </div>
    </div>
  );
};

export default SoilMoistureChart;

