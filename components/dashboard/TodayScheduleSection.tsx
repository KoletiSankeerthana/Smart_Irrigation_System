'use client';

import React, { useState, useEffect, useCallback } from 'react';
import { 
  CalendarClock, 
  Droplet, 
  Sparkles, 
  CheckCircle2, 
  Clock, 
  Play, 
  Square, 
  RotateCw,
  Info,
  ChevronRight,
  ShieldCheck,
  AlertTriangle
} from 'lucide-react';
import { IrrigationSchedule } from '@/types';
import { apiService } from '@/lib/apiService';

interface TodayScheduleSectionProps {
  schedules: IrrigationSchedule[];
  onTriggerSchedule?: (id: string, action: 'start' | 'stop') => void;
}

export const TodayScheduleSection: React.FC<TodayScheduleSectionProps> = ({ 
  schedules: initialSchedules,
  onTriggerSchedule 
}) => {
  const [schedules, setSchedules] = useState<IrrigationSchedule[]>(initialSchedules);
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [statusFeedback, setStatusFeedback] = useState<string | null>(null);

  const fetchSchedules = useCallback(async () => {
    setIsRefreshing(true);
    try {
      const realSchedules = await apiService.irrigation.getSchedules();
      if (realSchedules && realSchedules.length > 0) {
        setSchedules(realSchedules);
        setStatusFeedback('Schedule optimized with live field sensors and weather forecast.');
      }
    } catch (err) {
      console.warn('Could not load live schedules:', err);
    } finally {
      setIsRefreshing(false);
      setTimeout(() => setStatusFeedback(null), 5000);
    }
  }, []);

  useEffect(() => {
    fetchSchedules();
  }, [fetchSchedules]);

  const handleToggle = async (item: IrrigationSchedule) => {
    setUpdatingId(item.id);
    const newStatus = item.status === 'in_progress' ? 'completed' : 'in_progress';
    const action = newStatus === 'in_progress' ? 'start' : 'stop';

    try {
      if (item.fieldId) {
        await apiService.irrigation.triggerDripValve({
          field_id: item.fieldId,
          action: action,
          duration_minutes: item.durationMinutes,
          target_liters: item.recommendedWaterLiters,
          trigger_reason: `ML Schedule: ${item.justification.slice(0, 80)}`,
        });
      }
    } catch (e) {
      console.warn('Physical/simulated valve trigger log:', e);
    }

    setSchedules(prev => prev.map(s => {
      if (s.id === item.id) {
        return { ...s, status: newStatus };
      }
      return s;
    }));
    setUpdatingId(null);
    if (onTriggerSchedule) {
      onTriggerSchedule(item.id, action);
    }
  };

  const getStatusBadge = (status: IrrigationSchedule['status']) => {
    switch (status) {
      case 'in_progress':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-blue-100 text-blue-800 border border-blue-200 animate-pulse">
            <span className="h-2 w-2 rounded-full bg-blue-600 animate-ping" />
            Pump Running
          </span>
        );
      case 'completed':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 border border-emerald-200">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
            Completed
          </span>
        );
      case 'scheduled':
      default:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-200">
            <Clock className="h-3.5 w-3.5 text-amber-600" />
            Scheduled Today
          </span>
        );
    }
  };

  return (
    <section className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <CalendarClock className="h-5 w-5 text-emerald-800" />
              Today&apos;s Predictive Irrigation Schedule
            </h2>
            <span className="text-[11px] font-semibold bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-full border border-emerald-200">
              AI Water Optimization
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Automated recommendations based on crop evapotranspiration, soil moisture sensors & weather forecast
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start sm:self-center">
          <button
            onClick={fetchSchedules}
            disabled={isRefreshing}
            className="text-xs font-semibold text-emerald-800 bg-emerald-50 hover:bg-emerald-100 border border-emerald-300 px-3 py-1.5 rounded-lg flex items-center gap-1.5 transition-colors disabled:opacity-60"
            title="Re-run ML optimization model across all registered fields"
          >
            <RotateCw className={`h-3.5 w-3.5 text-emerald-700 ${isRefreshing ? 'animate-spin' : ''}`} />
            <span>{isRefreshing ? 'Optimizing...' : 'Run Schedule Optimizer'}</span>
          </button>
          <span className="text-[11px] font-semibold text-emerald-800 bg-emerald-100/70 border border-emerald-300 px-2.5 py-1 rounded-full flex items-center gap-1">
            <CheckCircle2 className="h-3 w-3 text-emerald-700" />
            Live ML Engine
          </span>
        </div>
      </div>

      {statusFeedback && (
        <div className="mt-3 p-2.5 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
          <span>{statusFeedback}</span>
        </div>
      )}

      {/* Schedule Items List */}
      <div className="divide-y divide-slate-100 mt-3">
        {schedules.map((schedule) => {
          const isUpdating = updatingId === schedule.id;

          return (
            <div
              key={schedule.id}
              className="py-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4 hover:bg-slate-50/60 p-3 rounded-xl transition-colors"
            >
              {/* Left Details */}
              <div className="flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-sm sm:text-base font-bold text-slate-900 truncate">
                    {schedule.fieldName}
                  </h3>
                  <span className="text-xs font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200 px-2 py-0.5 rounded-md">
                    {schedule.cropType}
                  </span>
                  {schedule.isAiRecommendation && (
                    <span className="inline-flex items-center gap-1 text-[11px] font-bold bg-purple-100 text-purple-800 border border-purple-200 px-2 py-0.5 rounded-md">
                      <Sparkles className="h-3 w-3 text-purple-600" />
                      AI Confidence: {schedule.aiConfidencePercentage}%
                    </span>
                  )}
                  {getStatusBadge(schedule.status)}
                </div>

                {/* Justification & Timing details */}
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed bg-slate-50 p-2 rounded-lg border border-slate-100">
                  <span className="font-semibold text-slate-700">AI Logic: </span>
                  {schedule.justification}
                </p>

                <div className="flex flex-wrap items-center gap-4 mt-2 text-xs text-slate-500">
                  <span className="flex items-center gap-1.5 font-medium text-slate-700">
                    <Clock className="h-3.5 w-3.5 text-emerald-700" />
                    Time: {schedule.recommendedTime}
                  </span>
                  <span className="flex items-center gap-1.5 font-medium text-slate-700">
                    <Droplet className="h-3.5 w-3.5 text-blue-600" />
                    Water: ~{schedule.recommendedWaterLiters.toLocaleString()} Liters ({schedule.durationMinutes} mins)
                  </span>
                  <span className="text-slate-400 font-mono text-[11px]">
                    Zone: {schedule.valveZone}
                  </span>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center gap-2 self-end lg:self-center shrink-0">
                {schedule.status === 'in_progress' ? (
                  <button
                    onClick={() => handleToggle(schedule)}
                    disabled={isUpdating}
                    className="px-4 py-2 rounded-xl text-xs font-bold bg-red-600 hover:bg-red-700 text-white flex items-center gap-2 shadow-xs transition-colors"
                  >
                    {isUpdating ? <RotateCw className="h-4 w-4 animate-spin" /> : <Square className="h-3.5 w-3.5 fill-current" />}
                    <span>Stop Pump</span>
                  </button>
                ) : schedule.status === 'completed' ? (
                  <button
                    onClick={() => handleToggle(schedule)}
                    disabled={isUpdating}
                    className="px-3.5 py-1.5 rounded-xl text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 border border-slate-200 flex items-center gap-1.5 transition-colors"
                  >
                    {isUpdating ? <RotateCw className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3 w-3 fill-current text-slate-500" />}
                    <span>Run Again</span>
                  </button>
                ) : (
                  <button
                    onClick={() => handleToggle(schedule)}
                    disabled={isUpdating}
                    className="px-4 py-2 rounded-xl text-xs font-bold bg-emerald-700 hover:bg-emerald-800 text-white flex items-center gap-2 shadow-xs transition-colors"
                  >
                    {isUpdating ? <RotateCw className="h-4 w-4 animate-spin" /> : <Play className="h-3.5 w-3.5 fill-current" />}
                    <span>Start Valve Now</span>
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

