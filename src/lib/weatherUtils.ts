import { WeatherCondition } from '@/types';

/**
 * Maps raw FastAPI WeatherResponse JSON into the frontend WeatherCondition view model.
 * Never fabricates temperatures or forecasts.
 */
export function mapApiWeatherToCondition(data: any): WeatherCondition {
  const resolvedRaw = String(data.location_resolved || data.field_name || 'Field Location');
  const parts = resolvedRaw.split(',').map((s: string) => s.trim()).filter(Boolean);
  const location = parts[0] || resolvedRaw;
  const state = parts.slice(1).join(', ') || '';

  const currentTemp = Number(Number(data.temperature).toFixed(1));
  const feelsLike =
    data.feels_like !== null && data.feels_like !== undefined
      ? Number(Number(data.feels_like).toFixed(1))
      : currentTemp;

  const humidity = Math.round(Number(data.humidity ?? 0));
  const rainfallProbability = Math.round(Number(data.rainfall_probability ?? 0));
  const rainfallForecastMm = Number(Number(data.expected_precipitation_mm ?? 0).toFixed(1));
  const windSpeedKmh = Number(Number(data.wind_speed ?? 0).toFixed(1));
  const et0 =
    data.et0_mm !== null && data.et0_mm !== undefined
      ? Number(Number(data.et0_mm).toFixed(2))
      : 0;

  const hourlyRaw: any[] = Array.isArray(data.hourly_forecast) && data.hourly_forecast.length > 0
    ? data.hourly_forecast
    : Array.isArray(data.upcoming_forecast)
      ? data.upcoming_forecast
      : [];

  const hourlyForecast = hourlyRaw.map((h: any) => {
    const dt = new Date(h.forecast_timestamp);
    const timeLabel = isNaN(dt.getTime())
      ? String(h.forecast_timestamp || '')
      : dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    return {
      time: timeLabel,
      timestamp: String(h.forecast_timestamp || ''),
      temp: Number(Number(h.temperature).toFixed(1)),
      feelsLike: h.feels_like !== undefined && h.feels_like !== null ? Number(Number(h.feels_like).toFixed(1)) : undefined,
      humidity: h.humidity !== undefined && h.humidity !== null ? Math.round(Number(h.humidity)) : undefined,
      condition: String(h.weather_condition || 'Clear'),
      rainProb: Math.round(Number(h.rainfall_probability ?? 0)),
      rainMm: Number(Number(h.expected_precipitation_mm ?? 0).toFixed(1)),
      windKmh: Number(Number(h.wind_speed ?? 0).toFixed(1)),
      icon: h.weather_icon || undefined,
    };
  });

  const dailyRaw: any[] = Array.isArray(data.daily_forecast) ? data.daily_forecast : [];
  const dailyForecast = dailyRaw.map((d: any) => ({
    day: String(d.day_label || d.date || ''),
    date: d.date ? String(d.date) : undefined,
    tempMax: Number(Number(d.temp_max).toFixed(1)),
    tempMin: Number(Number(d.temp_min).toFixed(1)),
    condition: String(d.weather_condition || 'Clear'),
    rainProb: Math.round(Number(d.rainfall_probability ?? 0)),
    rainMm: Number(Number(d.expected_precipitation_mm ?? 0).toFixed(1)),
    windKmh: d.wind_speed !== undefined ? Number(Number(d.wind_speed).toFixed(1)) : undefined,
    icon: d.weather_icon || undefined,
    et0Mm: d.et0_mm !== undefined && d.et0_mm !== null ? Number(Number(d.et0_mm).toFixed(2)) : undefined,
  }));

  const updatedDate = data.created_at || data.forecast_timestamp;
  const parsedUpdated = updatedDate ? new Date(updatedDate) : new Date();
  const lastUpdated = isNaN(parsedUpdated.getTime())
    ? 'Just now'
    : parsedUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

  return {
    fieldId: data.field_id,
    fieldName: data.field_name,
    location,
    state,
    locationSource: data.location_source,
    latitude: data.latitude ?? undefined,
    longitude: data.longitude ?? undefined,
    currentTemp,
    tempFeel: feelsLike,
    tempMin: data.temp_min !== undefined && data.temp_min !== null ? Number(Number(data.temp_min).toFixed(1)) : undefined,
    tempMax: data.temp_max !== undefined && data.temp_max !== null ? Number(Number(data.temp_max).toFixed(1)) : undefined,
    humidity,
    rainfallProbability,
    rainfallForecastMm,
    condition: String(data.weather_condition || 'Clear'),
    weatherIcon: data.weather_icon || undefined,
    windSpeedKmh,
    uvIndex: 0,
    evapotranspirationEt0Mm: et0,
    sunrise: data.sunrise || undefined,
    sunset: data.sunset || undefined,
    lastUpdated,
    forecastTimestamp: data.forecast_timestamp,
    provider: data.provider || 'weather-api',
    isLive: Boolean(data.is_live),
    statusMessage: data.status_message,
    irrigationRecommendation: data.irrigation_recommendation,
    delayExplanation: data.delay_explanation,
    shouldDelayIrrigation: Boolean(data.should_delay_irrigation),
    hourlyForecast,
    dailyForecast,
  };
}
