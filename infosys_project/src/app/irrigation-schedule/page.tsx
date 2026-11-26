'use client';

import React from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { TodayScheduleSection } from '@/components/dashboard/TodayScheduleSection';
import { INITIAL_SCHEDULES } from '@/lib/mockData';
import { CalendarClock, Sparkles, CheckCircle2, ShieldCheck, Zap } from 'lucide-react';

export default function IrrigationSchedulePage() {
  return (
    <DashboardShell>
      <div className="space-y-6">
        <TodayScheduleSection schedules={INITIAL_SCHEDULES} />

        {/* Integration Readiness Info */}
        <div className="bg-white rounded-2xl p-6 border border-emerald-900/10 shadow-soft">
          <div className="flex items-center gap-2 pb-4 border-b border-slate-100">
            <Zap className="h-5 w-5 text-amber-600" />
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Automated Valve Actuation Architecture
              </h2>
              <p className="text-xs text-slate-500">
                MQTT broker & Python FastAPI microservice architecture for solenoid valve switching
              </p>
            </div>
          </div>

          <div className="mt-4 p-4 rounded-xl bg-slate-900 text-slate-200 font-mono text-xs overflow-x-auto">
            <p className="text-emerald-400"># MQTT Topic for Valve Control (Future Integration):</p>
            <p className="text-slate-100 mt-1">Topic: <span className="text-amber-300">krishijal/farm_001/valves/zone_1/command</span></p>
            <p className="text-slate-100">Payload: <span className="text-teal-300">&#123;&quot;valveId&quot;: &quot;VALVE-01&quot;, &quot;action&quot;: &quot;OPEN&quot;, &quot;durationMinutes&quot;: 45, &quot;flowRateLpm&quot;: 40&#125;</span></p>
          </div>
        </div>
      </div>
    </DashboardShell>
  );
}

