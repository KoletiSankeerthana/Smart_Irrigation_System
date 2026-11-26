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
import { INITIAL_FIELDS, INITIAL_WEATHER, INITIAL_SCHEDULES } from '@/lib/mockData';
import { Field } from '@/types';

export default function DashboardPage() {
  const [fields, setFields] = useState<Field[]>(INITIAL_FIELDS);
  const [selectedFieldForEdit, setSelectedFieldForEdit] = useState<Field | null>(null);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);

  // Load persisted fields from localStorage if present
  useEffect(() => {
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
        <WeatherSection weather={INITIAL_WEATHER} />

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

