'use client';

import React, { useState } from 'react';
import { 
  Sparkles, 
  Droplet, 
  CloudRain, 
  CheckCircle2, 
  AlertTriangle, 
  Clock, 
  Play, 
  RotateCw,
  Info,
  Calendar
} from 'lucide-react';
import { SMART_RECOMMENDATIONS, SmartRecommendation } from '@/lib/mockData';

interface IrrigationRecommendationsProps {
  onTriggerIrrigation?: (fieldId: string) => void;
}

export const IrrigationRecommendations: React.FC<IrrigationRecommendationsProps> = ({ 
  onTriggerIrrigation 
}) => {
  const [recommendations, setRecommendations] = useState<SmartRecommendation[]>(SMART_RECOMMENDATIONS);
  const [actingId, setActingId] = useState<string | null>(null);
  const [appliedIds, setAppliedIds] = useState<string[]>([]);

  const handleApply = (rec: SmartRecommendation) => {
    setActingId(rec.id);
    setTimeout(() => {
      setActingId(null);
      setAppliedIds(prev => [...prev, rec.id]);
      if (onTriggerIrrigation) {
        onTriggerIrrigation(rec.fieldId);
      }
    }, 900);
  };

  const getUrgencyBadge = (rec: SmartRecommendation) => {
    switch (rec.type) {
      case 'urgent_irrigation':
        return {
          icon: AlertTriangle,
          badge: 'Irrigation Needed',
          badgeClass: 'bg-red-100 text-red-800 border-red-200 animate-pulse',
          borderClass: 'border-red-200/90 bg-gradient-to-r from-red-50/40 via-white to-white',
          buttonText: 'Trigger Valve Now',
          buttonClass: 'bg-red-600 hover:bg-red-700 text-white shadow-red-950/20',
        };
      case 'no_irrigation':
        return {
          icon: CheckCircle2,
          badge: 'Moisture Optimal',
          badgeClass: 'bg-emerald-100 text-emerald-800 border-emerald-200',
          borderClass: 'border-emerald-200/80 bg-gradient-to-r from-emerald-50/30 via-white to-white',
          buttonText: 'Moisture Adequate',
          buttonClass: 'bg-emerald-50 text-emerald-800 border border-emerald-200 cursor-default',
        };
      case 'rain_delay':
      default:
        return {
          icon: CloudRain,
          badge: 'Rain Postponed',
          badgeClass: 'bg-blue-100 text-blue-800 border-blue-200',
          borderClass: 'border-blue-200/80 bg-gradient-to-r from-blue-50/30 via-white to-white',
          buttonText: 'Rain Delay Active',
          buttonClass: 'bg-blue-50 text-blue-800 border border-blue-200 cursor-default',
        };
    }
  };

  return (
    <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Section Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-emerald-800" />
              Smart Irrigation Recommendations
            </h3>
            <span className="text-[11px] font-bold bg-purple-100 text-purple-800 px-2.5 py-0.5 rounded-full border border-purple-200">
              AI Crop Model
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Predictive machine learning recommendations synthesizing soil moisture, evapotranspiration & precipitation
          </p>
        </div>

        <span className="text-[11px] font-semibold text-slate-400 bg-slate-100 px-2.5 py-1 rounded-full self-start sm:self-center">
          Sample AI Recommendations (ML Ready)
        </span>
      </div>

      {/* Recommendations Cards */}
      <div className="space-y-3.5 mt-4">
        {recommendations.map((rec) => {
          const config = getUrgencyBadge(rec);
          const Icon = config.icon;
          const isActing = actingId === rec.id;
          const isApplied = appliedIds.includes(rec.id);

          return (
            <div
              key={rec.id}
              className={`rounded-2xl border p-4 sm:p-5 transition-all shadow-xs hover:shadow-card ${config.borderClass}`}
            >
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                {/* Left Description */}
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h4 className="text-sm sm:text-base font-bold text-slate-900">
                      {rec.fieldName}
                    </h4>
                    <span className="text-xs font-semibold text-emerald-800 bg-emerald-100/70 border border-emerald-200 px-2 py-0.5 rounded-md">
                      {rec.cropName}
                    </span>
                    <span className={`inline-flex items-center gap-1 text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${config.badgeClass}`}>
                      <Icon className="h-3 w-3" />
                      {rec.actionTitle}
                    </span>
                    <span className="text-[10px] font-semibold text-purple-700 bg-purple-50 px-2 py-0.5 rounded border border-purple-200">
                      {rec.confidenceScore}% Confidence
                    </span>
                  </div>

                  <p className="text-xs text-slate-700 mt-2 font-medium leading-relaxed bg-white/80 p-2.5 rounded-xl border border-slate-100">
                    <span className="font-bold text-slate-900">Recommendation Logic: </span>
                    {rec.reason}
                  </p>

                  <div className="flex flex-wrap items-center gap-4 mt-2.5 text-xs text-slate-600">
                    <span className="flex items-center gap-1.5 font-semibold text-slate-800">
                      <Clock className="h-3.5 w-3.5 text-emerald-700" />
                      Time: {rec.suggestedTime}
                    </span>
                    <span className="flex items-center gap-1.5 font-semibold text-slate-800">
                      <Droplet className="h-3.5 w-3.5 text-blue-600" />
                      Water Quantity: {rec.suggestedWaterQuantity}
                    </span>
                  </div>
                </div>

                {/* Right Action Button */}
                <div className="self-end lg:self-center shrink-0">
                  {rec.type === 'urgent_irrigation' ? (
                    <button
                      onClick={() => handleApply(rec)}
                      disabled={isActing || isApplied}
                      className={`px-4 py-2.5 rounded-xl text-xs font-bold flex items-center gap-2 transition-all shadow-md ${
                        isApplied 
                          ? 'bg-emerald-700 text-white' 
                          : config.buttonClass
                      }`}
                    >
                      {isActing ? (
                        <>
                          <RotateCw className="h-3.5 w-3.5 animate-spin" />
                          <span>Opening Solenoid Valve...</span>
                        </>
                      ) : isApplied ? (
                        <>
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          <span>Valve Activated</span>
                        </>
                      ) : (
                        <>
                          <Play className="h-3.5 w-3.5 fill-current" />
                          <span>{config.buttonText}</span>
                        </>
                      )}
                    </button>
                  ) : (
                    <span className={`px-4 py-2 rounded-xl text-xs font-semibold inline-flex items-center gap-1.5 ${config.buttonClass}`}>
                      <Icon className="h-3.5 w-3.5" />
                      {config.buttonText}
                    </span>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default IrrigationRecommendations;

