'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { 
  CalendarClock, 
  CheckCircle2, 
  Clock, 
  Hourglass, 
  Droplet, 
  ArrowRight,
  RotateCw
} from 'lucide-react';
import { INITIAL_SCHEDULE_TABLE, DashboardScheduleItem } from '@/lib/mockData';

export const IrrigationSchedule: React.FC = () => {
  const [schedules, setSchedules] = useState<DashboardScheduleItem[]>(INITIAL_SCHEDULE_TABLE);
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  const cycleStatus = (id: string) => {
    setUpdatingId(id);
    setTimeout(() => {
      setSchedules(prev => prev.map(item => {
        if (item.id === id) {
          const nextStatus = item.status === 'Scheduled' ? 'Completed' : item.status === 'Completed' ? 'Pending' : 'Scheduled';
          return { ...item, status: nextStatus };
        }
        return item;
      }));
      setUpdatingId(null);
    }, 400);
  };

  const getStatusBadge = (status: DashboardScheduleItem['status']) => {
    switch (status) {
      case 'Completed':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800 border border-emerald-200">
            <CheckCircle2 className="h-3 w-3 text-emerald-600" />
            Completed
          </span>
        );
      case 'Scheduled':
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-blue-100 text-blue-800 border border-blue-200">
            <Clock className="h-3 w-3 text-blue-600" />
            Scheduled
          </span>
        );
      case 'Pending':
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-amber-100 text-amber-800 border border-amber-200">
            <Hourglass className="h-3 w-3 text-amber-600" />
            Pending
          </span>
        );
    }
  };

  return (
    <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <CalendarClock className="h-5 w-5 text-emerald-800" />
              Irrigation Schedule Planner
            </h3>
            <span className="text-[11px] font-bold bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-full border border-emerald-200">
              Active Plan
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Synchronized valve timings across field zones with automated cycle tracking
          </p>
        </div>

        <Link
          href="/irrigation-schedule"
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-emerald-50 text-emerald-800 hover:bg-emerald-100 border border-emerald-200 transition-colors self-start sm:self-center"
        >
          <span>View Full Schedule</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      {/* Schedule Table */}
      <div className="overflow-x-auto mt-4">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50/70 text-slate-500 font-bold uppercase text-[10px] tracking-wider">
              <th className="py-3 px-3.5">Field Name</th>
              <th className="py-3 px-3.5">Crop</th>
              <th className="py-3 px-3.5">Irrigation Date</th>
              <th className="py-3 px-3.5">Time</th>
              <th className="py-3 px-3.5">Est. Duration</th>
              <th className="py-3 px-3.5">Water Qty</th>
              <th className="py-3 px-3.5">Status</th>
              <th className="py-3 px-3.5 text-right">Quick Toggle</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 font-medium text-slate-700">
            {schedules.map((item) => (
              <tr key={item.id} className="hover:bg-slate-50/70 transition-colors">
                <td className="py-3.5 px-3.5 font-bold text-slate-900">{item.fieldName}</td>
                <td className="py-3.5 px-3.5">
                  <span className="font-semibold text-emerald-900 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                    {item.cropName}
                  </span>
                </td>
                <td className="py-3.5 px-3.5 font-semibold text-slate-800">{item.recommendedDate}</td>
                <td className="py-3.5 px-3.5 font-mono text-[11px] text-slate-600">{item.recommendedTime}</td>
                <td className="py-3.5 px-3.5 text-slate-600">{item.estimatedDuration}</td>
                <td className="py-3.5 px-3.5 font-bold text-slate-900">{item.waterQuantity}</td>
                <td className="py-3.5 px-3.5">{getStatusBadge(item.status)}</td>
                <td className="py-3.5 px-3.5 text-right">
                  <button
                    onClick={() => cycleStatus(item.id)}
                    disabled={updatingId === item.id}
                    className="p-1.5 text-xs text-slate-500 hover:text-emerald-800 hover:bg-emerald-50 border border-slate-200 rounded-lg transition-colors inline-flex items-center gap-1"
                    title="Click to toggle status (Scheduled -> Completed -> Pending)"
                  >
                    {updatingId === item.id ? (
                      <RotateCw className="h-3.5 w-3.5 animate-spin text-emerald-700" />
                    ) : (
                      <span className="text-[10px] font-bold px-1">Update</span>
                    )}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between text-xs text-slate-500 pt-3 border-t border-slate-100 mt-2">
        <span className="text-slate-500">
          Showing 4 next automated solenoid cycles
        </span>
        <span className="text-[11px] font-semibold text-slate-400 bg-slate-100 px-2 py-0.5 rounded">
          Sample Schedule Data
        </span>
      </div>
    </div>
  );
};

export default IrrigationSchedule;

