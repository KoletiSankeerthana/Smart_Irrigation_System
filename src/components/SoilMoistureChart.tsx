'use client';

import React, { useState, useEffect, useMemo } from 'react';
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
import { Activity, Droplet, Radio, Wifi, Layers, Calendar, PlusCircle, Database, RefreshCw } from 'lucide-react';
import { SEVEN_DAY_MOISTURE_TRENDS } from '@/lib/mockData';
import { fieldDataService } from '@/lib/fieldDataService';
import { Field } from '@/types';

interface SoilMoistureChartProps {
  fields: Field[];
}

export const SoilMoistureChart: React.FC<SoilMoistureChartProps> = ({ fields }) => {
  const [isMounted, setIsMounted] = useState(false);
  const [selectedFieldId, setSelectedFieldId] = useState<string>(fields[0]?.id || 'fld-02');
  const [dbReadings, setDbReadings] = useState<any[]>([]);
  const [loadingReadings, setLoadingReadings] = useState(false);

  useEffect(() => {
    setIsMounted(true);
  }, []);

  useEffect(() => {
    if (fields.length > 0 && !fields.some(f => f.id === selectedFieldId)) {
      setSelectedFieldId(fields[0].id);
    }
  }, [fields, selectedFieldId]);

  // Load historical readings from backend whenever selectedFieldId changes
  const loadHistoricalReadings = async (fieldId: string) => {
    setLoadingReadings(true);
    try {
      const readings = await fieldDataService.fetchHistoricalSensorReadings(fieldId);
      if (readings && readings.length > 0) {
        setDbReadings(readings);
      } else {
        setDbReadings([]);
      }
    } catch {
      setDbReadings([]);
    } finally {
      setLoadingReadings(false);
    }
  };

  useEffect(() => {
    if (selectedFieldId) {
      loadHistoricalReadings(selectedFieldId);
    }
  }, [selectedFieldId]);

  const selectedField = fields.find(f => f.id === selectedFieldId) || fields[0] || {
    id: 'fld-02',
    name: 'Field 2 – Wheat',
    currentMoisture: 28,
    moistureThresholdMin: 35,
    moistureThresholdMax: 70,
    sensorStatus: 'online',
    sensorId: 'SENS-WHEAT-02',
    cropName: 'Wheat',
  };

  const getConditionDetails = (moisture: number) => {
    if (moisture < (selectedField?.moistureThresholdMin || 35)) {
      return { label: 'Low Moisture (Irrigate)', color: 'text-red-700 bg-red-100 border-red-200' };
    } else if (moisture > (selectedField?.moistureThresholdMax || 75)) {
      return { label: 'High Saturation', color: 'text-blue-700 bg-blue-100 border-blue-200' };
    }
    return { label: 'Optimal Hydration', color: 'text-emerald-800 bg-emerald-100 border-emerald-200' };
  };

  const currentMoisture = selectedField?.currentMoisture ?? 45;
  const condition = getConditionDetails(currentMoisture);

  // Build chart points from PostgreSQL readings if available, otherwise fallback
  const chartData = useMemo(() => {
    if (dbReadings.length > 0) {
      // Sort chronological ascending
      const sorted = [...dbReadings].sort((a, b) => 
        new Date(a.reading_timestamp).getTime() - new Date(b.reading_timestamp).getTime()
      );
      // Take last 14 chronological points or daily summaries
      return sorted.slice(-14).map((r, idx) => {
        const d = new Date(r.reading_timestamp);
        const dayStr = d.toLocaleDateString('en-US', { weekday: 'short' });
        const dateStr = d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
        return {
          day: `${dayStr} ${d.getDate()}`,
          date: dateStr,
          moisture: Number(r.soil_moisture.toFixed(1)),
          temperature: r.soil_temperature ? Number(r.soil_temperature.toFixed(1)) : null,
          time: d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        };
      });
    }

    // Fallback to sample trend
    const key = selectedField.name.toLowerCase().includes('rice') 
      ? 'field1Rice' 
      : selectedField.name.toLowerCase().includes('cotton') 
        ? 'field3Cotton' 
        : 'field2Wheat';

    return SEVEN_DAY_MOISTURE_TRENDS.map(item => ({
      day: item.day,
      date: item.date,
      moisture: item[key as keyof typeof item] as number,
      time: '12:00 PM',
    }));
  }, [dbReadings, selectedField]);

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
            value={selectedFieldId}
            onChange={(e) => setSelectedFieldId(e.target.value)}
            className="text-xs font-semibold bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5 text-slate-800 focus:outline-hidden focus:border-emerald-600"
          >
            {fields.map(f => (
              <option key={f.id} value={f.id}>
                {f.name} ({f.currentMoisture}% VWC)
              </option>
            ))}
          </select>

          <button
            onClick={() => loadHistoricalReadings(selectedFieldId)}
            disabled={loadingReadings}
            className="p-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-600 transition-colors"
            title="Reload from PostgreSQL"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loadingReadings ? 'animate-spin text-emerald-700' : ''}`} />
          </button>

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
          <LineChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f2" />
            <XAxis dataKey="day" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} />
            <YAxis domain={[15, 90]} tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} unit="%" />
            <Tooltip
              content={({ active, payload, label }) => {
                if (active && payload && payload.length) {
                  const dataPoint = payload[0].payload as any;
                  return (
                    <div className="bg-slate-900 text-white p-3 rounded-xl shadow-lg text-xs space-y-1">
                      <p className="font-bold text-emerald-300">{label} ({dataPoint.date || dataPoint.time})</p>
                      <p className="text-slate-100">
                        {selectedField.name}: <span className="font-bold text-emerald-400">{payload[0].value}% VWC</span>
                      </p>
                      {dataPoint.temperature && (
                        <p className="text-slate-300 text-[11px]">
                          Soil Temp: {dataPoint.temperature}°C
                        </p>
                      )}
                      <p className="text-[10px] text-slate-400 pt-1 border-t border-slate-700">
                        Target Crop Range: {selectedField.moistureThresholdMin}% – {selectedField.moistureThresholdMax}%
                      </p>
                    </div>
                  );
                }
                return null;
              }}
            />
            {/* Target optimal threshold line */}
            <ReferenceLine y={selectedField.moistureThresholdMin || 35} stroke="#f59e0b" strokeDasharray="3 3" label={{ value: 'Min Threshold', fill: '#d97706', fontSize: 10, position: 'insideBottomLeft' }} />
            <ReferenceLine y={selectedField.moistureThresholdMax || 75} stroke="#10b981" strokeDasharray="3 3" label={{ value: 'Optimal Ceiling', fill: '#059669', fontSize: 10, position: 'insideTopLeft' }} />
            
            <Line
              type="monotone"
              dataKey="moisture"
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
        <span className="flex items-center gap-1.5 text-slate-600 font-medium">
          <Calendar className="h-3.5 w-3.5 text-emerald-700" />
          {dbReadings.length > 0
            ? `PostgreSQL Telemetry History (${dbReadings.length} Chronological Readings)`
            : '7-Day Historical Sensor Telemetry (Daily Average % VWC)'}
        </span>
        <span className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${
          dbReadings.length > 0 
            ? 'bg-emerald-50 text-emerald-800 border-emerald-200' 
            : 'bg-slate-100 text-slate-600 border-slate-200'
        }`}>
          {dbReadings.length > 0 ? 'Live PostgreSQL History (krishijal_db)' : 'Demonstration Telemetry Active'}
        </span>
      </div>
    </div>
  );
};

export default SoilMoistureChart;

