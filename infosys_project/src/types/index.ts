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
  currentMoisture: number; // percentage
  moistureThresholdMin: number; // Low moisture trigger %
  moistureThresholdMax: number; // Sufficient moisture cutoff %
  moistureStatus: MoistureCondition;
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

export interface WeatherCondition {
  location: string;
  state: string;
  currentTemp: number; // in Celsius
  tempFeel: number;
  humidity: number; // %
  rainfallProbability: number; // %
  rainfallForecastMm: number;
  condition: 'Sunny' | 'Partly Cloudy' | 'Cloudy' | 'Light Rain' | 'Thunderstorm';
  windSpeedKmh: number;
  uvIndex: number;
  evapotranspirationEt0Mm: number; // mm/day
  lastUpdated: string;
  dailyForecast: {
    day: string;
    tempMax: number;
    tempMin: number;
    condition: string;
    rainProb: number;
  }[];
}

export type IrrigationStatus = 'scheduled' | 'in_progress' | 'completed' | 'cancelled';

export interface IrrigationSchedule {
  id: string;
  fieldId: string;
  fieldName: string;
  cropType: string;
  recommendedTime: string;
  durationMinutes: number;
  recommendedWaterLiters: number;
  status: IrrigationStatus;
  isAiRecommendation: boolean;
  aiConfidencePercentage: number;
  justification: string;
  valveZone: string;
}

export type AlertSeverity = 'critical' | 'warning' | 'info';
export type AlertCategory = 
  | 'low_moisture' 
  | 'drought_risk' 
  | 'overwatering_warning' 
  | 'sensor_disconnected' 
  | 'irrigation_recommendation';

export interface AlertNotification {
  id: string;
  category: AlertCategory;
  severity: AlertSeverity;
  title: string;
  message: string;
  fieldName?: string;
  fieldId?: string;
  timestamp: string;
  read: boolean;
  actionRequired?: string;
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

export interface AIChatMessage {
  message_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  model_used?: string;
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
    air_temperature?: number;
    humidity?: number;
    weather_condition?: string;
  };
  created_at: string;
}

export interface AIHealthStatus {
  status: string;
  provider: string;
  model: string;
  is_pretrained: boolean;
  description: string;
  ollama_available: boolean;
}
