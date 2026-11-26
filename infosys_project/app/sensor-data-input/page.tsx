'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { 
  Radio, 
  Droplet, 
  Thermometer, 
  Calendar, 
  Clock, 
  Activity, 
  Check, 
  RotateCcw, 
  ArrowLeft, 
  CheckCircle2, 
  AlertCircle,
  Wind,
  Layers,
  Sparkles
} from 'lucide-react';
import { Sidebar } from '@/components/Sidebar';
import { Header } from '@/components/Header';
import { fieldDataService } from '@/lib/fieldDataService';
import { Field, SensorReadingRecord } from '@/types';

export default function SensorDataInputPage() {
  const router = useRouter();
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [fields, setFields] = useState<Field[]>([]);
  const [readings, setReadings] = useState<SensorReadingRecord[]>([]);

  // Form State
  const [selectedFieldId, setSelectedFieldId] = useState('');
  const [sensorId, setSensorId] = useState('');
  const [soilMoisture, setSoilMoisture] = useState<string>('45');
  const [soilTemperature, setSoilTemperature] = useState<string>('24');
  const [airTemperature, setAirTemperature] = useState<string>('28');
  const [soilPh, setSoilPh] = useState<string>('6.8');
  const [readingDate, setReadingDate] = useState('');
  const [readingTime, setReadingTime] = useState('');
  const [sensorStatus, setSensorStatus] = useState<'Online' | 'Offline'>('Online');
  const [notes, setNotes] = useState('');

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [successBanner, setSuccessBanner] = useState('');

  const loadData = () => {
    const loadedFields = fieldDataService.getFields();
    setFields(loadedFields);
    setReadings(fieldDataService.getSensorReadings());

    if (loadedFields.length > 0 && !selectedFieldId) {
      setSelectedFieldId(loadedFields[0].id);
      setSensorId(loadedFields[0].sensorId);
    }
  };

  useEffect(() => {
    const now = new Date();
    setReadingDate(now.toISOString().split('T')[0]);
    setReadingTime(now.toTimeString().slice(0, 5));
    loadData();
    fieldDataService.syncFieldsFromBackend().then((syncedFields) => {
      setFields(syncedFields);
      if (syncedFields.length > 0 && !selectedFieldId) {
        setSelectedFieldId(syncedFields[0].id);
        setSensorId(syncedFields[0].sensorId);
      }
    });
    const handleUpdate = () => loadData();
    window.addEventListener('krishijal_data_updated', handleUpdate);
    return () => window.removeEventListener('krishijal_data_updated', handleUpdate);
  }, []);

  // When field changes, auto-populate associated sensor ID
  const handleFieldChange = (fieldId: string) => {
    setSelectedFieldId(fieldId);
    const selected = fields.find(f => f.id === fieldId);
    if (selected) {
      setSensorId(selected.sensorId);
      // Pre-fill moisture with current moisture as reference
      setSoilMoisture(String(selected.currentMoisture));
    }
  };

  const resetForm = () => {
    if (fields.length > 0) {
      setSelectedFieldId(fields[0].id);
      setSensorId(fields[0].sensorId);
      setSoilMoisture(String(fields[0].currentMoisture));
    }
    setSoilTemperature('24');
    setAirTemperature('28');
    setSoilPh('6.8');
    setReadingDate(new Date().toISOString().split('T')[0]);
    const now = new Date();
    setReadingTime(now.toTimeString().slice(0, 5));
    setSensorStatus('Online');
    setNotes('');
    setErrors({});
  };

  const validate = () => {
    const err: Record<string, string> = {};

    if (!selectedFieldId) err.selectedFieldId = 'Please select a registered field';
    if (!sensorId.trim()) err.sensorId = 'Sensor ID is required';

    const moistureNum = Number(soilMoisture);
    if (soilMoisture === '' || isNaN(moistureNum)) {
      err.soilMoisture = 'Soil moisture is required';
    } else if (moistureNum < 0 || moistureNum > 100) {
      err.soilMoisture = 'Soil moisture must be between 0% and 100%';
    }

    const soilTempNum = Number(soilTemperature);
    if (soilTemperature === '' || isNaN(soilTempNum)) {
      err.soilTemperature = 'Soil temperature is required';
    }

    if (soilPh !== '') {
      const ph = Number(soilPh);
      if (isNaN(ph) || ph < 0 || ph > 14) {
        err.soilPh = 'Soil pH must be between 0.0 and 14.0';
      }
    }

    if (!readingDate) err.readingDate = 'Reading date is required';
    if (!readingTime) err.readingTime = 'Reading time is required';

    setErrors(err);
    return Object.keys(err).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    const selectedField = fields.find(f => f.id === selectedFieldId);
    const fieldName = selectedField ? selectedField.name : 'Unknown Field';

    const { synced, error } = await fieldDataService.submitSensorReadingRemote({
      fieldId: selectedFieldId,
      fieldName,
      sensorId,
      soilMoisture: Number(soilMoisture),
      soilTemperature: Number(soilTemperature),
      airTemperature: airTemperature ? Number(airTemperature) : undefined,
      soilPh: soilPh ? Number(soilPh) : undefined,
      readingDate,
      readingTime,
      sensorStatus,
      notes: notes || undefined,
    });

    const syncLabel = synced ? ' (Stored in PostgreSQL)' : error ? ` (Saved locally — ${error})` : ' (Saved locally)';
    setSuccessBanner(
      `Sensor reading for "${fieldName}" submitted successfully! Latest soil moisture updated to ${soilMoisture}% across dashboard.${syncLabel}`
    );

    loadData();

    setTimeout(() => {
      setSuccessBanner('');
    }, 6000);
  };

  return (
    <div className="min-h-screen bg-[#f8faf8] flex">
      {/* Sidebar */}
      <Sidebar 
        isOpen={isSidebarOpen} 
        onClose={() => setIsSidebarOpen(false)}
        activeTab="sensor-data-input"
      />

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0 lg:pl-72">
        <Header onMenuToggle={() => setIsSidebarOpen(true)} />

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-5xl mx-auto w-full space-y-6">
          {/* Top Title Bar */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-5 sm:p-6 rounded-2xl border border-emerald-900/10 shadow-soft">
            <div>
              <div className="flex items-center gap-2">
                <Link 
                  href="/"
                  className="p-1.5 rounded-lg text-slate-500 hover:text-emerald-800 hover:bg-emerald-50 transition-colors"
                  title="Back to Dashboard"
                >
                  <ArrowLeft className="h-5 w-5" />
                </Link>
                <div className="h-9 w-9 rounded-xl bg-teal-100 flex items-center justify-center text-teal-800">
                  <Radio className="h-5 w-5" />
                </div>
                <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
                  Sensor Data Input
                </h1>
              </div>
              <p className="text-xs text-slate-600 mt-1 pl-9">
                Log manual soil telemetry, capacitive moisture probe readings, and soil temperature for registered plots
              </p>
            </div>

            <div className="flex items-center gap-2 self-start sm:self-center">
              <Link
                href="/field-registration"
                className="px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-50 text-emerald-800 hover:bg-emerald-100 border border-emerald-200 transition-colors"
              >
                + Register New Field
              </Link>
            </div>
          </div>

          {/* Success Banner */}
          {successBanner && (
            <div className="p-4 rounded-2xl bg-emerald-50 border border-emerald-200 flex items-center gap-3 text-xs text-emerald-900 animate-in fade-in">
              <CheckCircle2 className="h-5 w-5 text-emerald-700 shrink-0" />
              <div className="font-semibold">{successBanner}</div>
            </div>
          )}

          {/* Sensor Input Form */}
          <div className="bg-white rounded-2xl border border-emerald-900/10 shadow-soft p-5 sm:p-7">
            <div className="pb-4 mb-5 border-b border-slate-100">
              <h2 className="text-base font-bold text-slate-900">
                Log Telemetry Reading
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Submitted readings immediately synchronize with dashboard moisture monitoring and irrigation advice
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-5">
              {/* Row 1: Field Selection & Auto-Associated Sensor ID */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Select Registered Field <span className="text-red-500">*</span>
                  </label>
                  <select
                    value={selectedFieldId}
                    onChange={(e) => handleFieldChange(e.target.value)}
                    className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden bg-white ${
                      errors.selectedFieldId ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                    }`}
                  >
                    {fields.length === 0 && (
                      <option value="">No fields registered yet</option>
                    )}
                    {fields.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.name} – {f.cropName} ({f.location})
                      </option>
                    ))}
                  </select>
                  {errors.selectedFieldId && <p className="text-red-500 text-xs mt-1">{errors.selectedFieldId}</p>}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Associated Sensor ID <span className="text-red-500">*</span>
                  </label>
                  <div className="relative">
                    <Radio className="h-4 w-4 text-emerald-700 absolute left-3.5 top-3" />
                    <input
                      type="text"
                      value={sensorId}
                      onChange={(e) => setSensorId(e.target.value)}
                      className={`w-full pl-10 pr-3.5 py-2.5 rounded-xl border text-sm font-mono font-medium text-slate-900 focus:outline-hidden ${
                        errors.sensorId ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600 bg-slate-50'
                      }`}
                    />
                  </div>
                  <span className="text-[10px] text-slate-400 mt-1 block">
                    Automatically fetched from registered field profile
                  </span>
                  {errors.sensorId && <p className="text-red-500 text-xs mt-1">{errors.sensorId}</p>}
                </div>
              </div>

              {/* Row 2: Soil Moisture (%) & Soil Temperature (°C) */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Soil Moisture Level (%) <span className="text-red-500">* (0 - 100%)</span>
                  </label>
                  <div className="relative">
                    <Droplet className="h-4 w-4 text-blue-600 absolute left-3.5 top-3" />
                    <input
                      type="number"
                      min="0"
                      max="100"
                      step="1"
                      value={soilMoisture}
                      onChange={(e) => setSoilMoisture(e.target.value)}
                      className={`w-full pl-10 pr-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${
                        errors.soilMoisture ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                    />
                  </div>
                  {/* Visual Moisture Condition Hint */}
                  <div className="mt-1 flex items-center justify-between text-[11px]">
                    <span className="text-slate-500">Moisture status:</span>
                    <span className={`font-bold ${
                      Number(soilMoisture) < 35 
                        ? 'text-red-600' 
                        : Number(soilMoisture) > 75 
                        ? 'text-blue-600' 
                        : 'text-emerald-700'
                    }`}>
                      {Number(soilMoisture) < 35 ? 'Low (Water Needed)' : Number(soilMoisture) > 75 ? 'High (Saturated)' : 'Optimal Level'}
                    </span>
                  </div>
                  {errors.soilMoisture && <p className="text-red-500 text-xs mt-1">{errors.soilMoisture}</p>}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Soil Temperature (°C) <span className="text-red-500">*</span>
                  </label>
                  <div className="relative">
                    <Thermometer className="h-4 w-4 text-amber-600 absolute left-3.5 top-3" />
                    <input
                      type="number"
                      step="0.5"
                      value={soilTemperature}
                      onChange={(e) => setSoilTemperature(e.target.value)}
                      className={`w-full pl-10 pr-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${
                        errors.soilTemperature ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                    />
                  </div>
                  {errors.soilTemperature && <p className="text-red-500 text-xs mt-1">{errors.soilTemperature}</p>}
                </div>
              </div>

              {/* Row 3: Optional Measurements - Air Temp & Soil pH */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Air Temperature (°C) <span className="text-slate-400 font-normal">(Optional)</span>
                  </label>
                  <div className="relative">
                    <Wind className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
                    <input
                      type="number"
                      step="0.5"
                      value={airTemperature}
                      onChange={(e) => setAirTemperature(e.target.value)}
                      className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Soil pH <span className="text-slate-400 font-normal">(Optional, 0.0 - 14.0)</span>
                  </label>
                  <div className="relative">
                    <Layers className="h-4 w-4 text-slate-500 absolute left-3.5 top-3" />
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      max="14"
                      value={soilPh}
                      onChange={(e) => setSoilPh(e.target.value)}
                      className={`w-full pl-10 pr-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${
                        errors.soilPh ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                    />
                  </div>
                  {errors.soilPh && <p className="text-red-500 text-xs mt-1">{errors.soilPh}</p>}
                </div>
              </div>

              {/* Row 4: Reading Date, Time, and Status */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Reading Date <span className="text-red-500">*</span>
                  </label>
                  <div className="relative">
                    <Calendar className="h-4 w-4 text-slate-500 absolute left-3.5 top-3 pointer-events-none" />
                    <input
                      type="date"
                      value={readingDate}
                      onChange={(e) => setReadingDate(e.target.value)}
                      className={`w-full pl-10 pr-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden bg-white ${
                        errors.readingDate ? 'border-red-500' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                    />
                  </div>
                  {errors.readingDate && <p className="text-red-500 text-xs mt-1">{errors.readingDate}</p>}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Reading Time <span className="text-red-500">*</span>
                  </label>
                  <div className="relative">
                    <Clock className="h-4 w-4 text-slate-500 absolute left-3.5 top-3 pointer-events-none" />
                    <input
                      type="time"
                      value={readingTime}
                      onChange={(e) => setReadingTime(e.target.value)}
                      className={`w-full pl-10 pr-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden bg-white ${
                        errors.readingTime ? 'border-red-500' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                    />
                  </div>
                  {errors.readingTime && <p className="text-red-500 text-xs mt-1">{errors.readingTime}</p>}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Sensor Status <span className="text-red-500">*</span>
                  </label>
                  <select
                    value={sensorStatus}
                    onChange={(e) => setSensorStatus(e.target.value as 'Online' | 'Offline')}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                  >
                    <option value="Online">Online (Connected)</option>
                    <option value="Offline">Offline (Battery/Signal Loss)</option>
                  </select>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="pt-4 border-t border-slate-100 flex flex-wrap items-center justify-end gap-3">
                <button
                  type="button"
                  onClick={resetForm}
                  className="px-5 py-2.5 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-100 border border-slate-300 flex items-center gap-1.5 transition-colors"
                >
                  <RotateCcw className="h-4 w-4" />
                  <span>Reset</span>
                </button>

                <button
                  type="button"
                  onClick={() => router.push('/')}
                  className="px-5 py-2.5 rounded-xl text-xs font-bold text-slate-600 hover:bg-slate-100 transition-colors"
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="px-6 py-2.5 rounded-xl text-xs font-bold bg-emerald-800 hover:bg-emerald-900 text-white shadow-md shadow-emerald-950/20 flex items-center gap-2 transition-all transform active:scale-95"
                >
                  <Check className="h-4 w-4" />
                  <span>Submit Sensor Data</span>
                </button>
              </div>
            </form>
          </div>

          {/* Previously Submitted Sensor Readings Table */}
          <div className="bg-white rounded-2xl border border-emerald-900/10 shadow-soft p-5 sm:p-6">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Previously Submitted Sensor Readings ({readings.length})
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Historical telemetry readings saved in current application data layer
                </p>
              </div>

              <span className="text-[11px] font-semibold text-slate-500 bg-slate-100 px-2.5 py-1 rounded-full">
                Frontend Data Layer (localStorage)
              </span>
            </div>

            <div className="overflow-x-auto mt-4">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/70 text-slate-500 font-bold uppercase text-[10px] tracking-wider">
                    <th className="py-3 px-3">Date & Time</th>
                    <th className="py-3 px-3">Field Name</th>
                    <th className="py-3 px-3">Sensor Node</th>
                    <th className="py-3 px-3">Soil Moisture</th>
                    <th className="py-3 px-3">Soil Temp</th>
                    <th className="py-3 px-3">Air Temp</th>
                    <th className="py-3 px-3">Soil pH</th>
                    <th className="py-3 px-3 text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-medium text-slate-700">
                  {readings.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50/60 transition-colors">
                      <td className="py-3 px-3 font-mono text-[11px] text-slate-600">
                        {r.readingDate} {r.readingTime}
                      </td>
                      <td className="py-3 px-3 font-bold text-slate-900">{r.fieldName}</td>
                      <td className="py-3 px-3 font-mono text-[11px] text-slate-600">{r.sensorId}</td>
                      <td className="py-3 px-3">
                        <span className={`px-2 py-0.5 rounded-full font-bold text-[10px] ${
                          r.soilMoisture < 35 
                            ? 'bg-red-100 text-red-800' 
                            : r.soilMoisture > 75 
                            ? 'bg-blue-100 text-blue-800' 
                            : 'bg-emerald-100 text-emerald-800'
                        }`}>
                          {r.soilMoisture}% VWC
                        </span>
                      </td>
                      <td className="py-3 px-3 font-semibold text-slate-800">{r.soilTemperature}°C</td>
                      <td className="py-3 px-3 text-slate-600">{r.airTemperature !== undefined ? `${r.airTemperature}°C` : '—'}</td>
                      <td className="py-3 px-3 font-mono text-slate-600">{r.soilPh !== undefined ? r.soilPh : '—'}</td>
                      <td className="py-3 px-3 text-right">
                        <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          r.sensorStatus === 'Online'
                            ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                            : 'bg-amber-50 text-amber-800 border border-amber-200'
                        }`}>
                          {r.sensorStatus}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}

