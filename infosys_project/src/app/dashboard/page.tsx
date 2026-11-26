'use client';

import React, { useState, useEffect } from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { OverviewCards } from '@/components/dashboard/OverviewCards';
import { FieldMonitoringSection } from '@/components/dashboard/FieldMonitoringSection';
import { WeatherSection } from '@/components/dashboard/WeatherSection';
import { TodayScheduleSection } from '@/components/dashboard/TodayScheduleSection';
import { AlertsSection } from '@/components/dashboard/AlertsSection';
import { ChartsSection } from '@/components/dashboard/ChartsSection';
import { FieldFormModal } from '@/components/fields/FieldFormModal';
import { MlDatasetSection } from '@/components/dashboard/MlDatasetSection';
import { INITIAL_FIELDS, INITIAL_WEATHER, INITIAL_SCHEDULES } from '@/lib/mockData';
import { fieldDataService } from '@/lib/fieldDataService';
import { Field, WeatherCondition } from '@/types';

export default function DashboardPage() {
  const [fields, setFields] = useState<Field[]>(INITIAL_FIELDS);
  const [weather, setWeather] = useState<WeatherCondition>(INITIAL_WEATHER);
  const [selectedFieldForEdit, setSelectedFieldForEdit] = useState<Field | null>(null);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);

  // Load persisted fields and sync from backend
  useEffect(() => {
    try {
      const stored = localStorage.getItem('krishijal_fields');
      if (stored) {
        setFields(JSON.parse(stored));
      }
    } catch (e) {
      console.error(e);
    }

    const loadData = async () => {
      try {
        const remote = await fieldDataService.syncFieldsFromBackend();
        if (remote && remote.length > 0) {
          setFields(remote);
        }
        const w = await fieldDataService.fetchWeatherForField(remote?.[0]?.id || 'fld-01');
        if (w) {
          setWeather({
            location: w.location_resolved || 'Dharwad',
            state: 'Karnataka',
            currentTemp: Number(w.temperature.toFixed(1)),
            tempFeel: Number((w.temperature + 2).toFixed(1)),
            humidity: Math.round(w.humidity),
            rainfallProbability: Math.round(w.rainfall_probability),
            rainfallForecastMm: Number((w.rainfall_probability > 40 ? 4.2 : 0).toFixed(1)),
            condition: (w.weather_condition as any) || 'Sunny',
            windSpeedKmh: Number(w.wind_speed.toFixed(1)),
            uvIndex: 7,
            evapotranspirationEt0Mm: 4.8,
            lastUpdated: 'Live from API',
            dailyForecast: INITIAL_WEATHER.dailyForecast,
          });
        }
      } catch {}
    };

    loadData();
  }, []);

  const saveFields = (newFields: Field[]) => {
    setFields(newFields);
    try {
      localStorage.setItem('krishijal_fields', JSON.stringify(newFields));
    } catch (e) {
      console.error(e);
    }
  };

  const handleQuickIrrigate = (fieldId: string) => {
    const updated = fields.map(f => {
      if (f.id === fieldId) {
        const newMoisture = Math.min(f.currentMoisture + 18, f.moistureThresholdMax);
        return {
          ...f,
          currentMoisture: newMoisture,
          moistureStatus: newMoisture >= f.moistureThresholdMin ? ('sufficient' as const) : ('moderate' as const),
          irrigationStatus: 'irrigating' as const,
          waterQuantityTodayLiters: (f.waterQuantityTodayLiters || 0) + 450,
          lastUpdated: 'Just now (Irrigated)',
        };
      }
      return f;
    });
    saveFields(updated);
  };

  const handleEditField = (field: Field) => {
    setSelectedFieldForEdit(field);
    setIsEditModalOpen(true);
  };

  const handleSaveFieldEdit = (updatedData: Partial<Field>) => {
    const updated = fields.map(f => {
      if (f.id === updatedData.id) {
        return { ...f, ...updatedData } as Field;
      }
      return f;
    });
    saveFields(updated);
    setIsEditModalOpen(false);
  };

  return (
    <DashboardShell>
      <div className="space-y-6">
        {/* Section C: Overview Cards */}
        <OverviewCards fields={fields} />

        {/* Section D: Field Monitoring Section */}
        <FieldMonitoringSection
          fields={fields}
          onQuickIrrigate={handleQuickIrrigate}
          onEditField={handleEditField}
        />

        {/* Section E: Weather Section */}
        <WeatherSection weather={weather} />

        {/* AI Smart Irrigation & ML Pipeline Section */}
        <MlDatasetSection />

        {/* Section F: Today's Irrigation Schedule */}
        <TodayScheduleSection schedules={INITIAL_SCHEDULES} />

        {/* Section G: Alerts & Notifications (Compact) */}
        <AlertsSection compact={true} />

        {/* Section H: Charts & Historical Data */}
        <ChartsSection />
      </div>

      {/* Edit Thresholds / Field Modal */}
      <FieldFormModal
        isOpen={isEditModalOpen}
        onClose={() => setIsEditModalOpen(false)}
        onSave={handleSaveFieldEdit}
        initialData={selectedFieldForEdit}
      />
    </DashboardShell>
  );
}

