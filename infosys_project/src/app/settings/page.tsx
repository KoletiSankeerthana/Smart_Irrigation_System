'use client';

import React, { useState } from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { useAuth } from '@/lib/authContext';
import { 
  Settings, 
  User, 
  Languages, 
  Bell, 
  Radio, 
  Check, 
  ShieldCheck, 
  Sparkles 
} from 'lucide-react';
import { LanguageCode } from '@/types';

export default function SettingsPage() {
  const { user, updateLanguage, updateUserProfile } = useAuth();

  const [fullName, setFullName] = useState(user?.fullName || 'Rajesh Patel');
  const [email, setEmail] = useState(user?.email || 'rajesh.farmer@example.com');
  const [mobile, setMobile] = useState(user?.mobile || '9876543210');
  const [state, setState] = useState(user?.state || 'Karnataka');
  const [district, setDistrict] = useState(user?.district || 'Dharwad');

  const [saveSuccess, setSaveSuccess] = useState(false);
  const [pushAlerts, setPushAlerts] = useState(true);
  const [smsCriticalAlerts, setSmsCriticalAlerts] = useState(true);

  const handleSaveProfile = (e: React.FormEvent) => {
    e.preventDefault();
    updateUserProfile({ fullName, email, mobile, state, district });
    setSaveSuccess(true);
    setTimeout(() => setSaveSuccess(false), 2500);
  };

  return (
    <DashboardShell>
      <div className="space-y-6 max-w-4xl">
        <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
          <div className="flex items-center gap-2">
            <div className="h-9 w-9 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800">
              <Settings className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
                Farmer Profile & Platform Settings
              </h1>
              <p className="text-xs text-slate-500 mt-0.5">
                Manage your credentials, regional language preferences, and notification triggers
              </p>
            </div>
          </div>
        </div>

        {/* Language Selection Card (Sarvam AI Ready) */}
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-soft">
          <div className="flex items-center justify-between pb-4 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <Languages className="h-5 w-5 text-emerald-800" />
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Regional Language (Sarvam AI Translation Ready)
                </h2>
                <p className="text-xs text-slate-500">
                  Switch entire application interface between English, Hindi and Kannada
                </p>
              </div>
            </div>

            <span className="text-[11px] font-semibold bg-purple-100 text-purple-800 px-2.5 py-0.5 rounded-full border border-purple-200">
              Sarvam AI Indic LLM
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mt-4">
            {[
              { code: 'en', name: 'English', desc: 'Standard Technical Terminology' },
              { code: 'hi', name: 'हिन्दी (Hindi)', desc: 'कृषि और मौसम शब्दावली' },
              { code: 'kn', name: 'ಕನ್ನಡ (Kannada)', desc: 'ರೈತರ ಸ್ಥಳೀಯ ಭಾಷೆ' },
            ].map(l => (
              <button
                key={l.code}
                onClick={() => updateLanguage(l.code as LanguageCode)}
                className={`p-4 rounded-xl border text-left transition-all ${
                  user?.preferredLanguage === l.code
                    ? 'border-emerald-700 bg-emerald-50 text-emerald-950 ring-2 ring-emerald-600 shadow-xs'
                    : 'border-slate-200 hover:bg-slate-50 text-slate-700'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold text-sm">{l.name}</span>
                  {user?.preferredLanguage === l.code && (
                    <Check className="h-4 w-4 text-emerald-700" />
                  )}
                </div>
                <p className="text-[11px] text-slate-500 mt-1">{l.desc}</p>
              </button>
            ))}
          </div>
        </div>

        {/* Profile Details Form */}
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-soft">
          <div className="pb-4 border-b border-slate-100">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <User className="h-5 w-5 text-emerald-800" />
              Farmer Contact Information
            </h2>
            <p className="text-xs text-slate-500">
              Used for critical SMS alerts, valve failover notifications, and agricultural extension reports
            </p>
          </div>

          {saveSuccess && (
            <div className="mt-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-semibold flex items-center gap-2">
              <Check className="h-4 w-4 text-emerald-600" />
              <span>Profile details updated successfully!</span>
            </div>
          )}

          <form onSubmit={handleSaveProfile} className="space-y-4 mt-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">Full Name</label>
                <input
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">Email Address</label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">Mobile Number</label>
                <input
                  type="text"
                  value={mobile}
                  onChange={(e) => setMobile(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">State</label>
                <input
                  type="text"
                  value={state}
                  onChange={(e) => setState(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 uppercase mb-1">District</label>
                <input
                  type="text"
                  value={district}
                  onChange={(e) => setDistrict(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
              </div>
            </div>

            <div className="pt-2">
              <button
                type="submit"
                className="px-6 py-2.5 rounded-xl text-xs font-bold bg-emerald-800 hover:bg-emerald-900 text-white transition-all shadow-md shadow-emerald-950/20"
              >
                Save Profile Changes
              </button>
            </div>
          </form>
        </div>

        {/* Notifications and Alert Toggles */}
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-soft">
          <div className="pb-4 border-b border-slate-100 flex items-center gap-2">
            <Bell className="h-5 w-5 text-emerald-800" />
            <div>
              <h2 className="text-base font-bold text-slate-900">Notification Triggers</h2>
              <p className="text-xs text-slate-500">Configure how and when you receive smart irrigation notifications</p>
            </div>
          </div>

          <div className="divide-y divide-slate-100 mt-2">
            <div className="py-3.5 flex items-center justify-between">
              <div>
                <p className="text-xs font-bold text-slate-800">Critical Low Moisture Alerts</p>
                <p className="text-[11px] text-slate-500">Send instant browser notification when soil moisture falls below threshold</p>
              </div>
              <input
                type="checkbox"
                checked={pushAlerts}
                onChange={(e) => setPushAlerts(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-emerald-700 accent-emerald-700"
              />
            </div>

            <div className="py-3.5 flex items-center justify-between">
              <div>
                <p className="text-xs font-bold text-slate-800">SMS Water Valve Failover Alerts</p>
                <p className="text-[11px] text-slate-500">Send emergency SMS if an automated solenoid valve fails to shut off</p>
              </div>
              <input
                type="checkbox"
                checked={smsCriticalAlerts}
                onChange={(e) => setSmsCriticalAlerts(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-emerald-700 accent-emerald-700"
              />
            </div>
          </div>
        </div>
      </div>
    </DashboardShell>
  );
}

