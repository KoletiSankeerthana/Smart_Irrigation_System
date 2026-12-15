'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  Sprout,
  User,
  Phone,
  Mail,
  MapPin,
  Layers,
  Calendar,
  Radio,
  Check,
  AlertCircle,
  Search,
  Edit3,
  Trash2,
  ArrowLeft,
  RotateCcw,
  CheckCircle2,
  List,
  LayoutGrid
} from 'lucide-react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { useTranslation } from '@/lib/languageContext';
import { fieldDataService } from '@/lib/fieldDataService';
import { INDIAN_STATES_DISTRICTS } from '@/lib/mockData';
import { Field, CropGrowthStage, SoilType } from '@/types';

const SOIL_OPTIONS: SoilType[] = ['Clay', 'Sandy', 'Loamy', 'Black Soil', 'Red Soil'];
const CROP_OPTIONS = ['Rice', 'Wheat', 'Cotton', 'Maize', 'Sugarcane', 'Other'];
const GROWTH_STAGE_OPTIONS: CropGrowthStage[] = ['Seedling', 'Vegetative', 'Flowering', 'Maturity'];

export default function FieldRegistrationPage() {
  const router = useRouter();
  const { t } = useTranslation();
  const [fields, setFields] = useState<Field[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [fieldToDelete, setFieldToDelete] = useState<Field | null>(null);
  const [successMessage, setSuccessMessage] = useState('');

  // Form Fields State
  // Farmer Info
  const [farmerName, setFarmerName] = useState('Rajesh Patel');
  const [mobileNumber, setMobileNumber] = useState('9876543210');
  const [emailAddress, setEmailAddress] = useState('demo.farmer@example.com');

  // Farm & Field Info
  const [farmName, setFarmName] = useState('');
  const [fieldName, setFieldName] = useState('');
  const [fieldLocation, setFieldLocation] = useState('');
  const [state, setState] = useState('Karnataka');
  const [district, setDistrict] = useState('Dharwad');
  const [village, setVillage] = useState('');
  const [gpsLatitude, setGpsLatitude] = useState('');
  const [gpsLongitude, setGpsLongitude] = useState('');
  const [totalAreaAcres, setTotalAreaAcres] = useState('');
  const [soilType, setSoilType] = useState<SoilType>('Black Soil');
  const [cropType, setCropType] = useState('Wheat');
  const [cropVariety, setCropVariety] = useState('');
  const [sowingDate, setSowingDate] = useState('');
  const [growthStage, setGrowthStage] = useState<CropGrowthStage>('Vegetative');

  // Sensor Info
  const [sensorId, setSensorId] = useState('');
  const [sensorType, setSensorType] = useState('Capacitive Soil Moisture Probe');
  const [sensorInstallationDate, setSensorInstallationDate] = useState('');
  const [sensorLocationInField, setSensorLocationInField] = useState('Center Zone (Depth 30cm)');

  const [errors, setErrors] = useState<Record<string, string>>({});

  // Load fields
  const loadFields = () => {
    setFields(fieldDataService.getFields());
  };

  useEffect(() => {
    loadFields();
    fieldDataService.syncFieldsFromBackend().then(setFields);
    const today = new Date().toISOString().split('T')[0];
    setSowingDate(today);
    setSensorInstallationDate(today);
    const handleUpdate = () => loadFields();
    window.addEventListener('krishijal_data_updated', handleUpdate);
    return () => window.removeEventListener('krishijal_data_updated', handleUpdate);
  }, []);

  const handleStateChange = (newState: string) => {
    setState(newState);
    const districts = INDIAN_STATES_DISTRICTS[newState] || [];
    setDistrict(districts[0] || '');
  };

  const resetForm = () => {
    setEditingId(null);
    setFarmName('');
    setFieldName('');
    setFieldLocation('');
    setVillage('');
    setGpsLatitude('');
    setGpsLongitude('');
    setTotalAreaAcres('');
    setSoilType('Black Soil');
    setCropType('Wheat');
    setCropVariety('');
    setSowingDate(new Date().toISOString().split('T')[0]);
    setGrowthStage('Vegetative');
    setSensorId('');
    setSensorType('Capacitive Soil Moisture Probe');
    setSensorInstallationDate(new Date().toISOString().split('T')[0]);
    setSensorLocationInField('Center Zone (Depth 30cm)');
    setErrors({});
  };

  const handleEdit = (field: Field) => {
    setEditingId(field.id);
    setFarmerName(field.farmerName || 'Rajesh Patel');
    setMobileNumber(field.mobileNumber || '9876543210');
    setEmailAddress(field.emailAddress || 'demo.farmer@example.com');
    setFarmName(field.farmName || 'Green Field Farm');
    setFieldName(field.name);
    setFieldLocation(field.location);
    setState(field.state || 'Karnataka');
    setDistrict(field.district || 'Dharwad');
    setVillage(field.village || '');
    setGpsLatitude(
      field.gpsLatitude !== undefined
        ? String(field.gpsLatitude)
        : field.latitude !== undefined
          ? String(field.latitude)
          : ''
    );
    setGpsLongitude(
      field.gpsLongitude !== undefined
        ? String(field.gpsLongitude)
        : field.longitude !== undefined
          ? String(field.longitude)
          : ''
    );
    setTotalAreaAcres(String(field.area));
    setSoilType(field.soilType || 'Black Soil');
    setCropType(field.cropType || 'Wheat');
    setCropVariety(field.cropVariety || '');
    setSowingDate(field.sowingDate || new Date().toISOString().split('T')[0]);
    setGrowthStage(field.growthStage || 'Vegetative');
    setSensorId(field.sensorId);
    setSensorType(field.sensorType || 'Capacitive Soil Moisture Probe');
    setSensorInstallationDate(field.sensorInstallationDate || new Date().toISOString().split('T')[0]);
    setSensorLocationInField(field.sensorLocationInField || 'Center Zone');
    setErrors({});
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const validate = () => {
    const err: Record<string, string> = {};

    if (!farmerName.trim()) err.farmerName = 'Farmer name is required';

    if (!mobileNumber.trim()) {
      err.mobileNumber = 'Mobile number is required';
    } else if (!/^[6-9]\d{9}$/.test(mobileNumber.replace(/\s+/g, ''))) {
      err.mobileNumber = 'Please enter a valid 10-digit Indian mobile number';
    }

    if (!emailAddress.trim()) {
      err.emailAddress = 'Email address is required';
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(emailAddress)) {
      err.emailAddress = 'Please enter a valid email address';
    }

    if (!fieldName.trim()) err.fieldName = 'Field Name or Field ID is required';
    if (!farmName.trim()) err.farmName = 'Farm Name is required';
    if (!fieldLocation.trim()) err.fieldLocation = 'Field location is required';
    if (!village.trim()) err.village = 'Village name is required';

    if (!totalAreaAcres || isNaN(Number(totalAreaAcres)) || Number(totalAreaAcres) <= 0) {
      err.totalAreaAcres = 'Enter a valid positive field area (e.g. 3.5)';
    }

    if (!cropType) err.cropType = 'Please select crop type';
    if (!sensorId.trim()) err.sensorId = 'Sensor ID is required (e.g. SENS-WHEAT-05)';

    setErrors(err);
    return Object.keys(err).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    const { field: registered, synced, error } = await fieldDataService.saveFieldRemote({
      id: editingId || undefined,
      name: fieldName,
      cropName: cropVariety ? `${cropType} (${cropVariety})` : cropType,
      cropType,
      location: `${village}, ${district}`,
      area: Number(totalAreaAcres),
      areaUnit: 'Acres',
      growthStage,
      soilType,
      sensorId,
      farmerName,
      mobileNumber,
      emailAddress,
      farmName,
      state,
      district,
      village,
      gpsLatitude: gpsLatitude.trim() ? Number(gpsLatitude) : undefined,
      gpsLongitude: gpsLongitude.trim() ? Number(gpsLongitude) : undefined,
      cropVariety,
      sowingDate,
      sensorType,
      sensorInstallationDate,
      sensorLocationInField,
    });

    const syncLabel = synced ? ' (Saved to PostgreSQL)' : error ? ` (Saved locally — ${error})` : ' (Saved locally)';
    setSuccessMessage(
      editingId
        ? `Field details for "${registered.name}" updated successfully.${syncLabel}`
        : `Field "${registered.name}" successfully registered!${syncLabel}`
    );
    resetForm();
    loadFields();

    setTimeout(() => {
      setSuccessMessage('');
    }, 5000);
  };

  const confirmDelete = async () => {
    if (!fieldToDelete) return;
    await fieldDataService.deleteFieldRemote(fieldToDelete.id);
    const removedName = fieldToDelete.name;
    setFieldToDelete(null);
    loadFields();
    setSuccessMessage(`Field "${removedName}" was removed.`);
    setTimeout(() => setSuccessMessage(''), 4000);
  };

  const filteredFields = fields.filter(f =>
    f.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
    f.cropName.toLowerCase().includes(searchQuery.toLowerCase()) ||
    f.location.toLowerCase().includes(searchQuery.toLowerCase()) ||
    f.sensorId.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <DashboardShell>
      <div className="max-w-6xl mx-auto w-full space-y-6">
        {/* Page Title & Back */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-5 sm:p-6 rounded-2xl border border-emerald-900/10 shadow-soft">
          <div>
            <div className="flex items-center gap-2">
              <Link
                href="/"
                className="p-1.5 rounded-lg text-slate-500 hover:text-emerald-800 hover:bg-emerald-50 transition-colors"
                title={t.fields.backToDashboard}
              >
                <ArrowLeft className="h-5 w-5" />
              </Link>
              <div className="h-9 w-9 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800">
                <Sprout className="h-5 w-5" />
              </div>
              <h1 className="text-xl sm:text-2xl font-black text-slate-900 tracking-tight">
                {t.fields.regPageTitle}
              </h1>
            </div>
            <p className="text-xs text-slate-600 mt-1 pl-9">
              {t.fields.regPageSubtitle}
            </p>
          </div>

          <div className="flex items-center gap-2 self-start sm:self-center">
            <Link
              href="/sensor-data-input"
              className="px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-50 text-emerald-800 hover:bg-emerald-100 border border-emerald-200 transition-colors"
            >
              Go to Sensor Data Input &rarr;
            </Link>
          </div>
        </div>

        {/* Success Banner */}
        {successMessage && (
          <div className="p-4 rounded-2xl bg-emerald-50 border border-emerald-200 flex items-center gap-3 text-xs text-emerald-900 animate-in fade-in">
            <CheckCircle2 className="h-5 w-5 text-emerald-700 shrink-0" />
            <span className="font-semibold">{successMessage}</span>
          </div>
        )}

        {/* Registration Form */}
        <div className="bg-white rounded-2xl border border-emerald-900/10 shadow-soft p-5 sm:p-7">
          <div className="pb-4 mb-6 border-b border-slate-100 flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                {editingId ? 'Edit Registered Field' : 'Field Registration Form'}
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Enter details accurately to enable precision irrigation recommendations
              </p>
            </div>

            {editingId && (
              <span className="text-xs font-bold bg-amber-100 text-amber-800 px-2.5 py-1 rounded-full border border-amber-200">
                Editing Mode
              </span>
            )}
          </div>

          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Section 1: Farmer Information */}
            <div>
              <h3 className="text-xs font-bold text-emerald-900 uppercase tracking-wider mb-3 flex items-center gap-2">
                <User className="h-4 w-4 text-emerald-700" />
                {t.fields.farmerInfoHeading}
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Farmer Name <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={farmerName}
                    onChange={(e) => setFarmerName(e.target.value)}
                    className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${errors.farmerName ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                  />
                  {errors.farmerName && <p className="text-red-500 text-xs mt-1">{errors.farmerName}</p>}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Mobile Number <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="tel"
                    value={mobileNumber}
                    onChange={(e) => setMobileNumber(e.target.value)}
                    maxLength={10}
                    className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${errors.mobileNumber ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                  />
                  {errors.mobileNumber && <p className="text-red-500 text-xs mt-1">{errors.mobileNumber}</p>}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Email Address <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="email"
                    value={emailAddress}
                    onChange={(e) => setEmailAddress(e.target.value)}
                    className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${errors.emailAddress ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                  />
                  {errors.emailAddress && <p className="text-red-500 text-xs mt-1">{errors.emailAddress}</p>}
                </div>
              </div>
            </div>

            {/* Section 2: Farm and Field Information */}
            <div className="pt-4 border-t border-slate-100">
              <h3 className="text-xs font-bold text-emerald-900 uppercase tracking-wider mb-3 flex items-center gap-2">
                <MapPin className="h-4 w-4 text-emerald-700" />
                {t.fields.farmFieldHeading}
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Farm Name <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={farmName}
                    onChange={(e) => setFarmName(e.target.value)}
                    className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${errors.farmName ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                  />
                  {errors.farmName && <p className="text-red-500 text-xs mt-1">{errors.farmName}</p>}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Field Name or Field ID <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={fieldName}
                    onChange={(e) => setFieldName(e.target.value)}
                    className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${errors.fieldName ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                  />
                  {errors.fieldName && <p className="text-red-500 text-xs mt-1">{errors.fieldName}</p>}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Field Location / Survey No. <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={fieldLocation}
                    onChange={(e) => setFieldLocation(e.target.value)}
                    className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${errors.fieldLocation ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                  />
                  {errors.fieldLocation && <p className="text-red-500 text-xs mt-1">{errors.fieldLocation}</p>}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-4 gap-4 mt-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">State</label>
                  <select
                    value={state}
                    onChange={(e) => handleStateChange(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                  >
                    {Object.keys(INDIAN_STATES_DISTRICTS).map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">District</label>
                  <select
                    value={district}
                    onChange={(e) => setDistrict(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                  >
                    {(INDIAN_STATES_DISTRICTS[state] || []).map((d) => (
                      <option key={d} value={d}>{d}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Village <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={village}
                    onChange={(e) => setVillage(e.target.value)}
                    className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${errors.village ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                  />
                  {errors.village && <p className="text-red-500 text-xs mt-1">{errors.village}</p>}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Total Area (Acres) <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    min="0.1"
                    value={totalAreaAcres}
                    onChange={(e) => setTotalAreaAcres(e.target.value)}
                    className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-medium text-slate-900 focus:outline-hidden ${errors.totalAreaAcres ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                  />
                  {errors.totalAreaAcres && <p className="text-red-500 text-xs mt-1">{errors.totalAreaAcres}</p>}
                </div>
              </div>

              {/* Optional Field GPS Coordinates */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mt-4 items-end">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    GPS Latitude (Optional)
                  </label>
                  <input
                    type="number"
                    step="0.0001"
                    min="-90"
                    max="90"
                    value={gpsLatitude}
                    onChange={(e) => setGpsLatitude(e.target.value)}
                    placeholder="e.g. 15.4589"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-mono text-slate-900 focus:outline-hidden focus:border-emerald-600"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    GPS Longitude (Optional)
                  </label>
                  <input
                    type="number"
                    step="0.0001"
                    min="-180"
                    max="180"
                    value={gpsLongitude}
                    onChange={(e) => setGpsLongitude(e.target.value)}
                    placeholder="e.g. 75.0078"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-mono text-slate-900 focus:outline-hidden focus:border-emerald-600"
                  />
                </div>
                <div>
                  <button
                    type="button"
                    onClick={() => {
                      if (typeof navigator !== 'undefined' && navigator.geolocation) {
                        navigator.geolocation.getCurrentPosition((pos) => {
                          setGpsLatitude(pos.coords.latitude.toFixed(5));
                          setGpsLongitude(pos.coords.longitude.toFixed(5));
                        });
                      }
                    }}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-emerald-200 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 text-xs font-bold transition-colors"
                  >
                    Use Current GPS Coordinates
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-4 gap-4 mt-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">Soil Type</label>
                  <select
                    value={soilType}
                    onChange={(e) => setSoilType(e.target.value as SoilType)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                  >
                    {SOIL_OPTIONS.map((st) => (
                      <option key={st} value={st}>{st}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">Crop Type</label>
                  <select
                    value={cropType}
                    onChange={(e) => setCropType(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                  >
                    {CROP_OPTIONS.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">Crop Variety</label>
                  <input
                    type="text"
                    value={cropVariety}
                    onChange={(e) => setCropVariety(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">Current Growth Stage</label>
                  <select
                    value={growthStage}
                    onChange={(e) => setGrowthStage(e.target.value as CropGrowthStage)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                  >
                    {GROWTH_STAGE_OPTIONS.map((g) => (
                      <option key={g} value={g}>{g}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">Crop Sowing Date</label>
                  <input
                    type="date"
                    value={sowingDate}
                    onChange={(e) => setSowingDate(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                  />
                </div>
              </div>
            </div>

            {/* Section 3: Sensor Information */}
            <div className="pt-4 border-t border-slate-100">
              <h3 className="text-xs font-bold text-emerald-900 uppercase tracking-wider mb-3 flex items-center gap-2">
                <Radio className="h-4 w-4 text-emerald-700" />
                {t.fields.sensorConfigHeading}
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">
                    Sensor ID <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={sensorId}
                    onChange={(e) => setSensorId(e.target.value)}
                    className={`w-full px-3.5 py-2.5 rounded-xl border text-sm font-mono font-medium text-slate-900 focus:outline-hidden ${errors.sensorId ? 'border-red-500 bg-red-50/20' : 'border-slate-300 focus:border-emerald-600'
                      }`}
                  />
                  {errors.sensorId && <p className="text-red-500 text-xs mt-1">{errors.sensorId}</p>}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">Sensor Type</label>
                  <select
                    value={sensorType}
                    onChange={(e) => setSensorType(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                  >
                    <option value="Capacitive Soil Moisture Probe">Capacitive Moisture Probe</option>
                    <option value="FDR Multi-Depth Sensor">FDR Multi-Depth Sensor</option>
                    <option value="Tensiometric Soil Probe">Tensiometric Soil Probe</option>
                    <option value="Combined NPK & Moisture Node">Combined NPK & Moisture Node</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">Installation Date</label>
                  <input
                    type="date"
                    value={sensorInstallationDate}
                    onChange={(e) => setSensorInstallationDate(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-white"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-900 mb-1">Location within Field</label>
                  <input
                    type="text"
                    value={sensorLocationInField}
                    onChange={(e) => setSensorLocationInField(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm font-medium text-slate-900 focus:outline-hidden focus:border-emerald-600"
                  />
                </div>
              </div>
            </div>

            {/* Form Buttons */}
            <div className="pt-4 border-t border-slate-100 flex flex-wrap items-center justify-end gap-3">
              <button
                type="button"
                onClick={resetForm}
                className="px-5 py-2.5 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-100 border border-slate-300 flex items-center gap-1.5 transition-colors"
              >
                <RotateCcw className="h-4 w-4" />
                <span>{t.fields.resetFormBtn}</span>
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
                <span>{editingId ? t.fields.updateFieldBtn : t.fields.registerFieldBtn}</span>
              </button>
            </div>
          </form>
        </div>

        {/* Registered Fields Management Table */}
        <div className="bg-white rounded-2xl border border-emerald-900/10 shadow-soft p-5 sm:p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Registered Agricultural Fields ({fields.length})
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Search, filter, edit, or delete existing farm plots
              </p>
            </div>

            <div className="relative">
              <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search fields or sensor ID..."
                className="pl-8 pr-3 py-1.5 rounded-xl border border-slate-200 text-xs text-slate-900 focus:outline-hidden focus:border-emerald-600 bg-slate-50"
              />
            </div>
          </div>

          <div className="overflow-x-auto mt-4">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/70 text-slate-500 font-bold uppercase text-[10px] tracking-wider">
                  <th className="py-3 px-3">Field Name</th>
                  <th className="py-3 px-3">Crop & Variety</th>
                  <th className="py-3 px-3">Location / Village</th>
                  <th className="py-3 px-3">Area</th>
                  <th className="py-3 px-3">Soil Type</th>
                  <th className="py-3 px-3">Sensor ID</th>
                  <th className="py-3 px-3">Moisture</th>
                  <th className="py-3 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-medium text-slate-700">
                {filteredFields.map((f) => (
                  <tr key={f.id} className="hover:bg-slate-50/60 transition-colors">
                    <td className="py-3 px-3 font-bold text-slate-900">{f.name}</td>
                    <td className="py-3 px-3">
                      <span className="font-semibold text-emerald-900 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                        {f.cropName}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-slate-600">{f.location}</td>
                    <td className="py-3 px-3 font-semibold text-slate-800">{f.area} {f.areaUnit}</td>
                    <td className="py-3 px-3">{f.soilType}</td>
                    <td className="py-3 px-3 font-mono text-[11px] text-slate-600">{f.sensorId}</td>
                    <td className="py-3 px-3">
                      <span className={`px-2 py-0.5 rounded-full font-bold text-[10px] ${f.moistureStatus === 'low' ? 'bg-red-100 text-red-800' : 'bg-emerald-100 text-emerald-800'
                        }`}>
                        {f.currentMoisture}%
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => handleEdit(f)}
                          className="p-1.5 text-slate-500 hover:text-emerald-800 hover:bg-emerald-50 rounded-lg transition-colors"
                          title="Edit Field"
                        >
                          <Edit3 className="h-4 w-4" />
                        </button>
                        <button
                          onClick={() => setFieldToDelete(f)}
                          className="p-1.5 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                          title="Delete Field"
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
      </div>

      {/* Delete Confirmation Modal */}
      {fieldToDelete && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl p-6 max-w-sm w-full shadow-2xl border border-slate-100 text-center animate-in fade-in zoom-in-95">
            <div className="h-12 w-12 rounded-2xl bg-red-100 text-red-600 mx-auto flex items-center justify-center mb-3">
              <AlertCircle className="h-6 w-6" />
            </div>
            <h3 className="font-bold text-base text-slate-900">Delete Field Plot?</h3>
            <p className="text-xs text-slate-600 mt-1">
              Are you sure you want to delete <strong>{fieldToDelete.name}</strong>? Associated sensor data will be unlinked.
            </p>

            <div className="flex items-center gap-2 mt-5">
              <button
                onClick={() => setFieldToDelete(null)}
                className="flex-1 py-2 px-3 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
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
