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
  CheckCircle2, 
  AlertTriangle,
  Play,
  RotateCw,
  Clock,
  MapPin
} from 'lucide-react';
import { Field } from '@/types';

interface FieldMonitoringSectionProps {
  fields: Field[];
  onQuickIrrigate?: (fieldId: string) => void;
  onEditField?: (field: Field) => void;
}

export const FieldMonitoringSection: React.FC<FieldMonitoringSectionProps> = ({ 
  fields, 
  onQuickIrrigate, 
  onEditField 
}) => {
  const [activeTab, setActiveTab] = useState<'all' | 'low' | 'sufficient'>('all');
  const [irrigatingId, setIrrigatingId] = useState<string | null>(null);

  const filteredFields = fields.filter(field => {
    if (activeTab === 'low') return field.moistureStatus === 'low';
    if (activeTab === 'sufficient') return field.moistureStatus === 'sufficient';
    return true;
  });

  const handleIrrigate = (field: Field) => {
    setIrrigatingId(field.id);
    setTimeout(() => {
      setIrrigatingId(null);
      if (onQuickIrrigate) onQuickIrrigate(field.id);
    }, 1200);
  };

  const getMoistureBadge = (status: Field['moistureStatus'], moisture: number) => {
    switch (status) {
      case 'low':
        return {
          bg: 'bg-red-50 text-red-700 border-red-200',
          dot: 'bg-red-500 animate-ping',
          label: 'Low Moisture (Action Needed)',
          textColor: 'text-red-700',
          progressColor: 'bg-red-500',
        };
      case 'moderate':
        return {
          bg: 'bg-amber-50 text-amber-700 border-amber-200',
          dot: 'bg-amber-500',
          label: 'Moderate (Adequate)',
          textColor: 'text-amber-700',
          progressColor: 'bg-amber-500',
        };
      case 'sufficient':
      default:
        return {
          bg: 'bg-emerald-50 text-emerald-800 border-emerald-200',
          dot: 'bg-emerald-500',
          label: 'Sufficient (Optimal Zone)',
          textColor: 'text-emerald-800',
          progressColor: 'bg-emerald-600',
        };
    }
  };

  return (
    <section className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Section Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-5 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-base sm:text-lg font-bold text-slate-900">
              Live Field & Soil Moisture Monitoring
            </h2>
            <span className="text-[11px] font-semibold bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full border border-emerald-200">
              {fields.length} Plots Connected
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Configurable crop thresholds with real-time moisture conditions & IoT sensor health
          </p>
        </div>

        {/* Filter Pill Tabs and Link */}
        <div className="flex items-center gap-2 self-start sm:self-center">
          <div className="flex items-center p-1 bg-slate-100 rounded-xl text-xs font-semibold">
            <button
              onClick={() => setActiveTab('all')}
              className={`px-3 py-1 rounded-lg transition-all ${
                activeTab === 'all' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-500 hover:text-slate-900'
              }`}
            >
              All Plots ({fields.length})
            </button>
            <button
              onClick={() => setActiveTab('low')}
              className={`px-3 py-1 rounded-lg transition-all ${
                activeTab === 'low' ? 'bg-white text-red-700 shadow-xs' : 'text-slate-500 hover:text-slate-900'
              }`}
            >
              Needs Water ({fields.filter(f => f.moistureStatus === 'low').length})
            </button>
            <button
              onClick={() => setActiveTab('sufficient')}
              className={`px-3 py-1 rounded-lg transition-all ${
                activeTab === 'sufficient' ? 'bg-white text-emerald-700 shadow-xs' : 'text-slate-500 hover:text-slate-900'
              }`}
            >
              Optimal ({fields.filter(f => f.moistureStatus === 'sufficient').length})
            </button>
          </div>

          <Link
            href="/my-fields"
            className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-emerald-50 text-emerald-800 hover:bg-emerald-100 border border-emerald-200 transition-colors"
          >
            <span>Manage Fields</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      {/* Field Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4.5 mt-5">
        {filteredFields.map((field) => {
          const config = getMoistureBadge(field.moistureStatus, field.currentMoisture);
          const isCurrentlyIrrigating = irrigatingId === field.id || field.irrigationStatus === 'irrigating';

          return (
            <div
              key={field.id}
              className={`rounded-2xl border transition-all p-5 flex flex-col justify-between group hover:shadow-card bg-gradient-to-b ${
                field.moistureStatus === 'low'
                  ? 'from-red-50/30 to-white border-red-200/90'
                  : 'from-emerald-50/20 to-white border-slate-200/80 hover:border-emerald-300'
              }`}
            >
              {/* Card Top: Name, Sensor Status */}
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <span className="text-[11px] font-semibold text-emerald-800 bg-emerald-100/70 border border-emerald-200 px-2 py-0.5 rounded-md inline-block">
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
                    <div
                      className={`flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-md border ${
                        field.sensorStatus === 'online'
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          : field.sensorStatus === 'weak'
                          ? 'bg-amber-50 text-amber-700 border-amber-200'
                          : 'bg-slate-100 text-slate-600 border-slate-200'
                      }`}
                      title={`Sensor ID: ${field.sensorId}`}
                    >
                      {field.sensorStatus === 'online' ? (
                        <Wifi className="h-3 w-3 text-emerald-600" />
                      ) : (
                        <WifiOff className="h-3 w-3 text-amber-600" />
                      )}
                      <span>{field.sensorStatus === 'online' ? 'Online' : 'Weak Signal'}</span>
                    </div>
                    <span className="text-[10px] text-slate-400 font-mono">
                      {field.sensorId}
                    </span>
                  </div>
                </div>

                {/* Moisture Gauge / Meter */}
                <div className="mt-4 p-3.5 rounded-xl bg-white border border-slate-100 shadow-xs">
                  <div className="flex items-baseline justify-between">
                    <span className="text-xs font-semibold text-slate-600 flex items-center gap-1.5">
                      <Droplet className={`h-4 w-4 ${config.textColor}`} />
                      Soil Moisture Level
                    </span>
                    <div className="text-right">
                      <span className={`text-2xl font-black ${config.textColor}`}>
                        {field.currentMoisture}%
                      </span>
                    </div>
                  </div>

                  {/* Progress Bar with Configurable Threshold Markers */}
                  <div className="mt-2.5">
                    <div className="relative h-2.5 w-full bg-slate-100 rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all duration-500 ${config.progressColor}`}
                        style={{ width: `${Math.min(field.currentMoisture, 100)}%` }}
                      />
                    </div>

                    <div className="flex items-center justify-between text-[10px] text-slate-400 mt-1.5">
                      <span>Min: {field.moistureThresholdMin}%</span>
                      <span className="font-semibold text-slate-600">Target: {field.moistureThresholdMin}% - {field.moistureThresholdMax}%</span>
                      <span>Max: {field.moistureThresholdMax}%</span>
                    </div>
                  </div>

                  {/* Condition Tag */}
                  <div className="mt-2.5 flex items-center justify-between pt-2 border-t border-slate-100">
                    <div className="flex items-center gap-1.5">
                      <span className={`h-2 w-2 rounded-full ${config.dot}`} />
                      <span className="text-xs font-semibold text-slate-700">{config.label}</span>
                    </div>
                    <span className="text-[10px] text-slate-400 flex items-center gap-1">
                      <Clock className="h-2.5 w-2.5" />
                      {field.lastUpdated}
                    </span>
                  </div>
                </div>

                {/* Crop & Soil Metadata */}
                <div className="grid grid-cols-2 gap-2 mt-3 text-xs">
                  <div className="bg-slate-50 p-2 rounded-lg border border-slate-100">
                    <p className="text-[10px] text-slate-500 uppercase font-semibold">Growth Stage</p>
                    <p className="font-semibold text-slate-800 truncate">{field.growthStage}</p>
                  </div>
                  <div className="bg-slate-50 p-2 rounded-lg border border-slate-100">
                    <p className="text-[10px] text-slate-500 uppercase font-semibold">Area / Soil</p>
                    <p className="font-semibold text-slate-800 truncate">{field.area} {field.areaUnit} • {field.soilType.split(' ')[0]}</p>
                  </div>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="mt-4 pt-3 border-t border-slate-100 flex items-center gap-2">
                <button
                  onClick={() => handleIrrigate(field)}
                  disabled={isCurrentlyIrrigating}
                  className={`flex-1 py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 transition-all shadow-xs ${
                    field.moistureStatus === 'low'
                      ? 'bg-gradient-to-r from-red-600 to-amber-600 hover:from-red-700 hover:to-amber-700 text-white shadow-red-900/20'
                      : 'bg-emerald-700 hover:bg-emerald-800 text-white'
                  }`}
                >
                  {isCurrentlyIrrigating ? (
                    <>
                      <RotateCw className="h-3.5 w-3.5 animate-spin" />
                      <span>Opening Valve...</span>
                    </>
                  ) : (
                    <>
                      <Play className="h-3.5 w-3.5 fill-current" />
                      <span>{field.moistureStatus === 'low' ? 'Urgent Irrigate' : 'Quick Irrigate'}</span>
                    </>
                  )}
                </button>

                {onEditField && (
                  <button
                    onClick={() => onEditField(field)}
                    className="p-2 rounded-xl text-slate-500 hover:text-emerald-800 hover:bg-emerald-50 border border-slate-200 transition-colors"
                    title="Configure thresholds & crop settings"
                  >
                    <Sliders className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
};

