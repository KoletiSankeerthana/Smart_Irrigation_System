'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { 
  Sprout, 
  Radio, 
  AlertCircle, 
  Droplet, 
  Plus, 
  Search, 
  Filter, 
  Sparkles,
  RefreshCw,
  LayoutGrid,
  FileText
} from 'lucide-react';
import { Sidebar } from '@/components/Sidebar';
import { Header } from '@/components/Header';
import { StatCard } from '@/components/StatCard';
import { FieldCard } from '@/components/FieldCard';
import { SoilMoistureChart } from '@/components/SoilMoistureChart';
import { WeatherCard } from '@/components/WeatherCard';
import { IrrigationRecommendations } from '@/components/IrrigationRecommendations';
import { IrrigationSchedule } from '@/components/IrrigationSchedule';
import { AlertsPanel } from '@/components/AlertsPanel';
import { WaterUsageChart } from '@/components/WaterUsageChart';
import { FieldFormModal } from '@/components/fields/FieldFormModal';
import { INITIAL_FIELDS, INITIAL_WEATHER } from '@/lib/mockData';
import { fieldDataService } from '@/lib/fieldDataService';
import { Field } from '@/types';

export default function SmartIrrigationDashboardPage() {
  const [fields, setFields] = useState<Field[]>(INITIAL_FIELDS);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCropFilter, setSelectedCropFilter] = useState('all');
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [activeTab, setActiveTab] = useState('dashboard');

  // Modal states
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingField, setEditingField] = useState<Field | null>(null);
  const [fieldToDelete, setFieldToDelete] = useState<Field | null>(null);
  const [irrigatingId, setIrrigatingId] = useState<string | null>(null);

  // Sync with localStorage & listen for data updates from registration/sensor forms
  useEffect(() => {
    const loadFields = () => {
      try {
        const stored = localStorage.getItem('krishijal_fields');
        if (stored) {
          setFields(JSON.parse(stored));
        } else {
          localStorage.setItem('krishijal_fields', JSON.stringify(INITIAL_FIELDS));
        }
      } catch (e) {
        console.error(e);
      }
    };

    loadFields();
    fieldDataService.syncFieldsFromBackend().then(setFields);

    window.addEventListener('krishijal_data_updated', loadFields);
    return () => {
      window.removeEventListener('krishijal_data_updated', loadFields);
    };
  }, []);

  const saveFields = (newFields: Field[]) => {
    setFields(newFields);
    try {
      localStorage.setItem('krishijal_fields', JSON.stringify(newFields));
    } catch (e) {
      console.error(e);
    }
  };

  // Add / Edit field handlers
  const handleOpenAdd = () => {
    setEditingField(null);
    setIsModalOpen(true);
  };

  const handleOpenEdit = (field: Field) => {
    setEditingField(field);
    setIsModalOpen(true);
  };

  const handleSaveField = (data: Partial<Field>) => {
    if (editingField) {
      const updated = fields.map(f => f.id === editingField.id ? { ...f, ...data } as Field : f);
      saveFields(updated);
    } else {
      const newField: Field = {
        id: 'fld-' + Date.now(),
        name: data.name || 'Field ' + (fields.length + 1),
        cropName: data.cropName || 'Wheat',
        cropType: data.cropType || 'Cereal / Grain',
        location: data.location || 'Sector Ridge',
        area: Number(data.area) || 3.0,
        areaUnit: data.areaUnit || 'Acres',
        growthStage: data.growthStage || 'Vegetative',
        soilType: data.soilType || 'Black Cotton Soil',
        sensorId: data.sensorId || `SENS-NODE-0${fields.length + 1}`,
        sensorStatus: 'online',
        currentMoisture: 45,
        moistureThresholdMin: data.moistureThresholdMin || 35,
        moistureThresholdMax: data.moistureThresholdMax || 65,
        moistureStatus: 'moderate',
        lastUpdated: 'Just now',
        irrigationStatus: 'idle',
        waterQuantityTodayLiters: 0,
      };
      saveFields([...fields, newField]);
    }
    setIsModalOpen(false);
  };

  const handleDeleteField = (field: Field) => {
    setFieldToDelete(field);
  };

  const confirmDelete = () => {
    if (!fieldToDelete) return;
    const updated = fields.filter(f => f.id !== fieldToDelete.id);
    saveFields(updated);
    setFieldToDelete(null);
  };

  // Quick Irrigate Simulation
  const handleQuickIrrigate = (fieldId: string) => {
    setIrrigatingId(fieldId);
    setTimeout(() => {
      const updated = fields.map(f => {
        if (f.id === fieldId) {
          const newMoisture = Math.min(f.currentMoisture + 18, f.moistureThresholdMax);
          return {
            ...f,
            currentMoisture: newMoisture,
            moistureStatus: newMoisture >= f.moistureThresholdMin ? ('sufficient' as const) : ('moderate' as const),
            irrigationStatus: 'irrigating' as const,
            waterQuantityTodayLiters: (f.waterQuantityTodayLiters || 0) + 500,
            lastUpdated: 'Just now (Irrigated)',
          };
        }
        return f;
      });
      saveFields(updated);
      setIrrigatingId(null);
    }, 1000);
  };

  // Summary Metrics
  const totalFields = fields.length;
  const activeSensors = fields.filter(f => f.sensorStatus === 'online').length;
  const fieldsNeedingWater = fields.filter(f => f.currentMoisture < f.moistureThresholdMin).length;
  const totalWaterUsedLiters = fields.reduce((acc, f) => acc + (f.waterQuantityTodayLiters || 0), 0);

  // Filtered fields
  const filteredFields = fields.filter(f => {
    const matchesSearch = f.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          f.cropName.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          f.location.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          f.sensorId.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesCrop = selectedCropFilter === 'all' || f.cropName.toLowerCase().includes(selectedCropFilter.toLowerCase());
    return matchesSearch && matchesCrop;
  });

  return (
    <div className="min-h-screen bg-[#f8faf8] flex">
      {/* 2. Sidebar Navigation */}
      <Sidebar 
        isOpen={isSidebarOpen} 
        onClose={() => setIsSidebarOpen(false)}
        activeTab={activeTab}
        onTabChange={(tab) => setActiveTab(tab)}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 lg:pl-72">
        {/* Top Header */}
        <Header onMenuToggle={() => setIsSidebarOpen(true)} />

        {/* Main Dashboard Body */}
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl mx-auto w-full space-y-6">
          {/* 3. Dashboard Overview Welcome Header */}
          <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
                  Welcome back, Farmer!
                </h1>
                <span className="inline-flex items-center gap-1 text-[11px] font-bold bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full border border-emerald-200">
                  <Sparkles className="h-3 w-3 text-emerald-600" />
                  Farm Online
                </span>
              </div>
              <p className="text-xs sm:text-sm text-slate-600 font-medium mt-1">
                Monitor your fields, track soil conditions, and make smarter irrigation decisions.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2 self-start md:self-center">
              <Link
                href="/field-registration"
                className="flex items-center gap-2 px-3.5 py-2.5 rounded-xl border border-emerald-700/30 bg-emerald-50 text-emerald-800 hover:bg-emerald-100 text-xs font-bold transition-all shadow-xs"
              >
                <FileText className="h-4 w-4" />
                <span>Register Field</span>
              </Link>
              <Link
                href="/sensor-data-input"
                className="flex items-center gap-2 px-3.5 py-2.5 rounded-xl border border-teal-700/30 bg-teal-50 text-teal-800 hover:bg-teal-100 text-xs font-bold transition-all shadow-xs"
              >
                <Radio className="h-4 w-4" />
                <span>Enter Sensor Data</span>
              </Link>
              <button
                onClick={handleOpenAdd}
                className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white text-xs font-bold shadow-md shadow-emerald-950/20 transition-all transform active:scale-95"
              >
                <Plus className="h-4 w-4" />
                <span>Add Quick Field</span>
              </button>
            </div>
          </div>

          {/* 3. Four Summary Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              title="Total Fields"
              value={totalFields}
              unit="Plots"
              description="Registered agricultural plots"
              icon={Sprout}
              badge="Active Season"
              badgeType="success"
              iconBgColor="bg-emerald-800 text-white"
            />

            <StatCard
              title="Active Sensors"
              value={`${activeSensors}/${totalFields}`}
              unit="Nodes"
              description="Connected IoT telemetry nodes"
              icon={Radio}
              badge="100% Online"
              badgeType="info"
              iconBgColor="bg-teal-700 text-white"
            />

            <StatCard
              title="Fields Requiring Irrigation"
              value={fieldsNeedingWater}
              unit="Plots"
              description={fieldsNeedingWater > 0 ? "Soil moisture below threshold" : "All fields at optimal moisture"}
              icon={AlertCircle}
              badge={fieldsNeedingWater > 0 ? "Action Required" : "Optimal"}
              badgeType={fieldsNeedingWater > 0 ? "critical" : "success"}
              iconBgColor={fieldsNeedingWater > 0 ? "bg-amber-600 text-white" : "bg-emerald-700 text-white"}
            />

            <StatCard
              title="Total Water Used"
              value={(totalWaterUsedLiters / 1000).toFixed(1)}
              unit="k Liters"
              description="~9,950 L conserved this week vs flood"
              icon={Droplet}
              badge="34% Saved"
              badgeType="success"
              iconBgColor="bg-blue-700 text-white"
            />
          </div>

          {/* 4. My Fields Section */}
          <section className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
                    <Sprout className="h-5 w-5 text-emerald-800" />
                    My Fields
                  </h2>
                  <span className="text-[11px] font-bold bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full border border-emerald-200">
                    {fields.length} Plots
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  Agricultural field cards featuring real-time soil moisture, telemetry health, and crop growth stages
                </p>
              </div>

              {/* Search & Filter Controls */}
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative">
                  <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search field or crop..."
                    className="pl-8 pr-3 py-1.5 rounded-xl border border-slate-200 text-xs focus:outline-hidden focus:border-emerald-600 bg-slate-50"
                  />
                </div>

                <select
                  value={selectedCropFilter}
                  onChange={(e) => setSelectedCropFilter(e.target.value)}
                  className="px-2.5 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white focus:outline-hidden"
                >
                  <option value="all">All Crops</option>
                  <option value="rice">Rice</option>
                  <option value="wheat">Wheat</option>
                  <option value="cotton">Cotton</option>
                </select>

                <Link
                  href="/field-registration"
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold transition-colors shadow-xs"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Register Field</span>
                </Link>
              </div>
            </div>

            {/* Field Cards Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 mt-5">
              {filteredFields.map((field) => (
                <FieldCard
                  key={field.id}
                  field={field}
                  onEdit={handleOpenEdit}
                  onDelete={handleDeleteField}
                  onQuickIrrigate={handleQuickIrrigate}
                  isIrrigating={irrigatingId === field.id}
                />
              ))}
            </div>
          </section>

          {/* 7. Smart Irrigation Recommendations (AI-Based) */}
          <IrrigationRecommendations onTriggerIrrigation={handleQuickIrrigate} />

          {/* 5. Soil Moisture Monitoring (7-Day Recharts Trend) */}
          <SoilMoistureChart fields={fields} />

          {/* 6. Weather Forecast & Microclimate */}
          <WeatherCard weather={INITIAL_WEATHER} />

          {/* 8. Irrigation Schedule Table */}
          <IrrigationSchedule />

          {/* 10. Water Usage Analytics (Recharts Bar Chart) */}
          <WaterUsageChart />

          {/* 9. Alerts and Notifications Panel */}
          <AlertsPanel />
        </main>
      </div>

      {/* Add / Edit Field Modal */}
      <FieldFormModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onSave={handleSaveField}
        initialData={editingField}
      />

      {/* Delete Confirmation Modal */}
      {fieldToDelete && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl p-6 max-w-sm w-full shadow-2xl border border-slate-100 text-center animate-in fade-in zoom-in-95">
            <div className="h-12 w-12 rounded-2xl bg-red-100 text-red-600 mx-auto flex items-center justify-center mb-3">
              <AlertCircle className="h-6 w-6" />
            </div>
            <h3 className="font-bold text-base text-slate-900">Delete Field Plot?</h3>
            <p className="text-xs text-slate-500 mt-1">
              Are you sure you want to remove <strong>{fieldToDelete.name}</strong>? Telemetry history for this plot will be unlinked.
            </p>

            <div className="flex items-center gap-2 mt-5">
              <button
                onClick={() => setFieldToDelete(null)}
                className="flex-1 py-2 px-3 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-50 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={confirmDelete}
                className="flex-1 py-2 px-3 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-bold transition-colors"
              >
                Yes, Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
