'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { FieldFormModal } from '@/components/fields/FieldFormModal';
import { 
  Sprout, 
  Plus, 
  Search, 
  SlidersHorizontal, 
  Edit3, 
  Trash2, 
  Wifi, 
  WifiOff, 
  Droplet, 
  MapPin, 
  Layers, 
  Ruler, 
  AlertCircle,
  LayoutGrid,
  List,
  FileText
} from 'lucide-react';
import { Field } from '@/types';
import { INITIAL_FIELDS } from '@/lib/mockData';
import { fieldDataService } from '@/lib/fieldDataService';

export default function MyFieldsPage() {
  const [fields, setFields] = useState<Field[]>(INITIAL_FIELDS);
  const [searchQuery, setSearchQuery] = useState('');
  const [cropFilter, setCropFilter] = useState('all');
  const [viewMode, setViewMode] = useState<'grid' | 'table'>('grid');

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingField, setEditingField] = useState<Field | null>(null);
  const [fieldToDelete, setFieldToDelete] = useState<Field | null>(null);

  // Load from local storage and listen for updates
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

  const handleOpenAdd = () => {
    setEditingField(null);
    setIsModalOpen(true);
  };

  const handleOpenEdit = (field: Field) => {
    setEditingField(field);
    setIsModalOpen(true);
  };

  const handleSaveField = async (data: Partial<Field>) => {
    if (editingField) {
      await fieldDataService.saveFieldRemote({ ...editingField, ...data });
    } else {
      await fieldDataService.saveFieldRemote(data);
    }
    const updated = await fieldDataService.syncFieldsFromBackend();
    setFields(updated);
  };

  const confirmDelete = async () => {
    if (!fieldToDelete) return;
    await fieldDataService.deleteFieldRemote(fieldToDelete.id);
    const updated = await fieldDataService.syncFieldsFromBackend();
    setFields(updated);
    setFieldToDelete(null);
  };

  // Filter fields
  const filteredFields = fields.filter(f => {
    const matchesSearch = f.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          f.cropName.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          f.location.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          f.sensorId.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesCrop = cropFilter === 'all' || f.cropName.toLowerCase().includes(cropFilter.toLowerCase());
    return matchesSearch && matchesCrop;
  });

  return (
    <DashboardShell>
      <div className="space-y-6">
        {/* Header & Add Button */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 sm:p-6 rounded-2xl border border-emerald-900/10 shadow-soft">
          <div>
            <div className="flex items-center gap-2">
              <div className="h-9 w-9 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800">
                <Sprout className="h-5 w-5" />
              </div>
              <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
                My Agricultural Fields & Plots
              </h1>
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Configure field geometry, soil properties, crop growth stages, and IoT moisture nodes
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start sm:self-center">
            <Link
              href="/field-registration"
              className="flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-emerald-700/30 bg-emerald-50 text-emerald-800 hover:bg-emerald-100 text-xs font-bold transition-all shadow-xs"
            >
              <FileText className="h-4 w-4" />
              <span>Register Field (Full Form)</span>
            </Link>
            <button
              onClick={handleOpenAdd}
              className="flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white text-xs font-bold shadow-md shadow-emerald-950/20 transition-all transform active:scale-95"
            >
              <Plus className="h-4 w-4" />
              <span>Quick Add</span>
            </button>
          </div>
        </div>

        {/* Filter & Search Bar */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 bg-white p-4 rounded-2xl border border-slate-200 shadow-soft">
          <div className="flex-1 relative">
            <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by field name, crop, location or sensor ID..."
              className="w-full pl-10 pr-3.5 py-2 rounded-xl border border-slate-200 text-xs font-medium focus:outline-hidden focus:border-emerald-600 bg-slate-50/50"
            />
          </div>

          <div className="flex items-center gap-2">
            <select
              value={cropFilter}
              onChange={(e) => setCropFilter(e.target.value)}
              className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white focus:outline-hidden focus:border-emerald-600"
            >
              <option value="all">All Crops ({fields.length})</option>
              <option value="wheat">Wheat</option>
              <option value="cotton">Cotton</option>
              <option value="tomato">Tomato</option>
              <option value="pomegranate">Pomegranate</option>
              <option value="chilli">Chilli</option>
            </select>

            <div className="flex items-center border border-slate-200 rounded-xl p-1 bg-slate-50">
              <button
                onClick={() => setViewMode('grid')}
                className={`p-1.5 rounded-lg transition-colors ${
                  viewMode === 'grid' ? 'bg-white shadow-xs text-emerald-800' : 'text-slate-400 hover:text-slate-700'
                }`}
                title="Grid View"
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
              <button
                onClick={() => setViewMode('table')}
                className={`p-1.5 rounded-lg transition-colors ${
                  viewMode === 'table' ? 'bg-white shadow-xs text-emerald-800' : 'text-slate-400 hover:text-slate-700'
                }`}
                title="Table View"
              >
                <List className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>

        {/* View Mode: Grid Cards */}
        {viewMode === 'grid' ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {filteredFields.map((field) => (
              <div
                key={field.id}
                className="bg-white rounded-2xl border border-slate-200 p-5 shadow-soft hover:shadow-card transition-all flex flex-col justify-between"
              >
                <div>
                  {/* Card Header */}
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="text-[11px] font-bold text-emerald-800 bg-emerald-100/70 border border-emerald-200 px-2 py-0.5 rounded-md inline-block">
                        {field.cropName}
                      </span>
                      <h3 className="text-base font-bold text-slate-900 mt-1.5">
                        {field.name}
                      </h3>
                      <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                        <MapPin className="h-3 w-3 text-slate-400 shrink-0" />
                        <span className="truncate">{field.location}</span>
                      </p>
                    </div>

                    <div className="flex flex-col items-end gap-1">
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md border flex items-center gap-1 ${
                        field.sensorStatus === 'online'
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          : 'bg-amber-50 text-amber-700 border-amber-200'
                      }`}>
                        {field.sensorStatus === 'online' ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
                        {field.sensorStatus}
                      </span>
                      <span className="text-[10px] font-mono text-slate-400">{field.sensorId}</span>
                    </div>
                  </div>

                  {/* Attributes Matrix */}
                  <div className="grid grid-cols-2 gap-2 mt-4 text-xs">
                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <p className="text-[10px] font-bold text-slate-400 uppercase">Growth Stage</p>
                      <p className="font-semibold text-slate-800 mt-0.5">{field.growthStage}</p>
                    </div>
                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <p className="text-[10px] font-bold text-slate-400 uppercase">Field Area</p>
                      <p className="font-semibold text-slate-800 mt-0.5">{field.area} {field.areaUnit}</p>
                    </div>
                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <p className="text-[10px] font-bold text-slate-400 uppercase">Soil Type</p>
                      <p className="font-semibold text-slate-800 mt-0.5 truncate">{field.soilType}</p>
                    </div>
                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <p className="text-[10px] font-bold text-slate-400 uppercase">Moisture Range</p>
                      <p className="font-semibold text-emerald-800 mt-0.5">
                        {field.moistureThresholdMin}% - {field.moistureThresholdMax}%
                      </p>
                    </div>
                  </div>

                  {/* Live Status Pill */}
                  <div className="mt-4 p-3 rounded-xl bg-emerald-50/40 border border-emerald-100 flex items-center justify-between text-xs">
                    <span className="text-slate-600 flex items-center gap-1.5">
                      <Droplet className="h-4 w-4 text-emerald-700" />
                      Current Moisture
                    </span>
                    <span className="text-sm font-black text-slate-900">
                      {field.currentMoisture}%
                    </span>
                  </div>
                </div>

                {/* Footer Edit/Delete */}
                <div className="mt-5 pt-3 border-t border-slate-100 flex items-center justify-end gap-2">
                  <button
                    onClick={() => handleOpenEdit(field)}
                    className="px-3 py-1.5 rounded-xl text-xs font-semibold text-emerald-800 bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 flex items-center gap-1.5 transition-colors"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    <span>Edit Field</span>
                  </button>

                  <button
                    onClick={() => setFieldToDelete(field)}
                    className="p-1.5 rounded-xl text-slate-400 hover:text-red-600 hover:bg-red-50 border border-slate-200 transition-colors"
                    title="Delete field"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          /* Table View */
          <div className="bg-white rounded-2xl border border-slate-200 shadow-soft overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/70 text-slate-500 font-semibold uppercase text-[10px] tracking-wider">
                    <th className="py-3 px-4">Field Name</th>
                    <th className="py-3 px-4">Crop</th>
                    <th className="py-3 px-4">Location</th>
                    <th className="py-3 px-4">Area</th>
                    <th className="py-3 px-4">Growth Stage</th>
                    <th className="py-3 px-4">Soil Type</th>
                    <th className="py-3 px-4">Sensor Node</th>
                    <th className="py-3 px-4">Moisture Thresholds</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-medium text-slate-700">
                  {filteredFields.map((field) => (
                    <tr key={field.id} className="hover:bg-slate-50/60 transition-colors">
                      <td className="py-3.5 px-4 font-bold text-slate-900">{field.name}</td>
                      <td className="py-3.5 px-4">
                        <span className="font-semibold text-emerald-800 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                          {field.cropName}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-slate-600">{field.location}</td>
                      <td className="py-3.5 px-4">{field.area} {field.areaUnit}</td>
                      <td className="py-3.5 px-4">{field.growthStage}</td>
                      <td className="py-3.5 px-4">{field.soilType}</td>
                      <td className="py-3.5 px-4 font-mono text-[11px] text-slate-600">{field.sensorId}</td>
                      <td className="py-3.5 px-4 text-emerald-800 font-semibold">{field.moistureThresholdMin}% - {field.moistureThresholdMax}%</td>
                      <td className="py-3.5 px-4 text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            onClick={() => handleOpenEdit(field)}
                            className="p-1.5 text-slate-600 hover:text-emerald-800 hover:bg-emerald-50 rounded-lg transition-colors"
                          >
                            <Edit3 className="h-4 w-4" />
                          </button>
                          <button
                            onClick={() => setFieldToDelete(field)}
                            className="p-1.5 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Field Create/Edit Modal */}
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
              Are you sure you want to delete <strong>{fieldToDelete.name}</strong>? Telemetry logs for this plot will be unlinked.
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
    </DashboardShell>
  );
}

