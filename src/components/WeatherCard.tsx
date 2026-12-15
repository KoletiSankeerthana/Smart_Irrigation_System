'use client';

import React from 'react';
import { 
  CloudSun, 
  Droplets, 
  Wind, 
  Sun, 
  CloudRain, 
  Calendar,
  Sparkles,
  RefreshCw,
  CheckCircle2
} from 'lucide-react';
import { WeatherCondition } from '@/types';

interface WeatherCardProps {
  weather: WeatherCondition;
  isLive?: boolean;
  provider?: string;
  onRefresh?: () => void;
  isLoading?: boolean;
}

export const WeatherCard: React.FC<WeatherCardProps> = ({ 
  weather, 
  isLive = false, 
  provider = 'agronomic_fallback_v1',
  onRefresh,
  isLoading = false
}) => {
  return (
    <div className="bg-white rounded-2xl p-5 sm:p-6 border border-emerald-900/10 shadow-soft">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <CloudSun className="h-5 w-5 text-emerald-800" />
              Weather Forecast & Microclimate
            </h3>
            <span className="text-[11px] font-bold bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full border border-emerald-200">
              {weather.location}, {weather.state}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Microclimate station telemetry feeding automated evapotranspiration and rain pause algorithms
          </p>
        </div>

        <div className="flex items-center gap-2 self-start sm:self-center">
          <span className={`inline-flex items-center gap-1.5 text-[11px] font-bold px-3 py-1 rounded-full border ${
            isLive 
              ? 'bg-emerald-50 text-emerald-800 border-emerald-200' 
              : 'bg-teal-50 text-teal-800 border-teal-200'
          }`}>
            <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
            {provider === 'openweathermap'
              ? 'OpenWeatherMap (Live)'
              : provider === 'open-meteo'
                ? 'Open-Meteo (Live)'
                : `Weather Service (${provider})`}
          </span>

          {onRefresh && (
            <button
              onClick={onRefresh}
              disabled={isLoading}
              className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 text-slate-600 transition-colors"
              title="Refresh Weather Data"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin text-emerald-700' : ''}`} />
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 mt-4">
        {/* Current Weather Highlight Card */}
        <div className="bg-gradient-to-br from-emerald-800 via-emerald-700 to-teal-800 text-white rounded-2xl p-5 shadow-md flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between text-xs text-emerald-200">
              <span className="font-semibold bg-white/10 px-2.5 py-0.5 rounded-full">Current Agro-Weather</span>
              <span>Feels like {weather.tempFeel}°C</span>
            </div>

            <div className="flex items-center gap-4 mt-3">
              <div className="h-14 w-14 rounded-2xl bg-white/15 flex items-center justify-center text-amber-300">
                <Sun className="h-9 w-9 animate-spin" style={{ animationDuration: '24s' }} />
              </div>
              <div>
                <div className="text-4xl font-black tracking-tight">
                  {weather.currentTemp}°<span className="text-2xl font-light text-emerald-200">C</span>
                </div>
                <p className="text-sm font-semibold text-emerald-100">{weather.condition}</p>
              </div>
            </div>
          </div>

          <div className="mt-4 p-3 rounded-xl bg-black/20 text-xs border border-white/10">
            <div className="flex items-center gap-1.5 text-amber-300 font-semibold mb-0.5">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Agro Impact</span>
            </div>
            <p className="text-[11px] text-emerald-100 leading-relaxed">
              Evapotranspiration is <strong>{weather.evapotranspirationEt0Mm} mm/day</strong>. Low rainfall chance ({weather.rainfallProbability}%). Water early morning to prevent evaporation.
            </p>
          </div>
        </div>

        {/* 4 Core Agro Weather Metrics */}
        <div className="grid grid-cols-2 gap-3">
          <div className="bg-slate-50 p-3.5 rounded-xl border border-slate-100 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-500 text-xs">
              <span className="font-semibold uppercase text-[10px]">Air Humidity</span>
              <Droplets className="h-4 w-4 text-blue-600" />
            </div>
            <div className="mt-2">
              <span className="text-2xl font-black text-slate-900">{weather.humidity}%</span>
              <p className="text-[10px] text-slate-500 mt-0.5">Relative Humidity</p>
            </div>
          </div>

          <div className="bg-slate-50 p-3.5 rounded-xl border border-slate-100 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-500 text-xs">
              <span className="font-semibold uppercase text-[10px]">Rainfall Chance</span>
              <CloudRain className="h-4 w-4 text-teal-600" />
            </div>
            <div className="mt-2">
              <span className="text-2xl font-black text-slate-900">{weather.rainfallProbability}%</span>
              <p className="text-[10px] text-slate-500 mt-0.5">{weather.rainfallForecastMm} mm today</p>
            </div>
          </div>

          <div className="bg-slate-50 p-3.5 rounded-xl border border-slate-100 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-500 text-xs">
              <span className="font-semibold uppercase text-[10px]">Wind Velocity</span>
              <Wind className="h-4 w-4 text-emerald-600" />
            </div>
            <div className="mt-2">
              <span className="text-2xl font-black text-slate-900">{weather.windSpeedKmh} <span className="text-xs font-normal">km/h</span></span>
              <p className="text-[10px] text-slate-500 mt-0.5">Gentle East Breeze</p>
            </div>
          </div>

          <div className="bg-slate-50 p-3.5 rounded-xl border border-slate-100 flex flex-col justify-between">
            <div className="flex items-center justify-between text-slate-500 text-xs">
              <span className="font-semibold uppercase text-[10px]">Condition</span>
              <CloudSun className="h-4 w-4 text-amber-600" />
            </div>
            <div className="mt-2">
              <span className="text-base font-black text-slate-900 truncate block">{weather.condition}</span>
              <p className="text-[10px] text-slate-500 mt-0.5">UV Index: {weather.uvIndex}</p>
            </div>
          </div>
        </div>

        {/* 7-Day Weather Forecast */}
        <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 flex flex-col justify-between">
          <div className="flex items-center justify-between pb-2 border-b border-slate-200 text-xs font-bold text-slate-800">
            <span className="flex items-center gap-1.5">
              <Calendar className="h-3.5 w-3.5 text-emerald-700" />
              7-Day Weather Forecast
            </span>
            <span className="text-[10px] text-slate-400 font-normal">Rain %</span>
          </div>

          <div className="divide-y divide-slate-100 my-1 max-h-48 overflow-y-auto">
            {weather.dailyForecast.map((day, idx) => (
              <div key={idx} className="py-1.5 flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-800 w-16">{day.day}</span>
                <span className="text-slate-500 text-[11px] truncate flex-1 text-center">{day.condition}</span>
                <div className="flex items-center gap-2">
                  <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${
                    day.rainProb > 40 ? 'bg-blue-100 text-blue-800' : 'bg-slate-200 text-slate-600'
                  }`}>
                    {day.rainProb}%
                  </span>
                  <span className="font-bold text-slate-800 text-[11px] whitespace-nowrap text-right font-mono min-w-[84px]">
                    {day.tempMax}° / {day.tempMin}°
                  </span>
                </div>
              </div>
            ))}
          </div>

          <p className="text-[10px] text-slate-400 text-center pt-1 border-t border-slate-200">
            Auto-postpones valves if rain probability &gt; 60%
          </p>
        </div>
      </div>
    </div>
  );
};

export default WeatherCard;

