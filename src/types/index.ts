export type LanguageCode = 'en' | 'hi' | 'kn';

export interface FarmerUser {
  id: string;
  fullName: string;
  email: string;
  mobile: string;
  state: string;
  district: string;
  preferredLanguage: LanguageCode;
  createdAt: string;
  avatarUrl?: string;
}

export type MoistureCondition = 'low' | 'moderate' | 'sufficient' | 'excess';
export type SensorConnectivity = 'online' | 'offline' | 'weak';

export type CropGrowthStage = 
  | 'Seedling'
  | 'Germination' 
  | 'Vegetative' 
  | 'Flowering' 
  | 'Yield Formation' 
  | 'Maturity'
  | 'Ripening / Maturity';

export type SoilType = 
  | 'Clay'
  | 'Sandy'
  | 'Loamy'
  | 'Black Soil'
  | 'Red Soil'
  | 'Alluvial Soil' 
  | 'Black Cotton Soil' 
  | 'Laterite Soil' 
  | 'Sandy Loam' 
  | 'Clay Loam';

export type EffectiveSensorStatus = 'online' | 'stale' | 'offline';

export interface FieldSensorSummary {
  sensorId: string;
  fieldId: string;
  sensorType: string;
  sensorStatus: string;
  effectiveStatus: EffectiveSensorStatus;
  isStale: boolean;
  latestReadingTimestamp?: string | null;
  latestSoilMoisture?: number | null;
  latestReadingIsSimulated?: boolean | null;
  lastHeartbeat?: string | null;
}

export interface Field {
  id: string;
  name: string;
  cropName: string;
  cropType: string;
  location: string;
  area: number;
  areaUnit: 'Acres' | 'Hectares';
  growthStage: CropGrowthStage;
  soilType: SoilType;
  sensorId: string;
  sensorStatus: SensorConnectivity;
  effectiveSensorStatus?: EffectiveSensorStatus;
  sensors?: FieldSensorSummary[];
  currentMoisture: number; // percentage
  moistureThresholdMin: number; // Low moisture trigger %
  moistureThresholdMax: number; // Sufficient moisture cutoff %
  moistureStatus: MoistureCondition;
  moistureTier?: 'critical' | 'warning' | 'healthy' | 'unknown';
  hasReading?: boolean;
  latestReadingTimestamp?: string | null;
  latestReadingIsSimulated?: boolean;
  isStaleReading?: boolean;
  lastUpdated: string;
  irrigationStatus: 'idle' | 'irrigating' | 'scheduled_today';
  waterQuantityTodayLiters: number;

  // Extended Farm & Farmer Registration Information
  farmerName?: string;
  mobileNumber?: string;
  emailAddress?: string;
  farmName?: string;
  state?: string;
  district?: string;
  village?: string;
  latitude?: number;
  longitude?: number;
  gpsLatitude?: number;
  gpsLongitude?: number;
  cropVariety?: string;
  sowingDate?: string;
  cropSowingDate?: string;
  sensorType?: string;
  sensorInstallationDate?: string;
  sensorLocationInField?: string;
}

export interface SensorReadingRecord {
  id: string;
  fieldId: string;
  fieldName: string;
  sensorId: string;
  soilMoisture: number; // 0 - 100%
  soilTemperature: number; // °C
  airTemperature?: number; // °C
  soilPh?: number;
  readingDate: string;
  readingTime: string;
  sensorStatus: 'Online' | 'Offline';
  submittedAt: string;
  notes?: string;
}

export interface WeatherHourlyPoint {
  time: string;
  timestamp: string;
  temp: number;
  feelsLike?: number;
  humidity?: number;
  condition: string;
  rainProb: number;
  rainMm: number;
  windKmh: number;
  icon?: string;
}

export interface WeatherDailyPoint {
  day: string;
  date?: string;
  tempMax: number;
  tempMin: number;
  condition: string;
  rainProb: number;
  rainMm?: number;
  windKmh?: number;
  icon?: string;
  et0Mm?: number;
}

export interface WeatherCondition {
  fieldId?: string;
  fieldName?: string;
  location: string;
  state: string;
  locationSource?: string;
  latitude?: number;
  longitude?: number;
  currentTemp: number; // in Celsius
  tempFeel: number;
  tempMin?: number;
  tempMax?: number;
  humidity: number; // %
  rainfallProbability: number; // %
  rainfallForecastMm: number;
  condition: 'Sunny' | 'Partly Cloudy' | 'Cloudy' | 'Light Rain' | 'Thunderstorm' | string;
  weatherIcon?: string;
  windSpeedKmh: number;
  uvIndex: number;
  evapotranspirationEt0Mm: number; // mm/day
  sunrise?: string;
  sunset?: string;
  lastUpdated: string;
  forecastTimestamp?: string;
  provider?: string;
  isLive?: boolean;
  statusMessage?: string;
  irrigationRecommendation?: string;
  delayExplanation?: string;
  shouldDelayIrrigation?: boolean;
  hourlyForecast?: WeatherHourlyPoint[];
  dailyForecast: WeatherDailyPoint[];
}

export type IrrigationStatus =
  | 'scheduled'
  | 'in_progress'
  | 'completed'
  | 'postponed'
  | 'cancelled'
  | 'not_required'
  | 'insufficient_data'
  | 'stale_sensor';

export interface IrrigationSchedule {
  id: string;
  scheduleId?: string;
  fieldId: string;
  fieldName: string;
  cropType: string;
  growthStage?: string;
  areaAcres?: number | null;
  currentSoilMoisture?: number | null;
  thresholdMin?: number | null;
  thresholdMax?: number | null;
  irrigationRequired?: boolean;
  action?: string;
  statusIndicator?: 'irrigation_required' | 'not_required' | 'rainfall_expected' | 'insufficient_data' | 'stale_sensor';
  urgency?: string;
  recommendedDate?: string;
  recommendedTime: string;
  recommendedStartTime?: string;
  durationMinutes: number;
  recommendedWaterLiters: number;
  recommendedVolumeLiters?: number | null;
  estimatedRequirementLiters?: number | null;
  mlPredictedVolumeLiters?: number | null;
  actualRecordedWaterLiters?: number | null;
  status: IrrigationStatus;
  isAiRecommendation: boolean;
  aiConfidencePercentage: number | null;
  justification: string;
  explanationsI18n?: Record<string, string>;
  valveZone: string;
  weatherConsideration?: string;
  weatherAvailable?: boolean;
  expectedPrecipitationMm?: number | null;
  rainProbabilityPct?: number | null;
  etcMm?: number | null;
  decisionSource?: string;
  modelUsed?: string;
  modelVersion?: string | null;
  predictionTimestamp?: string | null;
  generatedAt?: string;
  inputFreshness?: string;
  isStaleSensor?: boolean;
  isSimulatedSensor?: boolean | null;
  insufficientData?: boolean;
  fallbackReason?: string | null;
  flowRateLitersPerMin?: number;
  weatherDeferral?: boolean;
  overwateringPrevented?: boolean;
  duplicatePrevented?: boolean;
  valveActive?: boolean;
  waterConservedLiters?: number;
  completedAt?: string | null;
  postponedUntil?: string | null;
  cancelledAt?: string | null;
  statusReason?: string | null;
}

export type AlertSeverity = 'critical' | 'high' | 'medium' | 'low' | 'warning' | 'info';
export type AlertLifecycleStatus = 'active' | 'acknowledged' | 'resolved' | 'dismissed';
export type AlertCategory = 
  | 'low_moisture' 
  | 'drought_risk' 
  | 'overwatering_warning' 
  | 'sensor_disconnected' 
  | 'irrigation_recommendation';

export interface AlertNotification {
  id: string;
  dbId?: string;
  alertType?: string;
  category: AlertCategory;
  severity: AlertSeverity;
  source?: 'rule' | 'ml';
  sourceLabel?: string;
  status?: AlertLifecycleStatus;
  title: string;
  message: string;
  recommendedAction?: string;
  fieldName?: string;
  fieldId?: string;
  sensorId?: string;
  timestamp: string;
  timestampIso?: string;
  createdAt?: string;
  acknowledgedAt?: string | null;
  resolvedAt?: string | null;
  dismissedAt?: string | null;
  read: boolean;
  actionRequired?: string;
  currentMoisture?: number;
  thresholdMin?: number;
  thresholdMax?: number;
  mlModelName?: string | null;
  mlConfidencePct?: number | null;
  mlProbability?: number | null;
  mlRecommendedLiters?: number | null;
}

export interface AlertSummaryCounts {
  mlAvailable: boolean;
  totalAlerts: number;
  criticalCount: number;
  highCount: number;
  mediumCount: number;
  lowCount: number;
  activeCount: number;
  acknowledgedCount: number;
  resolvedCount: number;
  dismissedCount: number;
}

export interface MoistureTrendPoint {
  time: string;
  moisture: number;
  optimalMin: number;
  optimalMax: number;
}

export interface WaterUsageRecord {
  day: string;
  traditionalUsage: number; // in Liters
  aiOptimizedUsage: number; // in Liters
  waterSaved: number; // in Liters
}

export interface HistoricalIrrigationActivity {
  id: string;
  date: string; // ISO date or 'YYYY-MM-DD HH:mm'
  fieldName: string;
  fieldId?: string;
  cropName: string;
  cropType?: string;
  durationMinutes: number;
  waterAppliedLiters: number;
  method: 'Drip' | 'Sprinkler' | 'Subsurface' | 'Micro-Sprinkler' | 'Basin / Furrow' | string;
  efficiencyScore: number; // % (0-100)
  triggerType?: 'AI Automated' | 'Scheduled Pulse' | 'Manual Override' | string;
  soilMoistureBefore?: number;
  soilMoistureAfter?: number;
}

export interface DashboardMetrics {
  totalRegisteredFields: number;
  activeSensors: number;
  totalSensors: number;
  fieldsRequiringIrrigation: number;
  waterUsageTodayLiters: number;
  waterSavedThisWeekLiters: number;
  averageSoilMoisture: number;
}

export interface MLPredictionSummary {
  field_id: string;
  field_name: string;
  crop_type?: string;
  requires_irrigation?: boolean;
  recommended_volume_liters?: number;
  confidence_pct?: number;
  model_used?: string;
  recommended_start_time?: string;
}

export interface AIChatMessage {
  message_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  model_used?: string;
  ml_model_used?: string;
  explanation_source?: string;
  is_pretrained?: boolean;
  language?: string;
  context_grounding?: {
    field_id?: string;
    field_name?: string;
    crop_type?: string;
    growth_stage?: string;
    soil_type?: string;
    latest_soil_moisture?: number;
    moisture_status?: string;
    sensor_status?: string;
    reading_timestamp?: string;
    is_stale?: boolean;
    staleness_note?: string;
    air_temperature?: number;
    humidity?: number;
    weather_condition?: string;
    active_alerts_count?: number;
    active_alerts_summary?: string[];
    recent_irrigation_count?: number;
    last_irrigation_at?: string;
    ml_prediction?: MLPredictionSummary;
    explanation_provider?: string;
  };
  created_at: string;
}

export interface AIHealthStatus {
  status: string;
  provider: string;
  model: string;
  is_pretrained: boolean;
  description: string;
  sarvam_configured?: boolean;
  ollama_available: boolean;
  stt_model?: string;
  tts_model?: string;
  chat_model?: string;
}

export type ValveCommandLifecycleStatus =
  | 'PENDING'
  | 'SENT'
  | 'ACKNOWLEDGED'
  | 'RUNNING'
  | 'COMPLETED'
  | 'FAILED'
  | 'TIMEOUT'
  | 'CANCELLED'
  | 'EMERGENCY_STOPPED';

export interface ValveCommand {
  command_id: string;
  field_id: string;
  field_name: string;
  device_id: string;
  device_name?: string | null;
  schedule_id?: string | null;
  command_type: 'OPEN' | 'CLOSE' | 'EMERGENCY_STOP' | string;
  trigger_mode: string;
  execution_source: 'wokwi' | 'physical' | string;
  status: ValveCommandLifecycleStatus;
  requested_duration_seconds: number;
  max_duration_seconds: number;
  target_volume_liters?: number | null;
  actual_duration_seconds?: number | null;
  actual_water_liters?: number | null;
  confirmed_by_farmer: boolean;
  safety_checks: Record<string, any>;
  reason?: string | null;
  failure_reason?: string | null;
  acknowledged_valve_state?: string | null;
  device_message?: string | null;
  created_at?: string | null;
  sent_at?: string | null;
  acknowledged_at?: string | null;
  started_at?: string | null;
  expires_at?: string | null;
  completed_at?: string | null;
  updated_at?: string | null;
}

export interface FieldValveStatus {
  field_id: string;
  field_name: string;
  crop_type?: string | null;
  automation_enabled: boolean;
  max_irrigation_duration_minutes: number;
  max_water_volume_liters?: number | null;
  device_id?: string | null;
  device_name?: string | null;
  device_source?: 'wokwi' | 'physical' | string | null;
  connection_status: string;
  is_stale_sensor: boolean;
  valve_state: 'ON' | 'OFF' | 'ERROR' | string;
  last_valve_state_at?: string | null;
  active_command?: ValveCommand | null;
  last_execution?: ValveCommand | null;
}

export interface ValveControlOverview {
  fields: FieldValveStatus[];
  commands: ValveCommand[];
  stats: Record<string, number>;
}
