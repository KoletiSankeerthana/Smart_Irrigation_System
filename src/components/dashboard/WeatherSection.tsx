'use client';

import React from 'react';
import {
  CloudSun,
  Droplets,
  Wind,
  Sun,
  CloudRain,
  Cloud,
  CloudLightning,
  Gauge,
  Calendar,
  Sparkles,
  RefreshCw,
  AlertTriangle,
  MapPin,
  Clock,
  Sunrise,
  Sunset,
  Loader2,
} from 'lucide-react';
import { Field, WeatherCondition } from '@/types';
import { useTranslation } from '@/lib/languageContext';

interface WeatherSectionProps {
  weather: WeatherCondition | null;
  fields?: Field[];
  selectedFieldId?: string;
  onFieldChange?: (fieldId: string) => void;
  onRefresh?: () => void;
  isLoading?: boolean;
  error?: string | null;
}

function renderWeatherIcon(condition: string, sizeClass = 'h-10 w-10') {
  const lower = (condition || '').toLowerCase();
  if (lower.includes('thunder') || lower.includes('storm')) {
    return <CloudLightning className={`${sizeClass} text-amber-300`} />;
  }
  if (lower.includes('rain') || lower.includes('drizzle') || lower.includes('shower')) {
    return <CloudRain className={`${sizeClass} text-sky-200`} />;
  }
  if (lower.includes('overcast') || lower === 'cloudy') {
    return <Cloud className={`${sizeClass} text-slate-200`} />;
  }
  if (lower.includes('cloud') || lower.includes('fog')) {
    return <CloudSun className={`${sizeClass} text-amber-200`} />;
  }
  return <Sun className={`${sizeClass} text-amber-300`} />;
}

function formatSunTime(iso?: string): string | null {
  if (!iso) return null;
  const d = new Date(iso);
  if (isNaN(d.getTime())) {
    const match = iso.match(/T(\d{2}:\d{2})/);
    return match ? match[1] : null;
  }
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function formatLocationSource(source?: string): string {
  switch (source) {
    case 'field_gps':
      return 'Field GPS';
    case 'field_coordinates':
      return 'Field Coordinates';
    case 'field_location':
      return 'Field Location';
    case 'farmer_coordinates':
      return 'Farmer Coordinates';
    case 'farmer_location':
      return 'Farmer Profile';
    default:
      return 'Registered Location';
  }
}

export const WeatherSection: React.FC<WeatherSectionProps> = ({
  weather,
  fields,
  selectedFieldId,
  onFieldChange,
  onRefresh,
  isLoading = false,
  error = null,
}) => {
  const { t } = useTranslation();
  const providerLabel =
    weather?.provider === 'openweathermap'
      ? 'OpenWeatherMap Live'
      : weather?.provider === 'open-meteo'
        ? 'Open-Meteo Live'
        : weather?.provider || 'Live Weather API';

  const sunriseStr = formatSunTime(weather?.sunrise);
  const sunsetStr = formatSunTime(weather?.sunset);

  return (
    <section className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft space-y-5">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <CloudSun className="h-5 w-5 text-emerald-800" />
              {t.weatherPage.sectionTitle}
            </h2>
            {weather && (
              <span className="inline-flex items-center gap-1 text-[11px] font-semibold bg-amber-50 text-amber-900 px-2.5 py-0.5 rounded-full border border-amber-200">
                <MapPin className="h-3 w-3 text-amber-700" />
                {weather.location}
                {weather.state ? `, ${weather.state}` : ''}
                {weather.latitude !== undefined && weather.longitude !== undefined && (
                  <span className="font-mono text-[10px] text-amber-700 ml-1">
                    ({weather.latitude.toFixed(2)}, {weather.longitude.toFixed(2)})
                  </span>
                )}
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 mt-1">{t.weatherPage.sectionSubtitle}</p>
        </div>

        {/* Field Selector + Status + Refresh */}
        <div className="flex flex-wrap items-center gap-2">
          {fields && fields.length > 0 && onFieldChange && (
            <select
              aria-label="Select field for weather"
              value={selectedFieldId || fields[0].id}
              onChange={(e) => onFieldChange(e.target.value)}
              className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-800 bg-slate-50 focus:outline-hidden focus:border-emerald-600"
            >
              {fields.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name} ({f.district || f.location})
                </option>
              ))}
            </select>
          )}

          {weather && (
            <span className="inline-flex items-center gap-1.5 text-[11px] text-emerald-800 bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200 font-bold">
              <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              <span>{providerLabel}</span>
            </span>
          )}

          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              disabled={isLoading}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-800 hover:bg-emerald-900 text-white text-xs font-bold transition-colors disabled:opacity-60"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`} />
              <span>{isLoading ? t.common.loading : t.weatherPage.refreshBtn}</span>
            </button>
          )}
        </div>
      </div>

      {/* Explicit Error State (never shows fabricated 28°C fallback) */}
      {error && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50/80 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <AlertTriangle className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
            <div>
              <h3 className="text-sm font-bold text-rose-900">{t.weatherPage.errorTitle}</h3>
              <p className="text-xs text-rose-700 mt-0.5">{error}</p>
            </div>
          </div>
          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              disabled={isLoading}
              className="px-4 py-2 rounded-xl bg-rose-700 hover:bg-rose-800 text-white text-xs font-bold shrink-0 transition-colors"
            >
              {t.common.retry}
            </button>
          )}
        </div>
      )}

      {/* Initial Loading State */}
      {!error && isLoading && !weather && (
        <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-8 flex flex-col items-center justify-center gap-2 text-slate-600">
          <Loader2 className="h-6 w-6 animate-spin text-emerald-700" />
          <p className="text-xs font-semibold">{t.weatherPage.fetchingMsg}</p>
        </div>
      )}

      {/* Live Weather Dashboard */}
      {!error && weather && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            {/* Left: Big Current Weather Display */}
            <div className="bg-gradient-to-br from-emerald-800 via-emerald-700 to-teal-800 text-white rounded-2xl p-5 sm:p-6 shadow-md flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-emerald-100 bg-white/10 px-2.5 py-1 rounded-full">
                    {formatLocationSource(weather.locationSource)}
                  </span>
                  <span className="text-xs text-emerald-100 font-mono">
                    {t.weatherPage.feelsLike} {weather.tempFeel}°C
                  </span>
                </div>

                <div className="flex items-center gap-4 mt-4">
                  <div className="h-16 w-16 rounded-2xl bg-white/15 backdrop-blur-sm flex items-center justify-center shadow-inner">
                    {renderWeatherIcon(weather.condition, 'h-10 w-10')}
                  </div>
                  <div>
                    <div className="text-4xl sm:text-5xl font-black tracking-tight">
                      {weather.currentTemp}°<span className="text-2xl font-light text-emerald-200">C</span>
                    </div>
                    <p className="text-sm font-semibold text-emerald-100 mt-0.5">{weather.condition}</p>
                    {(weather.tempMax !== undefined || weather.tempMin !== undefined) && (
                      <p className="text-[11px] text-emerald-200 mt-0.5 font-mono">
                        High {weather.tempMax ?? weather.currentTemp}°C • Low {weather.tempMin ?? weather.currentTemp}°C
                      </p>
                    )}
                  </div>
                </div>

                {(sunriseStr || sunsetStr) && (
                  <div className="flex items-center gap-4 mt-3 text-[11px] text-emerald-100/90">
                    {sunriseStr && (
                      <span className="inline-flex items-center gap-1">
                        <Sunrise className="h-3.5 w-3.5 text-amber-300" />
                        {t.weatherPage.sunrise} {sunriseStr}
                      </span>
                    )}
                    {sunsetStr && (
                      <span className="inline-flex items-center gap-1">
                        <Sunset className="h-3.5 w-3.5 text-orange-300" />
                        {t.weatherPage.sunset} {sunsetStr}
                      </span>
                    )}
                  </div>
                )}
              </div>

              {/* AI Irrigation Impact Tip */}
              <div className="mt-5 p-3 rounded-xl bg-black/20 backdrop-blur-xs border border-white/10 text-xs">
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="flex items-center gap-1.5 text-amber-300 font-semibold">
                    <Sparkles className="h-3.5 w-3.5" />
                    <span>{weather.irrigationRecommendation || 'AI Weather Advisory'}</span>
                  </span>
                </div>
                <p className="text-emerald-100 text-[11px] leading-relaxed">
                  {weather.delayExplanation ||
                    `Evapotranspiration today is ${weather.evapotranspirationEt0Mm} mm/day with ${weather.rainfallProbability}% rain probability (${weather.rainfallForecastMm} mm).`}
                </p>
              </div>
            </div>

            {/* Center: Agro-Meteorological Metrics + Hourly Strip */}
            <div className="flex flex-col justify-between gap-3">
              <div className="grid grid-cols-2 gap-3">
                <div className="bg-slate-50 p-4 rounded-xl border border-slate-100 flex flex-col justify-between hover:border-emerald-200 transition-colors">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-500 uppercase">{t.overview.humidityLabel}</span>
                    <Droplets className="h-4 w-4 text-blue-600" />
                  </div>
                  <div className="mt-2">
                    <span className="text-2xl font-extrabold text-slate-800">{weather.humidity}%</span>
                    <p className="text-[11px] text-slate-500 mt-0.5">{t.overview.humidityLabel}</p>
                  </div>
                </div>

                <div className="bg-slate-50 p-4 rounded-xl border border-slate-100 flex flex-col justify-between hover:border-emerald-200 transition-colors">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-500 uppercase">{t.weatherPage.rainProbLabel}</span>
                    <CloudRain className="h-4 w-4 text-teal-600" />
                  </div>
                  <div className="mt-2">
                    <span className="text-2xl font-extrabold text-slate-800">{weather.rainfallProbability}%</span>
                    <p className="text-[11px] text-slate-500 mt-0.5">{weather.rainfallForecastMm} mm {t.weatherPage.expectedRainLabel}</p>
                  </div>
                </div>

                <div className="bg-slate-50 p-4 rounded-xl border border-slate-100 flex flex-col justify-between hover:border-emerald-200 transition-colors">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-500 uppercase">{t.weatherPage.windSpeed}</span>
                    <Wind className="h-4 w-4 text-emerald-600" />
                  </div>
                  <div className="mt-2">
                    <span className="text-2xl font-extrabold text-slate-800">
                      {weather.windSpeedKmh} <span className="text-xs font-normal">km/h</span>
                    </span>
                    <p className="text-[11px] text-slate-500 mt-0.5">{t.weatherPage.windSpeed}</p>
                  </div>
                </div>

                <div className="bg-slate-50 p-4 rounded-xl border border-slate-100 flex flex-col justify-between hover:border-emerald-200 transition-colors">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-500 uppercase">{t.weatherPage.et0Label}</span>
                    <Gauge className="h-4 w-4 text-amber-600" />
                  </div>
                  <div className="mt-2">
                    <span className="text-2xl font-extrabold text-slate-800">
                      {weather.evapotranspirationEt0Mm} <span className="text-xs font-normal">mm</span>
                    </span>
                    <p className="text-[11px] text-slate-500 mt-0.5">{t.weatherPage.et0Label}</p>
                  </div>
                </div>
              </div>

              {/* Last Updated Strip */}
              <div className="px-3 py-2 rounded-xl bg-slate-50 border border-slate-200/80 flex items-center justify-between text-[11px] text-slate-600">
                <span className="flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5 text-emerald-700" />
                  {t.overview.updatedLabel}: <strong className="text-slate-800">{weather.lastUpdated}</strong>
                </span>
                {weather.fieldName && (
                  <span className="font-semibold text-emerald-900 truncate max-w-[160px]">
                    {weather.fieldName}
                  </span>
                )}
              </div>
            </div>

            {/* Right: 5-Day Agricultural Forecast */}
            <div className="bg-slate-50/70 p-4 rounded-xl border border-slate-200/80 flex flex-col justify-between">
              <div className="flex items-center justify-between pb-2 border-b border-slate-200 text-xs font-semibold text-slate-700">
                <span className="flex items-center gap-1.5">
                  <Calendar className="h-3.5 w-3.5 text-emerald-700" />
                  {t.weatherPage.fiveDayForecastTitle}
                </span>
                <span className="text-[10px] text-slate-400">{t.weatherPage.minMax}</span>
              </div>

              <div className="divide-y divide-slate-100 my-1">
                {weather.dailyForecast.length > 0 ? (
                  weather.dailyForecast.map((day, idx) => (
                    <div key={day.date || idx} className="py-2 flex items-center justify-between gap-2 text-xs">
                      <span className="font-semibold text-slate-800 w-24 shrink-0 truncate">{day.day}</span>
                      <span className="text-slate-500 text-[11px] truncate flex-1 text-center min-w-0">{day.condition}</span>
                      <div className="flex items-center gap-2 shrink-0">
                        <span
                          className={`text-[10px] font-bold px-1.5 py-0.5 rounded whitespace-nowrap ${
                            day.rainProb >= 50 ? 'bg-blue-100 text-blue-800' : 'bg-slate-200 text-slate-700'
                          }`}
                          title={day.rainMm !== undefined ? `${day.rainMm} mm expected` : undefined}
                        >
                          {day.rainProb}%{day.rainMm && day.rainMm > 0 ? ` (${day.rainMm}mm)` : ''}
                        </span>
                        <span className="font-bold text-slate-800 text-[11px] whitespace-nowrap text-right font-mono min-w-[92px]">
                          {day.tempMax}° / {day.tempMin}°
                        </span>
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="py-4 text-center text-xs text-slate-400">No 5-day forecast entries returned.</p>
                )}
              </div>

              <p className="text-[10px] text-slate-400 text-center pt-1 border-t border-slate-200">
                ML Scheduler defers valves when significant rain (&gt;=55% / 5mm) is forecast
              </p>
            </div>
          </div>

          {/* Hourly Forecast Strip */}
          {weather.hourlyForecast && weather.hourlyForecast.length > 0 && (
            <div className="pt-2 border-t border-slate-100">
              <h3 className="text-[11px] font-bold text-slate-500 uppercase tracking-wider mb-2.5">
                {t.weatherPage.hourlyForecastTitle}
              </h3>
              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
                {weather.hourlyForecast.slice(0, 8).map((slot, idx) => (
                  <div
                    key={slot.timestamp || idx}
                    className="p-2.5 rounded-xl bg-slate-50 border border-slate-200/80 text-center space-y-1"
                  >
                    <div className="text-[11px] font-bold text-slate-700">{slot.time}</div>
                    <div className="text-base font-black text-emerald-900">{slot.temp}°C</div>
                    <div className="text-[10px] text-slate-500 truncate" title={slot.condition}>
                      {slot.condition}
                    </div>
                    <div className="text-[10px] font-semibold text-teal-700">
                      {slot.rainProb}%{slot.rainMm > 0 ? ` • ${slot.rainMm}mm` : ''}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
};
