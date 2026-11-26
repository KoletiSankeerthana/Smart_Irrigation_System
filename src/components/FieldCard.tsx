'use client';

import React from 'react';
import { 
  Sprout, 
  Wifi, 
  WifiOff, 
  Droplet, 
  MapPin, 
  Layers, 
  Edit3, 
  Trash2, 
  Play, 
  Clock,
  CheckCircle2,
  AlertTriangle
} from 'lucide-react';
import { Field } from '@/types';

interface FieldCardProps {
  field: Field;
  onEdit?: (field: Field) => void;
  onDelete?: (field: Field) => void;
  onQuickIrrigate?: (fieldId: string) => void;
  isIrrigating?: boolean;
}

export const FieldCard: React.FC<FieldCardProps> = ({
  field,
  onEdit,
  onDelete,
  onQuickIrrigate,
  isIrrigating = false,
}) => {
  const getMoistureCondition = (moisture: number, min: number, max: number) => {
    if (moisture < min) {
      return {
        label: 'Low Moisture',
        badgeColor: 'bg-red-100 text-red-800 border-red-200',
        textColor: 'text-red-700',
        barColor: 'bg-red-500',
        dot: 'bg-red-500 animate-pulse',
      };
    } else if (moisture > max) {
      return {
        label: 'High / Saturated',
        badgeColor: 'bg-blue-100 text-blue-800 border-blue-200',
        textColor: 'text-blue-700',
        barColor: 'bg-blue-600',
        dot: 'bg-blue-500',
      };
    } else {
      return {
        label: 'Optimal Level',
        badgeColor: 'bg-emerald-100 text-emerald-800 border-emerald-200',
        textColor: 'text-emerald-800',
        barColor: 'bg-emerald-600',
        dot: 'bg-emerald-500',
      };
    }
  };

  const condition = getMoistureCondition(
    field.currentMoisture,
    field.moistureThresholdMin,
    field.moistureThresholdMax
  );

  return (
    <div
      className={`bg-white rounded-2xl border p-5 shadow-soft hover:shadow-card transition-all flex flex-col justify-between group ${
        field.currentMoisture < field.moistureThresholdMin
          ? 'border-red-200 bg-gradient-to-b from-red-50/20 to-white'
          : 'border-slate-200/80 hover:border-emerald-300'
      }`}
    >
      <div>
        {/* Card Header */}
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <span className="text-[11px] font-bold text-emerald-900 bg-emerald-100/80 border border-emerald-200 px-2 py-0.5 rounded-md inline-block">
              {field.cropName}
            </span>
            <h3 className="text-base font-bold text-slate-900 mt-1.5 truncate group-hover:text-emerald-800 transition-colors">
              {field.name}
            </h3>
            <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
              <MapPin className="h-3 w-3 text-slate-400 shrink-0" />
              <span className="truncate">{field.location}</span>
            </p>
          </div>

          <div className="flex flex-col items-end gap-1 shrink-0">
            <span
              className={`text-[10px] font-bold px-2 py-0.5 rounded-md border flex items-center gap-1 ${
                field.sensorStatus === 'online'
                  ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                  : 'bg-amber-50 text-amber-800 border-amber-200'
              }`}
            >
              {field.sensorStatus === 'online' ? (
                <Wifi className="h-3 w-3 text-emerald-600" />
              ) : (
                <WifiOff className="h-3 w-3 text-amber-600" />
              )}
              <span>{field.sensorStatus === 'online' ? 'Connected' : 'Disconnected'}</span>
            </span>
            <span className="text-[10px] font-mono text-slate-400">{field.sensorId}</span>
          </div>
        </div>

        {/* Moisture Level Gauge */}
        <div className="mt-4 p-3.5 rounded-xl bg-slate-50 border border-slate-100">
          <div className="flex items-baseline justify-between">
            <span className="text-xs font-semibold text-slate-600 flex items-center gap-1.5">
              <Droplet className={`h-4 w-4 ${condition.textColor}`} />
              Soil Moisture
            </span>
            <div className="flex items-baseline gap-1">
              <span className={`text-2xl font-black ${condition.textColor}`}>
                {field.currentMoisture}%
              </span>
              <span className="text-[10px] text-slate-400">VWC</span>
            </div>
          </div>

          {/* Moisture Bar */}
          <div className="mt-2.5">
            <div className="relative h-2.5 w-full bg-slate-200 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${condition.barColor}`}
                style={{ width: `${Math.min(field.currentMoisture, 100)}%` }}
              />
            </div>
            <div className="flex items-center justify-between text-[10px] text-slate-400 mt-1">
              <span>Low: &lt;{field.moistureThresholdMin}%</span>
              <span className="font-semibold text-slate-600">Target: {field.moistureThresholdMin}% - {field.moistureThresholdMax}%</span>
              <span>High: &gt;{field.moistureThresholdMax}%</span>
            </div>
          </div>

          <div className="mt-2.5 flex items-center justify-between pt-2 border-t border-slate-200 text-xs">
            <div className="flex items-center gap-1.5">
              <span className={`h-2 w-2 rounded-full ${condition.dot}`} />
              <span className={`font-bold ${condition.textColor}`}>{condition.label}</span>
            </div>
            <span className="text-[10px] text-slate-400 flex items-center gap-1">
              <Clock className="h-2.5 w-2.5" />
              {field.lastUpdated}
            </span>
          </div>
        </div>

        {/* Details Matrix */}
        <div className="grid grid-cols-2 gap-2 mt-3 text-xs">
          <div className="bg-slate-50/80 p-2 rounded-lg border border-slate-100">
            <p className="text-[10px] font-bold text-slate-400 uppercase">Growth Stage</p>
            <p className="font-semibold text-slate-800 truncate mt-0.5">{field.growthStage}</p>
          </div>
          <div className="bg-slate-50/80 p-2 rounded-lg border border-slate-100">
            <p className="text-[10px] font-bold text-slate-400 uppercase">Cultivated Area</p>
            <p className="font-semibold text-slate-800 truncate mt-0.5">{field.area} {field.areaUnit}</p>
          </div>
        </div>
      </div>

      {/* Action Footer */}
      <div className="mt-4 pt-3 border-t border-slate-100 flex items-center gap-2">
        {onQuickIrrigate && (
          <button
            onClick={() => onQuickIrrigate(field.id)}
            disabled={isIrrigating}
            className={`flex-1 py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 transition-all shadow-xs ${
              field.currentMoisture < field.moistureThresholdMin
                ? 'bg-gradient-to-r from-red-600 to-amber-600 hover:from-red-700 hover:to-amber-700 text-white'
                : 'bg-emerald-800 hover:bg-emerald-900 text-white'
            }`}
          >
            <Play className="h-3.5 w-3.5 fill-current" />
            <span>{isIrrigating ? 'Starting Valve...' : field.currentMoisture < field.moistureThresholdMin ? 'Irrigate Now' : 'Quick Irrigate'}</span>
          </button>
        )}

        {onEdit && (
          <button
            onClick={() => onEdit(field)}
            className="p-2 rounded-xl text-slate-500 hover:text-emerald-800 hover:bg-emerald-50 border border-slate-200 transition-colors"
            title="Edit Field"
          >
            <Edit3 className="h-4 w-4" />
          </button>
        )}

        {onDelete && (
          <button
            onClick={() => onDelete(field)}
            className="p-2 rounded-xl text-slate-400 hover:text-red-600 hover:bg-red-50 border border-slate-200 transition-colors"
            title="Delete Field"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        )}
      </div>
    </div>
  );
};

export default FieldCard;

