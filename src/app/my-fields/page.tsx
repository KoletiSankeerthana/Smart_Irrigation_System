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
import { fieldDataService } from '@/lib/fieldDataService';
import { formatReadingTimestamp, getFieldMoistureTier, isReadingStale } from '@/lib/moistureStatus';
import { useTranslation } from '@/lib/languageContext';

export default function MyFieldsPage() {
  const { t, localizeCrop, localizeStage, localizeSoil } = useTranslation();
  const [fields, setFields] = useState<Field[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [cropFilter, setCropFilter] = useState('all');
  const [viewMode, setViewMode] = useState<'grid' | 'table'>('grid');

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingField, setEditingField] = useState<Field | null>(null);
  const [fieldToDelete, setFieldToDelete] = useState<Field | null>(null);

  const loadFromBackend = async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const remote = await fieldDataService.fetchFieldsFromBackend();
      setFields(remote);
    } catch (err: any) {
      setLoadError(err?.message || 'Unable to sync fields from backend.');
      try {
        const stored = localStorage.getItem('krishijal_fields');
        if (stored) {
          setFields(JSON.parse(stored));
        }
      } catch {
        // Ignore invalid storage
      }
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadFromBackend();

    const syncLocal = () => {
      try {
        const stored = localStorage.getItem('krishijal_fields');
        if (stored) {
          setFields(JSON.parse(stored));
        }
      } catch (e) {
        console.error(e);
      }
    };

    window.addEventListener('krishijal_data_updated', syncLocal);
    return () => {
      window.removeEventListener('krishijal_data_updated', syncLocal);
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
    await loadFromBackend();
  };

  const confirmDelete = async () => {
    if (!fieldToDelete) return;
    await fieldDataService.deleteFieldRemote(fieldToDelete.id);
    await loadFromBackend();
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
                {t.fields.myFieldsTitle}
              </h1>
            </div>
            <p className="text-xs text-slate-500 mt-1">{t.fields.myFieldsSubtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start sm:self-center">
            <Link
              href="/field-registration"
              className="flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-emerald-700/30 bg-emerald-50 text-emerald-800 hover:bg-emerald-100 text-xs font-bold transition-all shadow-xs"
            >
              <FileText className="h-4 w-4" />
              <span>{t.fields.fullRegistrationLink}</span>
            </Link>
            <button
              onClick={handleOpenAdd}
              className="flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-800 to-teal-800 hover:from-emerald-900 hover:to-teal-900 text-white text-xs font-bold shadow-md shadow-emerald-950/20 transition-all transform active:scale-95"
            >
              <Plus className="h-4 w-4" />
              <span>{t.fields.quickAddBtn}</span>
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
              placeholder={t.fields.searchPlaceholder}
              className="w-full pl-10 pr-3.5 py-2 rounded-xl border border-slate-200 text-xs font-medium focus:outline-hidden focus:border-emerald-600 bg-slate-50/50"
            />
          </div>

          <div className="flex items-center gap-2">
            <select
              value={cropFilter}
              onChange={(e) => setCropFilter(e.target.value)}
              className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 bg-white focus:outline-hidden focus:border-emerald-600"
            >
              <option value="all">{t.fields.allCrops} ({fields.length})</option>
              <option value="rice">{localizeCrop('Rice')}</option>
              <option value="wheat">{localizeCrop('Wheat')}</option>
              <option value="cotton">{localizeCrop('Cotton')}</option>
              <option value="tomato">{localizeCrop('Tomato')}</option>
              <option value="maize">{localizeCrop('Maize')}</option>
            </select>

            <div className="flex items-center border border-slate-200 rounded-xl p-1 bg-slate-50">
              <button
                onClick={() => setViewMode('grid')}
                className={`p-1.5 rounded-lg transition-colors ${
                  viewMode === 'grid' ? 'bg-white shadow-xs text-emerald-800' : 'text-slate-400 hover:text-slate-700'
                }`}
                title={t.fields.gridView}
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
              <button
                onClick={() => setViewMode('table')}
                className={`p-1.5 rounded-lg transition-colors ${
                  viewMode === 'table' ? 'bg-white shadow-xs text-emerald-800' : 'text-slate-400 hover:text-slate-700'
                }`}
                title={t.fields.tableView}
              >
                <List className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>

        {/* Loading / Error Notices */}
        {loadError && (
          <div role="alert" className="p-3.5 rounded-2xl bg-amber-50 border border-amber-300 text-xs text-amber-950 flex items-center justify-between gap-2">
            <span>{t.common.cachedNoticeBody} ({loadError}).</span>
            <button
              type="button"
              onClick={loadFromBackend}
              className="min-h-[36px] px-3 py-1 rounded-lg bg-amber-700 text-white font-bold"
            >
              {t.common.retry}
            </button>
          </div>
        )}

        {/* View Mode: Grid Cards */}
        {isLoading && fields.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-600">
            {t.overview.loadingFields}
          </div>
        ) : filteredFields.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center space-y-3">
            <p className="text-sm font-semibold text-slate-700">{t.fields.noFilterMatch}</p>
            <button
              type="button"
              onClick={handleOpenAdd}
              className="min-h-[44px] px-4 py-2 rounded-xl bg-emerald-800 text-white text-xs font-bold"
            >
              {t.fields.registerFieldPlot}
            </button>
          </div>
        ) : viewMode === 'grid' ? (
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
                        {localizeCrop(field.cropName)}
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
                        {field.sensorStatus === 'online' ? t.fields.sensorOnline : t.fields.sensorOffline}
                      </span>
                      <span className="text-[10px] font-mono text-slate-400">{field.sensorId}</span>
                    </div>
                  </div>

                  {/* Attributes Matrix */}
                  <div className="grid grid-cols-2 gap-2 mt-4 text-xs">
                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <p className="text-[10px] font-bold text-slate-400 uppercase">{t.fields.growthStage}</p>
                      <p className="font-semibold text-slate-800 mt-0.5">{localizeStage(field.growthStage)}</p>
                    </div>
                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <p className="text-[10px] font-bold text-slate-400 uppercase">{t.fields.fieldArea}</p>
                      <p className="font-semibold text-slate-800 mt-0.5">
                        {field.area} {field.areaUnit === 'Hectares' ? t.common.hectares : t.common.acres}
                      </p>
                    </div>
                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <p className="text-[10px] font-bold text-slate-400 uppercase">{t.fields.soilType}</p>
                      <p className="font-semibold text-slate-800 mt-0.5 truncate">{localizeSoil(field.soilType)}</p>
                    </div>
                    <div className="bg-slate-50 p-2.5 rounded-xl border border-slate-100">
                      <p className="text-[10px] font-bold text-slate-400 uppercase">{t.fields.moistureRange}</p>
                      <p className="font-semibold text-emerald-800 mt-0.5">
                        {field.moistureThresholdMin}% - {field.moistureThresholdMax}%
                      </p>
                    </div>
                  </div>

                  {/* Live Status Pill */}
                  {(() => {
                    const tier = getFieldMoistureTier(field);
                    const stale = Boolean(
                      field.isStaleReading ??
                        isReadingStale(field.latestReadingTimestamp, field.sensorStatus)
                    );
                    const boxCls =
                      tier === 'critical'
                        ? 'bg-red-50 border-red-200 text-red-900'
                        : tier === 'warning'
                        ? 'bg-amber-50 border-amber-200 text-amber-900'
                        : tier === 'healthy'
                        ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                        : 'bg-slate-50 border-slate-200 text-slate-800';
                    return (
                      <div className={`mt-4 p-3 rounded-xl border space-y-1 text-xs ${boxCls}`}>
                        <div className="flex items-center justify-between">
                          <span className="flex items-center gap-1.5 font-semibold">
                            <Droplet className="h-4 w-4 shrink-0" />
                            {t.fields.currentMoisture}
                          </span>
                          <span className="text-sm font-black">
                            {field.hasReading === false ? '--' : `${field.currentMoisture}%`}
                          </span>
                        </div>
                        <div className="flex items-center justify-between text-[11px] opacity-90">
                          <span>
                            {field.hasReading === false
                              ? t.overview.noReadingYet
                              : `${t.overview.updatedLabel}: ${formatReadingTimestamp(field.latestReadingTimestamp)}`}
                          </span>
                          {stale && <span className="font-bold">{t.overview.staleNotLive}</span>}
                        </div>
                      </div>
                    );
                  })()}
                </div>

                {/* Footer Edit/Delete */}
                <div className="mt-5 pt-3 border-t border-slate-100 flex items-center justify-end gap-2">
                  <button
                    onClick={() => handleOpenEdit(field)}
                    className="min-h-[44px] px-3.5 py-2 rounded-xl text-xs font-semibold text-emerald-900 bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 flex items-center gap-1.5 transition-colors"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    <span>{t.fields.editFieldThresholds}</span>
                  </button>

                  <button
                    onClick={() => setFieldToDelete(field)}
                    className="min-h-[44px] min-w-[44px] p-2 rounded-xl text-slate-500 hover:text-red-700 hover:bg-red-50 border border-slate-200 transition-colors flex items-center justify-center"
                    aria-label={`Delete ${field.name}`}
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
                    <th className="py-3 px-4">{t.fields.fieldNameLabel}</th>
                    <th className="py-3 px-4">{t.fields.cropVarietyLabel}</th>
                    <th className="py-3 px-4">{t.fields.locationLabel}</th>
                    <th className="py-3 px-4">{t.fields.fieldArea}</th>
                    <th className="py-3 px-4">{t.fields.growthStage}</th>
                    <th className="py-3 px-4">{t.fields.soilType}</th>
                    <th className="py-3 px-4">{t.soil.sensorIdLabel}</th>
                    <th className="py-3 px-4">{t.fields.moistureRange}</th>
                    <th className="py-3 px-4 text-right">{t.actions.edit}</th>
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
            <h3 className="font-bold text-base text-slate-900">{t.fields.deleteTitle}</h3>
            <p className="text-xs text-slate-500 mt-1">
              {t.fields.deleteConfirmBody} (<strong>{fieldToDelete.name}</strong>)
            </p>

            <div className="flex items-center gap-2 mt-5">
              <button
                onClick={() => setFieldToDelete(null)}
                className="flex-1 py-2 px-3 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-50 transition-colors"
              >
                {t.actions.cancel}
              </button>
              <button
                onClick={confirmDelete}
                className="flex-1 py-2 px-3 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-bold transition-colors"
              >
                {t.actions.delete}
              </button>
            </div>
          </div>
        </div>
      )}
    </DashboardShell>
  );
}

