'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { 
  Bell, 
  AlertTriangle, 
  Droplet, 
  Sun, 
  Radio, 
  Sparkles, 
  CloudRain, 
  Check, 
  ArrowRight,
  Filter,
  X
} from 'lucide-react';
import { AlertNotification, AlertCategory } from '@/types';
import { INITIAL_ALERTS } from '@/lib/mockData';
import {
  TriggerValveModal,
  CheckDiagnosticsModal,
  ViewForecastModal,
} from './AlertActionModals';

interface AlertsSectionProps {
  alerts?: AlertNotification[];
  compact?: boolean;
}

export const AlertsSection: React.FC<AlertsSectionProps> = ({ 
  alerts: propAlerts, 
  compact = false 
}) => {
  const [alerts, setAlerts] = useState<AlertNotification[]>(propAlerts || INITIAL_ALERTS);
  const [filterCategory, setFilterCategory] = useState<string>('all');
  const [activeModal, setActiveModal] = useState<'valve' | 'diagnostics' | 'forecast' | null>(null);
  const [selectedAlert, setSelectedAlert] = useState<AlertNotification | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const handleActionButtonClick = (alert: AlertNotification) => {
    const action = (alert.actionRequired || '').toLowerCase();
    setSelectedAlert(alert);
    if (action.includes('valve') || action.includes('drip') || action.includes('trigger')) {
      setActiveModal('valve');
    } else if (action.includes('diagnostic') || action.includes('sensor') || action.includes('check')) {
      setActiveModal('diagnostics');
    } else if (action.includes('forecast') || action.includes('weather') || action.includes('rain')) {
      setActiveModal('forecast');
    } else {
      markAsRead(alert.id);
    }
  };

  const markAsRead = (id: string) => {
    setAlerts(prev => prev.map(a => a.id === id ? { ...a, read: true } : a));
  };

  const markAllRead = () => {
    setAlerts(prev => prev.map(a => ({ ...a, read: true })));
  };

  const getAlertIcon = (category: AlertCategory) => {
    switch (category) {
      case 'low_moisture':
        return <Droplet className="h-5 w-5 text-red-600" />;
      case 'drought_risk':
        return <Sun className="h-5 w-5 text-amber-600" />;
      case 'overwatering_warning':
        return <CloudRain className="h-5 w-5 text-blue-600" />;
      case 'sensor_disconnected':
        return <Radio className="h-5 w-5 text-amber-600" />;
      case 'irrigation_recommendation':
      default:
        return <Sparkles className="h-5 w-5 text-purple-600" />;
    }
  };

  const getSeverityBadge = (severity: AlertNotification['severity']) => {
    switch (severity) {
      case 'critical':
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-red-100 text-red-800 border border-red-200">Critical</span>;
      case 'warning':
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 border border-amber-200">Warning</span>;
      case 'info':
      default:
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-blue-100 text-blue-800 border border-blue-200">Advisory</span>;
    }
  };

  const filteredAlerts = alerts.filter(a => {
    if (filterCategory === 'all') return true;
    return a.category === filterCategory;
  });

  const displayedAlerts = compact ? filteredAlerts.slice(0, 4) : filteredAlerts;

  return (
    <section className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <Bell className="h-5 w-5 text-emerald-800" />
              Smart Alerts & Diagnostics
            </h2>
            <span className="text-[11px] font-semibold bg-red-100 text-red-800 px-2 py-0.5 rounded-full border border-red-200">
              {alerts.filter(a => !a.read).length} Unresolved
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Real-time warnings for low soil moisture, high drought risk, sensor disconnects & AI recommendations
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={markAllRead}
            className="text-xs font-semibold text-emerald-700 hover:text-emerald-800 px-2.5 py-1 rounded-lg hover:bg-emerald-50 transition-colors"
          >
            Mark all read
          </button>
          {compact && (
            <Link
              href="/alerts"
              className="flex items-center gap-1 text-xs font-semibold text-emerald-800 bg-emerald-50 hover:bg-emerald-100 px-3 py-1.5 rounded-xl border border-emerald-200 transition-colors"
            >
              <span>View All</span>
              <ArrowRight className="h-3 w-3" />
            </Link>
          )}
        </div>
      </div>

      {/* Category Pills when not compact */}
      {!compact && (
        <div className="flex flex-wrap items-center gap-1.5 py-3 border-b border-slate-100 text-xs">
          <span className="text-slate-400 font-semibold mr-1 flex items-center gap-1">
            <Filter className="h-3.5 w-3.5" /> Filter:
          </span>
          {[
            { id: 'all', label: 'All Alerts' },
            { id: 'low_moisture', label: 'Low Moisture' },
            { id: 'drought_risk', label: 'Drought Risk' },
            { id: 'sensor_disconnected', label: 'Sensors' },
            { id: 'irrigation_recommendation', label: 'AI Recommendations' },
          ].map(tab => (
            <button
              key={tab.id}
              onClick={() => setFilterCategory(tab.id)}
              className={`px-2.5 py-1 rounded-lg font-semibold transition-colors ${
                filterCategory === tab.id
                  ? 'bg-emerald-800 text-white shadow-xs'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      )}

      {/* Alert Items List */}
      <div className="divide-y divide-slate-100 mt-2">
        {displayedAlerts.length === 0 ? (
          <div className="py-8 text-center text-slate-400 text-sm">
            No active alerts matching this filter.
          </div>
        ) : (
          displayedAlerts.map((alert) => (
            <div
              key={alert.id}
              className={`py-3.5 px-3 rounded-xl flex items-start gap-3.5 transition-colors ${
                !alert.read ? 'bg-emerald-50/40 hover:bg-emerald-50/70' : 'hover:bg-slate-50'
              }`}
            >
              <div className="p-2.5 rounded-xl bg-white border border-slate-200 shadow-xs shrink-0 mt-0.5">
                {getAlertIcon(alert.category)}
              </div>

              <div className="flex-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h4 className="text-sm font-bold text-slate-900 leading-tight">
                    {alert.title}
                  </h4>
                  {getSeverityBadge(alert.severity)}
                  {!alert.read && (
                    <span className="h-2 w-2 rounded-full bg-red-500 animate-pulse" />
                  )}
                </div>

                <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                  {alert.message}
                </p>

                <div className="flex flex-wrap items-center justify-between gap-2 mt-2 pt-1 text-[11px] text-slate-400">
                  <div className="flex items-center gap-3">
                    {alert.fieldName && (
                      <span className="font-semibold text-emerald-800 bg-emerald-100/60 px-2 py-0.5 rounded">
                        {alert.fieldName}
                      </span>
                    )}
                    <span>{alert.timestamp}</span>
                  </div>

                  <div className="flex items-center gap-2">
                    {alert.actionRequired && (
                      <button
                        onClick={() => handleActionButtonClick(alert)}
                        className="font-bold text-xs text-emerald-800 hover:text-emerald-950 bg-white border border-emerald-300 hover:bg-emerald-50 px-3 py-1.5 rounded-xl transition-all shadow-2xs hover:shadow-xs active:scale-98 flex items-center gap-1.5 cursor-pointer"
                      >
                        <span>{alert.actionRequired}</span>
                        <ArrowRight className="h-3 w-3 text-emerald-700" />
                      </button>
                    )}
                    {!alert.read && (
                      <button
                        onClick={() => markAsRead(alert.id)}
                        className="p-1.5 text-slate-400 hover:text-emerald-700 hover:bg-slate-100 rounded-lg transition-colors"
                        title="Mark as read"
                      >
                        <Check className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Action Feedback Toast */}
      {toastMessage && (
        <div className="mt-4 p-3 bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl text-xs flex items-center justify-between gap-2 animate-in fade-in">
          <div className="flex items-center gap-2">
            <Check className="h-4 w-4 text-emerald-600 shrink-0" />
            <span>{toastMessage}</span>
          </div>
          <button
            onClick={() => setToastMessage(null)}
            className="text-slate-400 hover:text-slate-700 p-1"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Interactive Modals */}
      {activeModal === 'valve' && selectedAlert && (
        <TriggerValveModal
          alert={selectedAlert}
          onClose={() => {
            setActiveModal(null);
            setSelectedAlert(null);
          }}
          onSuccess={(msg) => {
            setToastMessage(msg);
            markAsRead(selectedAlert.id);
            setTimeout(() => setToastMessage(null), 8000);
          }}
        />
      )}

      {activeModal === 'diagnostics' && selectedAlert && (
        <CheckDiagnosticsModal
          alert={selectedAlert}
          onClose={() => {
            setActiveModal(null);
            setSelectedAlert(null);
          }}
        />
      )}

      {activeModal === 'forecast' && selectedAlert && (
        <ViewForecastModal
          alert={selectedAlert}
          onClose={() => {
            setActiveModal(null);
            setSelectedAlert(null);
          }}
        />
      )}
    </section>
  );
};

