'use client';

import React, { useState } from 'react';
import { 
  Bell, 
  AlertTriangle, 
  Droplet, 
  Sun, 
  Radio, 
  Sparkles, 
  CloudRain, 
  Check, 
  CheckCheck,
  Filter,
  ArrowRight,
  X
} from 'lucide-react';
import { AlertNotification, AlertCategory } from '@/types';
import { INITIAL_ALERTS } from '@/lib/mockData';
import {
  TriggerValveModal,
  CheckDiagnosticsModal,
  ViewForecastModal,
} from './dashboard/AlertActionModals';

export const AlertsPanel: React.FC = () => {
  const [alerts, setAlerts] = useState<AlertNotification[]>(INITIAL_ALERTS);
  const [filter, setFilter] = useState<'all' | 'unread' | 'critical'>('all');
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
      case 'sensor_disconnected':
        return <Radio className="h-5 w-5 text-amber-600" />;
      case 'drought_risk':
        return <Sun className="h-5 w-5 text-amber-600" />;
      case 'overwatering_warning':
        return <CloudRain className="h-5 w-5 text-blue-600" />;
      case 'irrigation_recommendation':
      default:
        return <Sparkles className="h-5 w-5 text-purple-600" />;
    }
  };

  const getUrgencyBadge = (severity: AlertNotification['severity']) => {
    switch (severity) {
      case 'critical':
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-red-100 text-red-800 border border-red-200">Critical Priority</span>;
      case 'warning':
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 border border-amber-200">High Advisory</span>;
      case 'info':
      default:
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-blue-100 text-blue-800 border border-blue-200">Info Notice</span>;
    }
  };

  const filteredAlerts = alerts.filter(a => {
    if (filter === 'unread') return !a.read;
    if (filter === 'critical') return a.severity === 'critical';
    return true;
  });

  const unreadCount = alerts.filter(a => !a.read).length;

  return (
    <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <Bell className="h-5 w-5 text-emerald-800" />
              Alerts & Farm Diagnostics
            </h3>
            {unreadCount > 0 && (
              <span className="text-[11px] font-bold bg-red-100 text-red-800 px-2 py-0.5 rounded-full border border-red-200 animate-pulse">
                {unreadCount} Unresolved
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Automated notifications for moisture deficits, hardware disconnects, and weather anomalies
          </p>
        </div>

        {/* Action & Filter buttons */}
        <div className="flex items-center gap-2">
          <div className="flex items-center bg-slate-100 p-1 rounded-xl text-xs font-semibold">
            <button
              onClick={() => setFilter('all')}
              className={`px-2.5 py-1 rounded-lg transition-all ${
                filter === 'all' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-500 hover:text-slate-900'
              }`}
            >
              All ({alerts.length})
            </button>
            <button
              onClick={() => setFilter('unread')}
              className={`px-2.5 py-1 rounded-lg transition-all ${
                filter === 'unread' ? 'bg-white text-emerald-800 shadow-xs' : 'text-slate-500 hover:text-slate-900'
              }`}
            >
              Unread ({unreadCount})
            </button>
            <button
              onClick={() => setFilter('critical')}
              className={`px-2.5 py-1 rounded-lg transition-all ${
                filter === 'critical' ? 'bg-white text-red-700 shadow-xs' : 'text-slate-500 hover:text-slate-900'
              }`}
            >
              Critical
            </button>
          </div>

          <button
            onClick={markAllRead}
            className="p-1.5 text-slate-500 hover:text-emerald-800 hover:bg-emerald-50 rounded-lg text-xs font-semibold flex items-center gap-1 transition-colors"
            title="Mark all alerts as read"
          >
            <CheckCheck className="h-4 w-4" />
            <span className="hidden sm:inline">Mark read</span>
          </button>
        </div>
      </div>

      {/* Alerts List */}
      <div className="divide-y divide-slate-100 mt-2">
        {filteredAlerts.length === 0 ? (
          <div className="py-8 text-center text-slate-400 text-xs">
            No alerts matching the selected filter.
          </div>
        ) : (
          filteredAlerts.map((alert) => (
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
                  <h4 className="text-sm font-bold text-slate-900">
                    {alert.title}
                  </h4>
                  {getUrgencyBadge(alert.severity)}
                  {!alert.read && (
                    <span className="h-2 w-2 rounded-full bg-red-500" />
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

      {/* Action Toast */}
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
    </div>
  );
};

export default AlertsPanel;

