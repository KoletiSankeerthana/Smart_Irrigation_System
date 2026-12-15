'use client';

import React, { useState, useEffect } from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { WeatherSection } from '@/components/dashboard/WeatherSection';
import { fieldDataService } from '@/lib/fieldDataService';
import { mapApiWeatherToCondition } from '@/lib/weatherUtils';
import { Field, WeatherCondition } from '@/types';
import { Sparkles } from 'lucide-react';
import { useTranslation } from '@/lib/languageContext';

export default function WeatherPage() {
  const { t } = useTranslation();
  const [fields, setFields] = useState<Field[]>([]);
  const [selectedFieldId, setSelectedFieldId] = useState<string>('fld-01');
  const [weather, setWeather] = useState<WeatherCondition | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadWeather = async (fieldId: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await fieldDataService.fetchWeatherForecastForField(fieldId);
      setWeather(mapApiWeatherToCondition(data));
    } catch (err: any) {
      setWeather(null);
      setError(err?.message || 'Unable to fetch live weather forecast from backend.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    const init = async () => {
      const localFields = fieldDataService.getFields();
      if (localFields.length > 0) {
        setFields(localFields);
      }

      const synced = await fieldDataService.syncFieldsFromBackend();
      const activeFields = synced.length > 0 ? synced : localFields;
      setFields(activeFields);

      const firstId = activeFields[0]?.id || 'fld-01';
      setSelectedFieldId(firstId);
      await loadWeather(firstId);
    };

    init();
  }, []);

  const handleFieldChange = (fieldId: string) => {
    setSelectedFieldId(fieldId);
    loadWeather(fieldId);
  };

  return (
    <DashboardShell>
      <div className="space-y-6">
        {/* Full Weather Component with Field Selector, Refresh, Error Handling & 5-Day Forecast */}
        <WeatherSection
          weather={weather}
          fields={fields}
          selectedFieldId={selectedFieldId}
          onFieldChange={handleFieldChange}
          onRefresh={() => loadWeather(selectedFieldId)}
          isLoading={isLoading}
          error={error}
        />

        {/* Extended Agro-Meteorological Insights Card */}
        <div className="bg-white rounded-2xl p-6 border border-emerald-900/10 shadow-soft">
          <div className="flex items-center gap-2 pb-4 border-b border-slate-100">
            <div className="h-8 w-8 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">
                {t.weatherPage.agroInsightsTitle}
              </h2>
              <p className="text-xs text-slate-500">
                {t.weatherPage.agroInsightsSubtitle}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4">
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 text-xs">
              <span className="font-bold text-emerald-900 text-sm">{t.weatherPage.refEt0Title}</span>
              <p className="text-slate-600 mt-1 leading-relaxed">{t.weatherPage.refEt0Desc}</p>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 text-xs">
              <span className="font-bold text-emerald-900 text-sm">{t.weatherPage.rainHaltTitle}</span>
              <p className="text-slate-600 mt-1 leading-relaxed">{t.weatherPage.rainHaltDesc}</p>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 text-xs">
              <span className="font-bold text-emerald-900 text-sm">{t.weatherPage.diurnalTitle}</span>
              <p className="text-slate-600 mt-1 leading-relaxed">{t.weatherPage.diurnalDesc}</p>
            </div>
          </div>
        </div>
      </div>
    </DashboardShell>
  );
}
