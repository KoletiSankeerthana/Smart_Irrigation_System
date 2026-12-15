'use client';

import React, { useState, useEffect } from 'react';
import { X, Sprout, Check, Radio, MapPin, Layers, Ruler } from 'lucide-react';
import { Field, CropGrowthStage, SoilType } from '@/types';
import { CROP_PRESETS } from '@/lib/mockData';
import { useTranslation } from '@/lib/languageContext';

interface FieldFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSave: (fieldData: Partial<Field>) => void;
  initialData?: Field | null;
}

const GROWTH_STAGES: CropGrowthStage[] = [
  'Germination',
  'Vegetative',
  'Flowering',
  'Yield Formation',
  'Ripening / Maturity'
];

const SOIL_TYPES: SoilType[] = [
  'Black Cotton Soil',
  'Red Soil',
  'Alluvial Soil',
  'Sandy Loam',
  'Clay Loam',
  'Laterite Soil'
];

export const FieldFormModal: React.FC<FieldFormModalProps> = ({
  isOpen,
  onClose,
  onSave,
  initialData,
}) => {
  const { t, localizeCrop, localizeStage, localizeSoil } = useTranslation();
  const isEditing = !!initialData;

  const [name, setName] = useState('');
  const [cropName, setCropName] = useState('Wheat');
  const [cropType, setCropType] = useState('Cereal / Grain');
  const [location, setLocation] = useState('');
  const [gpsLatitude, setGpsLatitude] = useState('');
  const [gpsLongitude, setGpsLongitude] = useState('');
  const [area, setArea] = useState('3.5');
  const [areaUnit, setAreaUnit] = useState<'Acres' | 'Hectares'>('Acres');
  const [growthStage, setGrowthStage] = useState<CropGrowthStage>('Vegetative');
  const [soilType, setSoilType] = useState<SoilType>('Black Cotton Soil');
  const [sensorId, setSensorId] = useState('SENS-NODE-06');
  const [moistureMin, setMoistureMin] = useState(35);
  const [moistureMax, setMoistureMax] = useState(65);

  const [errors, setErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    if (initialData) {
      setName(initialData.name);
      setCropName(initialData.cropName);
      setCropType(initialData.cropType);
      setLocation(initialData.location);
      setGpsLatitude(
        initialData.gpsLatitude !== undefined
          ? String(initialData.gpsLatitude)
          : initialData.latitude !== undefined
            ? String(initialData.latitude)
            : ''
      );
      setGpsLongitude(
        initialData.gpsLongitude !== undefined
          ? String(initialData.gpsLongitude)
          : initialData.longitude !== undefined
            ? String(initialData.longitude)
            : ''
      );
      setArea(String(initialData.area));
      setAreaUnit(initialData.areaUnit);
      setGrowthStage(initialData.growthStage);
      setSoilType(initialData.soilType);
      setSensorId(initialData.sensorId);
      setMoistureMin(initialData.moistureThresholdMin);
      setMoistureMax(initialData.moistureThresholdMax);
    } else {
      setName('');
      setCropName('Wheat');
      setCropType('Cereal / Grain');
      setLocation('');
      setGpsLatitude('');
      setGpsLongitude('');
      setArea('3.5');
      setAreaUnit('Acres');
      setGrowthStage('Vegetative');
      setSoilType('Black Cotton Soil');
      setSensorId(`SENS-NODE-0${Math.floor(Math.random() * 9) + 1}`);
      setMoistureMin(35);
      setMoistureMax(65);
    }
    setErrors({});
  }, [initialData, isOpen]);

  const handleCropChange = (cropSelected: string) => {
    setCropName(cropSelected);
    const preset = CROP_PRESETS.find(c => c.name.toLowerCase().includes(cropSelected.toLowerCase()));
    if (preset) {
      setCropType(preset.type);
      setMoistureMin(preset.defaultMin);
      setMoistureMax(preset.defaultMax);
    }
  };

  const validate = () => {
    const newErrors: Record<string, string> = {};
    if (!name.trim()) newErrors.name = t.fields.errNameReq;
    if (!location.trim()) newErrors.location = t.fields.errLocReq;
    if (!area || isNaN(Number(area)) || Number(area) <= 0) {
      newErrors.area = t.fields.errAreaInvalid;
    }
    if (!sensorId.trim()) newErrors.sensorId = t.fields.errSensorReq;
    if (moistureMin >= moistureMax) {
      newErrors.threshold = t.fields.errThresholdOrder;
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    onSave({
      ...(initialData || {}),
      name,
      cropName,
      cropType,
      location,
      gpsLatitude: gpsLatitude.trim() ? Number(gpsLatitude) : undefined,
      gpsLongitude: gpsLongitude.trim() ? Number(gpsLongitude) : undefined,
      area: Number(area),
      areaUnit,
      growthStage,
      soilType,
      sensorId,
      moistureThresholdMin: Number(moistureMin),
      moistureThresholdMax: Number(moistureMax),
    });
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-3xl max-w-xl w-full shadow-2xl border border-slate-100 overflow-hidden animate-in fade-in zoom-in-95">
        {/* Modal Header */}
        <div className="px-6 py-4 bg-gradient-to-r from-emerald-800 to-teal-900 text-white flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-white/10 flex items-center justify-center">
              <Sprout className="h-5 w-5 text-emerald-300" />
            </div>
            <div>
              <h3 className="font-bold text-base">
                {isEditing ? t.fields.modalEditTitle : t.fields.modalCreateTitle}
              </h3>
              <p className="text-xs text-emerald-200">{t.fields.modalSubtitle}</p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-emerald-200 hover:text-white hover:bg-white/10 transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Modal Form */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4 max-h-[80vh] overflow-y-auto">
          {/* Field Name */}
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
              {t.fields.fieldNameLabel} <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t.fields.fieldNamePlaceholder}
              className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-medium focus:outline-hidden ${
                errors.name ? 'border-red-500 bg-red-50/30' : 'border-slate-300 focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600'
              }`}
            />
            {errors.name && <p className="text-red-500 text-xs mt-1">{errors.name}</p>}
          </div>

          {/* Crop Selection & Type */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                {t.fields.cropVarietyLabel} <span className="text-red-500">*</span>
              </label>
              <select
                value={cropName}
                onChange={(e) => handleCropChange(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
              >
                {CROP_PRESETS.map((c) => (
                  <option key={c.name} value={c.name}>
                    {localizeCrop(c.name)} ({c.type})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                {t.fields.cropVarietyLabel}
              </label>
              <input
                type="text"
                value={cropType}
                onChange={(e) => setCropType(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600 bg-slate-50"
              />
            </div>
          </div>

          {/* Location & Area */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="sm:col-span-2">
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                {t.fields.locationLabel} <span className="text-red-500">*</span>
              </label>
              <div className="relative">
                <MapPin className="h-4 w-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder={t.fields.locationPlaceholder}
                  className={`w-full pl-9 pr-3.5 py-2.5 rounded-xl border text-sm font-medium focus:outline-hidden ${
                    errors.location ? 'border-red-500 bg-red-50/30' : 'border-slate-300 focus:border-emerald-600'
                  }`}
                />
              </div>
              {errors.location && <p className="text-red-500 text-xs mt-1">{errors.location}</p>}
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                {t.fields.plotAreaLabel} <span className="text-red-500">*</span>
              </label>
              <div className="flex">
                <input
                  type="number"
                  step="0.1"
                  value={area}
                  onChange={(e) => setArea(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-l-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
                />
                <select
                  value={areaUnit}
                  onChange={(e) => setAreaUnit(e.target.value as any)}
                  className="bg-slate-100 border-y border-r border-slate-300 px-2 rounded-r-xl text-xs font-bold text-slate-600"
                >
                  <option value="Acres">{t.common.acres}</option>
                  <option value="Hectares">{t.common.hectares}</option>
                </select>
              </div>
              {errors.area && <p className="text-red-500 text-xs mt-1">{errors.area}</p>}
            </div>
          </div>

          {/* Optional GPS Coordinates */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                {t.fields.gpsLatLabel}
              </label>
              <input
                type="number"
                step="0.0001"
                min="-90"
                max="90"
                value={gpsLatitude}
                onChange={(e) => setGpsLatitude(e.target.value)}
                placeholder="15.4589"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-mono focus:outline-hidden focus:border-emerald-600"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                {t.fields.gpsLonLabel}
              </label>
              <input
                type="number"
                step="0.0001"
                min="-180"
                max="180"
                value={gpsLongitude}
                onChange={(e) => setGpsLongitude(e.target.value)}
                placeholder="75.0078"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-mono focus:outline-hidden focus:border-emerald-600"
              />
            </div>
          </div>

          {/* Growth Stage & Soil Type */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                {t.fields.growthStage}
              </label>
              <select
                value={growthStage}
                onChange={(e) => setGrowthStage(e.target.value as CropGrowthStage)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
              >
                {GROWTH_STAGES.map((stage) => (
                  <option key={stage} value={stage}>{localizeStage(stage)}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
                {t.fields.soilType}
              </label>
              <select
                value={soilType}
                onChange={(e) => setSoilType(e.target.value as SoilType)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium focus:outline-hidden focus:border-emerald-600"
              >
                {SOIL_TYPES.map((st) => (
                  <option key={st} value={st}>{localizeSoil(st)}</option>
                ))}
              </select>
            </div>
          </div>

          {/* Sensor ID Registration */}
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-1">
              {t.fields.sensorNodeIdLabel} <span className="text-red-500">*</span>
            </label>
            <div className="relative">
              <Radio className="h-4 w-4 text-emerald-700 absolute left-3 top-3" />
              <input
                type="text"
                value={sensorId}
                onChange={(e) => setSensorId(e.target.value)}
                placeholder="e.g. SENS-NODE-07"
                className={`w-full pl-9 pr-3.5 py-2.5 rounded-xl border text-sm font-mono font-medium focus:outline-hidden ${
                  errors.sensorId ? 'border-red-500' : 'border-slate-300 focus:border-emerald-600'
                }`}
              />
            </div>
            {errors.sensorId && <p className="text-red-500 text-xs mt-1">{errors.sensorId}</p>}
          </div>

          {/* Moisture Thresholds (Configurable per requirement) */}
          <div className="p-4 rounded-2xl bg-emerald-50/50 border border-emerald-200">
            <h4 className="text-xs font-bold text-emerald-950 uppercase tracking-wide flex items-center justify-between">
              <span>{t.fields.thresholdsTitle}</span>
            </h4>

            <div className="grid grid-cols-2 gap-4 mt-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t.fields.minThresholdLabel}: <span className="text-red-600 font-bold">{moistureMin}%</span>
                </label>
                <input
                  type="range"
                  min="15"
                  max="50"
                  value={moistureMin}
                  onChange={(e) => setMoistureMin(Number(e.target.value))}
                  className="w-full accent-red-600 cursor-pointer"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t.fields.maxThresholdLabel}: <span className="text-emerald-700 font-bold">{moistureMax}%</span>
                </label>
                <input
                  type="range"
                  min="55"
                  max="90"
                  value={moistureMax}
                  onChange={(e) => setMoistureMax(Number(e.target.value))}
                  className="w-full accent-emerald-600 cursor-pointer"
                />
              </div>
            </div>

            {errors.threshold && <p className="text-red-500 text-xs mt-2">{errors.threshold}</p>}
          </div>

          {/* Buttons */}
          <div className="pt-3 border-t border-slate-100 flex items-center justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              className="min-h-[44px] px-5 py-2.5 rounded-xl text-xs font-semibold text-slate-600 hover:bg-slate-100 transition-colors"
            >
              {t.actions.cancel}
            </button>
            <button
              type="submit"
              className="min-h-[44px] px-6 py-2.5 rounded-xl text-xs font-bold bg-emerald-800 hover:bg-emerald-900 text-white flex items-center gap-2 shadow-md shadow-emerald-950/20 transition-all"
            >
              <Check className="h-4 w-4" />
              <span>{isEditing ? t.common.saveChanges : t.fields.registerFieldPlot}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

