import { 
  Field, 
  WeatherCondition, 
  IrrigationSchedule, 
  AlertNotification, 
  WaterUsageRecord, 
  HistoricalIrrigationActivity,
  FarmerUser,
  MoistureTrendPoint
} from '../types';

export const INITIAL_USER: FarmerUser = {
  id: 'usr_farmer_001',
  fullName: 'Rajesh Patel',
  email: 'rajesh.farmer@example.com',
  mobile: '9876543210',
  state: 'Karnataka',
  district: 'Dharwad',
  preferredLanguage: 'en',
  createdAt: '2026-01-15T09:30:00Z',
  avatarUrl: '',
};

export const INITIAL_FIELDS: Field[] = [
  {
    id: 'fld-01',
    name: 'Field 1 – Rice',
    farmerName: 'Rajesh Patel',
    mobileNumber: '9876543210',
    emailAddress: 'rajesh.farmer@example.com',
    farmName: 'Green Valley Organic Farms',
    village: 'Navalgund',
    district: 'Dharwad',
    state: 'Karnataka',
    cropName: 'Rice (Paddy - Basmati)',
    cropType: 'Rice',
    cropVariety: 'Basmati 1121',
    cropSowingDate: '2026-01-10',
    location: 'North Basin, Plot 12',
    area: 3.5,
    areaUnit: 'Acres',
    growthStage: 'Vegetative',
    soilType: 'Clay',
    sensorId: 'SENS-RICE-01',
    sensorType: 'Capacitive FMCW Soil Probe',
    sensorInstallationDate: '2026-01-05',
    sensorLocationInField: 'Centre Plot (30cm root depth)',
    sensorStatus: 'online',
    currentMoisture: 72, // Optimal/High
    moistureThresholdMin: 50,
    moistureThresholdMax: 80,
    moistureStatus: 'sufficient', // Optimal
    lastUpdated: '5 mins ago',
    irrigationStatus: 'idle',
    waterQuantityTodayLiters: 1200,
  },
  {
    id: 'fld-02',
    name: 'Field 2 – Wheat',
    farmerName: 'Rajesh Patel',
    mobileNumber: '9876543210',
    emailAddress: 'rajesh.farmer@example.com',
    farmName: 'Green Valley Organic Farms',
    village: 'Navalgund',
    district: 'Dharwad',
    state: 'Karnataka',
    cropName: 'Wheat (Sharbati)',
    cropType: 'Wheat',
    cropVariety: 'Sharbati HD-2967',
    cropSowingDate: '2025-11-20',
    location: 'Sector 4 Ridge, Plot 8',
    area: 4.0,
    areaUnit: 'Acres',
    growthStage: 'Flowering',
    soilType: 'Black Soil',
    sensorId: 'SENS-WHEAT-02',
    sensorType: 'TDR Frequency Domain Probe',
    sensorInstallationDate: '2025-11-15',
    sensorLocationInField: 'East Sub-basin Root Level',
    sensorStatus: 'online',
    currentMoisture: 28, // Low
    moistureThresholdMin: 38,
    moistureThresholdMax: 65,
    moistureStatus: 'low', // Low
    lastUpdated: '12 mins ago',
    irrigationStatus: 'scheduled_today',
    waterQuantityTodayLiters: 1850,
  },
  {
    id: 'fld-03',
    name: 'Field 3 – Cotton',
    farmerName: 'Rajesh Patel',
    mobileNumber: '9876543210',
    emailAddress: 'rajesh.farmer@example.com',
    farmName: 'Green Valley Organic Farms',
    village: 'Navalgund',
    district: 'Dharwad',
    state: 'Karnataka',
    cropName: 'Cotton (Bt Hybrid)',
    cropType: 'Cotton',
    cropVariety: 'Bollgard II Hybrid',
    cropSowingDate: '2026-01-02',
    location: 'West Terrace Ridge, Plot 15',
    area: 5.2,
    areaUnit: 'Acres',
    growthStage: 'Vegetative',
    soilType: 'Loamy',
    sensorId: 'SENS-COTTON-03',
    sensorType: 'Capacitive FMCW Soil Probe',
    sensorInstallationDate: '2026-01-02',
    sensorLocationInField: 'Zone 3 Terrace Sub-surface',
    sensorStatus: 'online',
    currentMoisture: 48, // Moderate / Optimal
    moistureThresholdMin: 35,
    moistureThresholdMax: 60,
    moistureStatus: 'moderate', // Optimal
    lastUpdated: '8 mins ago',
    irrigationStatus: 'idle',
    waterQuantityTodayLiters: 2100,
  }
];

export interface SmartRecommendation {
  id: string;
  fieldId: string;
  fieldName: string;
  cropName: string;
  type: 'urgent_irrigation' | 'no_irrigation' | 'rain_delay';
  actionTitle: string;
  reason: string;
  suggestedTime: string;
  suggestedWaterQuantity: string;
  confidenceScore: number;
  urgency: 'high' | 'normal' | 'info';
}

export const SMART_RECOMMENDATIONS: SmartRecommendation[] = [
  {
    id: 'rec-01',
    fieldId: 'fld-02',
    fieldName: 'Field 2 – Wheat',
    cropName: 'Wheat (Sharbati)',
    type: 'urgent_irrigation',
    actionTitle: 'Irrigation Recommended',
    reason: 'Soil moisture is at 28%, significantly below the 38% crop wilting threshold during critical flowering stage.',
    suggestedTime: 'Today at 06:30 AM (or early morning)',
    suggestedWaterQuantity: '~1,800 Liters (45 min drip pulse)',
    confidenceScore: 95,
    urgency: 'high',
  },
  {
    id: 'rec-02',
    fieldId: 'fld-01',
    fieldName: 'Field 1 – Rice',
    cropName: 'Rice (Paddy - Basmati)',
    type: 'no_irrigation',
    actionTitle: 'No Irrigation Required',
    reason: 'Soil moisture is currently at 72%, within the optimal saturation band (50% - 80%). No water stress detected.',
    suggestedTime: 'Next check tomorrow at 08:00 AM',
    suggestedWaterQuantity: '0 Liters (Conserving water)',
    confidenceScore: 92,
    urgency: 'normal',
  },
  {
    id: 'rec-03',
    fieldId: 'fld-03',
    fieldName: 'Field 3 – Cotton',
    cropName: 'Cotton (Bt Hybrid)',
    type: 'rain_delay',
    actionTitle: 'Postpone Irrigation - Rain Expected',
    reason: 'Precipitation forecast predicts 65% chance of showers (12 mm) within next 36 hours. Postpone to avoid waterlogging and runoff.',
    suggestedTime: 'Deferred until Saturday after rainfall assessment',
    suggestedWaterQuantity: 'Delayed (~2,100 Liters conserved)',
    confidenceScore: 89,
    urgency: 'info',
  }
];

export interface SevenDayMoisturePoint {
  day: string;
  date: string;
  field1Rice: number;
  field2Wheat: number;
  field3Cotton: number;
  optimalMin: number;
  optimalMax: number;
}

export const SEVEN_DAY_MOISTURE_TRENDS: SevenDayMoisturePoint[] = [
  { day: 'Thu', date: 'Oct 30', field1Rice: 78, field2Wheat: 55, field3Cotton: 58, optimalMin: 40, optimalMax: 70 },
  { day: 'Fri', date: 'Oct 31', field1Rice: 75, field2Wheat: 49, field3Cotton: 55, optimalMin: 40, optimalMax: 70 },
  { day: 'Sat', date: 'Nov 01', field1Rice: 74, field2Wheat: 44, field3Cotton: 52, optimalMin: 40, optimalMax: 70 },
  { day: 'Sun', date: 'Nov 02', field1Rice: 71, field2Wheat: 38, field3Cotton: 50, optimalMin: 40, optimalMax: 70 },
  { day: 'Mon', date: 'Nov 03', field1Rice: 73, field2Wheat: 34, field3Cotton: 49, optimalMin: 40, optimalMax: 70 },
  { day: 'Tue', date: 'Nov 04', field1Rice: 70, field2Wheat: 30, field3Cotton: 47, optimalMin: 40, optimalMax: 70 },
  { day: 'Today', date: 'Nov 05', field1Rice: 72, field2Wheat: 28, field3Cotton: 48, optimalMin: 40, optimalMax: 70 },
];

export const MOISTURE_TRENDS_24H: MoistureTrendPoint[] = [
  { time: '00:00', moisture: 54, optimalMin: 40, optimalMax: 70 },
  { time: '03:00', moisture: 52, optimalMin: 40, optimalMax: 70 },
  { time: '06:00', moisture: 49, optimalMin: 40, optimalMax: 70 },
  { time: '09:00', moisture: 44, optimalMin: 40, optimalMax: 70 },
  { time: '12:00', moisture: 36, optimalMin: 40, optimalMax: 70 },
  { time: '14:00', moisture: 30, optimalMin: 40, optimalMax: 70 },
  { time: '16:00', moisture: 28, optimalMin: 40, optimalMax: 70 },
  { time: '18:00', moisture: 58, optimalMin: 40, optimalMax: 70 },
  { time: '21:00', moisture: 55, optimalMin: 40, optimalMax: 70 },
  { time: '23:59', moisture: 53, optimalMin: 40, optimalMax: 70 },
];

export const INITIAL_WEATHER: WeatherCondition = {
  location: 'Dharwad Agro-Station',
  state: 'Karnataka',
  currentTemp: 28,
  tempFeel: 30,
  humidity: 58,
  rainfallProbability: 15,
  rainfallForecastMm: 0.0,
  condition: 'Partly Cloudy',
  windSpeedKmh: 14,
  uvIndex: 6,
  evapotranspirationEt0Mm: 4.5,
  lastUpdated: 'Live Feed (Sample Demo Data)',
  dailyForecast: [
    { day: 'Today', tempMax: 31, tempMin: 21, condition: 'Partly Cloudy', rainProb: 15 },
    { day: 'Tomorrow', tempMax: 32, tempMin: 22, condition: 'Sunny', rainProb: 10 },
    { day: 'Friday', tempMax: 30, tempMin: 20, condition: 'Scattered Clouds', rainProb: 25 },
    { day: 'Saturday', tempMax: 27, tempMin: 19, condition: 'Light Showers', rainProb: 65 },
    { day: 'Sunday', tempMax: 28, tempMin: 19, condition: 'Scattered Rain', rainProb: 55 },
    { day: 'Monday', tempMax: 29, tempMin: 20, condition: 'Partly Cloudy', rainProb: 20 },
    { day: 'Tuesday', tempMax: 30, tempMin: 21, condition: 'Clear Sky', rainProb: 10 },
  ]
};

export interface DashboardScheduleItem {
  id: string;
  fieldName: string;
  cropName: string;
  recommendedDate: string;
  recommendedTime: string;
  estimatedDuration: string;
  waterQuantity: string;
  status: 'Scheduled' | 'Completed' | 'Pending';
}

export const INITIAL_SCHEDULE_TABLE: DashboardScheduleItem[] = [
  {
    id: 'sch-101',
    fieldName: 'Field 2 – Wheat',
    cropName: 'Wheat (Sharbati)',
    recommendedDate: 'Today (Nov 5)',
    recommendedTime: '06:30 AM',
    estimatedDuration: '45 mins',
    waterQuantity: '1,800 L',
    status: 'Scheduled',
  },
  {
    id: 'sch-102',
    fieldName: 'Field 1 – Rice',
    cropName: 'Rice (Basmati)',
    recommendedDate: 'Nov 4',
    recommendedTime: '07:00 AM',
    estimatedDuration: '60 mins',
    waterQuantity: '2,400 L',
    status: 'Completed',
  },
  {
    id: 'sch-103',
    fieldName: 'Field 3 – Cotton',
    cropName: 'Cotton (Bt Hybrid)',
    recommendedDate: 'Nov 6',
    recommendedTime: '05:45 PM',
    estimatedDuration: '30 mins',
    waterQuantity: '1,200 L',
    status: 'Pending',
  },
  {
    id: 'sch-104',
    fieldName: 'Field 2 – Wheat (Cycle 2)',
    cropName: 'Wheat (Sharbati)',
    recommendedDate: 'Nov 8',
    recommendedTime: '06:30 AM',
    estimatedDuration: '40 mins',
    waterQuantity: '1,600 L',
    status: 'Scheduled',
  }
];

export const INITIAL_SCHEDULES: IrrigationSchedule[] = [
  {
    id: 'sch-001',
    fieldId: 'fld-02',
    fieldName: 'Field 2 – Wheat',
    cropType: 'Wheat (Sharbati)',
    recommendedTime: '06:30 AM',
    durationMinutes: 45,
    recommendedWaterLiters: 1800,
    status: 'scheduled',
    isAiRecommendation: true,
    aiConfidencePercentage: 95,
    justification: 'Moisture at 28% below 38% threshold. Early morning cycle minimizes evaporative loss.',
    valveZone: 'Zone #2',
  },
  {
    id: 'sch-002',
    fieldId: 'fld-01',
    fieldName: 'Field 1 – Rice',
    cropType: 'Rice (Basmati)',
    recommendedTime: 'Yesterday 07:00 AM',
    durationMinutes: 60,
    recommendedWaterLiters: 2400,
    status: 'completed',
    isAiRecommendation: true,
    aiConfidencePercentage: 92,
    justification: 'Paddy basin hydration cycle completed.',
    valveZone: 'Zone #1',
  },
  {
    id: 'sch-003',
    fieldId: 'fld-03',
    fieldName: 'Field 3 – Cotton',
    cropType: 'Cotton (Bt Hybrid)',
    recommendedTime: 'Nov 6 05:45 PM',
    durationMinutes: 30,
    recommendedWaterLiters: 1200,
    status: 'scheduled',
    isAiRecommendation: true,
    aiConfidencePercentage: 89,
    justification: 'Rain delayed. Scheduled after precipitation evaluation.',
    valveZone: 'Zone #3',
  }
];

export const INITIAL_ALERTS: AlertNotification[] = [
  {
    id: 'alt-01',
    category: 'low_moisture',
    severity: 'critical',
    title: 'Low Soil Moisture Alert',
    message: 'Field 2 – Wheat moisture dropped to 28% (Critical threshold: 38%). Immediate watering recommended.',
    fieldName: 'Field 2 – Wheat',
    fieldId: 'fld-02',
    timestamp: '10 mins ago',
    read: false,
    actionRequired: 'Trigger Drip Valve',
  },
  {
    id: 'alt-02',
    category: 'sensor_disconnected',
    severity: 'warning',
    title: 'Sensor Disconnected Warning',
    message: 'Telemetry node SENS-AUX-04 stopped heartbeats for 45 minutes. Battery or antenna check advised.',
    fieldName: 'Auxiliary Plot',
    timestamp: '1 hour ago',
    read: false,
    actionRequired: 'Check Diagnostics',
  },
  {
    id: 'alt-03',
    category: 'overwatering_warning',
    severity: 'warning',
    title: 'Heavy Rainfall Expected (Rain Delay)',
    message: 'Saturday forecast shows 65% probability of heavy showers. Irrigation postponed for Field 3 – Cotton.',
    fieldName: 'Field 3 – Cotton',
    fieldId: 'fld-03',
    timestamp: '2 hours ago',
    read: false,
    actionRequired: 'View Forecast',
  },
  {
    id: 'alt-04',
    category: 'overwatering_warning',
    severity: 'info',
    title: 'Possible Overwatering Detected',
    message: 'Root zone saturation at 78% in Field 1 – Rice. Automated drainage valve recommended to prevent hypoxia.',
    fieldName: 'Field 1 – Rice',
    fieldId: 'fld-01',
    timestamp: 'Yesterday',
    read: true,
  },
  {
    id: 'alt-05',
    category: 'irrigation_recommendation',
    severity: 'info',
    title: 'AI Smart Irrigation Schedule Ready',
    message: 'Optimal morning schedule calculated saving ~450 Liters of water and 1.2 kWh electricity.',
    fieldName: 'Field 2 – Wheat',
    fieldId: 'fld-02',
    timestamp: 'Yesterday',
    read: true,
  }
];

export const WEEKLY_WATER_USAGE: WaterUsageRecord[] = [
  { day: 'Mon', traditionalUsage: 4200, aiOptimizedUsage: 2900, waterSaved: 1300 },
  { day: 'Tue', traditionalUsage: 3900, aiOptimizedUsage: 2750, waterSaved: 1150 },
  { day: 'Wed', traditionalUsage: 4500, aiOptimizedUsage: 3100, waterSaved: 1400 },
  { day: 'Thu', traditionalUsage: 4100, aiOptimizedUsage: 2600, waterSaved: 1500 },
  { day: 'Fri', traditionalUsage: 4300, aiOptimizedUsage: 2850, waterSaved: 1450 },
  { day: 'Sat', traditionalUsage: 3800, aiOptimizedUsage: 2200, waterSaved: 1600 },
  { day: 'Sun', traditionalUsage: 4400, aiOptimizedUsage: 2950, waterSaved: 1450 },
];

export const HISTORICAL_ACTIVITIES: HistoricalIrrigationActivity[] = [
  {
    id: 'act-01',
    date: '2026-11-05 06:15',
    fieldName: 'Field 2 – Wheat',
    fieldId: 'fld-02',
    cropName: 'Wheat (Sharbati)',
    cropType: 'Wheat',
    durationMinutes: 45,
    waterAppliedLiters: 1800,
    method: 'Drip',
    efficiencyScore: 96,
    triggerType: 'AI Automated',
    soilMoistureBefore: 28,
    soilMoistureAfter: 54,
  },
  {
    id: 'act-02',
    date: '2026-11-04 07:00',
    fieldName: 'Field 1 – Rice',
    fieldId: 'fld-01',
    cropName: 'Rice (Basmati)',
    cropType: 'Rice',
    durationMinutes: 60,
    waterAppliedLiters: 2400,
    method: 'Micro-Sprinkler',
    efficiencyScore: 94,
    triggerType: 'AI Automated',
    soilMoistureBefore: 62,
    soilMoistureAfter: 78,
  },
  {
    id: 'act-03',
    date: '2026-11-03 17:30',
    fieldName: 'Field 3 – Cotton',
    fieldId: 'fld-03',
    cropName: 'Cotton (Bt Hybrid)',
    cropType: 'Cotton',
    durationMinutes: 35,
    waterAppliedLiters: 1350,
    method: 'Sprinkler',
    efficiencyScore: 91,
    triggerType: 'Scheduled Pulse',
    soilMoistureBefore: 38,
    soilMoistureAfter: 52,
  },
  {
    id: 'act-04',
    date: '2026-11-02 06:00',
    fieldName: 'Field 2 – Wheat',
    fieldId: 'fld-02',
    cropName: 'Wheat (Sharbati)',
    cropType: 'Wheat',
    durationMinutes: 40,
    waterAppliedLiters: 1600,
    method: 'Drip',
    efficiencyScore: 97,
    triggerType: 'AI Automated',
    soilMoistureBefore: 32,
    soilMoistureAfter: 56,
  },
  {
    id: 'act-05',
    date: '2026-11-01 18:00',
    fieldName: 'Field 1 – Rice',
    fieldId: 'fld-01',
    cropName: 'Rice (Basmati)',
    cropType: 'Rice',
    durationMinutes: 75,
    waterAppliedLiters: 3000,
    method: 'Basin / Furrow',
    efficiencyScore: 88,
    triggerType: 'Manual Override',
    soilMoistureBefore: 55,
    soilMoistureAfter: 76,
  },
  {
    id: 'act-06',
    date: '2026-10-31 05:45',
    fieldName: 'Field 3 – Cotton',
    fieldId: 'fld-03',
    cropName: 'Cotton (Bt Hybrid)',
    cropType: 'Cotton',
    durationMinutes: 30,
    waterAppliedLiters: 1200,
    method: 'Subsurface',
    efficiencyScore: 98,
    triggerType: 'AI Automated',
    soilMoistureBefore: 36,
    soilMoistureAfter: 50,
  },
  {
    id: 'act-07',
    date: '2026-10-30 06:30',
    fieldName: 'Field 2 – Wheat',
    fieldId: 'fld-02',
    cropName: 'Wheat (Sharbati)',
    cropType: 'Wheat',
    durationMinutes: 50,
    waterAppliedLiters: 2000,
    method: 'Drip',
    efficiencyScore: 95,
    triggerType: 'AI Automated',
    soilMoistureBefore: 30,
    soilMoistureAfter: 58,
  },
  {
    id: 'act-08',
    date: '2026-10-28 07:15',
    fieldName: 'Field 1 – Rice',
    fieldId: 'fld-01',
    cropName: 'Rice (Basmati)',
    cropType: 'Rice',
    durationMinutes: 60,
    waterAppliedLiters: 2350,
    method: 'Micro-Sprinkler',
    efficiencyScore: 93,
    triggerType: 'Scheduled Pulse',
    soilMoistureBefore: 60,
    soilMoistureAfter: 77,
  }
];

export const INDIAN_STATES_DISTRICTS: Record<string, string[]> = {
  'Karnataka': ['Dharwad', 'Belagavi', 'Mandya', 'Mysuru', 'Ballari', 'Shivamogga', 'Bagalkote', 'Vijayapura'],
  'Maharashtra': ['Pune', 'Nashik', 'Solapur', 'Kolhapur', 'Ahmednagar', 'Nagpur', 'Aurangabad', 'Satara'],
  'Punjab': ['Ludhiana', 'Amritsar', 'Patiala', 'Jalandhar', 'Bathinda', 'Sangrur', 'Ferozepur'],
  'Uttar Pradesh': ['Varanasi', 'Lucknow', 'Prayagraj', 'Agra', 'Meerut', 'Gorakhpur', 'Bareilly'],
  'Tamil Nadu': ['Coimbatore', 'Thanjavur', 'Madurai', 'Tiruchirappalli', 'Salem', 'Erode'],
  'Andhra Pradesh': ['Guntur', 'Krishna', 'Kurnool', 'Anantapur', 'East Godavari', 'Chittoor'],
  'Telangana': ['Warangal', 'Nalgonda', 'Khammam', 'Karimnagar', 'Nizamabad', 'Mahbubnagar'],
  'Gujarat': ['Rajkot', 'Surat', 'Vadodara', 'Ahmedabad', 'Junagadh', 'Mehsana', 'Bhavnagar'],
  'Haryana': ['Karnal', 'Hisar', 'Ambala', 'Rohtak', 'Sirsa', 'Kurukshetra'],
  'Madhya Pradesh': ['Indore', 'Bhopal', 'Ujjain', 'Jabalpur', 'Hoshangabad', 'Gwalior'],
};

export const CROP_PRESETS = [
  { name: 'Rice (Paddy)', type: 'Cereal / Grain', defaultMin: 50, defaultMax: 80, durationAvg: 60 },
  { name: 'Wheat', type: 'Cereal / Grain', defaultMin: 38, defaultMax: 65, durationAvg: 45 },
  { name: 'Cotton', type: 'Fiber Crop', defaultMin: 35, defaultMax: 60, durationAvg: 40 },
  { name: 'Tomato', type: 'Vegetable', defaultMin: 45, defaultMax: 75, durationAvg: 30 },
  { name: 'Sugarcane', type: 'Cash Crop', defaultMin: 55, defaultMax: 85, durationAvg: 75 },
  { name: 'Maize / Corn', type: 'Cereal / Grain', defaultMin: 35, defaultMax: 65, durationAvg: 45 },
];
