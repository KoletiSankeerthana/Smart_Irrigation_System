'use client';

import React, { useState, useEffect } from 'react';
import { DashboardShell } from '@/components/layout/DashboardShell';
import { WeatherSection } from '@/components/dashboard/WeatherSection';
import { INITIAL_WEATHER, INITIAL_FIELDS } from '@/lib/mockData';
import { fieldDataService } from '@/lib/fieldDataService';
import { Field, WeatherCondition } from '@/types';
import { 
  Sparkles,
  RefreshCw,
  MapPin
} from 'lucide-react';

function mapCondition(raw: string): WeatherCondition['condition'] {
  const lower = raw.toLowerCase();
  if (lower.includes('thunder')) return 'Thunderstorm';
  if (lower.includes('rain') || lower.includes('drizzle')) return 'Light Rain';
  if (lower.includes('overcast') || lower.includes('cloud')) return lower.includes('partly') || lower.includes('scattered') || lower.includes('few') ? 'Partly Cloudy' : 'Cloudy';
  return 'Sunny';
}

export default function WeatherPage() {
  const [fields, setFields] = useState<Field[]>(INITIAL_FIELDS);
  const [selectedFieldId, setSelectedFieldId] = useState<string>('fld-01');
  const [weather, setWeather] = useState<WeatherCondition>(INITIAL_WEATHER);
  const [providerLabel, setProviderLabel] = useState<string>('Demo Baseline');
  const [isLoading, setIsLoading] = useState<boolean>(false);

  const loadWeather = async (fieldId: string) => {
    setIsLoading(true);
    const data = await fieldDataService.fetchWeatherForField(fieldId);
    if (data) {
      const [district = 'Dharwad', state = 'Karnataka'] = (data.location_resolved || 'Dharwad, Karnataka').split(',').map((s: string) => s.trim());
      setWeather({
        ...INITIAL_WEATHER,
        location: district,
        state: state,
        currentTemp: Math.round(data.temperature),
        tempFeel: Math.round(data.temperature + 1),
        humidity: Math.round(data.humidity),
        rainfallProbability: Math.round(data.rainfall_probability),
        windSpeedKmh: Math.round(data.wind_speed),
        condition: mapCondition(data.weather_condition || 'Partly Cloudy'),
        lastUpdated: 'Synced from Backend API',
        dailyForecast: data.upcoming_forecast && data.upcoming_forecast.length > 0
          ? data.upcoming_forecast.slice(0, 5).map((item: any, idx: number) => ({
              day: idx === 0 ? 'Next 3h' : `+${(idx + 1) * 3}h`,
              tempMax: Math.round(item.temperature + 1),
              tempMin: Math.round(item.temperature - 2),
              condition: item.weather_condition,
              rainProb: Math.round(item.rainfall_probability),
            }))
          : INITIAL_WEATHER.dailyForecast,
      });
      setProviderLabel(data.provider || 'FastAPI Weather Service');
    } else {
      setWeather(INITIAL_WEATHER);
      setProviderLabel('Demo Baseline (Backend Offline)');
    }
    setIsLoading(false);
  };

  useEffect(() => {
    const localFields = fieldDataService.getFields();
    setFields(localFields);
    const firstId = localFields[0]?.id || 'fld-01';
    setSelectedFieldId(firstId);
    loadWeather(firstId);

    fieldDataService.syncFieldsFromBackend().then((synced) => {
      if (synced.length > 0) {
        setFields(synced);
      }
    });
  }, []);

  const handleFieldChange = (fieldId: string) => {
    setSelectedFieldId(fieldId);
    loadWeather(fieldId);
  };

  return (
    <DashboardShell>
      <div className="space-y-6">
        {/* Field Weather Selector Bar */}
        <div className="bg-white rounded-2xl p-4 border border-emerald-900/10 shadow-soft flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-slate-600">
            <MapPin className="h-4 w-4 text-emerald-700" />
            <span className="font-bold text-slate-900">Field Location Weather:</span>
            <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 font-semibold text-[11px]">
              {providerLabel}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={selectedFieldId}
              onChange={(e) => handleFieldChange(e.target.value)}
              className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-800 bg-slate-50 focus:outline-hidden focus:border-emerald-600"
            >
              {fields.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name} ({f.district || f.location})
                </option>
              ))}
            </select>
            <button
              onClick={() => loadWeather(selectedFieldId)}
              disabled={isLoading}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold transition-colors disabled:opacity-60"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </button>
          </div>
        </div>

        {/* Full Weather Component */}
        <WeatherSection weather={weather} />

        {/* Extended Agro-Meteorological Insights Card */}
        <div className="bg-white rounded-2xl p-6 border border-emerald-900/10 shadow-soft">
          <div className="flex items-center gap-2 pb-4 border-b border-slate-100">
            <div className="h-8 w-8 rounded-xl bg-emerald-100 flex items-center justify-center text-emerald-800">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Evapotranspiration & Rain Delay Algorithm
              </h2>
              <p className="text-xs text-slate-500">
                How predictive weather forecasts prevent crop water stress and waterlogging
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4">
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 text-xs">
              <span className="font-bold text-emerald-900 text-sm">Reference ET₀ Model</span>
              <p className="text-slate-600 mt-1 leading-relaxed">
                Calculated via the FAO-56 Penman-Monteith equation using temperature, humidity, wind velocity, and solar net radiation to estimate crop water requirements.
              </p>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 text-xs">
              <span className="font-bold text-emerald-900 text-sm">Automated Rain Halt</span>
              <p className="text-slate-600 mt-1 leading-relaxed">
                If the 24h precipitation forecast exceeds 5 mm with over 60% probability, scheduled valve activations are automatically paused to conserve water.
              </p>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 text-xs">
              <span className="font-bold text-emerald-900 text-sm">Diurnal Water Loss Optimization</span>
              <p className="text-slate-600 mt-1 leading-relaxed">
                Mid-day irrigation loses up to 30% of water directly to atmospheric vaporization. KrishiJal AI schedules cycles before 08:00 AM or after 05:30 PM.
              </p>
            </div>
          </div>
        </div>
      </div>
    </DashboardShell>
  );
}
