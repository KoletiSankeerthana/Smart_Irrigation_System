'use client';

import React from 'react';
import { 
  CloudSun, 
  Droplets, 
  Wind, 
  Sun, 
  CloudRain, 
  Gauge, 
  Calendar,
  Sparkles,
  Info
} from 'lucide-react';
import { WeatherCondition } from '@/types';

interface WeatherSectionProps {
  weather: WeatherCondition;
}

export const WeatherSection: React.FC<WeatherSectionProps> = ({ weather }) => {
  return (
    <section className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <CloudSun className="h-5 w-5 text-emerald-800" />
              Microclimate & Agro-Weather Advisory
            </h2>
            <span className="text-[11px] font-semibold bg-amber-100 text-amber-800 px-2 py-0.5 rounded-full border border-amber-200">
              Station: {weather.location}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Integrated Evapotranspiration (ET₀) and precipitation forecast for predictive irrigation scheduling
          </p>
        </div>

        <div className="flex items-center gap-1.5 text-[11px] text-emerald-800 bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200 self-start sm:self-center font-bold">
          <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
          <span>OpenWeatherMap / Agronomic Engine</span>
        </div>
      </div>

      {/* Main Weather Card Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 mt-5">
        {/* Left: Big Current Weather Display */}
        <div className="bg-gradient-to-br from-emerald-800 via-emerald-700 to-teal-800 text-white rounded-2xl p-5 sm:p-6 shadow-md flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-emerald-200 bg-white/10 px-2.5 py-1 rounded-full backdrop-blur-xs">
                Current Agricultural Weather
              </span>
              <span className="text-xs text-emerald-200 font-mono">
                Feels like {weather.tempFeel}°C
              </span>
            </div>

            <div className="flex items-center gap-4 mt-4">
              <div className="h-16 w-16 rounded-2xl bg-white/15 backdrop-blur-sm flex items-center justify-center text-amber-300 shadow-inner">
                <Sun className="h-10 w-10 animate-spin" style={{ animationDuration: '24s' }} />
              </div>
              <div>
                <div className="text-4xl sm:text-5xl font-black tracking-tight">
                  {weather.currentTemp}°<span className="text-2xl font-light text-emerald-200">C</span>
                </div>
                <p className="text-sm font-semibold text-emerald-100 mt-0.5">{weather.condition}</p>
              </div>
            </div>
          </div>

          {/* AI Irrigation Impact Tip */}
          <div className="mt-5 p-3 rounded-xl bg-black/20 backdrop-blur-xs border border-white/10 text-xs">
            <div className="flex items-center gap-1.5 text-amber-300 font-semibold mb-1">
              <Sparkles className="h-3.5 w-3.5" />
              <span>AI Water Advisory</span>
            </div>
            <p className="text-emerald-100 text-[11px] leading-relaxed">
              Evapotranspiration today is <strong>{weather.evapotranspirationEt0Mm} mm/day</strong>. Low rainfall probability ({weather.rainfallProbability}%). Water crops during early morning or evening to minimize vaporization.
            </p>
          </div>
        </div>

        {/* Center: Agro-Meteorological Metrics */}
        <div className="grid grid-cols-2 gap-3">
          <div className="bg-slate-50 p-4 rounded-xl border border-slate-100 flex flex-col justify-between hover:border-emerald-200 transition-colors">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-500 uppercase">Air Humidity</span>
              <Droplets className="h-4 w-4 text-blue-600" />
            </div>
            <div className="mt-2">
              <span className="text-2xl font-extrabold text-slate-800">{weather.humidity}%</span>
              <p className="text-[11px] text-slate-500 mt-0.5">Relative Humidity</p>
            </div>
          </div>

          <div className="bg-slate-50 p-4 rounded-xl border border-slate-100 flex flex-col justify-between hover:border-emerald-200 transition-colors">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-500 uppercase">Rain Probability</span>
              <CloudRain className="h-4 w-4 text-teal-600" />
            </div>
            <div className="mt-2">
              <span className="text-2xl font-extrabold text-slate-800">{weather.rainfallProbability}%</span>
              <p className="text-[11px] text-slate-500 mt-0.5">{weather.rainfallForecastMm} mm forecast</p>
            </div>
          </div>

          <div className="bg-slate-50 p-4 rounded-xl border border-slate-100 flex flex-col justify-between hover:border-emerald-200 transition-colors">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-500 uppercase">Wind Velocity</span>
              <Wind className="h-4 w-4 text-emerald-600" />
            </div>
            <div className="mt-2">
              <span className="text-2xl font-extrabold text-slate-800">{weather.windSpeedKmh} <span className="text-xs font-normal">km/h</span></span>
              <p className="text-[11px] text-slate-500 mt-0.5">Gentle Breeze (East)</p>
            </div>
          </div>

          <div className="bg-slate-50 p-4 rounded-xl border border-slate-100 flex flex-col justify-between hover:border-emerald-200 transition-colors">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-500 uppercase">ET₀ Water Loss</span>
              <Gauge className="h-4 w-4 text-amber-600" />
            </div>
            <div className="mt-2">
              <span className="text-2xl font-extrabold text-slate-800">{weather.evapotranspirationEt0Mm} <span className="text-xs font-normal">mm</span></span>
              <p className="text-[11px] text-slate-500 mt-0.5">Crop Evapotranspiration</p>
            </div>
          </div>
        </div>

        {/* Right: 5-Day Agricultural Forecast */}
        <div className="bg-slate-50/70 p-4 rounded-xl border border-slate-200/80 flex flex-col justify-between">
          <div className="flex items-center justify-between pb-2 border-b border-slate-200 text-xs font-semibold text-slate-700">
            <span className="flex items-center gap-1.5">
              <Calendar className="h-3.5 w-3.5 text-emerald-700" />
              5-Day Irrigation Forecast
            </span>
            <span className="text-[10px] text-slate-400">Rain Prob.</span>
          </div>

          <div className="divide-y divide-slate-100 my-1">
            {weather.dailyForecast.map((day, idx) => (
              <div key={idx} className="py-2 flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-800 w-16">{day.day}</span>
                <span className="text-slate-500 text-[11px] truncate flex-1 text-center">{day.condition}</span>
                <div className="flex items-center gap-2">
                  <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${
                    day.rainProb > 40 ? 'bg-blue-100 text-blue-800' : 'bg-slate-200 text-slate-600'
                  }`}>
                    {day.rainProb}%
                  </span>
                  <span className="font-bold text-slate-800 text-[11px] w-12 text-right">
                    {day.tempMax}° / {day.tempMin}°
                  </span>
                </div>
              </div>
            ))}
          </div>

          <p className="text-[10px] text-slate-400 text-center pt-1 border-t border-slate-200">
            Smart system auto-pauses irrigation valves if rain probability &gt; 60%
          </p>
        </div>
      </div>
    </section>
  );
};

